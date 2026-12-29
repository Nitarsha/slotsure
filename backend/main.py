import json
from zoneinfo import ZoneInfo
import hashlib, hmac, os, secrets, time
from datetime import datetime, timedelta, timezone
import psycopg
from dotenv import load_dotenv

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from psycopg.rows import dict_row
from pydantic import BaseModel
from groq import Groq
from ml.predict import predict_no_show

load_dotenv()
DB = os.environ["DATABASE_URL"]
SECRET = os.environ["SECRET_KEY"].encode()
DOMAIN = os.getenv("EMAIL_DOMAIN", "college.edu")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

GROQ_MODEL = "openai/gpt-oss-20b"

groq_client = (
    Groq(api_key=GROQ_API_KEY)
    if GROQ_API_KEY else None
)
MAX_ACTIVE = 3

app = FastAPI(title="SlotSure")
app.add_middleware(CORSMiddleware, allow_methods=["*"], allow_headers=["*"],
                   allow_origins=os.getenv("FRONTEND_URL", "http://localhost:5173").split(","))


def db():
    # one transaction per request: commit on success, rollback on error
    with psycopg.connect(DB, row_factory=dict_row) as conn:
        yield conn


# scope="function" commits BEFORE the response is sent
Conn = Depends(db, scope="function")


def sign(data: str) -> str:
    return hmac.new(SECRET, data.encode(), hashlib.sha256).hexdigest()


def make_token(user_id: int) -> str:
    data = f"{user_id}.{int(time.time()) + 86400}"  # valid for 1 day
    return f"{data}.{sign(data)}"


def hash_password(password: str, salt: str) -> str:
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600_000)
    return f"{salt}${digest.hex()}"


from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security = HTTPBearer()

def current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    conn=Conn
):
    authorization = f"Bearer {credentials.credentials}"

    try:
        uid, exp, sig = authorization.removeprefix("Bearer ").split(".")
        if not hmac.compare_digest(sig.encode(), sign(f"{uid}.{exp}").encode()) or int(exp) < time.time():
            raise ValueError
    except ValueError:
        raise HTTPException(401, "Please log in")

    user = conn.execute(
        "SELECT id, email, is_admin FROM users WHERE id=%s", [uid]
    ).fetchone()

    if not user:
        raise HTTPException(401, "Please log in")

    return user
    


class Credentials(BaseModel):
    email: str
    password: str


@app.post("/register", status_code=201)
def register(c: Credentials, conn=Conn):
    email = c.email.strip().lower()
    name, _, domain = email.partition("@")
    if not name or domain != DOMAIN or len(c.password) < 8:
        raise HTTPException(400, f"Use an @{DOMAIN} email and a password of 8+ characters")
    row = conn.execute(
        """INSERT INTO users(email, password_hash) VALUES (%s, %s)
           ON CONFLICT DO NOTHING RETURNING id""",
        [email, hash_password(c.password, secrets.token_hex(16))],
    ).fetchone()
    if not row:
        raise HTTPException(409, "Account already exists")
    return {"token": make_token(row["id"])}


@app.post("/login")
def login(c: Credentials, conn=Conn):
    key = c.email.strip().lower()
    if too_many(FAILS, key, 5, 300):
        raise HTTPException(429, "Too many attempts. Try again in 5 minutes")
    user = conn.execute(
        "SELECT id, password_hash FROM users WHERE email=%s", [c.email.strip().lower()]
    ).fetchone()
    salt = user["password_hash"].split("$")[0] if user else ""
    if not user or not hmac.compare_digest(user["password_hash"], hash_password(c.password, salt)):
        FAILS[key].append(time.time())
        raise HTTPException(401, "Wrong email or password")
    return {"token": make_token(user["id"])}


@app.get("/me")
def me(user=Depends(current_user)):
    return user


def release_no_shows(conn):
    """Free slots not checked in within 10 minutes of the start (or of booking, if later)."""
    conn.execute("""UPDATE bookings SET status='no_show' WHERE status='booked'
        AND now() > greatest(lower(during), created_at) + interval '10 minutes'""")


@app.get("/resources")
def resources(conn=Conn):
    return conn.execute("SELECT id, name FROM resources ORDER BY id").fetchall()


@app.get("/resources/{rid}/bookings")
def taken_slots(rid: int, conn=Conn):
    release_no_shows(conn)
    return conn.execute("""SELECT lower(during) AS start, status FROM bookings
        WHERE resource_id=%s AND status IN ('booked','checked_in') AND upper(during) > now()
        UNION ALL SELECT start, 'blocked' FROM blocks
        WHERE resource_id=%s AND start > now() ORDER BY 1""", [rid, rid]).fetchall()


class AIBookingRequest(BaseModel):
    message: str

@app.post("/ai/parse-booking")
def parse_booking(
    request: AIBookingRequest,
    user=Depends(current_user),
    conn=Conn
):
    if too_many(AI_CALLS, user["id"], 10, 60):
        raise HTTPException(429, "Too many AI requests. Wait a minute")
    AI_CALLS[user["id"]].append(time.time())
    if not groq_client:
        raise HTTPException(503, "Groq API key is not configured")

    # Get actual resources from database
    resources_list = conn.execute(
        "SELECT id, name FROM resources ORDER BY id"
    ).fetchall()

    if not resources_list:
        raise HTTPException(404, "No resources available")

    # Current Indian date and time
    current_time = datetime.now(ZoneInfo("Asia/Kolkata"))

    prompt = f"""
You are an assistant for a college booking application.

Current date and time in India: {current_time.isoformat()}

Available resources:
{json.dumps(resources_list, default=str)}

Student request:
{request.message}

Identify the requested resource and booking start time.

Rules:
1. Select a resource only from available resources.
2. Interpret relative dates using current date and time.
3. Booking duration is one hour.
4. Booking must start on an exact hour.
5. Return start time in ISO 8601 format with +05:30 timezone.
6. If information is missing, ask for clarification.
7. Never invent a resource ID.

Return ONLY valid JSON:

{{
    "resource_id": 1,
    "resource_name": "Badminton Court 1",
    "start": "2026-12-29T18:00:00+05:30",
    "needs_clarification": false,
    "message": "Please confirm your booking."
}}

If clarification is needed, use null for missing values.
"""

    # Call Groq AI
    try:
        response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "You are a college booking assistant. Return only valid JSON."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            response_format={"type": "json_object"}
        )

        result = json.loads(
            response.choices[0].message.content
        )

    except Exception as e:
        print("GROQ ERROR:", repr(e))
        raise HTTPException(
            502,
            "AI request failed. Check backend terminal for details."
        )

    # Check whether clarification is needed
    if result.get("needs_clarification"):
        return result

    # Validate AI response
    try:
        resource_id = int(result["resource_id"])
        start = datetime.fromisoformat(result["start"])
    except (KeyError, ValueError, TypeError):
        raise HTTPException(502, "AI returned invalid booking details")

    # Verify resource exists
    valid_resource = next(
        (r for r in resources_list if r["id"] == resource_id),
        None
    )

    if not valid_resource:
        raise HTTPException(400, "Invalid resource selected by AI")

    # Validate booking time
    now = datetime.now(ZoneInfo("UTC"))

    if start.tzinfo is None or start.minute or start.second or start.microsecond:
        raise HTTPException(400, "AI returned an invalid start time")

    if start <= now or start > now + timedelta(days=7):
        raise HTTPException(400, "Choose a time within the next 7 days")

    return {
        "resource_id": resource_id,
        "resource_name": valid_resource["name"],
        "start": start.isoformat(),
        "needs_clarification": False,
        "message": "Please confirm your booking."
    }
class NewBooking(BaseModel):
    resource_id: int
    start: datetime


@app.post("/bookings", status_code=201)
def book(b: NewBooking, user=Depends(current_user), conn=Conn):
    now = datetime.now(timezone.utc)

    if b.start.tzinfo is None or b.start.minute or b.start.second or b.start.microsecond:
        raise HTTPException(400, "Start must be on the hour, with a timezone")

    end = b.start + timedelta(hours=1)

    if end <= now or b.start > now + timedelta(days=7):
        raise HTTPException(400, "Pick a slot within the next 7 days")

    release_no_shows(conn)

    # Lock per user to protect the booking limit
    conn.execute("SELECT pg_advisory_xact_lock(%s)", [user["id"]])

    active = conn.execute(
        """SELECT count(*) AS n FROM bookings
           WHERE user_id=%s
           AND status IN ('booked','checked_in')
           AND upper(during) > now()""",
        [user["id"]]
    ).fetchone()["n"]

    if active >= MAX_ACTIVE:
        raise HTTPException(429, f"Limit is {MAX_ACTIVE} active bookings")

    check_slot(conn, user["id"], b.resource_id, b.start)
    price = price_of(conn, b.resource_id)
    if balance_of(conn, user["id"]) < price:  # safe: the per-user lock is still held
        raise HTTPException(402, f"Not enough credits. This slot costs {price}")

    try:
        row = conn.execute(
            """INSERT INTO bookings(user_id, resource_id, during)
               VALUES (%s, %s, tstzrange(%s, %s))
               RETURNING id""",
            [user["id"], b.resource_id, b.start, end]
        ).fetchone()
        conn.execute("INSERT INTO booking_charges VALUES (%s,%s)", [row["id"], price])
        return row

    except (psycopg.errors.ExclusionViolation, psycopg.errors.DeadlockDetected):
        raise HTTPException(409, "Someone just booked this slot")

    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(404, "No such resource")

@app.post("/bookings/{bid}/checkin")
def checkin(bid: int, qr_code: str, user=Depends(current_user), conn=Conn):
    release_no_shows(conn)
    row = conn.execute("""UPDATE bookings b SET status='checked_in' FROM resources r
        WHERE b.id=%s AND b.user_id=%s AND r.id=b.resource_id AND r.qr_code=%s
        AND b.status='booked' AND now() >= lower(b.during) - interval '5 minutes'
        AND now() < upper(b.during) RETURNING b.id""",
        [bid, user["id"], qr_code]).fetchone()
    if not row:
        raise HTTPException(409, "Check-in not allowed: wrong QR, too early or released")
    return row


@app.delete("/bookings/{bid}")
def cancel(bid: int, user=Depends(current_user), conn=Conn):
    release_no_shows(conn)
    row = conn.execute("""UPDATE bookings SET status='cancelled' WHERE id=%s
        AND status='booked' AND (user_id=%s OR %s) RETURNING id""",
        [bid, user["id"], user["is_admin"]]).fetchone()
    if not row:
        raise HTTPException(404, "No cancellable booking found")
    late = conn.execute("""SELECT b.user_id, lower(b.during) - now() AS left_, c.amount
        FROM bookings b LEFT JOIN booking_charges c ON c.booking_id=b.id WHERE b.id=%s""", [bid]).fetchone()
    if not user["is_admin"]:
        if late["left_"] <= timedelta(0):
            raise HTTPException(409, "The slot has started and can no longer be cancelled")
        if late["left_"] < timedelta(hours=1) and late["amount"]:
            conn.execute("INSERT INTO late_fees VALUES (%s,%s)", [bid, late["amount"] // 2])
    return row


@app.get("/me/bookings")
def my_bookings(user=Depends(current_user), conn=Conn):
    release_no_shows(conn)
    return conn.execute("""SELECT id, resource_id, lower(during) AS start, status
        FROM bookings WHERE user_id=%s ORDER BY start DESC""", [user["id"]]).fetchall()
def risk_for(conn, booking_id, student_id, start):
    h = conn.execute("""SELECT
          COUNT(*) FILTER (WHERE status='no_show') AS no_shows,
          COUNT(*) FILTER (WHERE status='checked_in') AS checkins,
          COUNT(*) FILTER (WHERE created_at >= now() - interval '30 days') AS recent
        FROM bookings WHERE user_id=%s AND id != %s""", [student_id, booking_id]).fetchone()
    ist = ZoneInfo("Asia/Kolkata")  # the model expects local hours, not UTC
    local = start.astimezone(ist)
    return predict_no_show(
        previous_no_shows=h["no_shows"], previous_checkins=h["checkins"],
        bookings_last_30_days=h["recent"], booking_hour=local.hour,
        days_ahead=max(0, (local.date() - datetime.now(ist).date()).days),
        is_weekend=1 if local.weekday() >= 5 else 0)


@app.get("/ml/no-show-risk/{booking_id}")
def get_no_show_risk(
    booking_id: int,
    user=Depends(current_user),
    conn=Conn
):
    # Get booking details
    booking = conn.execute(
        """
        SELECT b.id, b.user_id, b.resource_id, b.during,
               u.id AS student_id
        FROM bookings b
        JOIN users u ON b.user_id = u.id
        WHERE b.id = %s
        """,
        [booking_id]
    ).fetchone()

    if not booking:
        raise HTTPException(404, "Booking not found")

    # Only admins can view another student's prediction
    if not user["is_admin"] and booking["user_id"] != user["id"]:
        raise HTTPException(403, "Access denied")

    result = risk_for(conn, booking_id, booking["user_id"], booking["during"].lower)

    return {
        "booking_id": booking_id,
        "risk": result["risk"],
        "probability": result["probability"],
        "notice": "Experimental prediction based on synthetic training data."
    }


# ---------- SLOT ALERTS (tell me when a taken slot frees up) ----------
@app.on_event("startup")
def create_alerts_table():
    with psycopg.connect(DB) as conn:  # additive only: existing tables are untouched
        conn.execute("""CREATE TABLE IF NOT EXISTS slot_alerts(
            id SERIAL PRIMARY KEY, user_id INT NOT NULL REFERENCES users,
            resource_id INT NOT NULL REFERENCES resources, start TIMESTAMPTZ NOT NULL,
            UNIQUE (user_id, resource_id, start))""")


@app.post("/alerts", status_code=201)
def add_alert(b: NewBooking, user=Depends(current_user), conn=Conn):
    if b.start.tzinfo is None or b.start <= datetime.now(timezone.utc):
        raise HTTPException(400, "Choose a future slot")
    try:
        conn.execute("""INSERT INTO slot_alerts(user_id, resource_id, start)
            VALUES (%s,%s,%s) ON CONFLICT DO NOTHING""", [user["id"], b.resource_id, b.start])
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(404, "No such resource")
    return {"ok": True}


@app.get("/alerts")
def my_alerts(user=Depends(current_user), conn=Conn):
    release_no_shows(conn)
    return conn.execute("""SELECT a.id, a.resource_id, a.start, NOT EXISTS(
          SELECT 1 FROM bookings b WHERE b.resource_id=a.resource_id
          AND b.status IN ('booked','checked_in') AND b.during @> a.start)
          AND NOT EXISTS(SELECT 1 FROM blocks k WHERE k.resource_id=a.resource_id AND k.start=a.start) AS free
        FROM slot_alerts a WHERE a.user_id=%s AND a.start > now() ORDER BY a.start""",
        [user["id"]]).fetchall()


@app.delete("/alerts/{aid}")
def remove_alert(aid: int, user=Depends(current_user), conn=Conn):
    conn.execute("DELETE FROM slot_alerts WHERE id=%s AND user_id=%s", [aid, user["id"]])
    return {"ok": True}


# ---------- ADMIN ----------
def admin_user(user=Depends(current_user)):
    if not user["is_admin"]:
        raise HTTPException(403, "Admins only")
    return user


@app.get("/admin/stats")
def admin_stats(user=Depends(admin_user), conn=Conn):
    release_no_shows(conn)
    q = lambda sql: conn.execute(sql).fetchall()
    return {
        "status": q("SELECT status, count(*) AS n FROM bookings GROUP BY status"),
        "active": q("""SELECT count(*) AS n FROM bookings
            WHERE status IN ('booked','checked_in') AND upper(during) > now()""")[0]["n"],
        "students": q("SELECT count(*) AS n FROM users WHERE NOT is_admin")[0]["n"],
        "resources": q("""SELECT r.id, r.name, r.qr_code,
            count(b.id) FILTER (WHERE b.status IN ('booked','checked_in')) AS used,
            count(b.id) AS total
            FROM resources r LEFT JOIN bookings b ON b.resource_id=r.id
            AND lower(b.during) > now() - interval '7 days' GROUP BY r.id ORDER BY r.id"""),
        "hours": q("""SELECT extract(hour FROM lower(during) AT TIME ZONE 'Asia/Kolkata')::int AS hour,
            count(*) AS n FROM bookings WHERE status != 'cancelled' GROUP BY 1 ORDER BY 1"""),
    }


@app.get("/admin/bookings")
def admin_bookings(user=Depends(admin_user), conn=Conn):
    release_no_shows(conn)
    rows = conn.execute("""SELECT b.id, b.user_id, u.email, r.name AS resource,
        lower(b.during) AS start, b.status FROM bookings b
        JOIN users u ON u.id=b.user_id JOIN resources r ON r.id=b.resource_id
        ORDER BY (b.status='booked') DESC, lower(b.during) DESC LIMIT 50""").fetchall()
    for row in rows:
        row["risk"] = (risk_for(conn, row["id"], row["user_id"], row["start"])
                       if row["status"] == "booked" else None)
    return rows


class NewResource(BaseModel):
    name: str


@app.post("/admin/resources", status_code=201)
def add_resource(r: NewResource, user=Depends(admin_user), conn=Conn):
    name = r.name.strip()
    if not 2 <= len(name) <= 50:
        raise HTTPException(400, "Name must be 2 to 50 characters")
    row = conn.execute("""INSERT INTO resources(name) VALUES (%s)
        ON CONFLICT DO NOTHING RETURNING id""", [name]).fetchone()
    if not row:
        raise HTTPException(409, "That resource already exists")
    return row


from features import balance_of, price_of, check_slot, too_many, FAILS, AI_CALLS  # noqa: E402  (also registers the extra routes)
