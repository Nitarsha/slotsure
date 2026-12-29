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
                   allow_origins=[os.getenv("FRONTEND_URL", "http://localhost:5173")])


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
    user = conn.execute(
        "SELECT id, password_hash FROM users WHERE email=%s", [c.email.strip().lower()]
    ).fetchone()
    salt = user["password_hash"].split("$")[0] if user else ""
    if not user or not hmac.compare_digest(user["password_hash"], hash_password(c.password, salt)):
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
class AIBookingRequest(BaseModel):
    message: str

@app.post("/ai/parse-booking")
def parse_booking(
    request: AIBookingRequest,
    user=Depends(current_user),
    conn=Conn
):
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

    try:
        return conn.execute(
            """INSERT INTO bookings(user_id, resource_id, during)
               VALUES (%s, %s, tstzrange(%s, %s))
               RETURNING id""",
            [user["id"], b.resource_id, b.start, end]
        ).fetchone()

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
    return row


@app.get("/me/bookings")
def my_bookings(user=Depends(current_user), conn=Conn):
    release_no_shows(conn)
    return conn.execute("""SELECT id, resource_id, lower(during) AS start, status
        FROM bookings WHERE user_id=%s ORDER BY start DESC""", [user["id"]]).fetchall()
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

    student_id = booking["user_id"]

    # Get student's previous booking history
    history = conn.execute(
        """
        SELECT
            COUNT(*) FILTER (WHERE status = 'no_show') AS no_shows,
            COUNT(*) FILTER (WHERE status = 'checked_in') AS checkins,
            COUNT(*) FILTER (
                WHERE created_at >= now() - interval '30 days'
            ) AS recent_bookings
        FROM bookings
        WHERE user_id = %s AND id != %s
        """,
        [student_id, booking_id]
    ).fetchone()

    start = booking["during"].lower
    now = datetime.now(timezone.utc)

    days_ahead = max(0, (start.date() - now.date()).days)
    is_weekend = 1 if start.weekday() >= 5 else 0

    result = predict_no_show(
        previous_no_shows=history["no_shows"],
        previous_checkins=history["checkins"],
        bookings_last_30_days=history["recent_bookings"],
        booking_hour=start.hour,
        days_ahead=days_ahead,
        is_weekend=is_weekend
    )

    return {
        "booking_id": booking_id,
        "risk": result["risk"],
        "probability": result["probability"],
        "notice": "Experimental prediction based on synthetic training data."
    }