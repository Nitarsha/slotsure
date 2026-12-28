CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE IF NOT EXISTS users(
  id SERIAL PRIMARY KEY,
  email TEXT UNIQUE NOT NULL CHECK (email = lower(email)),
  password_hash TEXT NOT NULL,
  is_admin BOOLEAN NOT NULL DEFAULT false);

CREATE TABLE IF NOT EXISTS resources(
  id SERIAL PRIMARY KEY,
  name TEXT UNIQUE NOT NULL,
  qr_code TEXT NOT NULL DEFAULT gen_random_uuid()::text);

CREATE TABLE IF NOT EXISTS bookings(
  id SERIAL PRIMARY KEY,
  user_id INT NOT NULL REFERENCES users,
  resource_id INT NOT NULL REFERENCES resources,
  during TSTZRANGE NOT NULL
    CHECK (upper(during) - lower(during) = interval '1 hour'),
  status TEXT NOT NULL DEFAULT 'booked'
    CHECK (status IN ('booked','checked_in','cancelled','no_show')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  -- no two active bookings of one resource can overlap
  EXCLUDE USING gist (resource_id WITH =, during WITH &&)
    WHERE (status IN ('booked','checked_in')));

INSERT INTO resources(name) VALUES
  ('Badminton Court 1'), ('Seminar Room A')
ON CONFLICT DO NOTHING;
