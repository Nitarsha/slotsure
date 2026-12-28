import hashlib, hmac, os, secrets, time
from datetime import datetime, timedelta, timezone

import psycopg
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from psycopg.rows import dict_row
from pydantic import BaseModel

load_dotenv()
DB = os.environ["DATABASE_URL"]
SECRET = os.environ["SECRET_KEY"].encode()
DOMAIN = os.getenv("EMAIL_DOMAIN", "college.edu")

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


def current_user(authorization: str = Header(""), conn=Conn):
    try:
        uid, exp, sig = authorization.removeprefix("Bearer ").split(".")
        if not hmac.compare_digest(sig.encode(), sign(f"{uid}.{exp}").encode()) or int(exp) < time.time():
            raise ValueError
    except ValueError:
        raise HTTPException(401, "Please log in")
    user = conn.execute("SELECT id, email, is_admin FROM users WHERE id=%s", [uid]).fetchone()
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


@app.get("/resources/{rid}/bookings")
def taken_slots(rid: int, conn=Conn):
    release_no_shows(conn)
    return conn.execute("""SELECT lower(during) AS start, status FROM bookings
        WHERE resource_id=%s AND status IN ('booked','checked_in')
        AND upper(during) > now() ORDER BY 1""", [rid]).fetchall()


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
    # lock per user so parallel requests cannot beat the booking limit
    conn.execute("SELECT pg_advisory_xact_lock(%s)", [user["id"]])
    active = conn.execute("""SELECT count(*) AS n FROM bookings WHERE user_id=%s
        AND status IN ('booked','checked_in') AND upper(during) > now()""",
        [user["id"]]).fetchone()["n"]
    if active >= MAX_ACTIVE:
        raise HTTPException(429, f"Limit is {MAX_ACTIVE} active bookings")
    try:
        return conn.execute("""INSERT INTO bookings(user_id, resource_id, during)
            VALUES (%s, %s, tstzrange(%s, %s)) RETURNING id""",
            [user["id"], b.resource_id, b.start, end]).fetchone()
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