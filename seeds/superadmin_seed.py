"""Bootstrap a local superadmin on the superadmins DB."""

from __future__ import annotations

from app.api.superadmin.helper import create_superadmin, get_superadmin_by_email
from app.models import SuperAdmin

SUPERADMIN_EMAIL = "superadmin@voklaagyo.com"
SUPERADMIN_PASSWORD = "devpassword"


def seed_superadmin() -> SuperAdmin:
    existing = get_superadmin_by_email(SUPERADMIN_EMAIL)
    if existing is not None:
        return existing

    row, message, _key = create_superadmin(
        {
            "email": SUPERADMIN_EMAIL,
            "password": SUPERADMIN_PASSWORD,
            "first_name": "Super",
            "last_name": "Admin",
        }
    )
    if row is None:
        raise RuntimeError(message or "Failed to seed superadmin")
    return row
