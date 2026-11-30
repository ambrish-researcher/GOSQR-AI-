# GOSQR AI — System Architecture, Database Schema & API Specification

## 1. System Architecture

GOSQR AI follows the fixed 10-layer enterprise intelligence architecture:

```text
Company Data Sources (CSV, XLSX, JSON, Authorised APIs, Live Events)
  ↓
Data Ingestion & Validation Layer (FastAPI /api/v1/ingestion/*)
  ↓
Firebase Enterprise Data Layer (Cloud Firestore `grosqr-ai` + Tenant-Scoped Store)
  ↓
Hybrid AI Intelligence Engine (On-Device Browser AI / Fallback + Cloud Gemini via Firebase AI Logic)
  ↓
Enterprise Dependency & Context Engine (NetworkX Directed Graph over stored `dependencies`)
  ↓
Decision & Optimisation Engine (Python Deterministic Multi-Strategy Evaluator)
  ↓
Human Approval & Policy Layer (RBAC, Dual-Control, Policy Guards)
  ↓
Execution & Simulation Engine (Controlled Simulator State Mutations)
  ↓
Verification & Reporting Layer (Independent Before/After State Inspector)
  ↓
Enterprise Control Center (Next.js 16 + React 19 + TypeScript + Tailwind CSS)
```

### Technology Stack
- **Frontend:** Next.js 16.4.6, React 19, TypeScript, Tailwind CSS v4 (`d:\GOSQR AI\frontend`)
- **Backend:** Python 3.14, FastAPI, Pydantic v2, NetworkX, NumPy, Uvicorn (`d:\GOSQR AI\backend`)
- **Cloud & Database:** Firebase Authentication, Cloud Firestore (Production Mode, `grosqr-ai`), Firebase AI Logic (`firebase/ai`), Google Cloud Run

---

## 2. Firestore Database Schema (29 Collections, Company-Isolated)

All tenant data is scoped by `companyId` under `companies/{companyId}/...`:

- `companies/{companyId}` — Root company profile, industry, size, locations, onboarding status
- `users/{uid}` — User profiles
- `companies/{companyId}/memberships/{uid}` — Role (`viewer`, `analyst`, `dept_manager`, `finance_controller`, `operations_director`, `company_admin`), department scope, status
- `companies/{companyId}/departments/{departmentId}` — 10 enterprise departments (5 primary demo + 5 extended)
- `companies/{companyId}/data_sources/{sourceId}` — Configured file, API, and live event sources
- `companies/{companyId}/integrations/{integrationId}` — Authorised connector configs
- `companies/{companyId}/ingestion_jobs/{jobId}` — Upload/import history, schema mapping, duplicate/error counts
- `companies/{companyId}/documents/{docId}` — Ingested document metadata & provenance
- `companies/{companyId}/finance_records/{recordId}` — Budgets, burn rate, SLA penalty exposure
- `companies/{companyId}/infrastructure_assets/{assetId}` — Servers, clusters, power distribution units
- `companies/{companyId}/datacenters/{dcId}` — Facility power capacity (MW), cooling, utilization
- `companies/{companyId}/gpu_inventory/{gpuId}` — GPU pools (allocated, available, reserved, delayed)
- `companies/{companyId}/workloads/{workloadId}` — AI training & customer inference workloads with priority & deadlines
- `companies/{companyId}/suppliers/{supplierId}` — Hardware/utility vendors & reliability scores
- `companies/{companyId}/purchase_orders/{poId}` — Open POs, delivery ETAs, delay status
- `companies/{companyId}/customers/{customerId}` — Enterprise customers & revenue tiers
- `companies/{companyId}/service_commitments/{slaId}` — SLAs, latency/uptime targets, penalty terms
- `companies/{companyId}/dependencies/{edgeId}` — Typed directed edges (`source_type`, `source_id`, `relation`, `target_type`, `target_id`)
- `companies/{companyId}/security_policies/{policyId}` — Service accounts, IAM scopes, least-privilege status
- `companies/{companyId}/access_events/{eventId}` — Authorized & unauthorized access attempts
- `companies/{companyId}/incidents/{incidentId}` — Active/resolved incidents & crisis triggers
- `companies/{companyId}/impact_assessments/{assessmentId}` — Deterministic calculated impacts + hypothetical scenarios
- `companies/{companyId}/recovery_plans/{planId}` — Multi-strategy comparisons & recommended plan
- `companies/{companyId}/decisions/{decisionId}` — Investigation reports & decision records
- `companies/{companyId}/approvals/{approvalId}` — Human approval state machine & action history
- `companies/{companyId}/actions/{actionId}` — Individual executable simulation actions
- `companies/{companyId}/simulation_runs/{runId}` — Simulation lifecycle (`idle`, `running`, `paused`, `completed`), baseline snapshot
- `companies/{companyId}/verification_results/{verificationId}` — Independent before-and-after verification
- `companies/{companyId}/audit_logs/{logId}` — Immutable append-only audit trail

---

## 3. FastAPI Endpoint Specification (`/api/v1`)

- `GET /health` — Service health & runtime capabilities
- `POST /api/v1/companies` — Create new company workspace
- `POST /api/v1/companies/seed-nexus` — Seed / reset Nexus Technologies sample company
- `GET /api/v1/companies/{company_id}/overview` — Full enterprise overview & department health
- `GET /api/v1/companies/{company_id}/entities/{collection}` — Tenant-scoped entity listing
- `PUT /api/v1/companies/{company_id}/departments/{dept_id}` — Update department config/permissions
- `POST /api/v1/companies/{company_id}/ingestion/preview` — Parse & validate CSV/XLSX/JSON, detect schema & duplicates
- `POST /api/v1/companies/{company_id}/ingestion/commit` — Commit mapped records into tenant store
- `POST /api/v1/companies/{company_id}/ingestion/live-event` — Ingest live operational event
- `GET /api/v1/companies/{company_id}/dependencies/graph` — Full dependency graph nodes & edges
- `GET /api/v1/companies/{company_id}/dependencies/traverse/{entity_id}` — Downstream traversal & explanation
- `POST /api/v1/companies/{company_id}/simulation/crisis` — Inject combined crisis (Power, GPU, Security)
- `POST /api/v1/companies/{company_id}/simulation/control` — Pause, resume, or reset simulation
- `POST /api/v1/companies/{company_id}/intelligence/investigate` — Run 11-step investigation & impact analysis
- `POST /api/v1/companies/{company_id}/recovery/plan` — Generate & compare multi-strategy recovery plans
- `POST /api/v1/companies/{company_id}/approvals/{approval_id}/decide` — Human approve/reject with policy & RBAC checks
- `POST /api/v1/companies/{company_id}/execution/run` — Execute approved recovery plan in simulator
- `POST /api/v1/companies/{company_id}/verification/verify` — Independently verify before-and-after simulation state
- `GET /api/v1/companies/{company_id}/audit-logs` — Immutable audit log stream

---

## 4. Development Milestones

1. **Milestone 1:** Repository inspection and architecture *(Current)*
2. **Milestone 2:** Firebase setup, database schema, security rules, and Nexus Technologies sample company
3. **Milestone 3:** Next.js frontend shell, Firebase Auth, and 6-screen onboarding
4. **Milestone 4:** Data Integration Center (CSV/XLSX/JSON, API, Live Events)
5. **Milestone 5:** Enterprise Control Center (all 18 sections)
6. **Milestone 6:** Hybrid AI integration (On-device + Firebase AI Logic Gemini + orchestration)
7. **Milestone 7:** Enterprise Dependency & Intelligence Engine
8. **Milestone 8:** Crisis Simulation Engine (3-condition flagship crisis)
9. **Milestone 9:** AI Investigation & Recovery Decision Engine
10. **Milestone 10:** Human Approval & Controlled Execution
11. **Milestone 11:** Independent Verification & 3-Minute Demo Mode
12. **Milestone 12:** Security hardening, automated tests, and Cloud Run / Firebase deployment config
