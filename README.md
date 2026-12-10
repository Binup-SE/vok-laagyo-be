# Vok Laagyo API

Developer handover: [Restaurant and Menu Integration](docs/restaurant-menu-integration-handover.md)
documents the changes, schema, API contracts, setup, verification, and outstanding work.

Database reference: [Restaurant and Menu Database Schema](docs/restaurant-menu-database-schema.md)
lists every new column, type, default, constraint, index, and relationship.

## Restaurant profiles, menus, and shared files

Restaurant/menu records and file metadata live in the existing PostgreSQL database.
Supabase stores file contents only; Flask remains responsible for authentication.

See [Shared File Storage](docs/file-storage.md) for upload/conversion rules, bucket
setup, API endpoints, and migration details. The current tables are `files`,
`restaurants`, and `menu_items`; migration `006_shared_files` renames the earlier
`images` table without changing existing IDs or menu references.

Create a **public** image bucket and a **private** general-file bucket, then configure
the backend `.env` (never frontend credentials):

```dotenv
SUPABASE_URL=https://YOUR_PROJECT.supabase.co
SUPABASE_SERVICE_ROLE_KEY=YOUR_LEGACY_SERVICE_ROLE_JWT
SUPABASE_STORAGE_BUCKET=restaurant-images
SUPABASE_PRIVATE_STORAGE_BUCKET=restaurant-files
```

Install requirements, run `flask --app run:app db upgrade`, and restart Flask.
General files retain their contents, up to 20 MB. Supported images convert to static
WebP, up to 5 MB input; animated/multi-page images use their first frame. HEIC/HEIF
requires the native codec to be permitted by the host's application-control policy.

Use `/api/files` to list/upload and `/api/files/:id` to delete unused own-client files.
Downloads use `/api/files/:id/download` and require the user's existing JWT. The older
`/api/images` upload route remains an image-only compatibility alias.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tests use isolated PostgreSQL schemas and mocked Supabase calls. Live storage still
needs verification after project/bucket configuration. Tables/orders remain browser previews.

Single Flask API + Postgres. Schema ownership lives **in this repo** (models + Alembic) — same workflow as Reg-1 db-manager, without a separate migrate service.

## Prerequisites

- Python 3.11+
- Local Postgres 17 (or Docker Compose via `docker-compose.yml`)

## Local setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Ensure .env exists with DATABASE_URL / FLASK_APP=run:app
```

Create DB/user once (or `scripts/setup_local_db.sql` as postgres superuser):

```sql
CREATE USER vok WITH PASSWORD 'vok';
CREATE DATABASE vok_laagyo OWNER vok;
```

Then:

```powershell
flask db upgrade
# or: python scripts/db_upgrade.py
flask run -p 5000
```

```powershell
curl http://127.0.0.1:5000/api/v1/health
```

## Database workflow (add a table)

Structured like Reg-1 db-manager:

1. **Model** — add/edit under `app/models/`  
   - Subclass `BaseModel` (UUID + `date_added` / `date_updated` / `added_by` / `updated_by`)
2. **Export** — import the model in `app/models/__init__.py`
3. **Migrate**
   ```powershell
   flask db migrate -m "add clients table"
   flask db upgrade
   ```

| Concern | Location |
|---------|----------|
| Models | `app/models/` (`base.py`, `client.py`, …) |
| Revisions | `migrations/versions/` |
| One-shot upgrade | `python scripts/db_upgrade.py` |

Avoid `flask db stamp head` as normal setup (Reg-1 habit). Prefer real upgrades from revision 0.

## `app/common` helpers

| Module | Use |
|--------|-----|
| `app.common.db` | session helpers, Postgres pool options |
| `app.common.response` | `{ success, data }` / `{ success, key, message }` |
| `app.common.exceptions` | `AppError` subclasses |
