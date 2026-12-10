# Restaurant and Menu Integration — Developer Handover

Last updated: 10 December 2026

## Purpose and current status

This change connects restaurant profiles and menus to the existing Flask/PostgreSQL
backend and adds Supabase Storage for image files. The companion frontend repository
contains its own `docs/restaurant-menu-integration-handover.md` with UI and Next.js
integration details.

| Area | Status |
| --- | --- |
| Restaurant details, appearance, and promotion settings | Implemented and persisted in PostgreSQL |
| Menu item creation, editing, visibility, and soft deletion | Implemented and persisted in PostgreSQL |
| Image metadata and image ID references | Implemented in PostgreSQL |
| Supabase upload/delete integration | Implemented; provider calls tested with mocks |
| Live Supabase project/bucket configuration | Pending at handover |
| Public restaurant menu | Implemented; visible, non-deleted items only |
| Tables, QR visits, and orders | Frontend browser previews; no operational backend yet |

The migration was applied to the configured development database during implementation.
Other environments must run their own migration upgrade. Existing clients receive
empty restaurant profiles; sample/browser menu data is not automatically imported.

Supabase is used for file storage only. Application records remain in the existing
PostgreSQL database, and authentication remains in Flask/NextAuth. An initial R2
implementation was replaced with Supabase before completion; no R2 configuration or
dependency is required.

## Request and data flow

```text
Browser screen
  -> React Query hook and Axios API function
  -> Next.js /api route handler
  -> Flask endpoint, with the user's JWT in X-Access-Token
  -> validation and client ownership checks
  -> PostgreSQL

Image upload:
Browser multipart file -> Next.js -> Flask validation/WebP conversion
  -> Supabase Storage file + PostgreSQL files record -> { id, url, ... }

Menu rendering:
menu_items.image_id -> files.storage_key -> public Supabase image URL
```

## Database changes

See the dedicated [database schema reference](restaurant-menu-database-schema.md)
for complete column definitions, defaults, constraints, indexes, and relationships.

Migration: [`50e4d30c9b97_restaurant_profiles_menu_items_and_.py`](../migrations/versions/50e4d30c9b97_restaurant_profiles_menu_items_and_.py)

Original revision: `50e4d30c9b97` after `004_superadmins`. Current revision: `006_shared_files`, which renames `images` to `files` and preserves existing IDs/references. See [Shared File Storage](file-storage.md) for current upload behavior and setup.

| Table | Columns added by this feature |
| --- | --- |
| `files` | `id`, `client_id`, `storage_key`, `bucket_name`, `original_name`, `mime_type`, `size_bytes`, `is_image`, nullable `width`/`height`, audit columns |
| `restaurants` | `id`, unique `client_id`, unique `slug`, `name`, `tagline`, `location`, `headline`, `hero_image_id`, `hero_image_alt`, `theme`, `promotion_visible`, `promotion_headline`, `promotion_details`, audit columns |
| `menu_items` | `id`, `restaurant_id`, `name`, `description`, `price`, `category`, `image_id`, `image_alt`, `vegetarian`, `allergens`, `tag`, `visible`, `display_order`, `is_deleted`, audit columns |

Audit columns are `date_added`, `date_updated`, `added_by`, and `updated_by` from
the existing `BaseModel`. IDs are UUIDs. Foreign keys link images to clients,
restaurants to clients, and menu items to restaurants and images.

Design decisions:

- One restaurant per client, enforced by a unique constraint.
- Client account names and public restaurant display names are separate.
- Prices are integer minor units: `78000` represents NPR 780.00.
- Categories currently match the frontend: Small plates, Mains, Pizza, Sweet endings,
  and Sips. “All dishes” is a UI filter, not a stored category.
- New dishes are hidden by default. Deleting a dish sets `is_deleted`.
- Restaurant theme colors are stored as JSONB and checked for readable contrast.
- Image files are stored in Supabase; base64/binary files are not stored in these tables.
- The bucket/project are configured per environment. Stored `storage_key` values
  assume that configuration stays stable; changing providers/buckets requires file migration.
- New clients receive an empty restaurant profile in the client-creation transaction.

## Backend endpoints

| Method | Flask path | Access and behavior |
| --- | --- | --- |
| GET | `/api/restaurant` | Authenticated client user; own profile and non-deleted dishes |
| PATCH | `/api/restaurant` | Owner/admin; profile, theme, or promotion fields |
| GET | `/api/restaurant/menu-items` | Authenticated client user; own non-deleted dishes |
| POST | `/api/restaurant/menu-items` | Owner/admin; create a dish |
| PATCH | `/api/restaurant/menu-items/:id` | Owner/admin; edit an own dish |
| DELETE | `/api/restaurant/menu-items/:id` | Owner/admin; soft-delete an own dish |
| GET, POST | `/api/files` | List own-client files / owner-admin multipart upload |
| GET | `/api/files/:id/download` | Authenticated same-client attachment download |
| DELETE | `/api/files/:id` | Owner/admin; delete an unreferenced own file |
| GET | `/api/public/restaurants/:slug/menu` | Anonymous; public restaurant and visible, non-deleted dishes |

Responses follow the existing `{ success, data }` or `{ success, key, message }`
envelope. Backend fields use snake_case; the frontend helpers convert responses to camelCase.

Example dish creation body:

```json
{
  "name": "Vegetable momo",
  "price": 25000,
  "category": "Mains",
  "image_id": null,
  "image_alt": "Steamed vegetable momo",
  "vegetarian": true,
  "visible": true
}
```

Use an uploaded image's UUID in `image_id` or `hero_image_id`. Do not send its URL
as a replacement for the ID. Both image references can be null.

## Authorization and image behavior

- Management requests derive ownership from the authenticated user's current database
  client, not a submitted client ID.
- Staff can read their own management data; writes require `is_admin` or `user_type=owner`.
- Deleted clients cannot use management endpoints or expose a public menu.
- An image must belong to the same client as the restaurant using it.
- Referenced images cannot be deleted, including references from soft-deleted dishes.
- General files accept any type up to 20 MB and remain private downloads. Supported images accept up to 5 MB and 20 megapixels; see the file-storage guide for codec support.
- Flask resizes images to a maximum 1600px dimension and encodes static WebP with metadata removed. Animated/multi-page inputs use their first frame. HEIC conversion is blocked by the native codec policy on the current Windows host.
- A failed database commit after upload triggers file cleanup. Cleanup failures are logged.
- Successfully uploaded but never attached images are not automatically garbage-collected.
  The delete endpoint can remove them; an image-library/cleanup UI is not implemented.
- Public bucket URLs are readable by anyone who has them. Hiding a dish removes it
  from public menu responses; it does not revoke a previously shared image URL.

## Supabase setup

1. Create a Supabase Free project, a **public** bucket named `restaurant-images`, and a **private** bucket named `restaurant-files` (allow all MIME types, 20 MB limit).
2. Restrict the bucket to image uploads with a 5 MB limit. Do not create anonymous
   upload/delete policies; writes go through authenticated Flask endpoints.
3. Add these variables to the backend `.env`, following [`.env.example`](../.env.example):

   ```dotenv
   SUPABASE_URL=https://YOUR_PROJECT.supabase.co
   SUPABASE_SERVICE_ROLE_KEY=YOUR_LEGACY_SERVICE_ROLE_JWT
   SUPABASE_STORAGE_BUCKET=restaurant-images
   SUPABASE_PRIVATE_STORAGE_BUCKET=restaurant-files
   ```

4. Restart Flask.

The current REST implementation expects the legacy `service_role` JWT. The key
belongs only on the backend; never place it in `NEXT_PUBLIC_*`, frontend source,
committed files, or chat. Never substitute the public/anonymous key for it.
Without storage configuration, image uploads return a clear 503 response; profile
and menu editing without uploaded images remains available.

## Local startup

From the backend repository:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app run:app db upgrade
.\.venv\Scripts\python.exe -m flask --app run:app run --debug --port 5000
```

Use development mode only for local work. If test accounts are needed in a
development database, run `flask --app run:app seed` through the same Python environment.
The seed command creates development accounts and does not reset an existing
account's password. Do not seed shared production credentials.

Start the frontend separately with `npm run dev`. Its server-only `API_URL` should
point to Flask, normally `http://127.0.0.1:5000`.

## Files to start with

| Concern | File |
| --- | --- |
| Models | [`app/models/restaurant.py`](../app/models/restaurant.py) |
| Restaurant/menu endpoints | [`app/api/restaurant/routes.py`](../app/api/restaurant/routes.py) |
| Field validation | [`app/api/restaurant/validators.py`](../app/api/restaurant/validators.py) |
| Client ownership/profile creation | [`app/api/restaurant/helper.py`](../app/api/restaurant/helper.py) |
| API serialization/image URLs | [`app/api/restaurant/serializer.py`](../app/api/restaurant/serializer.py) |
| Image validation/upload/delete | [`app/api/files/routes.py`](../app/api/files/routes.py) |
| Supabase REST integration | [`app/api/files/storage.py`](../app/api/files/storage.py) |
| New-client profile creation | [`app/api/clients/helper.py`](../app/api/clients/helper.py) |
| Environment settings | [`app/config.py`](../app/config.py) |

## Verification and outstanding work

Backend verification covers authorization, ownership isolation,
profile persistence, public filtering, soft deletion, upload validation, resizing,
provider errors, and database/file cleanup behavior.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests require PostgreSQL schema creation permission. They create and remove a
random isolated `test_restaurant_*` schema and do not truncate application tables.
For Neon, tests use the direct host because a session search path is required.
Supabase HTTP calls are mocked; live upload/delete and incognito image rendering
still need verification after configuration.

Next work:

1. Configure Supabase and verify a real upload, attachment, public render, and unused-image deletion.
2. Persist tables/QR tokens and orders in the backend before enabling cross-device ordering.
3. Use the new Files page to delete unused uploads; there is no automatic garbage-collection job.
4. Review free-plan quotas and inactive-project behavior before production launch.

Keep future changes consistent with the existing client-based authorization and
response envelopes. Do not interpret the remaining browser preview data as backend functionality.
