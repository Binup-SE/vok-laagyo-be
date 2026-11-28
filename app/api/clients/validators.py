"""Request validators for clients routes."""

from __future__ import annotations


def _require_str(body: dict, key: str, *, required: bool = True) -> tuple[str | None, str | None]:
    value = body.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            return None, f"{key} is required."
        return None, None
    if not isinstance(value, str):
        return None, f"{key} must be a string."
    return value.strip(), None


def validate_client_create(body: dict) -> tuple[dict | None, str | None]:
    name, err = _require_str(body, "name")
    if err:
        return None, err
    return {"name": name}, None


def validate_client_update(body: dict) -> tuple[dict | None, str | None]:
    name, err = _require_str(body, "name", required=False)
    if err:
        return None, err
    if name is None:
        return None, "name is required."
    return {"name": name}, None
