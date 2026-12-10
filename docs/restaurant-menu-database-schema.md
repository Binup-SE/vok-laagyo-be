# Backend Database Schema: Files, Restaurants, and Menu Items

Last updated: 10 December 2026

This document describes the three PostgreSQL tables created for restaurant profiles,
menu items, and uploaded files (including images). It reflects the implemented models and migration,
rather than the earlier proposed schema.

Sources:

- [Restaurant and menu models](../app/models/restaurant.py)
- [Shared file model](../app/models/file.py)
- [Shared files migration `006_shared_files`](../migrations/versions/006_shared_files.py)
- [Shared base model](../app/models/base.py)
- [Migration `50e4d30c9b97`](../migrations/versions/50e4d30c9b97_restaurant_profiles_menu_items_and_.py)
- [Integration handover](restaurant-menu-integration-handover.md)

## Overview

Current tables: [`files`](#1-files), [`restaurants`](#2-restaurants), and
[`menu_items`](#3-menu_items). The earlier `images` table has been renamed to
`files`; it is not a fourth table. Menu image IDs still point to image records
inside `files`.

| Table | One row represents | Purpose |
| --- | --- | --- |
| `files` | One uploaded file | Records ownership, file location, original name, and type metadata |
| `restaurants` | One client's restaurant | Stores public details, appearance, promotion, and cover image reference |
| `menu_items` | One dish or drink | Stores menu content, price, category, visibility, and image reference |

Actual uploaded files live in Supabase Storage. PostgreSQL stores their metadata and
references. Existing `clients`, `users`, and `superadmins` tables were not created by
this migration.

## Shared columns

Every table below includes these columns inherited from `BaseModel`. They are
listed here once; they are physically present in all three tables.

| Column | PostgreSQL type | Nullable | Default / behavior | Purpose |
| --- | --- | --- | --- | --- |
| `id` | UUID | No | SQLAlchemy generates UUID v4 | Primary key |
| `date_added` | TIMESTAMP WITH TIME ZONE | No | Database `now()`; ORM also supplies UTC time | Record creation time |
| `date_updated` | TIMESTAMP WITH TIME ZONE | No | Database `now()` on insert; ORM updates UTC time on changes | Last update time |
| `added_by` | UUID | Yes | No default | ID of the actor that created the record |
| `updated_by` | UUID | Yes | No default | ID of the actor that last updated the record |

`added_by` and `updated_by` have indexes but are **not foreign-key constraints**.
Their values may identify actors from different account tables.

Defaults in the tables below are SQLAlchemy/application defaults. The migration
does not create database defaults for those fields. Raw SQL inserts must supply
required values explicitly. In particular, UUID generation and automatic
`date_updated` changes are not database triggers; the migration uses
`gen_random_uuid()` explicitly when backfilling restaurant IDs.

## 1. `files`

Stores one metadata row per uploaded file. Renamed from `images` by migration
`006_shared_files`, preserving existing UUIDs and references. Includes all five
shared columns above.

| Column | PostgreSQL type | Nullable | Default | Rules / purpose |
| --- | --- | --- | --- | --- |
| `client_id` | UUID | No | None | Indexed foreign key to `clients.id` |
| `storage_key` | TEXT | No | None | Unique object path within its bucket |
| `bucket_name` | VARCHAR(100) | No | None | Actual Supabase bucket containing this file |
| `original_name` | VARCHAR(255) | No | None | Original filename, stripped of path/control characters |
| `mime_type` | VARCHAR(100) | No | None | `image/webp` for images; inferred type for other files |
| `size_bytes` | INTEGER | No | None | Size of the stored content, in bytes |
| `is_image` | BOOLEAN | No | None | Whether this is a converted image |
| `width` | INTEGER | Yes | NULL | Image width in pixels; NULL for non-images |
| `height` | INTEGER | Yes | NULL | Image height in pixels; NULL for non-images |

Database constraints:

- Primary key: `id`.
- Unique: `storage_key`.
- Foreign key: `client_id -> clients.id`.
- Check `ck_files_size`: `size_bytes > 0`.
- Check `ck_files_dimensions`: images require `mime_type='image/webp'` and positive,
  non-null dimensions; non-images require both dimensions to be NULL.
- Additional indexes: `client_id`, `added_by`, and `updated_by`.

New storage keys use `clients/{client_id}/files/{file_id}.webp` for images, and
`clients/{client_id}/files/{file_id}.bin` for other files. Non-image bytes remain
unchanged; downloads use their original filename. Migrated keys remain unchanged.
Images use the public bucket; general files use a separate private bucket.

No credentials, expiring signed URLs, or binary file contents are stored in this table.
See [Shared File Storage](file-storage.md) for bucket configuration and conversion limits.

## 2. `restaurants`

Stores one restaurant profile per client. Includes all five shared columns above.

| Column | PostgreSQL type | Nullable | Application default | Rules / purpose |
| --- | --- | --- | --- | --- |
| `client_id` | UUID | No | None | Unique foreign key to `clients.id`; at most one profile per client |
| `slug` | VARCHAR(100) | No | Generated during profile creation | Unique public identifier used in `/r/{slug}` |
| `name` | VARCHAR(60) | No | Initialized from client name | Public restaurant name; independent of the client account name |
| `tagline` | VARCHAR(80) | No | Empty string | Short restaurant description |
| `location` | VARCHAR(100) | No | Empty string | Public location/address text |
| `headline` | VARCHAR(100) | No | Empty string | Customer menu welcome headline |
| `hero_image_id` | UUID | Yes | NULL | Foreign key to `files.id`; optional cover image |
| `hero_image_alt` | VARCHAR(160) | No | Empty string | Accessible description of the cover image |
| `theme` | JSONB | No | Rose & Merlot theme shown below | Theme name and colors |
| `promotion_visible` | BOOLEAN | No | `false` | Whether to display the promotion banner |
| `promotion_headline` | VARCHAR(60) | No | Empty string | Promotion title |
| `promotion_details` | VARCHAR(120) | No | Empty string | Promotion details |

Default `theme`:

```json
{
  "name": "Rose & Merlot",
  "canvas": "#FFFAFB",
  "surface": "#FAE5EC",
  "accent": "#803650"
}
```

Database constraints:

- Primary key: `id`.
- Unique: `client_id` and `slug` (separate constraints).
- Foreign keys: `client_id -> clients.id`, `hero_image_id -> files.id`.
- Additional indexes: `added_by` and `updated_by`.

Migration behavior: creates an empty profile for every existing client, using a
slug based on its client UUID. New-client creation also creates a profile in the
same transaction. The public API excludes profiles whose client is soft-deleted.
No previous browser sample dishes are imported automatically.

## 3. `menu_items`

Stores dishes and drinks for a restaurant. Includes all five shared columns above.

| Column | PostgreSQL type | Nullable | Application default | Rules / purpose |
| --- | --- | --- | --- | --- |
| `restaurant_id` | UUID | No | None | Foreign key to `restaurants.id` |
| `name` | VARCHAR(80) | No | None | Dish or drink name |
| `description` | VARCHAR(240) | No | Empty string | Menu description |
| `price` | BIGINT | No | None | Integer minor currency units; `78000` = NPR 780.00 |
| `category` | VARCHAR(40) | No | None | Category selected from the currently supported choices |
| `image_id` | UUID | Yes | NULL | Foreign key to `files.id`; optional dish image |
| `image_alt` | VARCHAR(160) | No | Empty string | Accessible image description for this dish |
| `vegetarian` | BOOLEAN | No | `false` | Vegetarian flag |
| `allergens` | VARCHAR(160) | No | Empty string | Allergen information |
| `tag` | VARCHAR(40) | No | Empty string | Optional badge text, such as “House favourite” |
| `visible` | BOOLEAN | No | `false` | Whether the item appears on the public menu |
| `display_order` | INTEGER | No | `0` | Sort position; lower values come first |
| `is_deleted` | BOOLEAN | No | `false` | Soft-delete flag |

Database constraints:

- Primary key: `id`.
- Foreign keys: `restaurant_id -> restaurants.id`, `image_id -> files.id`.
- Check `ck_menu_items_price`: `price > 0 AND price <= 100000000`.
- Check `ck_menu_items_display_order`: `display_order >= 0`.
- Additional indexes: `restaurant_id`, `added_by`, and `updated_by`.

The ORM orders restaurant items by `display_order`, then `date_added`, then `id`.
The public menu includes only items where `visible = true AND is_deleted = false`.
The management menu includes hidden items but excludes soft-deleted items.

## Relationships

| Source column | Referenced column | Meaning |
| --- | --- | --- |
| `files.client_id` | `clients.id` | A client owns many files |
| `restaurants.client_id` | `clients.id` | A client has at most one restaurant profile |
| `restaurants.hero_image_id` | `files.id` | A restaurant optionally references a cover image |
| `menu_items.restaurant_id` | `restaurants.id` | A restaurant owns many menu items |
| `menu_items.image_id` | `files.id` | A menu item optionally references an image |

An image file can be reused by multiple records belonging to the same client. Alt text
is stored on the record using the image because its description depends on context.

These foreign keys do not specify cascading deletion. The API soft-deletes dishes
and refuses to delete any image still referenced by a restaurant or menu item,
including a soft-deleted menu item.

## Rules enforced by Flask rather than database constraints

The distinction matters when writing migrations, scripts, or direct SQL:

- Image ownership must match the restaurant's client. An ordinary foreign key alone
  does not enforce this; Flask validates it before attachment.
- Management writes require an owner/admin of the active client. Staff have read access.
- Restaurant and dish names must not be blank.
- Supported categories are `Small plates`, `Mains`, `Pizza`, `Sweet endings`, and
  `Sips`. `All dishes` is only a frontend filter. Category choices are not a database enum.
- At most 100 active menu items are allowed per restaurant.
- API `display_order` values must be between 0 and 100000; the database only checks the lower bound.
- Themes must have the expected keys, valid hex colors, and readable contrast.
- A visible promotion must have a non-empty headline.
- General uploads accept any non-image type, up to 20 MB, and keep the original bytes.
- Supported images convert to WebP, up to 5 MB input and 20 megapixels, with a maximum
  1600px dimension. Animated/multi-page images use their first frame. See the file-storage
  guide for HEIC codec availability and SVG restrictions.
- Menu and cover references must point to an image (`files.is_image=true`), not another file type.

## Migration commands

From the backend repository:

```powershell
.\.venv\Scripts\python.exe -m flask --app run:app db current
.\.venv\Scripts\python.exe -m flask --app run:app db upgrade
```

The current revision is `006_shared_files`, following `50e4d30c9b97`. The older revision
created `images`, `restaurants`, and `menu_items`; the new revision generalizes `images`
to `files`. Downgrade of `006_shared_files` refuses non-image records. Downgrading the
older revision drops the restaurant/menu tables and data; it is not a normal setup step.

Backend tables for dining tables, QR visits, and orders are not part of this schema.
Those features remain browser previews at the time of writing.
