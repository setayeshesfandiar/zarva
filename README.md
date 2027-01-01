# Zarva — Integrated Gold Shop Accounting & Inventory Management System

**Zarva** is a multi-tenant web application designed to replace manual paper ledgers in gold shops with a unified, accurate, and reliable platform for managing daily operations, Rial and gold accounts, piece-level inventory, digital certificates (QR Code), and daily account closings.

## Team Members & Responsibilities
* **Mona Ahmadi — Frontend & UX:** Designed the design system and interactive prototype in Figma, defined User Stories and Acceptance Criteria, created the UML Use Case diagram, and implements the web interface using React and TypeScript.
* **Setayesh Esfandiar — Backend & Business Logic:** Defined the API Contract, created the UML Activity diagram, and implements business rules, financial calculation engines, and server-side access control using Django REST Framework.
* **Kiana Ghanbari — Data, Architecture, QA & DevOps:** Designed the Entity-Relationship Diagram (ERD) and System Architecture, implements the PostgreSQL database layer, writes automated Unit & Integration tests, and manages deployment and CI/CD workflows.

## Tech Stack
* **Frontend:** React, TypeScript, Vite, Tailwind CSS
* **Backend:** Python 3.12+, Django 5.2, Django REST Framework, SimpleJWT
* **Database:** PostgreSQL

---

## Local Development Setup

### Prerequisites
* Python 3.12+
* Node.js 20+ and npm
* PostgreSQL 16+ (create an empty database named `zarva_db`)

### 1. Backend Setup (Django + PostgreSQL)
```bash
cd backend
python -m venv venv
```

Activate the virtual environment:
* **Windows (PowerShell):** `.\venv\Scripts\Activate.ps1`
* **Linux / macOS:** `source venv/bin/activate`

Install dependencies and configure environment variables:
```bash
pip install -r requirements.txt
cp .env.example .env
```
Edit `backend/.env` and set your local PostgreSQL credentials (`DB_USER`, `DB_PASSWORD`, `DB_PORT`) and `DJANGO_SECRET_KEY` (at least 32 characters).

Run migrations and start the backend server:
```bash
python manage.py migrate
python manage.py createcachetable
python manage.py runserver
```
The API will be available at `http://127.0.0.1:8000/api/v1/` (health check: `/health/`).

### 2. Frontend Setup (React + Vite)
Open a second terminal:
```bash
cd frontend
npm install
cp .env.example .env
```
Make sure `frontend/.env` points to the backend API:
```env
VITE_API_URL=http://localhost:8000/api/v1
```

Start the development server:
```bash
npm run dev
```
The web application will be available at `http://localhost:5173/`. Keep `localhost` for both frontend and API (do not mix it with `127.0.0.1`) so local HttpOnly cookies remain same-site.

---

## Running Tests & Quality Checks

### Backend Automated Tests
From `backend/` with `venv` activated:
```bash
python manage.py createcachetable  # required once per database
python manage.py test
```
*(Runs the full suite of unit, integration, accounting, and multi-tenant authorization tests against PostgreSQL.)*

### Frontend Type-Check, Build & Lint
From `frontend/`:
```bash
npm run build
npm run lint
```

---

## Production deployment

See [Production VPS Deployment](docs/deployment/production.md) for environment configuration, Gunicorn, Nginx, HTTPS, and the pre-launch checklist.

## Documentation
* **Phase 1 (MVP & User Stories):** `docs/phase-01-mvp-user-stories/`
* **Phase 2 (Analysis & Design — ERD, UML, Architecture):** `docs/phase-02-system-analysis-design-/`
  * ERD: `docs/phase-02-system-analysis-design-/erd1.png` (`erd1.dbml`)
  * Architecture: `docs/phase-02-system-analysis-design-/architecture.png` (`architecture-and-hosting.md`)
* **Phase 3 (API Contract, Examples & Tech Stack):** `docs/phase-03-prototype-api-tech/`
  * API Contract: `docs/phase-03-prototype-api-tech/API_CONTRACT.md`
  * API Examples: `docs/phase-03-prototype-api-tech/API_EXAMPLES.md`
* **Interactive UI Prototype (Figma):** [Zarva Figma Prototype](https://www.figma.com/design/C2wPCNOlXPuRk8bnBYCv6q/Zarvaa?node-id=0-1&t=NLBE97ArFhTVllGG-1)
