"""Runs during a Vercel build. Updates the live database's tables before the new version takes traffic."""

import os
import subprocess
import sys

if os.environ.get("VERCEL_ENV") != "production":
    print("Not a production build, so the database is left alone.")
elif not os.environ.get("DATABASE_URL"):
    print("DATABASE_URL is not set yet. Connect a Postgres database in Vercel, then redeploy.")
else:
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
