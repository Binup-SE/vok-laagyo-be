"""Validation shared by profile and menu writes."""
import re
from uuid import UUID
from app.common.exceptions import BadRequestError

CATEGORIES = {"Small plates", "Mains", "Pizza", "Sweet endings", "Sips"}


def object_body(body):
    if not isinstance(body, dict):
        raise BadRequestError("Expected a JSON object.")
    return body


def text(value, key, limit, required=False):
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise BadRequestError(f"{key} must be {'non-empty text' if required else 'text'} of at most {limit} characters.")
    return value.strip()


def image_id(value):
    if value is None:
        return None
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise BadRequestError("Invalid image ID.")


def _contrast(first, second):
    def luminance(color):
        channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        values = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
        return sum(a * b for a, b in zip(values, (.2126, .7152, .0722)))
    a, b = luminance(first), luminance(second)
    return (max(a, b) + .05) / (min(a, b) + .05)


def validate_theme(value):
    object_body(value)
    if set(value) != {"name", "canvas", "surface", "accent"}:
        raise BadRequestError("Provide a theme name, canvas, surface and accent.")
    result = {"name": text(value.get("name"), "Theme name", 60, True)}
    for key in ("canvas", "surface", "accent"):
        color = value.get(key)
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            raise BadRequestError("Theme colors must use six-digit hex values.")
        result[key] = color.upper()
    pairs = [("#38232D", result[k]) for k in ("canvas", "surface")]
    pairs += [("#FFFFFF", result["accent"])]
    pairs += [(result["accent"], result[k]) for k in ("canvas", "surface")]
    if any(_contrast(a, b) < 4.5 for a, b in pairs):
        raise BadRequestError("Theme text and buttons need at least 4.5:1 contrast.")
    return result


def validate_profile(body):
    body = object_body(body)
    limits = {"name": 60, "tagline": 80, "location": 100, "headline": 100, "hero_image_alt": 160,
              "promotion_headline": 60, "promotion_details": 120}
    allowed = set(limits) | {"hero_image_id", "theme", "promotion_visible"}
    if not body or set(body) - allowed:
        raise BadRequestError("Provide supported restaurant fields.")
    result = {k: text(v, k, limits[k], k == "name") for k, v in body.items() if k in limits}
    if "hero_image_id" in body:
        result["hero_image_id"] = image_id(body["hero_image_id"])
    if "theme" in body:
        result["theme"] = validate_theme(body["theme"])
    if "promotion_visible" in body:
        if type(body["promotion_visible"]) is not bool:
            raise BadRequestError("promotion_visible must be a boolean.")
        result["promotion_visible"] = body["promotion_visible"]
    return result


def validate_item(body, *, creating=False):
    body = object_body(body)
    limits = {"name": 80, "description": 240, "image_alt": 160, "allergens": 160, "tag": 40}
    allowed = set(limits) | {"price", "category", "image_id", "vegetarian", "visible", "display_order"}
    if not body or set(body) - allowed:
        raise BadRequestError("Provide supported menu item fields.")
    if creating and not {"name", "price", "category"} <= set(body):
        raise BadRequestError("Name, price and category are required.")
    result = {k: text(v, k, limits[k], k == "name") for k, v in body.items() if k in limits}
    if "price" in body:
        if type(body["price"]) is not int or not 0 < body["price"] <= 100_000_000:
            raise BadRequestError("Price must be a positive integer in minor currency units, at most 100000000.")
        result["price"] = body["price"]
    if "category" in body:
        if not isinstance(body["category"], str) or body["category"] not in CATEGORIES:
            raise BadRequestError("Choose a supported menu category.")
        result["category"] = body["category"]
    for key in ("vegetarian", "visible"):
        if key in body:
            if type(body[key]) is not bool:
                raise BadRequestError(f"{key} must be a boolean.")
            result[key] = body[key]
    if "display_order" in body:
        if type(body["display_order"]) is not int or not 0 <= body["display_order"] <= 100_000:
            raise BadRequestError("Display order must be an integer from 0 to 100000.")
        result["display_order"] = body["display_order"]
    if "image_id" in body:
        result["image_id"] = image_id(body["image_id"])
    return result
