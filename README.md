# ResolveIQ

AI-assisted customer support platform: Django + DRF + MySQL backend, React + Vite frontend.

## Setup (Windows, from the project root)

Prerequisites: Python 3.12+, Node 18+, MySQL 8 running locally.

1. Copy `.env.example` to `.env` and fill in the MySQL credentials and a random `DJANGO_SECRET_KEY`. Never commit `.env`.
2. Create the database once: `CREATE DATABASE resolveiq CHARACTER SET utf8mb4;`

### Backend
```powershell
cd backend
.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py seed_users
python manage.py generate_demo_data
python manage.py seed_knowledge
python manage.py runserver
```
Optional: `python manage.py import_data --help` imports your own CSV/Excel (idempotent).
Tests: `python manage.py test`

### Frontend
```powershell
cd frontend
copy .env.example .env      # VITE_API_URL=http://127.0.0.1:8000/api
npm install
npm run dev                 # http://localhost:5173
```

## Demo logins (password `ResolveIQ-demo-1`, sign in with the email)
| Role | Email |
|---|---|
| Admin | admin_demo@example.com |
| Manager | mgr_priya@example.com |
| Agent | agent_aisha@example.com |

## Demo script
Manager login -> Dashboard -> a critical ticket -> related complaints -> Copilot ("which customers are at risk?") -> assign an agent -> resolve with a resolution -> Activity History. Then log in as an agent and confirm only their own tickets appear.

## AI status
External AI (Claude) is **disabled** (`AI_ENABLED=False`). The Copilot answers from the database. The provider endpoint and its terms have not been verified; do not enable it until they are.
