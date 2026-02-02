# Kist Library Backend (Django + DRF)

Backend API for a library management system consumed by a PyQt desktop client. Implements JWT auth, role-based permissions (ADMIN vs LIBRARIAN), circulation rules, fines, and basic reporting.

## Stack
- Python 3.11+
- Django 5.x, Django REST Framework
- djangorestframework-simplejwt (with blacklist)
- SQLite by default; PostgreSQL via env vars

## Project layout
```
manage.py
kistlibrary/
    settings.py
    urls.py
accounts/
    models.py, views.py, serializers.py, permissions.py, admin.py, migrations/
library/
    models.py, views.py, serializers.py, admin.py, migrations/
    management/commands/seed_data.py
tests/
    test_api.py
requirements.txt
pytest.ini
```

## Setup
1) Create env & install deps
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
2) Migrate DB
```bash
python manage.py migrate
```
3) Seed sample data (creates admin/admin1234, librarian/lib1234, sample members & books)
```bash
python manage.py seed_data
```
4) Run server
```bash
python manage.py runserver
```

### PostgreSQL (optional)
Set env vars before running migrations:
```
export DB_ENGINE=postgres
export POSTGRES_DB=kistlibrary
export POSTGRES_USER=kistlibrary
export POSTGRES_PASSWORD=secret
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432
```

## Auth
- POST `/api/auth/login/` `{ "username": "...", "password": "..." }` → `access`, `refresh`, `role`
- POST `/api/auth/refresh/` `{ "refresh": "..." }`
- POST `/api/auth/logout/` `{ "refresh": "..." }` (blacklists)

Use header `Authorization: Bearer <access>`.

## Roles & permissions
- ADMIN: full access, manage users & books.
- LIBRARIAN: CRUD members, read-only books, issue/return/pay fines, view reports. No user/book creation.

## Key endpoints
- Users (ADMIN only): `POST/GET /api/users/`, `PATCH /api/users/{id}/`
- Members: `GET/POST/PUT/PATCH /api/members/`, `DELETE` (ADMIN only)
- Books: `GET /api/books/`, `POST/PUT/PATCH/DELETE` (ADMIN only)
- Borrowing:
  - `POST /api/transactions/issue/` `{ member_id, book_id, due_days?, notes? }`
  - `POST /api/transactions/{id}/return/`
  - `GET /api/transactions/?member=&book=&fine_status=&overdue=true`
  - `GET /api/transactions/overdue/`
- Fines:
  - `POST /api/transactions/{id}/pay/` `{ amount_paid }`
  - `GET /api/fines/summary/`

## Business rules (enforced)
- Member must be ACTIVE to borrow.
- Borrow limit: `BORROW_LIMIT` env (default 3).
- Issue: decrements `available_copies`, sets `due_date = today + DEFAULT_BORROW_DAYS` (default 14).
- Return: prevents double return, increments availability, fine = overdue_days × `FINE_PER_DAY` (default 5.00), fine_status set.
- Payments cannot exceed outstanding; fine_status updates to PARTIAL/PAID.
- available_copies never exceeds total_copies.

## Sample cURL flow
```bash
# login as admin
ACCESS=$(curl -s -X POST http://127.0.0.1:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin1234"}' | jq -r .access)

# create librarian (admin only)
curl -X POST http://127.0.0.1:8000/api/users/ \
  -H "Authorization: Bearer $ACCESS" \
  -H "Content-Type: application/json" \
  -d '{"username":"lib2","password":"lib12345","role":"LIBRARIAN","is_active":true}'

# issue a book (librarian)
LIB_ACCESS=$(curl -s -X POST http://127.0.0.1:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username":"librarian","password":"lib1234"}' | jq -r .access)
curl -X POST http://127.0.0.1:8000/api/transactions/issue/ \
  -H "Authorization: Bearer $LIB_ACCESS" \
  -H "Content-Type: application/json" \
  -d '{"member_id":1,"book_id":1}'

# return & see fine
curl -X POST http://127.0.0.1:8000/api/transactions/1/return/ \
  -H "Authorization: Bearer $LIB_ACCESS"

# pay fine
curl -X POST http://127.0.0.1:8000/api/transactions/1/pay/ \
  -H "Authorization: Bearer $LIB_ACCESS" \
  -H "Content-Type: application/json" \
  -d '{"amount_paid":"5.00"}'
```

## Testing
```bash
# built-in tests
python manage.py test

# or with pytest
pytest
```

## Notes for client integrators
- All responses are JSON.
- Pagination: standard DRF page-number (20/page).
- Date-times are UTC ISO8601.
- Fine rates and borrow limits are configurable via env vars `FINE_PER_DAY`, `BORROW_LIMIT`, `DEFAULT_BORROW_DAYS`.

## PyQt Desktop Client
The repository includes a PyQt6 desktop UI in `library_client/` that talks to this backend over HTTP.

### Setup (desktop client)
1) Create & activate a virtualenv (same as above).
2) Install requirements (adds PyQt6 + requests):
```bash
pip install -r requirements.txt
```
3) Run the backend API (default http://127.0.0.1:8000).
4) Launch the desktop app:
```bash
python -m library_client.app
```

### Configuration
- API base URL: set env var `LIBRARY_API_BASE` (defaults to `http://127.0.0.1:8000`).
- Tokens are persisted when “Remember me” is checked to `~/.local/share/library_client/session.json`.

### Features
- JWT login with auto-refresh, roles ADMIN/LIBRARIAN.
- Sidebar navigation: Dashboard, Members, Books, Transactions, Fines, Users (admin only).
- Background-threaded HTTP to keep UI responsive; status & error dialogs for network or validation failures.
- Role-based UI restrictions: librarians cannot manage users and have read-only books.
- CRUD flows for members/books/users, issue/return, pay fines, overdue filters.

