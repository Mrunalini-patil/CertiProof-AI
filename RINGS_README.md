# Rings Integration — CertiProof AI

## 1. Overview

CertiProof AI uses Rings as a proof-of-work activity data source in its evidence verification workflow.

The purpose of this integration is to use structured work-session information to help evaluate a candidate's learning activities, completed tasks, project progress, and problem-solving evidence.

Instead of relying only on certificates or self-declared skills, CertiProof AI evaluates activity metadata and supporting evidence to build a more informative picture of a candidate's work.

The current implementation supports:

- A modular Rings adapter interface.
- Simulated Rings-format activity records through `RingsDemoAdapter`.
- User-authorized local JSON ingestion through the `/api/rings/ingest-local` endpoint.
- Consent-based filtering of activity sources.
- Integration of activity records with the CertiProof AI verification pipeline.

**Integration status:** The project currently runs in Rings Demo Mode and supports Local JSON Ingestion. It does not claim a live connection to the Rings platform.

---

## 2. Why Rings Is Used

Rings activity information can help provide context about how a candidate works and learns.

Traditional verification methods often focus on certificates, degrees, and self-reported skills. However, these do not always demonstrate how a candidate developed or applied a skill.

CertiProof AI uses structured activity information to examine signals such as:

- Work-session duration and timestamps.
- Tasks completed.
- Problems solved.
- Project progress and workflow milestones.
- Learning activities and quiz attempts.
- Optional browser, IDE, and Git-related metadata.

These signals are evaluated together rather than treating any single activity as proof of a candidate's ability.

---

## 3. Integration Architecture

The Rings integration follows a modular adapter-based architecture.

The adapter layer separates activity collection from the main verification system. This makes it possible to replace the demo implementation with an authorized live connector in the future without redesigning the entire verification pipeline.

### Data Flow

1. Activity session information is provided through the demo adapter or local JSON ingestion.
2. The adapter supplies structured session records.
3. Consent settings determine which activity channels are allowed.
4. The records are passed into the CertiProof AI backend.
5. The verification agents analyse the available evidence.
6. The decision engine evaluates the results.
7. Evidence can be verified automatically or sent for human review.
8. Approved evidence can be included in a cryptographically signed Proof-of-Work Smart Card.

### Architecture Diagram

```text
             Rings Activity Information
                         |
              +----------+----------+
              |                     |
        RingsDemoAdapter      Local JSON Export
              |                     |
              |              Local JSON Ingestion
              |                     |
              +----------+----------+
                         |
                  Consent Controls
                         |
                  FastAPI Backend
                         |
              Structured Session Records
                         |
             Four Verification Agents
                         |
                 Decision Engine
                         |
             +-----------+-----------+
             |                       |
       Auto Verification        Human Review
             |                       |
             +-----------+-----------+
                         |
              Verified Evidence Records
                         |
             SHA-256 Hash + Ed25519
                         |
               Signed Smart Card
                         |
               Recruiter Verification
```

---

## 4. Rings Adapter Implementation

The integration is implemented in:

`backend/app/adapters/rings_adapter.py`

The project defines an abstract base class called `RingsAdapter`.

It provides two main methods:

- `status()` — returns the adapter's connection and integration status.
- `fetch_sessions()` — provides structured work-session records for a candidate.

This interface makes the integration modular and replaceable.

### 4.1 RingsAdapter

`RingsAdapter` is the abstract interface used for Rings-related activity collection.

It defines the expected methods that an adapter must implement.

The interface allows different data sources to follow a common structure.

### 4.2 RingsDemoAdapter

`RingsDemoAdapter` is the currently active implementation.

It generates representative Rings-format session records for demonstration and testing.

The adapter returns clearly labelled simulated records and reports:

- Provider: Rings
- Adapter: RingsDemoAdapter
- Mode: Demo
- Live Connected: False

It supports representative activity information such as:

- Work-session timestamps and duration.
- Completed tasks and workflow milestones.
- Problems solved and project progress summaries.
- Optional Chrome learning, IDE, and Git metadata, subject to consent settings.

All records generated by this adapter are marked as synthetic and include source-provenance information.

### 4.3 LocalExportRingsAdapter

`LocalExportRingsAdapter` is designed to support user-authorized local Rings-format JSON exports.

It provides a separate integration path for structured records supplied by the user.

Its status reports:

- Provider: Rings
- Adapter: LocalExportRingsAdapter
- Mode: Local Export
- Live Connected: False

This allows the project to accept compatible local activity data without depending on an undocumented live API.

---

## 5. Activity Signals and Evidence

CertiProof AI works with structured activity metadata.

The activity records can contain fields such as:

| Activity Signal | Purpose |
|---|---|
| Session ID | Identifies an individual work session |
| Title | Describes the activity |
| Summary | Provides a short description of the work |
| Activity Type | Identifies the kind of activity |
| Project Name | Associates the activity with a project |
| Skills | Lists the skills associated with the activity |
| Duration | Records session duration |
| Start and End Time | Provides session timestamps |
| Tasks Completed | Records completed tasks |
| Problems Solved | Records problem-solving activity |
| Outcomes | Describes reported work outcomes |
| Interaction Intervals | Provides interaction-timing metadata |
| Idle Ratio | Represents the proportion of idle activity |
| Paste Ratio | Represents the proportion of paste activity |
| Git Commits | Provides Git activity metadata |
| Channel | Identifies the activity source |

These fields help the verification system analyse activity consistency and supporting evidence.

Not every record needs to contain every field. The available information depends on the source and the type of activity.

---

## 6. Synthetic Activity Logs and Three Personas

The project includes synthetic activity records to demonstrate how different activity patterns can be evaluated.

Three personas are used:

### 6.1 Genuine Worker

The genuine worker represents a candidate with consistent learning and project activity.

Example activity signals include:

- Meaningful work-session durations.
- Different interaction intervals.
- Tasks and problems completed.
- Project-related outcomes.
- Supporting Git or learning activity.

The records demonstrate how consistent activity and supporting outcomes can contribute to stronger evidence.

### 6.2 Padded Profile

The padded profile represents activity that may appear extensive but contains suspicious patterns.

Example signals include:

- Long sessions with a high idle ratio.
- High paste activity.
- Repetitive task completion.
- Limited meaningful project outcomes.

These patterns can be considered by the fraud detection agent.

### 6.3 Scripted Fake

The scripted fake represents artificially generated or automated-looking activity.

Example signals include:

- Highly regular interaction intervals.
- Repeated event sequences.
- Duplicate activity records.
- Large numbers of tasks completed without corresponding problem-solving evidence.
- Rapid repeated quiz submissions.

The verification system evaluates these patterns to identify possible inconsistencies.

**Important:** These personas are controlled synthetic test scenarios. Their results demonstrate the verification workflow and should not be presented as real-world fraud detection accuracy.

---

## 7. Local JSON Ingestion

CertiProof AI provides an API endpoint for local Rings-format JSON ingestion.

**Endpoint:**

`POST /api/rings/ingest-local`

This endpoint is designed to accept user-authorized local activity data in the expected CertiProof AI session format.

The backend processes the submitted records and identifies their provenance as:

`User-Uploaded Local Rings-Format JSON Export`

This provides an alternative to the simulated demo adapter.

### Why Local JSON Ingestion?

Local JSON ingestion provides:

- A way to test the integration using structured activity records.
- A way to work with user-authorized exported data.
- Separation between data collection and verification.
- A path for future integration with an officially supported Rings export or API.

The local ingestion feature should not be confused with a live Rings API connection.

---

## 8. Consent and Privacy

Consent is an important part of the CertiProof AI architecture.

Activity information should only be used according to the candidate's permissions.

The integration supports granular activity-source controls, including:

- Rings activity.
- Browser activity.
- IDE activity.
- Git activity.

The adapter checks the relevant consent settings before including records from each channel.

### Privacy Principles

CertiProof AI is designed around the following principles:

- Activity collection should be consent-based.
- Only permitted activity sources should be processed.
- Sensitive information should not be required for activity verification.
- Verification should focus on structured evidence and metadata.
- Candidates should have control over evidence sharing.

The Rings adapter's declared exclusions include:

- Keystrokes.
- Passwords or credentials.
- Private source-code contents.
- Private screen recordings or browser history.

The system uses activity metadata rather than treating private source-code contents as the evidence being collected.

---

## 9. Verification Pipeline

After activity records enter the backend, they can be evaluated by the CertiProof AI verification pipeline.

The project uses four independent verification agents.

### Agent 1 — Extraction Agent

Structures activity records and extracts relevant information.

It helps organise session information and its source provenance.

### Agent 2 — Validation Agent

Checks the consistency of activity information.

It evaluates details such as timestamps, record consistency, and the distinction between directly supported and inferred information.

### Agent 3 — Fraud Detection Agent

Evaluates suspicious activity patterns.

Examples include:

- Repetitive interaction intervals.
- Unusual idle activity.
- High paste ratios.
- Duplicate records.
- Rapid quiz attempts.
- Suspicious activity sequences.

### Agent 4 — Certificate Agent

Evaluates certificate-related evidence.

It checks available certificate information, missing fields, duplicate records, and issuer-related information.

### Decision Engine

The decision engine combines the verification results and applies the configured decision policies.

Evidence can be automatically verified or marked for human review when the result requires additional assessment.

The system does not treat a suspicious metadata pattern as definitive proof of cheating or plagiarism.

---

## 10. Cryptographic Integrity and Smart Cards

After evidence has been approved, CertiProof AI can protect the resulting records using cryptographic mechanisms.

The project implements:

- SHA-256 hashing for canonical record integrity.
- Ed25519 digital signatures.
- QR-linked verification.
- Downloadable Proof-of-Work Smart Cards.
- Anonymous and revealed card versions.
- Selective disclosure for recruiter access.

These mechanisms help verify that an approved record has not been altered after signing.

A digital signature establishes the integrity and authenticity of the signed record. It does not independently prove that a person personally authored every piece of work.

---

## 11. Current Integration Status and Limitations

The current implementation uses a modular adapter and clearly labelled demo data.

The project inspection did not identify a public, documented local Rings API or an authorized Rings OAuth integration.

Therefore:

| Feature | Current Status |
|---|---|
| Rings adapter interface | Implemented |
| Rings Demo Adapter | Implemented |
| Synthetic Rings-format sessions | Implemented |
| Three synthetic personas | Supported |
| Local JSON ingestion endpoint | Implemented |
| Consent-based source filtering | Implemented |
| Four-agent verification pipeline | Implemented |
| Cryptographic signing and hashing | Implemented |
| Live Rings API connection | Not implemented |

The architecture is designed to support a future live connector when an official integration method and the necessary authorization become available.

The project does not claim that simulated records are live Rings activity.

---

## 12. Running and Testing the Integration

### Start the Backend

From the project directory, open a PowerShell terminal:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Open API Documentation

Visit:

`http://localhost:8000/docs`

The FastAPI documentation can be used to inspect available endpoints, including:

- `GET /api/rings/status`
- `POST /api/rings/ingest-local`

### Check Rings Status

Use the status endpoint to inspect the current adapter mode and consent-related connection information.

The demo adapter should identify itself as `RingsDemoAdapter` and report that a live connection is not active.

### Run Automated Tests

Open another terminal from the project root:

```powershell
.\backend\.venv\Scripts\Activate.ps1
pytest tests/test_certiproof.py -v
```

---

## 13. Future Scope

The modular design allows the Rings integration to be extended in the future.

Possible improvements include:

- An officially authorized live Rings API connector.
- Automated synchronization of permitted activity records.
- More detailed activity provenance.
- Additional evidence consistency checks.
- Expanded support for structured learning and project outcomes.
- More comprehensive integration tests using authorized activity exports.

Any future live integration would require an officially supported access method and appropriate user authorization.

---

## 14. Conclusion

The Rings integration provides CertiProof AI with a structured way to work with proof-of-work activity information.

Through its modular adapter architecture, synthetic activity scenarios, local JSON ingestion, and consent-based source filtering, the project demonstrates how activity metadata can be incorporated into a multi-agent evidence verification workflow.

By combining activity evidence with validation, fraud-pattern analysis, human review, and cryptographic integrity, CertiProof AI aims to provide a more transparent and privacy-conscious approach to skill verification.

**Current implementation:** Rings Demo Mode + Local JSON Ingestion. Live Rings API integration is not currently claimed.
