# GOSQR AI — Enterprise Decision Intelligence & Autonomous Operations Platform

> **Built for the Firebase Hybrid AI Hackathon**  
> **Demo video:** [Watch GOSQR AI on YouTube](https://youtu.be/GKSPXJE4tHs)

> **Important Disclosure:** The **Nexus Technologies** workspace uses synthetic demo telemetry and deterministic simulator state. Recovery actions modify simulated enterprise resources inside the GOSQR AI backend simulator, not real-world production infrastructure. External enterprise connectors are architecture-ready stubs marked `not_configured` until real credentials and endpoints are supplied.

---

## 1. Introduction & Problem Statement

Modern enterprises run across fragmented silos—infrastructure, GPU compute clusters, finance, procurement, security/IAM, and customer SLA operations. When an unexpected operational anomaly occurs (such as a sudden datacenter power drop, a supplier GPU shipment delay, a cross-metric workload slowdown, or an over-permissive service account), teams struggle to:

1. **Detect unfamiliar, cross-metric problems early** without drowning in duplicate alerts or false positives.
2. **Trace downstream business impact** across departments, workloads, and customer SLAs.
3. **Separate verified facts from AI hypotheses** while keeping sensitive operational data secure.
4. **Enforce human-in-the-loop governance** (RBAC approval, execution idempotency, and independent post-execution verification) before mutating critical systems.

---

## 2. Our Solution & Innovation

**GOSQR AI** is a full-stack **Hybrid AI Enterprise Decision Intelligence & Autonomous Operations Platform** combining:

- **Autonomous Enterprise Monitoring & Unfamiliar Problem Discovery:** Evaluates telemetry with threshold rules, rolling Z-score baselines (NumPy), and cross-metric correlation (e.g., detecting when GPU utilization appears nominal while workload completion time and queue latency degrade simultaneously). Includes idempotency keys, persisted event cursors, and duplicate correlation into `evidence_history`.
- **Cloud-First Hybrid AI Architecture (Firebase AI Logic + Gemini):**
  - **Cloud AI (`ONLY_IN_CLOUD`):** Primary engine for complex cross-department investigation, structured root-cause reasoning, trade-off analysis, and recovery planning via Firebase AI Logic (`firebase/ai` + `GoogleAIBackend`) with structured JSON schema output (`Schema.object`, `responseMimeType: "application/json"`), 25-second timeout protection, and strict JSON validation.
  - **On-Device AI (`ONLY_ON_DEVICE` / `PREFER_ON_DEVICE`):** Optional browser-local Gemini Nano inference via Chrome's Prompt API and `initializeDeviceModel()` for lightweight, privacy-sensitive incident intake classification—never assuming every device supports local inference and always reporting the exact SDK `inferenceSource`.
  - **Intelligent AI Router:** Policy-driven router (`cloud_first`, `device_first`, `privacy_local_only`) that selects the provider based on capability, complexity, and availability, logs provenance to backend `audit_logs` (`AI_INFERENCE_ROUTED`), and falls back transparently to deterministic findings without ever pretending an AI model ran when it did not.
- **Deterministic Dependency Graph & Impact Engine:** NetworkX-powered downstream blast-radius traversal over stored dependency edges, strictly separating calculated operational/financial impacts from hypothetical scenarios.
- **Governed Lifecycle & Incident-Specific Verification:**
  `Monitoring / Manual Intake -> Investigation -> Recovery Plan -> RBAC Human Approval -> Atomic Controlled Execution -> Independent Verification -> Immutable Audit Trail`
  Every executed action persists `before_state`, `after_state`, `execution_status`, `execution_result`, `approval_status`, `incident_ids`, and `verification_result`. Independent verification checks whether the original incident metrics (e.g., `wl-rnd-foundation-v4` datacenter placement, GPU allocation, completion hours, and queue latency) actually recovered.

---

## 3. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js 16.4.6 (React 19.3, TypeScript 5, Webpack), Tailwind CSS 4, `lucide-react` |
| **Firebase & Hybrid AI** | `firebase` 13.4 (`firebase/auth`, `firebase/firestore`, `firebase/app-check`, `firebase/ai` with `GoogleAIBackend` & `InferenceMode`) |
| **Backend** | Python, FastAPI, Pydantic v2, Uvicorn, NetworkX, NumPy, HTTPX |
| **Persistence & Security** | Tenant-isolated JSON `TenantStore` (`backend/data/gosqr_store.json`), Cloud Firestore (opt-in sync for `users`, `companies`, `memberships`, `departments`), `firebase/firestore.rules`, server-side RBAC & Firebase ID token verification |
| **Testing** | Python `unittest` (`backend/tests/test_gosqr_e2e.py`), Node `--test` (`frontend/tests/hybrid-ai.test.mjs`), ESLint, Next.js production build |

---

## 4. Repository Structure

```text
GOSQR AI/
├── backend/
│   ├── app/
│   │   ├── api/routes.py                      # FastAPI REST endpoints & tenant/RBAC guards
│   │   ├── models/domain.py                   # Canonical Pydantic domain models
│   │   └── services/
│   │       ├── approval_execution_engine.py   # RBAC approval & atomic action execution
│   │       ├── auth_verifier.py               # Firebase ID token verification & actor resolution
│   │       ├── connectors.py                  # Synthetic Nexus stream & external connector stubs
│   │       ├── demo_provisioning.py           # Controlled sample-operator UID provisioning
│   │       ├── dependency_engine.py           # NetworkX stored-edge blast-radius traversal
│   │       ├── ingestion.py                   # CSV upload validation & duplicate detection
│   │       ├── intelligence_engine.py         # Deterministic investigation & recovery planning
│   │       ├── monitoring_engine.py            # Threshold, Z-score & cross-metric discovery
│   │       ├── problem_intake_engine.py       # Manual enterprise problem intake
│   │       ├── seed_nexus.py                  # Nexus Technologies synthetic baseline seeder
│   │       ├── simulation_engine.py           # Deterministic crisis & workload recovery simulator
│   │       ├── store.py                       # Thread-safe tenant-isolated JSON store
│   │       └── verification_engine.py         # Independent post-execution verification
│   ├── scripts/provision_demo_operator.py     # CLI helper for sample operator membership
│   ├── tests/test_gosqr_e2e.py                # 13 end-to-end backend & reliability tests
│   ├── .env.example                           # Safe backend environment template
│   └── requirements.txt                       # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── app/                               # Next.js App Router entry & global styles
│   │   ├── components/                        # ControlCenter, EnterpriseGraph, HybridDiagnosticsPanel, etc.
│   │   └── lib/
│   │       ├── api.ts                         # Typed backend API client
│   │       ├── firebase.ts                    # Firebase App, Auth, Firestore & App Check setup
│   │       ├── firestore-sync.ts              # Authenticated Firestore sync aligned with rules
│   │       ├── hybrid-ai.ts                   # Firebase AI Logic (Cloud + On-Device + Router)
│   │       └── hybrid-ai-parser.ts            # Strict JSON extraction, validation & route policy
│   ├── tests/hybrid-ai.test.mjs               # 7 unit tests for JSON parsing & AI routing
│   ├── .env.example                           # Safe frontend environment template
│   └── package.json                           # Frontend dependencies & scripts
├── firebase/
│   ├── firestore.rules                        # Production-grade tenant & RBAC Firestore rules
│   └── firestore.indexes.json                 # Firestore composite indexes
├── firebase.json
├── .firebaserc
├── .gitignore
├── LICENSE
└── README.md
```

---

## 5. Local Setup & Configuration

### Prerequisites
- **Node.js** 20+ and **npm**
- **Python** 3.11+
- A **Firebase project** with Authentication (Email/Password), Cloud Firestore, App Check, and **Firebase AI Logic (Gemini Developer API)** enabled.

### Step 1: Clone & Install Dependencies
```bash
git clone https://github.com/ambrish-researcher/gosqr-ai.git
cd gosqr-ai

# Backend
cd backend
pip install -r requirements.txt

# Frontend
cd ../frontend
npm install
```

### Step 2: Configure Environment Variables
Copy the safe templates and populate your own values (never commit `.env.local` files):

```bash
# Frontend
cp frontend/.env.example frontend/.env.local

# Backend
cp backend/.env.example backend/.env.local
```

In `frontend/.env.local`:
- Set `NEXT_PUBLIC_FIREBASE_API_KEY`, `NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN`, `NEXT_PUBLIC_FIREBASE_PROJECT_ID`, `NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET`, `NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID`, `NEXT_PUBLIC_FIREBASE_APP_ID`, and optionally `NEXT_PUBLIC_FIREBASE_MEASUREMENT_ID`.
- For **local App Check**: either leave `NEXT_PUBLIC_APP_CHECK_DEBUG_TOKEN` unset on `localhost` and register the debug token printed in Chrome DevTools Console under **Firebase Console -> App Check -> Apps -> Manage debug tokens**, or set `NEXT_PUBLIC_APP_CHECK_DEBUG_TOKEN` to a registered token.

In `backend/.env.local`:
- Optionally set `GOSQR_DEMO_OPERATOR_UIDS=<your-firebase-uid>` to grant your verified Firebase user `operations_director` permissions on the `nexus-tech` sample workspace.

### Step 3: Run Backend & Frontend
```bash
# Terminal 1 — FastAPI Backend (http://127.0.0.1:8000)
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Next.js Frontend (http://localhost:3000)
cd frontend
npm run dev
```

*(For a production frontend build: `npx next build --webpack && npx next start -p 3000`.)*

---

## 6. Testing

```bash
# Backend E2E & Reliability Suite (13 tests)
python -m unittest discover -s backend/tests -v

# Frontend Hybrid AI Parser & Router Suite (7 tests)
node --test frontend/tests/hybrid-ai.test.mjs

# Frontend Lint & Production Build
cd frontend
npm run lint
npx next build --webpack
```

---

## 7. Demo Workflow

[**Watch the full GOSQR AI demo on YouTube**](https://youtu.be/GKSPXJE4tHs)

1. **Authenticate or Enter Demo Mode:** Sign in via Firebase Authentication (or click *Development / Demo Mode* -> *Nexus Technologies* for local evaluation).
2. **Autonomous Monitoring:** Open **Monitoring**, select **Mode: Synthetic Live**, and click **Process Next Telemetry Event** (or toggle **Auto-Stream**). Normal fluctuations evaluate as `NORMAL`; cross-metric drift (e.g., nominal GPU utilization with degraded completion hours and queue latency) automatically creates a `SUSPECTED_PROBLEM` incident.
3. **Hybrid Investigation:** Open **Investigation** and click **Run Investigation & Generate Strategies** to run deterministic dependency/impact analysis alongside Firebase AI Logic Cloud Gemini reasoning (`ONLY_IN_CLOUD`).
4. **RBAC Approval & Execution:** Open **Resolution**, submit a strategy to the **Approval Center**, approve as `operations_director` (analysts are blocked with `403`), and execute.
5. **Independent Verification & Audit:** Review **Verification** for before/after workload metrics and check **Audit Logs** for complete incident -> action -> verification -> AI provenance traceability.
6. **Hybrid AI Diagnostics:** Open **Diagnostics** in Chrome Desktop (138+) to test `ONLY_ON_DEVICE`, `ONLY_IN_CLOUD`, `PREFER_ON_DEVICE`, and App Check status.

---

## 8. Limitations & Roadmap

- **Simulated Infrastructure:** Nexus Technologies telemetry, datacenter power, GPU pools, and recovery mutations operate inside the backend simulator; real external connectors (`DCIM`, `Cloud GPU Metrics`, `ERP`, `Procurement`, `Customer SLA`, `IAM`) are architecture stubs marked `not_configured`.
- **Persistence Split:** Operational state is persisted in the backend's local JSON `TenantStore`; Cloud Firestore stores opt-in workspace/department metadata synced by authenticated users.
- **On-Device AI Availability:** Gemini Nano on-device inference requires Chrome Desktop 138+ with local Prompt API availability; unsupported browsers automatically route to Cloud Gemini or deterministic fallback.
- **Roadmap:** Live OAuth2/mTLS external connector adapters, automated bi-directional Firestore operational streaming, and multi-region Cloud Run deployment.

---

## 9. Hackathon Attribution

Built by **Ambrish** (`ambrish-researcher`) for the **Firebase Hybrid AI Hackathon**.
