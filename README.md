# CertiProof AI — Autonomous Proof-of-Work Verification Platform

Built for **INCURSION 2027**.

CertiProof AI is a working, end-to-end, consent-based Proof-of-Work evidence collection and verification platform. It collects session metadata via a modular `RingsAdapter` (currently running in clearly labelled **Rings Demo Mode** because no live public local Rings API exists), runs every record through **four independent verification agents**, protects candidate identity by default with **server-side selective disclosure**, and issues **cryptographically signed Ed25519 + SHA-256 QR Smart Cards** (web & downloadable PDF) that recruiters can verify in under 60 seconds.

## Rings Integration

For detailed information about the Rings adapter architecture, activity
signals, synthetic personas, local JSON ingestion, consent controls,
and verification workflow, see:

[Read the Rings Integration Documentation](RINGS_README.md)

## Render Demo Deployment

The root `render.yaml` defines the FastAPI backend and React static site. In
Render, create a Blueprint from this repository and deploy its `main` branch.
Render generates the backend `AUTH_SECRET` and `DEMO_PASSWORD`; use the
`DEMO_PASSWORD` stored in the backend service environment to sign in. The
deployed login page does not display the local demo password.

This Blueprint uses Render's free, ephemeral web service. Its SQLite database,
uploaded documents, and generated signing key are demo-only and can reset when
the service restarts or redeploys. The local database, uploaded files, and
private signing key are excluded from Git and are not deployed.

---

## Architecture

```
certiproof-ai/
├── backend/
│   ├── app/
│   │   ├── adapters/
│   │   │   ├── rings_adapter.py      # Primary RingsAdapter interface + Demo & Local JSON adapters
│   │   │   ├── llm_adapter.py        # Ollama / LM Studio probe + deterministic rule fallback
│   │   │   ├── bhashini_adapter.py   # Bhashini API adapter + EN/MR/HI local fallbacks
│   │   │   └── ocr_adapter.py        # pypdf + Pillow + optional Tesseract OCR
│   │   ├── agents/
│   │   │   ├── extraction_agent.py   # Agent 1: Structures sessions & provenance
│   │   │   ├── validation_agent.py   # Agent 2: Consistency, timestamps, direct vs inferred
│   │   │   ├── fraud_agent.py        # Agent 3: Intervals, padding, duplicates, quiz bursts
│   │   │   ├── certificate_agent.py  # Agent 4: Missing fields, duplicates, issuer check
│   │   │   └── decision_engine.py    # Central decision engine with policy thresholds
│   │   ├── config.py
│   │   ├── database.py               # SQLAlchemy + SQLite
│   │   ├── models.py                 # Full relational schema
│   │   ├── security.py               # PBKDF2 auth, Ed25519, SHA-256, QR PNG, ReportLab PDF
│   │   ├── services.py               # Shared pipeline, selective disclosure, real metrics
│   │   ├── seed.py                   # Repeatable demo seed & reset
│   │   └── main.py                   # FastAPI REST API
│   └── requirements.txt
├── synthetic_evidence_generator/
│   └── generator.py                  # Standalone 3-persona generator (no hardcoded verdicts)
├── frontend/                         # React + Vite + Tailwind v4 + React Router + Recharts
└── tests/
    └── test_certiproof.py            # Automated crypto, fraud, RBAC, disclosure & consent tests
```

---

## Exact Run Commands (Windows – VS Code PowerShell)

### 1. Backend (FastAPI on port 8000)

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

API docs: http://localhost:8000/docs

### 2. Frontend (Vite React on port 5173)

Open a **second VS Code terminal**:

```powershell
cd frontend
npm run dev
```

Open: http://localhost:5173

### 3. Run Automated Tests

Open another VS Code terminal:

```powershell
cd ..
.\backend\.venv\Scripts\Activate.ps1
pytest tests/test_certiproof.py -v
```

Note: These commands assume your Python virtual environment is located at backend\.venv and dependencies are already installed. Keep the backend terminal running while starting the frontend

## Demo Accounts

For local development, seeded accounts use `demo1234`. Render deployments use
the separately generated `DEMO_PASSWORD` described above.
| Role | Email | Story |
|---|---|---|
| Candidate (Genuine) | `aarav@demo.certiproof.in` | Verified Python & SQL sessions, signed card `CP-2027-AARAV-01` |
| Candidate (Suspicious) | `riya@demo.certiproof.in` | Scripted regular intervals, padded idle sessions, quiz retry burst |
| Candidate (Uncertain) | `nitin@demo.certiproof.in` | Shareable card `CP-2027-NITIN-01`: one verified record and one pending human review |
| Reviewer | `reviewer@demo.certiproof.in` | Human review portal & issuer escalation response logging |
| Recruiter (Employer A) | `recruiter@demo.certiproof.in` | Shares independent token `tok-employer-a-aarav-2027` |
| Recruiter (Employer B) | `recruiterb@demo.certiproof.in` | Shares independent token `tok-employer-b-aarav-2027` |
| Admin | `admin@demo.certiproof.in` | Demo users, verification policy thresholds, activity overview |

Use the **Reset Demo Data** button in the sidebar (or `POST /api/demo/reset`) to repeat the demonstration cleanly at any time.

---

## Working vs Simulated Features

**Genuinely Working Locally:**
- FastAPI + SQLite persistence across restarts
- Token-based authentication (PBKDF2-HMAC-SHA256 passwords + SHA-256 hashed bearer tokens)
- Server-side Role-Based Access Control (candidate / reviewer / recruiter / admin)
- Reviewer evidence-status decisions are audit logged and issue a new signed card revision when verified evidence remains; prior card revisions are revoked
- Real Ed25519 digital signature generation, persistence, verification, and tamper detection
- Real SHA-256 canonical JSON hashing
- Real QR code PNG generation linked to `/verify/:proofId`
- Real downloadable PDF Proof-of-Work Smart Cards (anonymous & revealed versions via ReportLab)
- Smart cards disclose verified work claims separately from counts of evidence awaiting review
- Real 4-agent verification pipeline evaluating both Rings Demo records and Synthetic Evidence Generator logs
- Real server-side selective disclosure (Employer A vs Employer B token isolation & revocation)
- Real certificate upload, SHA-256 duplicate detection, and `pypdf`/Pillow metadata inspection
- Real computed evaluation metrics from persisted `SyntheticLabRun` records

**Clearly Labelled Simulated / Fallback Integrations:**
- `RingsDemoAdapter`: No public documented local API for Rings was found during inspection. Runs representative Rings-format sessions alongside a working **Local JSON Ingestion** endpoint (`POST /api/rings/ingest-local`).
- `BhashiniAdapter`: Uses high-quality local fallback summaries in English, Marathi (मराठी), and Hindi (हिन्दी) until live Bhashini API credentials are configured in `.env`.
- `LLMAdapter`: Probes Ollama / LM Studio if enabled; defaults to transparent deterministic heuristic rules.
- **Issuer Escalation**: Consent-gated audit workflow executes locally; never claims IBM or another organization confirmed a certificate externally.
- **Tesseract OCR**: Uses `pypdf` + `Pillow` metadata fallback if the `tesseract` binary is not installed.

---

## Known Limitations

- Digital signatures prove **record integrity after signing**, not personal authorship or absence of copied code.
- Anomaly detection evaluates metadata signals and does not definitively prove plagiarism or cheating.
- Synthetic test-bench metrics reflect controlled generated scenarios, not real-world fraud rates.
- SQLite is used for reliable local MVP execution; swap `DATABASE_URL` in `.env` for PostgreSQL in production.
