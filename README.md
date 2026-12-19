# Academic Intelligence Platform

A local-first academic document workspace for organizing course materials, exploring source-grounded answers, and creating revision activities.

## Features

- **Document library:** Upload PDF, DOCX, PPTX, JPEG, and PNG files with file-signature and archive validation.
- **Document extraction:** Extract PDF metadata, page text, layout blocks, tables, and embedded images; read DOCX headings, paragraphs, and tables; read PPTX slide text and tables; run OCR on supported image uploads.
- **Grounded study assistant:** Search processed documents with SQLite FTS5 and receive matching passages with document, section, and page citations.
- **Study tools:** Create extractive summaries, exam practice prompts, and cloze quizzes; submit quizzes and track results.
- **Private workspaces:** Register and sign in to a cookie-based account. Documents and study records are scoped to the signed-in user.
- **Minimal responsive interface:** A plain HTML, CSS, and JavaScript frontend served by FastAPI. No frontend build step is required.
- **Optional local answer synthesis:** Configure a locally running Ollama model to synthesize responses from retrieved excerpts. The default mode uses retrieved passages and makes no model calls.

## Requirements

- Python 3.13 recommended
- Windows PowerShell, macOS, or Linux
- Ollama is optional and only needed for local model synthesis

## Setup and run

From the repository root, create and activate a virtual environment, then install the backend dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

On macOS or Linux, activate the environment with `source .venv/bin/activate`.

Start the development server from the `backend` directory:

```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

On macOS or Linux, use `../.venv/bin/python -m uvicorn app.main:app --reload` instead. Open [http://127.0.0.1:8000](http://127.0.0.1:8000) and register an account to begin. API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Configuration

Configuration is read from process environment variables. Defaults support local development.

| Variable | Purpose | Default |
|---|---|---|
| `ACADEMICAI_DB_PATH` | SQLite database location | `backend/data/academicai.sqlite3` |
| `ACADEMICAI_COOKIE_SECURE` | Mark the session cookie secure when using HTTPS | `false` |
| `ACADEMICAI_LLM_PROVIDER` | Set to `ollama` to enable local answer synthesis | `extractive` |
| `ACADEMICAI_OLLAMA_URL` | Local Ollama server URL | `http://127.0.0.1:11434` |
| `ACADEMICAI_OLLAMA_MODEL` | Installed Ollama model name | unset |

For Ollama synthesis, install and start Ollama separately, select an installed model, then set `ACADEMICAI_LLM_PROVIDER=ollama` and `ACADEMICAI_OLLAMA_MODEL=<model-name>`. The adapter accepts a local Ollama endpoint only. For HTTPS deployments, set `ACADEMICAI_COOKIE_SECURE=true`.

## API overview

Protected routes require a signed-in session.

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/v1/auth/register` | Create an account |
| `POST` | `/api/v1/auth/login` | Sign in |
| `POST` | `/api/v1/auth/logout` | Sign out |
| `POST` | `/api/v1/documents/upload` | Upload a document |
| `POST` | `/api/v1/documents/{document_id}/extract` | Process and index an upload |
| `GET` | `/api/v1/documents` | List the current user's documents |
| `POST` | `/api/v1/tutor/ask` | Search processed materials for an answer |
| `POST` | `/api/v1/learning/documents/{document_id}/summary` | Create a study summary |
| `POST` | `/api/v1/learning/documents/{document_id}/questions` | Create exam practice prompts |
| `POST` | `/api/v1/learning/documents/{document_id}/quiz` | Create a quiz |
| `POST` | `/api/v1/learning/quizzes/{guide_id}/submit` | Grade a quiz attempt |
| `GET` | `/api/v1/learning/overview` | Read learning statistics |

## Tests

From `backend`, run:

```powershell
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The suite covers authentication, ownership boundaries, upload validation and cleanup, document processors, retrieval citations, study tools, and an end-to-end document workflow.

## Data and security notes

Uploads, generated extraction outputs, and the SQLite database are stored locally under `backend/` and are excluded from Git. Passwords are stored as salted PBKDF2 hashes; session tokens are stored as hashes and delivered in HttpOnly, SameSite cookies. Keep the local database and uploads backed up if you need to retain them.

This repository is a local MVP, not a production deployment. It does not include email verification, password recovery, rate limiting, PostgreSQL, vector embeddings, or a cloud model integration. Study guides use extractive and heuristic methods. OCR, table extraction, and reading order should be evaluated with representative academic documents before relying on them for high-stakes work. Embedded images in DOCX and PPTX files are not extracted.

## Project structure

```text
backend/
  app/
    api/routes/       Authentication, document, and learning endpoints
    core/             Runtime configuration
    schemas/          Request and response models
    services/         Auth, extraction, retrieval, and study logic
    db.py             SQLite persistence and full-text search
  tests/              Backend automated tests
frontend/             Static application UI
README.md
CHANGELOG.md
```
