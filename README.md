# Camrity

Camrity helps you rank job and internship listings, review a weekly application plan, and track application status. The React dashboard also displays tailored resumes and interview prep guides. FastAPI exposes a separate hiring shortlist endpoint for comparing candidate profiles against a job description.

## Workspace console

Start at **Overview** for application counts, pending actions and automation status. Open **Features** or press **Ctrl+K** (**⌘K** on Mac) to find a tool. **Profile** controls matching preferences, the weekly quota and confirmation mode. **Agent controls** manages the recruiting agent and workbook sync. **Recruiting inbox** lets you review individual messages and replies.

## Backend provider setup

The API and worker read the repository-root `.env`. Fill `GROQ_API_KEY` for AI profile extraction and résumé summaries, and `TAVILY_API_KEY` for company research and live resource searches. Choose a `GROQ_MODEL` available to your account. The regular dashboard prep guide uses local resources. Google OAuth, YouTube and weekly report delivery have their own entries in `.env.example`.

Run the following from the repository root in the backend virtual environment. The first command checks key presence. The second sends a synthetic prompt to Groq and a basic search to Tavily, using each provider's quota. Restart the API and worker after editing their configuration.

```bash
python -m scripts.check_providers
python -m scripts.check_providers --live
```

## Study Desk

Sign in with Google, connect public LeetCode, Codeforces and AtCoder handles, and choose a practice topic. Camrity filters questions you have already imported, recommends YouTube lessons and syncs your topic notes and application status to a Google workbook. Users grant file and mail permissions independently. [Configure sign-in and Study Desk](docs/study-desk.md)

## Quick start

### Docker Compose

From the repository root, with Docker Compose running:

```bash
cp .env.example .env
docker compose up --build
```

Open the dashboard at [localhost:3000](http://localhost:3000) and the API docs at [localhost:8000/docs](http://localhost:8000/docs). The API applies database migrations when it starts. The default Compose configuration binds the dashboard and API to the local machine. Set `AUTH_MODE=google` for end-user sign-in.

### Run directly

Use Python 3.11, Node.js 24, and a running PostgreSQL database. Create a database named `ai_jobs_automation`, then set `DATABASE_URL` in `.env` to match your database. An existing database can be reused by pointing `DATABASE_URL` to it.

```bash
cp .env.example .env
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn src.api.main:app --reload
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

## Try the workflow with sample jobs

1. Create an internship or job profile in the dashboard. The API returns your profile ID.
2. Seed the database and calculate job matches. The first embedding run downloads the configured model.

   ```bash
   python -m scripts.seed_jobs
   python -m src.pipelines.embedding_pipeline --embed-jobs
   python -m src.pipelines.match_scorer --user-id 1
   ```

   Replace `1` with the ID of your profile if it differs. With Compose, prefix each command with `docker compose exec api`.

3. Open **Weekly Plan** to review ranked matches, swap in alternatives, and confirm the jobs you want to pursue. Confirmation saves the selection for resume generation.
4. Use **Weekly Plan → Refresh job matches** whenever listings or preferences change. After confirmation, open **Applications → Generate résumé** to create and preview the PDF. Find it later in **Resumes**. The dashboard uses ReportLab. The CLI layout uses XeLaTeX.
5. Open **Applications → Prep guide** for any tracked role. Generate a guide, then open an interview rehearsal. Camrity saves your place and uses your self-ratings to choose the next round. [Interview rehearsal and API guide](docs/interview-rehearsal.md)

Install Chromium with `python -m playwright install chromium` before running the optional scrapers or form automation locally. The project provides those modules separately from plan confirmation. Use **Reports** to generate a weekly summary. Email delivery is a separate action.

## Preparation workspace

Open **Workspace** to pair a Google account, name your recruiting agent and sync a preparation workbook. The agent matches inbox updates to tracked roles, shows unread notifications and sends reviewed replies. Automatic receipt acknowledgements are optional and limited to an explicitly configured sender. The Compose worker starts with the application. [Connection instructions and architecture](docs/preparation-workspace.md)

## Checks

```bash
python -m pytest
cd frontend
npm run lint
npm test
npm run build
```

The backend tests use local Chromium and PostgreSQL for integration coverage. Use a separate test database for the backend suite.

## Use Camrity in Codex

Open this repository in Codex and invoke `$camrity`. Try “Use $camrity to show the skill radar demo” or “Use $camrity for profile 7. Which two skills would close the most gaps, and how does learning SQL alone compare?”

To practice an interview, ask “Use $camrity to rehearse for application 42, one question at a time.” You can switch between Codex and the dashboard during the same round.

The radar evaluates recorded skill gaps across eligible scored jobs and the current week's eligible planned jobs. It finds the best set of up to two skills, counts each role once, and returns the job IDs behind the result. Missing evidence is reported separately. The analysis reads existing scores and makes no changes to your profile or plan.

Run the same commands from the repository root with Python 3. The demo runs offline. Live commands use the running Camrity API at `http://localhost:8000` or the address in `CAMRITY_API_URL`.

```bash
python3 skills/camrity/scripts/camrity.py radar --demo
python3 skills/camrity/scripts/camrity.py radar --user 7 --budget 2 --assume SQL
python3 skills/camrity/scripts/camrity.py applications 7
```

The live evidence endpoint is `GET /weekly-plan/{user_id}/skill-evidence`. Save its JSON response and pass it to `radar --snapshot FILE` to reproduce the analysis later.
