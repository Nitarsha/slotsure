"""Venues, demo campus credits, reviews and notices. Only ADDS tables."""
import psycopg
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field

from main import app, DB, Conn, current_user, release_no_shows

START_CREDITS, MAX_BALANCE, DEFAULT_PRICE = 500, 2000, 20

# name, category, price, capacity, location, description
VENUES = [
    ("Badminton Court 1", "Sports", 30, 4, "Sports Complex", "Indoor wooden court with lighting."),
    ("Seminar Room A", "Study", 50, 40, "Academic Block", "Projector, whiteboard and air conditioning."),
    ("Tennis Court", "Sports", 40, 4, "East Ground", "Outdoor hard court with floodlights."),
    ("Football Turf", "Sports", 100, 14, "North Ground", "Seven-a-side artificial turf."),
    ("Computer Lab 2", "Labs", 20, 30, "CS Block", "Workstations for projects and practice."),
    ("Music Room", "Culture", 30, 8, "Student Centre", "Sound-treated room with basic instruments."),
    ("Auditorium", "Culture", 150, 300, "Main Block", "Stage, sound system and seating."),
]


@app.on_event("startup")
def setup_features():
    with psycopg.connect(DB) as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS venue_info(resource_id INT PRIMARY KEY REFERENCES resources,
          category TEXT NOT NULL, price INT NOT NULL CHECK (price >= 0), capacity INT, location TEXT, description TEXT);
        CREATE TABLE IF NOT EXISTS booking_charges(booking_id INT PRIMARY KEY REFERENCES bookings, amount INT NOT NULL);
        CREATE TABLE IF NOT EXISTS topups(id SERIAL PRIMARY KEY, user_id INT NOT NULL REFERENCES users,
          amount INT NOT NULL CHECK (amount > 0), created_at TIMESTAMPTZ NOT NULL DEFAULT now());
        CREATE TABLE IF NOT EXISTS reviews(user_id INT REFERENCES users, resource_id INT REFERENCES resources,
          rating INT NOT NULL CHECK (rating BETWEEN 1 AND 5), comment TEXT, created_at TIMESTAMPTZ DEFAULT now(),
          PRIMARY KEY (user_id, resource_id));
        CREATE TABLE IF NOT EXISTS notices(id SERIAL PRIMARY KEY, message TEXT NOT NULL,
          created_at TIMESTAMPTZ NOT NULL DEFAULT now());""")
        for name, *info in VENUES:
            c.execute("INSERT INTO resources(name) VALUES (%s) ON CONFLICT DO NOTHING", [name])
            c.execute("""INSERT INTO venue_info SELECT id,%s,%s,%s,%s,%s FROM resources WHERE name=%s
              ON CONFLICT DO NOTHING""", [*info, name])


def balance_of(conn, uid):
    """Cancelled bookings are left out of the sum, so cancelling refunds automatically."""
    return conn.execute("""SELECT %s
      + COALESCE((SELECT sum(amount) FROM topups WHERE user_id=%s),0)
      - COALESCE((SELECT sum(c.amount) FROM booking_charges c JOIN bookings b ON b.id=c.booking_id
          WHERE b.user_id=%s AND b.status<>'cancelled'),0)
      - COALESCE((SELECT sum(f.amount) FROM late_fees f JOIN bookings b ON b.id=f.booking_id
          WHERE b.user_id=%s),0) AS n""", [START_CREDITS, uid, uid, uid]).fetchone()["n"]


def price_of(conn, rid):
    row = conn.execute("SELECT price FROM venue_info WHERE resource_id=%s", [rid]).fetchone()
    return row["price"] if row else DEFAULT_PRICE


@app.get("/catalog")
def catalog(conn=Conn):
    return conn.execute("""SELECT r.id, r.name, COALESCE(v.category,'Other') AS category,
      COALESCE(v.price,%s) AS price, v.capacity, v.location, v.description,
      round(avg(x.rating),1)::float AS rating, count(x.rating) AS reviews
      FROM resources r LEFT JOIN venue_info v ON v.resource_id=r.id
      LEFT JOIN reviews x ON x.resource_id=r.id GROUP BY r.id, v.resource_id ORDER BY r.id""",
      [DEFAULT_PRICE]).fetchall()


@app.get("/wallet")
def wallet(user=Depends(current_user), conn=Conn):
    release_no_shows(conn)
    history = conn.execute("""
      SELECT 'Top-up' AS title, amount, created_at AS at, 'added' AS status FROM topups WHERE user_id=%s
      UNION ALL SELECT r.name, -c.amount, b.created_at,
        CASE b.status WHEN 'cancelled' THEN 'refunded' WHEN 'no_show' THEN 'forfeited' ELSE 'paid' END
      FROM booking_charges c JOIN bookings b ON b.id=c.booking_id JOIN resources r ON r.id=b.resource_id
      WHERE b.user_id=%s
      UNION ALL SELECT 'Late cancellation fee', -f.amount, b.created_at, 'charged'
      FROM late_fees f JOIN bookings b ON b.id=f.booking_id WHERE b.user_id=%s
      ORDER BY at DESC""", [user["id"], user["id"], user["id"]]).fetchall()
    return {"balance": balance_of(conn, user["id"]), "history": history}


class TopUp(BaseModel):
    amount: int = Field(ge=50, le=1000)


@app.post("/wallet/topup")
def top_up(t: TopUp, user=Depends(current_user), conn=Conn):
    conn.execute("SELECT pg_advisory_xact_lock(%s)", [user["id"]])
    if balance_of(conn, user["id"]) + t.amount > MAX_BALANCE:
        raise HTTPException(400, f"Balance cannot exceed {MAX_BALANCE}")
    conn.execute("INSERT INTO topups(user_id, amount) VALUES (%s,%s)", [user["id"], t.amount])
    return {"balance": balance_of(conn, user["id"])}


class Review(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field("", max_length=200)


@app.get("/resources/{rid}/reviews")
def reviews(rid: int, conn=Conn):
    return conn.execute("""SELECT rating, comment, created_at FROM reviews
      WHERE resource_id=%s ORDER BY created_at DESC LIMIT 10""", [rid]).fetchall()


@app.post("/resources/{rid}/reviews")
def add_review(rid: int, r: Review, user=Depends(current_user), conn=Conn):
    if not conn.execute("SELECT 1 FROM bookings WHERE user_id=%s AND resource_id=%s AND status='checked_in'",
                        [user["id"], rid]).fetchone():
        raise HTTPException(403, "You can review a venue after checking in there")
    conn.execute("""INSERT INTO reviews(user_id, resource_id, rating, comment) VALUES (%s,%s,%s,%s)
      ON CONFLICT (user_id, resource_id) DO UPDATE SET rating=excluded.rating, comment=excluded.comment""",
      [user["id"], rid, r.rating, r.comment.strip()])
    return {"ok": True}


class Notice(BaseModel):
    message: str = Field(min_length=3, max_length=200)


@app.get("/notices")
def notices(conn=Conn):
    return conn.execute("SELECT id, message, created_at FROM notices ORDER BY id DESC LIMIT 3").fetchall()


@app.post("/admin/notices", status_code=201)
def post_notice(n: Notice, user=Depends(current_user), conn=Conn):
    if not user["is_admin"]:
        raise HTTPException(403, "Admins only")
    conn.execute("INSERT INTO notices(message) VALUES (%s)", [n.message.strip()])
    return {"ok": True}


# ---------- edge cases ----------
import time
from datetime import datetime, timedelta, timezone

FAILS: dict = {}   # in memory: resets on restart, enough for one server
AI_CALLS: dict = {}


def too_many(store, key, limit, seconds):
    now = time.time()
    store[key] = [t for t in store.get(key, []) if now - t < seconds]
    return len(store[key]) >= limit


@app.on_event("startup")
def setup_edge_tables():
    with psycopg.connect(DB) as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS late_fees(booking_id INT PRIMARY KEY REFERENCES bookings, amount INT NOT NULL);
        CREATE TABLE IF NOT EXISTS blocks(id SERIAL PRIMARY KEY, resource_id INT NOT NULL REFERENCES resources,
          start TIMESTAMPTZ NOT NULL, reason TEXT NOT NULL, UNIQUE(resource_id, start));
        CREATE TABLE IF NOT EXISTS issues(id SERIAL PRIMARY KEY, user_id INT NOT NULL REFERENCES users,
          resource_id INT NOT NULL REFERENCES resources, message TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','in_progress','resolved')),
          created_at TIMESTAMPTZ NOT NULL DEFAULT now());""")


def admin(user=Depends(current_user)):
    if not user["is_admin"]:
        raise HTTPException(403, "Admins only")
    return user


def lock_slot(conn, rid):
    # booking and blocking the same venue must take turns
    conn.execute("SELECT pg_advisory_xact_lock(1, %s)", [rid])


def check_slot(conn, uid, rid, start):
    lock_slot(conn, rid)
    if conn.execute("SELECT 1 FROM blocks WHERE resource_id=%s AND start=%s", [rid, start]).fetchone():
        raise HTTPException(409, "This slot is closed by the admin")
    if conn.execute("""SELECT 1 FROM bookings WHERE user_id=%s AND status IN ('booked','checked_in')
          AND during @> %s::timestamptz""", [uid, start]).fetchone():
        raise HTTPException(409, "You already have a booking at this time")


class Block(BaseModel):
    resource_id: int
    start: datetime
    reason: str = Field(min_length=3, max_length=100)


@app.post("/admin/blocks", status_code=201)
def block_slot(b: Block, user=Depends(admin), conn=Conn):
    if b.start.tzinfo is None or b.start.minute or b.start <= datetime.now(timezone.utc):
        raise HTTPException(400, "Choose a future time on the hour")
    if not conn.execute("SELECT 1 FROM resources WHERE id=%s", [b.resource_id]).fetchone():
        raise HTTPException(404, "No such venue")
    lock_slot(conn, b.resource_id)
    # existing bookings are cancelled, which refunds them in full
    hit = conn.execute("""UPDATE bookings SET status='cancelled' WHERE resource_id=%s AND status='booked'
        AND during @> %s::timestamptz RETURNING id""", [b.resource_id, b.start]).fetchall()
    conn.execute("INSERT INTO blocks(resource_id,start,reason) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                 [b.resource_id, b.start, b.reason])
    return {"cancelled": len(hit)}


class Issue(BaseModel):
    resource_id: int
    message: str = Field(min_length=5, max_length=300)


@app.post("/issues", status_code=201)
def report(i: Issue, user=Depends(current_user), conn=Conn):
    n = conn.execute("SELECT count(*) AS n FROM issues WHERE user_id=%s AND status<>'resolved'", [user["id"]]).fetchone()["n"]
    if n >= 5:
        raise HTTPException(429, "You already have 5 open issues")
    if not conn.execute("SELECT 1 FROM resources WHERE id=%s", [i.resource_id]).fetchone():
        raise HTTPException(404, "No such venue")
    conn.execute("INSERT INTO issues(user_id,resource_id,message) VALUES (%s,%s,%s)",
                 [user["id"], i.resource_id, i.message.strip()])
    return {"ok": True}


@app.get("/issues")
def issues(user=Depends(current_user), conn=Conn):
    return conn.execute("""SELECT i.id, r.name AS venue, i.message, i.status, u.email FROM issues i
        JOIN resources r ON r.id=i.resource_id JOIN users u ON u.id=i.user_id
        WHERE %s OR i.user_id=%s ORDER BY i.id DESC LIMIT 50""", [user["is_admin"], user["id"]]).fetchall()


@app.post("/admin/issues/{iid}/{status}")
def set_issue(iid: int, status: str, user=Depends(admin), conn=Conn):
    if status not in ("in_progress", "resolved"):
        raise HTTPException(400, "Unknown status")
    conn.execute("UPDATE issues SET status=%s WHERE id=%s", [status, iid])
    return {"ok": True}
