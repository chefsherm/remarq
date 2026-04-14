---
description: Run the daily connection-pull script (fetch curated posts → Firestore)
---

# /run-daily — Daily Connection Pull

Fetches fresh posts from Reddit, Hacker News, and LinkedIn, then writes them
into Firestore at `curated_posts/{platform}/posts/{id}`.

## Prerequisites

Confirm these are in place before running:

1. `backend/.env` has `GOOGLE_CLOUD_PROJECT` set.
2. Google Application Default Credentials are active:
   ```bash
   gcloud auth application-default login
   ```
3. The Python venv is built:
   ```bash
   cd /Users/michaelsherman/cc-voice-comments/backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

---

## Steps

### Step 1 — Activate the virtual environment
```bash
cd /Users/michaelsherman/cc-voice-comments/backend
source .venv/bin/activate
```

### Step 2 — Run the pull script
// turbo
```bash
cd /Users/michaelsherman/cc-voice-comments/backend && source .venv/bin/activate && python -m scripts.pull_connections
```

The script will print a summary line like:
```
Done. Summary: {"reddit": 25, "hackernews": 20, "linkedin": 2}
```

---

## Schedule — macOS launchd (runs automatically every 24 hours)

To install the macOS `launchd` job so this runs daily at 06:00 AM
without you doing anything:

### Install the plist

```bash
cp /Users/michaelsherman/cc-voice-comments/.agent/launchd/com.cc-voice-comments.pull-connections.plist \
   ~/Library/LaunchAgents/

launchctl load -w ~/Library/LaunchAgents/com.cc-voice-comments.pull-connections.plist
```

### Verify it loaded

```bash
launchctl list | grep cc-voice-comments
```

### Uninstall

```bash
launchctl unload ~/Library/LaunchAgents/com.cc-voice-comments.pull-connections.plist
rm ~/Library/LaunchAgents/com.cc-voice-comments.pull-connections.plist
```

### View logs

```bash
tail -f /tmp/cc-pull-connections.log
```

---

## Optional — cron alternative

If you prefer cron over launchd, add this line via `crontab -e`:

```
0 6 * * * cd /Users/michaelsherman/cc-voice-comments/backend && source .venv/bin/activate && python -m scripts.pull_connections >> /tmp/cc-pull-connections.log 2>&1
```

---

## LinkedIn live posts (optional)

LinkedIn's API requires an OAuth access token with `r_liteprofile` scope.
Once you have one, add it to `backend/.env`:

```
LINKEDIN_ACCESS_TOKEN=your_token_here
```

Without it, the script uses realistic seed posts so the rest of the pipeline
still works end-to-end.
