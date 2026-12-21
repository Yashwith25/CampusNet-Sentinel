# Module 1 implementation

## Implemented scope

Module 1 provides database-backed identity, registration, user, device, network
session and IP assignment management. FastAPI exposes the Module 1 endpoints,
and the React dashboard consumes the same live API.

## Database

The SQLAlchemy metadata contains exactly 15 tables:

| Table | Purpose | Primary key | Foreign keys |
|---|---|---|---|
| `registration_requests` | Pending and reviewed onboarding requests | `id` | optional `user_id -> users.id` |
| `registration_settings` | Registration configuration | `id` | none |
| `roster_entries` | Institutional identity reference records | `id` | none |
| `users` | Campus identities and roles | `id` | none |
| `devices` | User-owned registered devices | `id` | `user_id -> users.id` |
| `sessions` | Network sessions | `id` | `user_id -> users.id`, optional `device_id -> devices.id` |
| `ip_assignments` | IPv4/IPv6 assignments | `id` | `session_id -> sessions.id` |
| `usage_counters` | Cumulative usage observations | `id` | `session_id -> sessions.id` |
| `quota_events` | One-shot threshold events | `id` | `user_id -> users.id` |
| `enforcement_actions` | Network enforcement outcomes | `id` | `user_id -> users.id` |
| `flow_events` | Network flow observations | `id` | optional `user_id`, optional `session_id` |
| `domain_categories` | Domain policy categories | `id` | none |
| `events` | General application events | `id` | logical `user_id`, no foreign key |
| `notifications` | Notification delivery records | `id` | optional `user_id -> users.id` |
| `audit_logs` | SHA-256 hash-chain audit entries | `id` | none |

Delete rules:

- user deletion cascades devices, sessions, quota events and enforcement actions;
- session deletion cascades IP assignments and usage counters;
- optional device/session/user associations use `SET NULL`;
- `events.user_id` remains a logical association with no FK;
- `enforcement_actions.session_id` remains an external RADIUS session string,
  intentionally not an FK.

## Schema deviations and compatibility

- Existing CLI/service field names remain available as SQLAlchemy aliases:
  `User.name/status`, `NetSession.acct_session_id/start_time/end_time`,
  `QuotaEvent.period_key/threshold_percent`, `AuditLog.ts/detail/prev_hash/hash`,
  and notification/enforcement aliases.
- `sessions.ip` is retained as a compatibility column while IP assignments are
  also recorded in `ip_assignments`.
- `users.department` and `registration_requests.password_hash` are additional
  fields required to support department information and secure onboarding.
- `audit_logs` retains its existing physical `ts/detail/prev_hash/hash` columns
  so the established hash-chain and raw SQL checks remain valid.
- `events.user_id` is intentionally not enforced because it is a logical
  application association.

## Authentication and authorization

`POST /api/auth/login` authenticates an active user with PBKDF2-SHA256 password
verification and returns a signed bearer token. `CNS_AUTH_SECRET` is required
for API authentication. Administrative routes require `it_admin`.

Create the first administrator with the `create-admin` CLI command. Password
hashes are never returned by API schemas.

## API endpoints

Authentication:

- `POST /api/auth/login`
- `GET /api/auth/me`

Users:

- `POST /api/users/register`
- `GET /api/users`
- `GET /api/users/{user_id}`
- `PUT /api/users/{user_id}`
- `PATCH /api/users/{user_id}/status`

Registrations:

- `POST /api/registrations`
- `GET /api/registrations`
- `PATCH /api/registrations/{request_id}/approve`
- `PATCH /api/registrations/{request_id}/reject`

Devices:

- `POST /api/devices`
- `GET /api/devices`
- `GET /api/devices/{device_id}`
- `PUT /api/devices/{device_id}`

Sessions:

- `POST /api/sessions`
- `GET /api/sessions`
- `GET /api/sessions/active`
- `GET /api/sessions/{session_id}`

IP assignments:

- `POST /api/ip-assignments`
- `GET /api/ip-assignments`
- `PATCH /api/ip-assignments/{assignment_id}/release`

Dashboard:

- `GET /api/dashboard/stats`
- `GET /api/health`

Swagger/OpenAPI is available at `/docs`.

## Frontend behavior

The React dashboard has live pages for Dashboard, Users, Registrations,
Devices, Sessions and Settings. It supports login, search and filters, user
creation/edit/status changes, registration approval/rejection, device
registration/edit, session creation, active/history views, IPv4/IPv6 assignment,
assignment release, loading states, empty states and errors.

## Verification

Run:

```powershell
python -m pytest -q
cd frontend
npm run build
```

The database migration is checked with `python -m alembic upgrade head`.
The physical `campusnet.db` file is created and verified with 15 application
tables and SQLite foreign-key enforcement.

Current full test result: `129 passed` on Python 3.14.7, with one
Starlette/TestClient deprecation warning. The frontend production build
completed successfully. Backend health and the Vite dev server both returned
HTTP 200 during integration checks.

## Remaining incomplete features

- No real gateway adapter or RADIUS listener is included.
- No scheduled quota worker or complete policy-test execution runner is included.
- No production PostgreSQL server is provisioned by this repository.
- Frontend browser screenshots are not generated by automated build tests.
