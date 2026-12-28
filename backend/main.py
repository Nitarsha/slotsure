import hashlib, hmac, os, secrets, time

import psycopg
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from psycopg.rows import dict_row
from pydantic import BaseModel

load_dotenv()
DB = os.environ["DATABASE_URL"]
SECRET = os.environ["SECRET_KEY"].encode()
DOMAIN = os.getenv("EMAIL_DOMAIN", "college.edu")

app = FastAPI(title="SlotSure")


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
