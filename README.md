# FinTrack API

A role-based finance dashboard backend built with **FastAPI**, **SQLAlchemy**, and **SQLite**. Designed for correctness, clarity, and maintainability.

---

## Quick Start

```bash
# 1. Clone and enter the project
git clone <repo-url> && cd fintrack

# 2. Create a virtual environment
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment
cp .env.example .env        # defaults work out of the box

# 5. Seed the database with demo data
python scripts/seed.py

# 6. Start the server
make dev  # or: uvicorn app.main:app --reload
```

> **Tip:** run `make help` to see all available Makefile commands.

**API documentation** is auto-generated at:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

---

## Architecture Overview

```
fintrack/
├── app/
│   ├── api/v1/          # Route handlers — thin, no business logic
│   │   ├── auth.py
│   │   ├── users.py
│   │   ├── records.py
│   │   └── dashboard.py
│   ├── core/
│   │   ├── config.py       # Settings via pydantic-settings
│   │   ├── security.py     # JWT + bcrypt
│   │   └── dependencies.py # Auth + role enforcement (FastAPI Depends)
│   ├── db/
│   │   └── session.py      # Engine, session factory, get_db dependency
│   ├── models/             # SQLAlchemy ORM models
│   ├── schemas/            # Pydantic request/response models
│   ├── services/           # Business logic layer
│   └── main.py             # App factory, middleware, exception handlers
├── tests/                  # 72 tests — 72 passing
└── scripts/seed.py         # Demo data population
```

### The Three-Layer Rule

Every operation follows the same path:

```
HTTP Request → Route (schema validation) → Service (business logic) → ORM Model (data)
```

Routes never touch the database directly. Services never know about HTTP. This separation makes the system easy to test, extend, and reason about.

---

## Roles and Permissions

| Action                      | VIEWER | ANALYST | ADMIN |
|-----------------------------|:------:|:-------:|:-----:|
| View financial records      |   ✓    |    ✓    |   ✓   |
| View basic dashboard        |   ✓    |    ✓    |   ✓   |
| Access insights & trends    |        |    ✓    |   ✓   |
| Create / update records     |        |         |   ✓   |
| Delete records              |        |         |   ✓   |
| Manage users                |        |         |   ✓   |

Role enforcement is implemented as composable FastAPI dependencies, not middleware or scattered if-checks:

```python
# Clean — roles declared at route definition time
@router.post("/records", dependencies=[Depends(require_roles(Role.ADMIN))])
def create_record(...):
    ...

# Works for multiple roles too
@router.get("/trends", dependencies=[Depends(require_roles(Role.ANALYST, Role.ADMIN))])
def trends(...):
    ...
```

The `require_roles()` function returns a standard dependency that resolves to the current user, so routes that need both enforcement and the user object can use it directly:

```python
@router.delete("/{user_id}")
def deactivate_user(current_user: User = Depends(require_roles(Role.ADMIN)), ...):
    if user_id == current_user.id:
        raise HTTPException(400, "Cannot deactivate your own account.")
```

---

## API Reference

### Authentication

| Method | Endpoint             | Auth | Description                                  |
|--------|----------------------|------|----------------------------------------------|
| POST   | `/api/v1/auth/register` | None | Self-registration (first user → admin)     |
| POST   | `/api/v1/auth/login`    | None | Returns JWT access token                   |
| GET    | `/api/v1/auth/me`       | ✓    | Current user profile                       |

**Registration rule:** The first user to register automatically receives the `admin` role. All subsequent users receive `viewer`. Admins can then adjust roles via the users API.

**Login example:**
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@fintrack.local", "password": "Admin@12345"}'
```

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

Use the token in subsequent requests:
```bash
-H "Authorization: Bearer <token>"
```

---

### Users (Admin only)

| Method | Endpoint              | Description              |
|--------|-----------------------|--------------------------|
| GET    | `/api/v1/users`       | List users (paginated)   |
| POST   | `/api/v1/users`       | Create user with role    |
| GET    | `/api/v1/users/{id}`  | Get user by ID           |
| PATCH  | `/api/v1/users/{id}`  | Update role/name/status  |
| DELETE | `/api/v1/users/{id}`  | Deactivate user          |

**Create user:**
```bash
curl -X POST http://localhost:8000/api/v1/users \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "analyst@example.com",
    "full_name": "Jane Analyst",
    "password": "Secure123",
    "role": "analyst"
  }'
```

**Notes on user deletion:** Users are never hard-deleted. `DELETE /users/{id}` sets `is_active = false`. Deactivated users cannot authenticate or make API calls. This preserves referential integrity and audit history.

---

### Financial Records

| Method | Endpoint                | Auth    | Description                    |
|--------|-------------------------|---------|--------------------------------|
| GET    | `/api/v1/records`       | All     | List records (filtered/paged)  |
| POST   | `/api/v1/records`       | Admin   | Create a record                |
| GET    | `/api/v1/records/{id}`  | All     | Get single record              |
| PATCH  | `/api/v1/records/{id}`  | Admin   | Partial update                 |
| DELETE | `/api/v1/records/{id}`  | Admin   | Soft-delete                    |

> **Why PATCH and not PUT?** `PUT` requires sending the complete resource representation on every update — omitting a field means setting it to null. `PATCH` with Pydantic's `model_dump(exclude_unset=True)` is a better fit here because callers can update a single field (e.g. correcting a typo in `notes`) without re-sending the entire record. Financial record mutations are typically narrow corrections, not full replacements.

**Filtering query parameters:**

| Param       | Type   | Example              | Description                     |
|-------------|--------|----------------------|---------------------------------|
| `type`      | enum   | `income` / `expense` | Filter by record type           |
| `category`  | string | `salary`             | Filter by category (exact)      |
| `date_from` | date   | `2024-01-01`         | Inclusive start date            |
| `date_to`   | date   | `2024-03-31`         | Inclusive end date              |
| `search`    | string | `website`            | Substring search in notes/category |
| `page`      | int    | `1`                  | Page number (default: 1)        |
| `page_size` | int    | `20`                 | Items per page (max: 100)       |

**Example — expenses in January 2024:**
```bash
curl "http://localhost:8000/api/v1/records?type=expense&date_from=2024-01-01&date_to=2024-01-31" \
  -H "Authorization: Bearer <token>"
```

**Soft delete:** `DELETE /records/{id}` sets `is_deleted = true`. The row is retained in the database for audit purposes but excluded from all queries. This is intentional — financial data should never be physically removed.

---

### Dashboard

| Method | Endpoint                    | Auth       | Description                             |
|--------|-----------------------------|------------|-----------------------------------------|
| GET    | `/api/v1/dashboard/summary`    | All        | Totals: income, expenses, net balance   |
| GET    | `/api/v1/dashboard/by-category`| Analyst+   | Per-category income/expense breakdown   |
| GET    | `/api/v1/dashboard/trends`     | Analyst+   | Monthly or weekly time-series data      |
| GET    | `/api/v1/dashboard/recent`     | All        | Latest N records (activity feed)        |

All dashboard endpoints accept optional `date_from` and `date_to` query parameters to scope the analysis.

**Summary response:**
```json
{
  "total_income": "13750.00",
  "total_expenses": "5540.00",
  "net_balance": "8210.00",
  "record_count": 24,
  "date_range_from": null,
  "date_range_to": null
}
```

**Trends request (monthly):**
```bash
curl "http://localhost:8000/api/v1/dashboard/trends?period=monthly&date_from=2024-01-01&date_to=2024-03-31" \
  -H "Authorization: Bearer <token>"
```

**Trends response:**
```json
{
  "period": "monthly",
  "data": [
    {"period_label": "2024-01", "total_income": "4800.00", "total_expenses": "1565.00", "net": "3235.00"},
    {"period_label": "2024-02", "total_income": "5250.00", "total_expenses": "1655.00", "net": "3595.00"},
    {"period_label": "2024-03", "total_income": "6700.00", "total_expenses": "2320.00", "net": "4380.00"}
  ]
}
```

---

## Data Model

```
users
├── id            UUID (PK)
├── email         VARCHAR(255) UNIQUE
├── full_name     VARCHAR(255)
├── hashed_password VARCHAR(255)
├── role          ENUM(viewer, analyst, admin)
├── is_active     BOOLEAN
├── created_at    DATETIME
└── updated_at    DATETIME

financial_records
├── id            UUID (PK)
├── amount        NUMERIC(15, 2)        -- never negative; validated at schema level
├── type          ENUM(income, expense)
├── category      VARCHAR(100)          -- stored lowercase for consistency
├── date          DATE
├── notes         TEXT (nullable)
├── is_deleted    BOOLEAN               -- soft delete flag
├── created_by_id UUID (FK → users.id)
├── created_at    DATETIME
└── updated_at    DATETIME

Indexes:
  ix_records_date_type          -- optimises date+type queries (most dashboard queries)
  ix_records_category_deleted   -- optimises category filtering excluding deleted records
```

**Design decisions:**
- **UUID primary keys** — avoids sequential ID leakage and simplifies future horizontal sharding
- **Soft deletes** — financial records carry legal/audit weight; they should never be physically destroyed
- **Category normalisation** — categories are stored lowercase to prevent `"Food"` and `"food"` from being treated as different
- **Composite indexes** — the two composite indexes reflect the most common query patterns in the dashboard aggregation queries

---

## Validation

Validation is handled at the Pydantic schema layer before any business logic runs:

| Rule | Behaviour |
|------|-----------|
| `amount` must be positive | 422 with field error |
| `amount` max 2 decimal places | 422 with field error |
| `type` must be `income` or `expense` | 422 with field error |
| `date_to` must not precede `date_from` | 422 with descriptive error |
| Password: min 8 chars, 1 uppercase, 1 digit | 422 with reason |
| Email format validation | 422 |
| Duplicate email on registration | 409 Conflict |
| Record/user not found | 404 Not Found |
| Insufficient role | 403 Forbidden with required role listed |

Validation error responses are structured:

```json
{
  "detail": "Validation failed.",
  "errors": [
    {"field": "amount", "message": "Input should be greater than 0"},
    {"field": "date", "message": "Field required"}
  ]
}
```

---

## Running Tests

```bash
# All tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=app --cov-report=term-missing
```

The test suite covers:
- **Authentication:** registration, login, JWT validation, password policy
- **Access control:** every role/action combination, deactivated user behaviour
- **Record CRUD:** create, read, update, soft-delete, 404 handling
- **Filters:** type, category, date range, full-text search, pagination
- **Dashboard analytics:** totals correctness, category breakdowns, monthly/weekly trends

Tests use an **in-memory SQLite database** that is created fresh for every test function. No shared state, no side effects between tests.

---

## Configuration

All configuration is via environment variables (`.env` file for local development):

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///./fintrack.db` | Database connection string |
| `SECRET_KEY` | *(insecure default)* | JWT signing secret — **change in production** |
| `ALGORITHM` | `HS256` | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Token TTL |
| `APP_ENV` | `development` | Controls SQL echo, CORS policy |
| `ALLOWED_ORIGINS` | `[]` | JSON list of allowed CORS origins in production |

**Switching to PostgreSQL:**
```env
DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/fintrack
```
No code changes required — SQLAlchemy handles the dialect.

---

## Design Decisions & Tradeoffs

### Why FastAPI?
Automatic OpenAPI documentation, excellent type safety through Pydantic, and native async support. The dependency injection system is also a natural fit for role-based access control.

### Why SQLite?
Zero-setup, portable, and demonstrates proper relational modeling without requiring an external database for evaluation. The codebase is designed to swap to PostgreSQL in a single `.env` change. The only SQLite-specific code is `strftime` in the trends query — easily replaced with `date_trunc` for PostgreSQL.

### Why JWT (stateless) auth?
Stateless tokens are simpler to reason about for an assessment project, work naturally with the FastAPI dependency system, and avoid the need for a Redis session store. The tradeoff is that tokens can't be revoked before expiry — for production, adding a token blocklist in Redis would address this.

### Why soft deletes?
Financial records have audit implications. Physically removing a record destroys history. Soft delete (`is_deleted = true`) keeps the row in the database, excludes it from all application queries, and allows recovery. The tradeoff is slightly more complex queries (every query must filter `is_deleted = false`), handled cleanly via `FinancialRecord.is_deleted.is_(False)` in the base query methods.

### Why PATCH and not PUT for record updates?
`PUT` requires a complete resource representation — omitting a field means setting it to null. `PATCH` with Pydantic's `model_dump(exclude_unset=True)` is a better fit because callers update only what changed without re-sending the entire record. Financial corrections are narrow by nature.

### Why a service layer?
Routes should be thin translators between HTTP and Python. All business rules (who can do what, what happens when a user is deactivated, how categories are normalised) live in service classes. This means the same logic could be called from a CLI, a background job, or a test without going through HTTP.

### First user gets admin
The system needs at least one admin to bootstrap itself. Making the first registration an admin avoids the chicken-and-egg problem of needing an admin to create an admin. Documented clearly so deployments can reset this via the seed script.

### Shared validator pattern
`password_complexity` is defined once in `app/schemas/common.py` and imported into both `RegisterRequest` and `UserCreate`. Similarly, `RecordBase` holds `amount` and `category` validators that `RecordCreate` and `RecordUpdate` both inherit via `check_fields=False`. Single source of truth for business rules.

---

## Optional Enhancements Implemented

- [x] **JWT Authentication** — stateless token-based auth (PyJWT, timezone-aware)
- [x] **Pagination** — all list endpoints support `page` / `page_size`
- [x] **Full-text search** — `?search=` param on record listing
- [x] **Soft deletes** — financial records are flagged, not destroyed
- [x] **Structured logging** — request/response timing + error logging via stdlib `logging`
- [x] **Unit tests** — 79 tests covering all layers, role combinations, and empty-DB edge cases
- [x] **Auto API documentation** — Swagger UI at `/docs`, ReDoc at `/redoc`
