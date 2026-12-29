# SlotSure — Smart Campus Resource Booking Platform

**Beyond the Group Chat | Elan & nVision × Lambda | IIT Hyderabad**

SlotSure is a smart campus resource booking platform that simplifies how students reserve shared college facilities such as sports courts, rooms, and other campus resources.

Instead of depending on WhatsApp groups, spreadsheets, or manual coordination, SlotSure provides a centralized platform with real-time availability, conflict-free booking, QR-based check-in, automated booking management, and intelligent features.

**Live Demo:** https://slotsure-theta.vercel.app/  
**GitHub Repository:** https://github.com/Nitarsha/slotsure
**Demo Video:** https://drive.google.com/file/d/1Uc6VN1YWuRccWF3YsWJIBHlrby5XNSIc/view?usp=drivesdk

---
**Demo Access Credentials**
Judges can use the following demo accounts to explore the deployed SlotSure application.

Student Account
Email: 24104113@drngpit.ac.in
Password: poo@1234
Access: Student dashboard, venue exploration, bookings, credits, profile and other student features.

Admin Account
Email: 24104104@drngpit.ac.in
Password: nisha@1812
Access: Admin dashboard, booking management, venue management, maintenance slot blocking, issue reports and analytics.

Evaluation Instructions
Open the live application.
Log in using either the Student or Admin demo account.
Explore the features available under the respective role.
Log out before switching to the other account.

## 1. Problem Statement

In many colleges, shared resources are booked through informal methods such as WhatsApp groups, Google Forms, or direct communication with administrators.

This creates several challenges:

- Multiple students may request the same time slot.
- Booking information is scattered across different platforms.
- Reserved resources may remain unused when students do not arrive.
- Students may struggle to find available slots.
- Administrators have limited visibility into bookings and resource utilization.
- Cancellations and maintenance-related changes require manual coordination.

SlotSure addresses these challenges through a centralized and intelligent booking system.

## 2. Our Solution

SlotSure provides a unified platform where students can discover resources, check availability, reserve time slots, manage bookings, and receive booking-related updates.

The platform also provides administrators with tools to manage resources, monitor reservations, handle reported issues, and control slot availability.

Its key objective is to make campus resource allocation more organized, transparent, and efficient.

## 3. Key Features

### Student Features

**Authentication and Dashboard**
- College email domain-based registration and login.
- Personalized student dashboard.
- Booking activity and reservation overview.

**Resource Discovery**
- Browse available campus venues and resources.
- Search for venues.
- Add frequently used venues to favourites.
- View available booking slots.

**Smart Booking Management**
- Book available time slots.
- View current and previous bookings.
- Cancel eligible reservations.
- Book again using previous booking details.
- Export bookings to a calendar using an ICS file.

**Booking Reliability**
- Database-enforced prevention of overlapping reservations.
- Prevention of simultaneous bookings across different venues.
- Maximum of three active bookings per student.
- Automatic handling of booking credits and applicable refunds.
- Cancellation rules that apply a 50% refund when cancellation occurs within one hour of the booking.
- Started bookings cannot be cancelled.

**QR-Based Check-in**
- QR-based check-in for reservations.
- Booking status updates after successful check-in.
- Automatic release of reservations when a student does not check in within the configured 10-minute grace period.

**Smart Assistance**
- AI-powered Type-to-Book feature.
- Students can describe their booking requirements in natural language.
- Groq API processes the request and helps interpret the booking details.
- Experimental machine-learning-based no-show risk prediction.

**Student Engagement**
- In-app slot alerts.
- Venue reviews and ratings.
- Campus notices.
- Venue issue reporting.
- Light, dark, and system theme options.
  
### Campus Credit System

SlotSure includes an integrated demo credit system to support campus resource reservations and encourage responsible booking.

- Students receive and use campus credits when reserving available resources.
- Credits are deducted automatically when a booking is successfully created.
- Cancellation refunds are processed according to the booking cancellation policy.
- Eligible cancellations receive the applicable credit refund.
- Cancellations made within one hour of the booking receive a 50% refund.
- When an administrator blocks an existing reservation for maintenance, the affected booking is cancelled and the applicable credits are refunded.
- Credit balances are updated automatically to maintain consistency between bookings and student accounts.

The credit system provides a simple way to simulate resource allocation and manage booking transactions without requiring real-money payments.

**Note:** Campus credits are demonstration credits used within SlotSure. They do not represent actual currency or monetary transactions.

### Administrator Features

The administrator dashboard provides centralized control over campus bookings and resources.

- View booking statistics and activity.
- Monitor student reservations.
- Manage booking-related operations.
- Block time slots for maintenance.
- Automatically handle affected reservations when maintenance blocks an existing booking.
- Cancel eligible bookings that have not been checked in.
- View student-reported venue issues.
- Update issue statuses.
- Export booking records as CSV.

---

## 4. Edge Cases and Reliability

SlotSure incorporates safeguards to handle common booking conflicts and operational situations.

| Scenario | How SlotSure handles it |
|---|---|
| Two students attempt to reserve the same slot | Database-level constraints prevent overlapping reservations. |
| A student attempts to book multiple venues simultaneously | Conflicting active bookings are prevented. |
| A student exceeds the booking limit | A maximum of three active bookings is enforced. |
| A student cancels close to the booking time | The applicable cancellation and refund rules are applied automatically. |
| A student tries to cancel an already-started booking | Cancellation is restricted. |
| A student does not arrive for a reservation | The slot is released after the 10-minute check-in grace period. |
| An administrator blocks a reserved slot for maintenance | The affected reservation is cancelled and applicable credits are refunded. |
| An administrator cancels an unchecked-in booking | The booking management rules are applied. |
| Repeated incorrect login attempts occur | The account is temporarily locked for five minutes after five failed attempts. |
| Excessive AI booking requests are made | AI requests are limited to 10 per minute. |
| A student wants to report a venue problem | The student can submit an issue report, which administrators can track and update. |

These mechanisms help maintain consistent booking records, reduce scheduling conflicts, and improve resource utilization.

---

## 5. Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React.js, Vite, Tailwind CSS |
| UI and Animations | Motion, Lucide React |
| Backend | Python, FastAPI |
| Database | PostgreSQL (Neon) |
| AI Integration | Groq API |
| Machine Learning | Scikit-learn |
| ML Algorithm | Random Forest Classifier |
| Authentication | Secure password hashing and token-based authentication |
| Deployment | Vercel (Frontend), Render (Backend) |
| Version Control | Git and GitHub |

### Architecture

```text
              STUDENT / ADMIN
                     |
                     v
             REACT FRONTEND
               (Vite + UI)
                     |
                     v
              FASTAPI BACKEND
                     |
          +----------+-----------+
          |          |           |
          v          v           v
      PostgreSQL   Groq API   ML Model
       (Neon)      (AI)     (Scikit-learn)
          |
          v
    Booking Records,
    Users, Resources,
    Reviews and Issues
```

The React frontend communicates with the FastAPI backend through API endpoints. PostgreSQL stores application data, while external AI and machine-learning components support intelligent booking assistance and experimental no-show prediction.

---

## 6. Machine Learning Integration

SlotSure includes an experimental no-show risk prediction component.

- A Random Forest classifier is used.
- The model estimates the likelihood of a booking becoming a no-show.
- The prediction is intended to support better resource utilization and booking management.

**Model Note:** The current model is trained using synthetic data. Its predictions are experimental and should not be interpreted as validated real-world accuracy.

---

## 7. AI Integration

SlotSure uses the Groq API to support natural-language booking assistance.

For example, a student can enter a request describing the desired venue and booking time instead of manually navigating every booking field.

The AI component interprets the request and assists with the booking process. Final booking availability and reservation rules are handled by the backend.

### AI Tools and Development Disclosure

AI tools were used during development to assist with implementation, debugging, and documentation.

- **Claude:** Assisted with frontend development, backend implementation, and documentation.
- **Groq API:** Integrated into the application for natural-language booking assistance.

The application logic, integrations, deployment, and project configuration form part of the submitted project.

---

## 8. Database Design

SlotSure uses PostgreSQL to maintain structured application data.

The database supports:

- User accounts and roles.
- Campus resources and venues.
- Booking records and statuses.
- Booking constraints.
- Reviews and ratings.
- Notices and issue reports.

Database-level constraints help ensure that overlapping reservations cannot be created for the same resource and time slot.

---

## 9. Project Structure

```text
SlotSure/
│
├── backend/
│   ├── main.py
│   ├── features.py
│   ├── schema.sql
│   ├── requirements.txt
│   ├── ml/
│   │   ├── train_model.py
│   │   ├── predict.py
│   │   └── no_show_model.pkl
│   └── ...
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── pages.jsx
│   │   ├── Admin.jsx
│   │   ├── util.js
│   │   └── index.css
│   ├── package.json
│   └── ...
│
└── README.md
```

---

## 10. Local Setup and Installation

### Prerequisites

Install the following:

- Python 3.12
- Node.js and npm
- PostgreSQL database (or a Neon PostgreSQL database)
- Git

### Step 1: Clone the Repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd slotsure
```

### Step 2: Configure the Backend

Open a terminal:

```bash
cd backend
```

Create and activate a virtual environment:

**Windows:**

```bash
python -m venv venv
venv\Scripts\activate
```

**macOS / Linux:**

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file inside the `backend` directory:

```env
DATABASE_URL=your_postgresql_connection_string
SECRET_KEY=your_secure_secret_key
EMAIL_DOMAIN=your_college_email_domain
GROQ_API_KEY=your_groq_api_key
FRONTEND_URL=http://localhost:5173
```

Replace the example values with your own configuration. Never commit API keys, passwords, or database credentials to GitHub.

Initialize the database using the provided schema:

```bash
psql "$DATABASE_URL" -f schema.sql
```

On Windows PowerShell, use your PostgreSQL connection string in place of `$DATABASE_URL` if the environment variable is not configured.

Start the backend:

```bash
uvicorn main:app --reload
```

The backend will be available at:

```text
http://localhost:8000
```

### Step 3: Configure the Frontend

Open a second terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Create a `.env` file inside the `frontend` directory:

```env
VITE_API_URL=http://localhost:8000
```

Start the frontend:

```bash
npm run dev
```

The frontend will be available at:

```text
http://localhost:5173
```

Both the backend and frontend must be running for the complete local application to work.

---

## 11. Deployment

SlotSure is deployed using separate frontend and backend services.

| Component | Platform |
|---|---|
| Frontend | Vercel |
| Backend | Render |
| Database | Neon PostgreSQL |

### Frontend Deployment

- Connect the GitHub repository to Vercel.
- Set the root directory to `frontend`.
- Configure the environment variable `VITE_API_URL` with the deployed backend URL.
- Build and deploy the frontend.

### Backend Deployment

- Connect the GitHub repository to Render.
- Set the root directory to `backend`.
- Configure the build command:

```bash
pip install -r requirements.txt
```

- Configure the start command:

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

- Configure the required backend environment variables.
- Set `FRONTEND_URL` to the deployed frontend URL.

---

## 12. Security and Application Safeguards

SlotSure incorporates several application-level safeguards:

- Password hashing for account security.
- Role-based access for student and administrator operations.
- College email domain validation.
- Temporary account lock after repeated failed login attempts.
- Rate limiting for AI booking requests.
- Database-level booking conflict prevention.
- Server-side validation of booking operations.
- Environment-based configuration for sensitive credentials.

---

## 13. Scope and Implementation Notes

- Campus credits are demonstration credits and do not represent real monetary transactions.
- The no-show prediction model is experimental and trained using synthetic data.
- College email domain validation is implemented; ownership verification through email confirmation is not currently included.
- Slot alerts are provided within the application.
- QR check-in relies on the venue QR code and should be used with appropriate physical verification procedures.

---

## 14. Future Enhancements

Potential improvements include:

- Email and push notifications.
- Verified student email ownership.
- Improved machine-learning predictions using real booking history.
- Advanced resource utilization analytics.
- More detailed administrative reporting.
- Stronger QR check-in verification.
- Integration with official college identity systems.

---

## 15. Project Outcome

SlotSure transforms informal campus resource reservations into a centralized digital booking experience.

By combining real-time availability, database-enforced booking constraints, automated reservation handling, QR check-in, AI-assisted booking, and administrator controls, the platform aims to make shared campus resources easier to discover, reserve, and manage.

**SlotSure — Smarter Bookings. Better Campus Resource Management.**
