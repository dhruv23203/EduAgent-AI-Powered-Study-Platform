# EduAgent

EduAgent turns a syllabus into a daily study plan, quizzes the learner on each topic, and brings back missed questions until they stick. It also has a tutor chat that can read notes and photos.

- **Website:** Next.js, exported as static pages (`frontend/`)
- **API:** FastAPI (`backend/`)
- **Data:** Postgres for everything permanent, Redis for limits, locks and short-lived caches
- **AI:** Groq. One model writes quiz questions and a second one solves them; questions they disagree on are dropped.

[WEAK_POINTS.md](WEAK_POINTS.md) lists what was wrong with the first version and what changed.

## Put it live on Vercel

`vercel.json` at the top of the repository sets up both parts, so there is nothing to configure by hand except the secrets.

1. On [vercel.com/new](https://vercel.com/new), import this repository. Leave **Root Directory** at the top of the repository.
2. Under **Environment Variables**, add:
   - `AUTH_SECRET`: a long random value. Make one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
   - `GROQ_API_KEY`: from [console.groq.com/keys](https://console.groq.com/keys).
3. Press **Deploy**. The pages will load, and sign-up will say what is still missing until the next steps are done.
4. In the project's **Storage** tab, create **Neon** (Postgres) and **Upstash for Redis**, both in Singapore, and connect them to the project. They add `DATABASE_URL` and `REDIS_URL` for you.
5. In **Deployments**, choose **Redeploy** on the latest one. This build creates the database tables.
6. Open `https://your-project.vercel.app/api/ready`. It should say `{"database":true,"redis":true}`.

After that, every push to `main` goes live by itself.

Things to know:

- Vercel's free Hobby plan is for personal, non-commercial use. Move to Pro before charging money or launching as a business.
- Vercel refuses uploads above 4.5 MB. The app shrinks photos before sending them and limits files to 4 MB.
- Functions run in Singapore (`sin1`). Keep the database in the same region or every page gets slower.
- Database changes run only on production builds. Preview deployments never change tables.

### Settings

| Name | Needed | What it does |
| --- | --- | --- |
| `AUTH_SECRET` | Yes | Signs login sessions. At least 32 characters. Changing it signs everyone out. |
| `DATABASE_URL` | Yes | Postgres address |
| `REDIS_URL` | Yes | Redis address |
| `GROQ_API_KEY` | For AI | Without it, plans and practice use built-in rules and a small question bank |
| `APP_URL` | Custom domain | Used in password reset emails, for example `https://eduagent.in` |
| `GOOGLE_CLIENT_ID` | Optional | Turns on "Continue with Google" |
| `RESEND_API_KEY`, `EMAIL_FROM` | Optional | Turns on password reset by email. Needs a domain you own. |
| `SUPPORT_EMAIL` | Recommended | Shown on the privacy page |
| `AI_DAILY_REQUEST_BUDGET` | Optional | AI requests per day for the whole app. Default 200. |
| `AI_USER_DAILY_LIMIT` | Optional | AI requests per day for one learner. Default 30. |

## Run it on your computer

You need Python 3.13 and Node.js 22. Locally it uses a SQLite file, so you do not need Postgres or Redis.

First terminal, in PowerShell:

```powershell
cd eduagent\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
python -m uvicorn main:app --reload --port 8000
```

Second terminal:

```powershell
cd eduagent\frontend
npm install
npm run dev
```

Open http://localhost:3000. To use real AI, put your Groq key in `backend\.env`.

If PowerShell refuses to activate the environment, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first.

## Check a change

```powershell
cd eduagent\backend
python -m pytest
ruff check .
```

The same checks run on GitHub for every pull request, against real Postgres and Redis.

After changing `db/models.py`, create a migration with `alembic revision --autogenerate -m "what changed"` and commit it.

## Host it somewhere else

`docker compose up --build` runs the whole product (app, Postgres, Redis) on any machine with Docker. Set `AUTH_SECRET` and `POSTGRES_PASSWORD` first.
