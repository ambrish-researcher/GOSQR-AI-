# GOSQR AI — Setup, Testing & Deployment Guide

## 1. Prerequisites
- **Node.js:** v20+ (`npm.cmd` on Windows)
- **Python:** 3.12+ (`pip`)
- **Firebase CLI:** `npx.cmd -y firebase-tools@latest`
- **Google Cloud SDK (`gcloud`):** For Cloud Run deployment

---

## 2. Environment Variables (Never Commit Secrets)

### Frontend (`frontend/.env.local`)
Copy `frontend/.env.example` to `frontend/.env.local` and populate:
- `NEXT_PUBLIC_FIREBASE_API_KEY`
- `NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN`
- `NEXT_PUBLIC_FIREBASE_PROJECT_ID` (`grosqr-ai`)
- `NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET`
- `NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID`
- `NEXT_PUBLIC_FIREBASE_APP_ID`
- `NEXT_PUBLIC_FIREBASE_MEASUREMENT_ID`
- `NEXT_PUBLIC_BACKEND_URL` (e.g. `http://127.0.0.1:8000` locally, or Cloud Run URL in production)
- `NEXT_PUBLIC_GEMINI_MODEL` (optional, default `gemini-2.5-flash`)

### Backend (`backend`)
- `PORT` (default `8080` on Cloud Run, `8000` locally)
- `GOSQR_CORS_ORIGINS` (comma-separated allowed frontend origins)

---

## 3. Local Development Commands

### Start FastAPI Backend
```powershell
cd "d:\GOSQR AI\backend"
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Seed / Reset Nexus Technologies Sample Data
```powershell
Invoke-RestMethod -Method POST http://127.0.0.1:8000/api/v1/companies/seed-nexus
```

### Start Next.js Frontend
```powershell
cd "d:\GOSQR AI\frontend"
npm.cmd install
npm.cmd run dev -- --webpack
```
Open `http://localhost:3000`.

---

## 4. Automated Test Commands

### Backend End-to-End Tests
```powershell
python -m unittest discover -s "d:\GOSQR AI\backend\tests" -v
```

### Frontend Production Build & Type Check
```powershell
cd "d:\GOSQR AI\frontend"
npx.cmd tsc --noEmit
npm.cmd run build -- --webpack
```

---

## 5. Deployment Commands (Cloud Run & Firebase)

### Deploy Firestore Security Rules & Indexes (Project: `grosqr-ai`)
```powershell
cd "d:\GOSQR AI"
npx.cmd -y firebase-tools@latest use grosqr-ai
npx.cmd -y firebase-tools@latest deploy --only firestore:rules,firestore:indexes
```

### Deploy FastAPI Backend to Google Cloud Run
```powershell
cd "d:\GOSQR AI\backend"
gcloud run deploy gosqr-backend --source . --region us-central1 --allow-unauthenticated
```

### Deploy Next.js Frontend to Google Cloud Run (or Firebase App Hosting)
```powershell
cd "d:\GOSQR AI\frontend"
gcloud run deploy gosqr-frontend --source . --region us-central1 --allow-unauthenticated
```

---

## 6. Troubleshooting
- **Windows PowerShell blocks `npm` / `npx`:** Use `npm.cmd` and `npx.cmd`.
- **Turbopack CSS/Font error on restricted Windows environments:** Run Next.js with `--webpack` (`next build --webpack` / `next dev --webpack`).
- **Cloud Gemini AI fallback active:** If Firebase AI Logic API is not yet enabled on `grosqr-ai`, the Hybrid AI layer transparently falls back to deterministic Python reasoning without blocking workflows.
