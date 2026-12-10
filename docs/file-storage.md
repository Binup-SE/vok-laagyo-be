# Shared File Storage

## Current behavior

The shared `app/api/files/` module accepts general file uploads and image uploads.
The owner workspace exposes it at `/admin/files`. Original file names and metadata
live in PostgreSQL `files`; bytes live in Supabase Storage.

| Input | Stored content | Storage visibility | Limit |
| --- | --- | --- | --- |
| Recognized image | Resized, metadata-stripped static WebP | Public image bucket | 5 MB input; 20 megapixels |
| Any non-image file | Original bytes | Private general-file bucket | 20 MB input |

All uploads must be non-empty. Valid images are detected from their content, not
only their extension. Images renamed to `.bin` still convert to WebP. Corrupt or
unsupported files claiming to be images are rejected rather than stored unchanged.

Conversion is tested for JPEG, PNG, GIF, BMP, TIFF, ICO, AVIF, WebP, and SVG. Other
Pillow-readable image formats follow the same conversion path. SVGs are rasterized
using resvg without scripts or external/embedded file references. Images retain
transparency, are resized within 1600 x 1600, and lose embedded metadata.
Animated/multi-page inputs use their **first frame/page**; animation is not preserved.

HEIC/HEIF support uses `pillow-heif`. Windows Application Control currently blocks
its native codec on the development machine. HEIC/HEIF uploads return a clear error
there; the app and other file types remain available. The codec must be allowed by
the host's normal application-control policy before HEIC conversion can work.
An unsupported image decoder is never bypassed by storing the original as a public image.

## Supabase configuration

Create two buckets in the same Supabase project:

| Environment variable | Example bucket | Setting |
| --- | --- | --- |
| `SUPABASE_STORAGE_BUCKET` | `restaurant-images` | Public; allow `image/webp`; 5 MB limit |
| `SUPABASE_PRIVATE_STORAGE_BUCKET` | `restaurant-files` | Private; allow all MIME types; 20 MB limit |

The existing public image bucket is intentionally retained so existing file URLs
do not break. There is one shared metadata table/upload API, with separate delivery
rules for public images and private general files.

```dotenv
SUPABASE_URL=https://YOUR_PROJECT.supabase.co
SUPABASE_SERVICE_ROLE_KEY=YOUR_LEGACY_SERVICE_ROLE_JWT
SUPABASE_STORAGE_BUCKET=restaurant-images
SUPABASE_PRIVATE_STORAGE_BUCKET=restaurant-files
```

Keep both bucket names distinct. Do not make the general-file bucket public or add
anonymous write policies. The backend service-role JWT performs storage operations;
the application's existing JWT/client ownership checks control access.
Restart Flask after changing configuration. Live Supabase uploads remain unverified
until these values and buckets are configured.

## API

| Method | Endpoint | Behavior |
| --- | --- | --- |
| GET | `/api/files` | List files belonging to the authenticated client |
| POST | `/api/files` | Upload multipart `file`; optional `purpose=file` or `purpose=image` |
| GET | `/api/files/:id/download` | Authenticated same-client attachment download |
| DELETE | `/api/files/:id` | Owner/admin deletes an unreferenced own file |

Staff can list/download own-client files. Upload/delete require an owner/admin.
`purpose=image` rejects non-image files, as used by the menu/cover editor. The
`/api/images` routes remain compatibility aliases; image uploads through that path
are also image-only. New callers should use `/api/files`.

Upload/list records include `id`, `original_name`, `mime_type`, `size_bytes`,
`is_image`, nullable `width`/`height`, `date_added`, and `url`. Only public images
receive a `url`. General files have `url=null`; use their authenticated download
endpoint. Downloads use `Content-Disposition: attachment`, `application/octet-stream`,
`nosniff`, and private/no-store caching. Non-image files are not rendered or executed
by the application. No malware scanning is provided by this implementation.

New storage keys use `clients/{client_id}/files/{file_id}.webp` for images and
`clients/{client_id}/files/{file_id}.bin` for other files. Non-image bytes are unchanged;
their original filename is restored on download. Converted images download with
a `.webp` extension. Original names are metadata, not user-controlled storage paths.

Menu `image_id` and restaurant `hero_image_id` still reference images, now in the
`files` table. Flask verifies `is_image=true` and matching client ownership before
attachment. PDFs or other files cannot be used as dish/cover images.

Referenced files cannot be deleted, including references from soft-deleted dishes.
Unattached files can be removed from the Files page; there is no automatic garbage
collection. A database failure after upload attempts to remove the stored object.

## Migration and source files

[`006_shared_files`](../migrations/versions/006_shared_files.py) follows
`50e4d30c9b97`. It renames `images` to `files`, keeps UUIDs, storage keys, audit
fields, and existing foreign-key references, and adds filename/bucket/type metadata.
Existing image rows receive the configured public bucket name. A migration integration
test creates the old schema and verifies references survive the upgrade.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app run:app db upgrade
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The migration was applied to the configured development database. Other environments
must apply it before running the new code. Downgrade refuses to proceed while
non-image file records exist, to avoid silently discarding their metadata.

| Concern | Source |
| --- | --- |
| Metadata model | [`app/models/file.py`](../app/models/file.py) |
| Type detection/conversion | [`app/api/files/processing.py`](../app/api/files/processing.py) |
| Upload/list/download/delete | [`app/api/files/routes.py`](../app/api/files/routes.py) |
| Supabase HTTP calls | [`app/api/files/storage.py`](../app/api/files/storage.py) |
| Full database fields | [Database schema](restaurant-menu-database-schema.md) |

Backend tests use isolated PostgreSQL schemas and mocked Supabase operations.
The native HEIF-blocked path is tested on this host; successful HEIF encoding needs
verification on a host where the codec loads.
