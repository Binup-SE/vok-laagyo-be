"""Request validators for superadmin routes."""

from __future__ import annotations


ALLOWED_USER_TYPES = {"owner", "staff"}


def _require_str(body: dict, key: str, *, required: bool = True) -> tuple[str | None, str | None]:
    value = body.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            return None, f"{key} is required."
        return None, None
    if not isinstance(value, str):
        return None, f"{key} must be a string."
    return value.strip(), None


def validate_signup(body: dict) -> tuple[dict | None, str | None]:
    email, err = _require_str(body, "email")
    if err:
        return None, err
    password, err = _require_str(body, "password")
    if err:
        return None, err
    if len(password) < 6:
        return None, "password must be at least 6 characters."

    first_name, _ = _require_str(body, "first_name", required=False)
    last_name, _ = _require_str(body, "last_name", required=False)
    return {
        "email": email.lower(),
        "password": password,
        "first_name": first_name,
        "last_name": last_name,
    }, None


def validate_login(body: dict) -> tuple[dict | None, str | None]:
    email, err = _require_str(body, "email")
    if err:
        return None, err
    password, err = _require_str(body, "password")
    if err:
        return None, err
    return {"email": email.lower(), "password": password}, None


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


def validate_client_user_create(body: dict) -> tuple[dict | None, str | None]:
    email, err = _require_str(body, "email")
    if err:
        return None, err
    password, err = _require_str(body, "password")
    if err:
        return None, err
    if len(password) < 6:
        return None, "password must be at least 6 characters."

    user_type = (body.get("user_type") or "owner").strip().lower()
    if user_type not in ALLOWED_USER_TYPES:
        return None, "user_type must be owner or staff."

    first_name, _ = _require_str(body, "first_name", required=False)
    last_name, _ = _require_str(body, "last_name", required=False)
    is_admin = body.get("is_admin")
    if is_admin is None:
        is_admin = user_type == "owner"
    if not isinstance(is_admin, bool):
        return None, "is_admin must be a boolean."

    return {
        "email": email.lower(),
        "password": password,
        "first_name": first_name,
        "last_name": last_name,
        "user_type": user_type,
        "is_admin": is_admin,
    }, None


def validate_client_user_update(body: dict) -> tuple[dict | None, str | None]:
    data: dict = {}
    if "first_name" in body:
        first_name, err = _require_str(body, "first_name", required=False)
        if err:
            return None, err
        data["first_name"] = first_name
    if "last_name" in body:
        last_name, err = _require_str(body, "last_name", required=False)
        if err:
            return None, err
        data["last_name"] = last_name
    if "user_type" in body:
        user_type = str(body.get("user_type") or "").strip().lower()
        if user_type not in ALLOWED_USER_TYPES:
            return None, "user_type must be owner or staff."
        data["user_type"] = user_type
    if "is_admin" in body:
        if not isinstance(body["is_admin"], bool):
            return None, "is_admin must be a boolean."
        data["is_admin"] = body["is_admin"]
    if "is_disabled" in body:
        if not isinstance(body["is_disabled"], bool):
            return None, "is_disabled must be a boolean."
        data["is_disabled"] = body["is_disabled"]
    if "password" in body:
        password, err = _require_str(body, "password")
        if err:
            return None, err
        if len(password) < 6:
            return None, "password must be at least 6 characters."
        data["password"] = password

    if not data:
        return None, "No fields to update."
    return data, None
