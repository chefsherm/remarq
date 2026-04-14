# cc-voice-comments (MVP)

Monorepo:
- `frontend/`: Next.js 14 (App Router) + TypeScript + Tailwind + Zustand + TanStack Query
- `backend/`: FastAPI + Uvicorn + Docker + Firestore + Claude streaming (SSE)

## Who this is for

If you’re new to running web apps locally, this README is written to be copy/paste friendly.

## 0) Install the apps you’ll need (macOS)

This section assumes you are on macOS (you are). Install these first.

### A. Code editor (pick one)

- **Cursor** (recommended if you’re already using it)
  - Download: `https://www.cursor.com/`
- **VS Code**
  - Download: `https://code.visualstudio.com/`

After installing, open the app once so macOS finishes setup.

### B. A terminal

macOS includes **Terminal.app**.
- Open Spotlight (⌘ Space) → type “Terminal” → press Enter.

### C. Node.js (required)

Install **Node.js 20 LTS** (includes `npm`):
- Download: `https://nodejs.org/en/download`

After install, close/reopen Terminal and verify:

```bash
node --version
npm --version
```

### D. Python 3.11+ (required)

macOS ships with Python 3, but it may be old. Install **Python 3.11+**:
- Download: `https://www.python.org/downloads/macos/`

After install, close/reopen Terminal and verify:

```bash
python3 --version
pip3 --version
```

### E. Google Cloud SDK (recommended for Firestore)

Install `gcloud`:
- Docs: `https://cloud.google.com/sdk/docs/install`

Verify:

```bash
gcloud --version
```

### F. Docker Desktop (optional, only if you want Docker Compose)

- Download: `https://www.docker.com/products/docker-desktop/`

Verify:

```bash
docker --version
docker compose version
```

## 1) Open the project in your editor

1. Open Cursor or VS Code
2. Click **Open Folder…**
3. Select this folder: `cc-voice-comments`

You can also do it from Terminal:

```bash
cd /Users/michaelsherman/cc-voice-comments
```

## 2) Get API keys & credentials

### Required

- **Python 3.11+**
  - Check: `python3 --version`
- **Node.js 20+** (comes with `npm`)
  - Check: `node --version`
  - Check: `npm --version`

### Recommended (for Firestore auth)

- **Google Cloud SDK** (`gcloud`)
  - Check: `gcloud --version`

## 1) Get API keys & credentials

### Anthropic (required for comment generation)

- Create an Anthropic API key and set it as `ANTHROPIC_API_KEY` in `backend/.env`.

### Firestore / GCP (required for saving voice profiles + comment history)

The backend uses the official Google Cloud Firestore client. Locally, the easiest auth is:

```bash
gcloud auth application-default login
```

Then set:
- `GOOGLE_CLOUD_PROJECT` in `backend/.env`

If you don’t have Firestore set up yet, you can still start the server, but any endpoint that writes/reads Firestore will fail until credentials/project are configured.

## 2) Run the backend (FastAPI)

From the repo root (`cc-voice-comments/`):

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip3 install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8080
```

Now open `backend/.env` and fill in at least:

- `ANTHROPIC_API_KEY=...`
- `GOOGLE_CLOUD_PROJECT=...`

If you installed `gcloud`, run this once (in any terminal) to authorize Firestore access:

```bash
gcloud auth application-default login
```

Quick check (in a new terminal):

- Health check: `curl http://localhost:8080/healthz`

## 3) Run the frontend (Next.js)

From the repo root (`cc-voice-comments/`):

```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

Open `http://localhost:3000`.

If your backend is not on `http://localhost:8080`, update:
- `frontend/.env.local` (`NEXT_PUBLIC_API_URL=...`)

## Optional: run with Docker (one command)

If you prefer Docker, you can run both services with compose.

From the repo root (`cc-voice-comments/`):

```bash
cp backend/.env.example backend/.env
docker compose up --build
```

Then edit `backend/.env` and set `ANTHROPIC_API_KEY` (and `GOOGLE_CLOUD_PROJECT` if using Firestore).

## How to use the app (MVP flow)

1. **Step 1 — Voice ingestion**
   - Paste some writing, click **Save pasted text**, or upload a Claude JSON / ChatGPT ZIP export.
   - The app stores the corpus in Firestore at: `users/{uid}/voiceProfile/current`
2. **Step 2 — Pick a post**
   - Choose one curated sample (LinkedIn / X / Reddit).
3. **Step 3 — Generate**
   - Click **Generate** and watch the comment stream in real-time.
   - Click **Copy** to copy it to your clipboard.

## API (implemented)

- `POST /api/voice-profile/text`
- `POST /api/voice-profile/upload?uid=...`
- `POST /api/voice-profile/audio?uid=...`
- `GET /api/voice-profile/{uid}`
- `POST /api/generate-comment` (SSE stream, ends with `[[DONE]]`)
- `POST /api/comments/schedule`

OAuth/Twilio autopilot are stubbed (501) for now to match the MVP build order.

## Troubleshooting

### “npm: command not found”

Install Node.js (recommended: Node 20+). After install, verify:

```bash
node --version
npm --version
```

### Firestore errors (permission / default credentials)

You likely need Application Default Credentials:

```bash
gcloud auth application-default login
```

And ensure `backend/.env` has `GOOGLE_CLOUD_PROJECT` set to the correct project id.

### CORS / frontend can’t reach backend

- Confirm backend is running: `curl http://localhost:8080/healthz`
- Confirm frontend env: `frontend/.env.local` has `NEXT_PUBLIC_API_URL=http://localhost:8080`
- If needed, set `CORS_ORIGINS=http://localhost:3000` in `backend/.env`

### “python3: command not found” or wrong Python version

Install Python from `https://www.python.org/downloads/macos/`, then close/reopen Terminal and re-check:

```bash
python3 --version
```

