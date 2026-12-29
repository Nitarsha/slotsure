# SlotSure
Campus booking for courts and rooms, replacing WhatsApp groups and Google Forms.

## Problem
Double claims, empty booked courts and no record of who has priority.

## Features
Venue catalogue with search and favourites, demo campus credits with automatic refunds, reviews, admin notices, booking history,
College-email login, live slot grid, database-enforced no double booking, 3-booking limit, QR check-in,
10-minute no-show release, slot alerts, calendar export, AI type-to-book, admin dashboard,
experimental no-show risk, light/dark/system themes, mobile-first UI.

## Architecture
React (Vite) -> FastAPI -> PostgreSQL (Neon). Groq API parses booking text. Scikit-learn Random Forest scores no-show risk.

## Setup
    cd backend
    pip install -r requirements.txt
    psql "$DATABASE_URL" -f schema.sql
    uvicorn main:app --reload
    cd ../frontend && npm install && npm run dev

Backend env: DATABASE_URL, SECRET_KEY, EMAIL_DOMAIN, GROQ_API_KEY, FRONTEND_URL. Frontend env: VITE_API_URL.

## Limitations
- The ML model is trained on synthetic data; no real-world accuracy is claimed.
- Email domain is checked, but ownership is not verified. No login rate limiting.
- Slot alerts appear inside the app only.
- A photo of a venue QR code could be used to check in remotely.

## AI tools used
Claude (backend, frontend and documentation). Groq API (in-app booking text parsing).
