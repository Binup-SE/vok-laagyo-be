"""Serializers for superadmin package."""

from __future__ import annotations

from app.models import Client, SuperAdmin, User


def serialize_superadmin(row: SuperAdmin) -> dict:
    first = row.first_name or ""
    last = row.last_name or ""
    name = f"{first} {last}".strip() or None
    return {
        "id": str(row.id),
        "email": row.email,
        "first_name": row.first_name,
        "last_name": row.last_name,
        "name": name,
    }


def serialize_client(client: Client) -> dict:
    return {
        "id": str(client.id),
        "name": client.name,
        "is_deleted": client.is_deleted,
        "date_added": client.date_added.isoformat() if client.date_added else None,
        "date_updated": client.date_updated.isoformat() if client.date_updated else None,
    }


def serialize_user(user: User) -> dict:
    first = user.first_name or ""
    last = user.last_name or ""
    name = f"{first} {last}".strip() or None
    return {
        "id": str(user.id),
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "name": name,
        "is_admin": user.is_admin,
        "user_type": user.user_type,
        "client_id": str(user.client_id) if user.client_id else None,
        "validated": user.validated,
        "is_disabled": user.is_disabled,
        "is_deleted": user.is_deleted,
    }
