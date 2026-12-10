from urllib.parse import quote
from flask import current_app


def image_url(row):
    if not row:
        return None
    cfg = current_app.config
    return f"{cfg['SUPABASE_URL']}/storage/v1/object/public/{quote(row.bucket_name, safe='')}/{quote(row.storage_key, safe='/')}"


def serialize_file(row):
    return {"id": str(row.id), "url": image_url(row) if row.is_image else None,
            "original_name": row.original_name, "is_image": row.is_image, "date_added": row.date_added.isoformat(),
            "mime_type": row.mime_type,
            "size_bytes": row.size_bytes, "width": row.width, "height": row.height}


def serialize_item(row):
    return {"id": str(row.id), "name": row.name, "description": row.description, "price": row.price,
            "category": row.category, "image_id": str(row.image_id) if row.image_id else None,
            "image": image_url(row.image) or "/images/dish-placeholder.svg", "image_alt": row.image_alt,
            "vegetarian": row.vegetarian, "allergens": row.allergens, "tag": row.tag,
            "visible": row.visible, "display_order": row.display_order}


def serialize_restaurant(row, *, public=False):
    items = [item for item in row.items if not item.is_deleted and (not public or item.visible)]
    result = {"id": str(row.id), "slug": row.slug, "name": row.name, "tagline": row.tagline,
              "location": row.location, "headline": row.headline,
              "hero_image_id": str(row.hero_image_id) if row.hero_image_id else None,
              "hero": image_url(row.hero_image) or "/images/hero.jpg", "hero_image_alt": row.hero_image_alt,
              "theme": row.theme, "promotion": {"visible": row.promotion_visible,
              "headline": row.promotion_headline, "details": row.promotion_details},
              "items": [serialize_item(item) for item in items]}
    if not public:
        result["client_id"] = str(row.client_id)
    return result
