# MediBridge – Demonstration Guide

MediBridge connects local clinics, referral hospitals, and ASHA community health workers through a single shared backend and database.

## 1. Starting the Application

### Backend (FastAPI on `http://127.0.0.1:8010`)
```powershell
cd backend
.venv\Scripts\alembic.exe upgrade head
.venv\Scripts\python.exe seed_dev.py
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8010
```
- API Docs: `http://127.0.0.1:8010/docs`

### Frontend (Vite on `http://localhost:5174`)
```powershell
cd frontend
$env:VITE_BACKEND_URL="http://127.0.0.1:8010"
$env:VITE_API_BASE_URL="/api/v1"
npm run dev -- --port 5174
```
- Web App: `http://localhost:5174`

---

## 2. Demo Accounts (Development Only)

| Portal | Email | Password | Organization |
| :--- | :--- | :--- | :--- |
| **General Clinic** | `clinic@medibridge.demo` | `Clinic@123` | Arogya Primary Health Clinic |
| **Hospital** | `hospital@medibridge.demo` | `Hospital@123` | District Apex Referral Hospital |
| **ASHA Worker** | `asha@medibridge.demo` | `Asha@123` | Varanasi Community Health Network (`Sunita Devi`) |

> Note: Running `python seed_dev.py` is idempotent and safe to re-run without duplicating demo records or deleting user-created records.

---

## 3. Recommended 5–10 Minute Demo Sequence

### Scenario A: Clinic → Hospital Referral Flow
1. Log in as **Clinic** (`clinic@medibridge.demo`).
2. Open **Patients** → view seeded demo patients (`PAT-DEMO-001` through `PAT-DEMO-005`) or register a new patient.
3. Open **Referrals → New Referral**. Notice **District Apex Referral Hospital** is selected by default so referrals route directly to the demo hospital portal.
4. Select `PAT-DEMO-001`, choose **Cardiology**, enter a referral reason, confirm consent, and submit.
5. Log in as **Hospital** (`hospital@medibridge.demo`) → **Referral Inbox** → open the newly submitted referral (or `REF-DEMO-003`).

### Scenario B: Hospital Approval & ASHA Allocation
1. In the **Hospital Portal**, open `REF-DEMO-003` (or the newly submitted referral) and click **Approve** (or **Review** → **Approve**).
2. Click **Request ASHA Assistance**, select assistance categories (e.g., *Patient contact*, *Transportation coordination*), and select **Sunita Devi** from the searchable ASHA worker dropdown.
3. Submit the assignment.

### Scenario C: ASHA Worker Coordination
1. Log in as **ASHA Worker** (`asha@medibridge.demo`).
2. On the **ASHA Dashboard**, see database-backed counts for **New Assignments**, **Active Tasks**, **Contact Pending**, and **Upcoming Hospital Visits**.
3. Open **My Assignments** → open `REF-DEMO-004` (*Master Karthikeya (Demo)*) or the newly assigned referral.
4. Click **Accept Assignment**, then **Mark Patient Contacted**, and **Start Coordination** or **Request Follow-up**.
5. Switch back to **Hospital Portal** (`hospital@medibridge.demo`) to verify the updated ASHA status and notifications.

### Scenario D: Government Scheme Assistance & Advisory Suggestions
1. On an ASHA assignment detail page (e.g., `REF-DEMO-004` or `REF-DEMO-005`), scroll to **Suggested Schemes (Advisory)** to see explainable rules-based scheme matches (*Criteria Matched*, *Requires Verification / Unknown*, and official portal links).
2. Click **Start Assistance** (or open **Government Schemes** from the sidebar) to track document collection and update assistance status (`Documents Required` → `In Progress` → `Application Submitted`).

### Scenario E: Patient Transport Coordination
1. Open **Transport Assistance** (`/asha/transport`) in the ASHA Portal.
2. View `REF-DEMO-005` (*Arranged* community van) or click **New Transport Request** for an active assigned patient.
3. Record provider details, mark **Patient Informed**, and **Mark Journey Completed**; verify the hospital receives the transport notification.

### Scenario F: Hospital Request for Additional Information
1. In **Clinic Portal** (`clinic@medibridge.demo`), open `REF-DEMO-002` (*More Info Requested*).
2. Submit the requested response; log in as **Hospital** (`hospital@medibridge.demo`) to see the clinic response and updated timeline.

---

## 4. Known Limitations
- **Directory Hospitals**: Andhra Pradesh directory facilities (e.g., KGH, GGH Guntur) are populated for realistic browsing and routing, while `hospital@medibridge.demo` is scoped to **District Apex Referral Hospital**.
- **External Integrations**: Government scheme links and transport coordination are advisory/coordination tools; MediBridge does not submit government applications, determine official eligibility, or dispatch ambulances (`108 / 112`).
