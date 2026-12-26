# RoadGuard
Run locally:
ADMIN_PASSWORD=admin123 python3 -m flask --app app run
Deploy on Render:
Build: pip install -r requirements.txt
Start: gunicorn app:app --preload --workers 1 --threads 4 --timeout 120
Health check: /healthz
Env vars: SECRET_KEY, DATABASE_URL, ADMIN_PASSWORD
