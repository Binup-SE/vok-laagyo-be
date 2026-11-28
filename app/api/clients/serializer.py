"""Serializers for clients package."""

from __future__ import annotations

from app.models import Client


def serialize_client(client: Client) -> dict:
    return {
        "id": str(client.id),
        "name": client.name,
        "is_deleted": client.is_deleted,
        "added_by": str(client.added_by) if client.added_by else None,
        "updated_by": str(client.updated_by) if client.updated_by else None,
        "date_added": client.date_added.isoformat() if client.date_added else None,
        "date_updated": client.date_updated.isoformat() if client.date_updated else None,
    }
