import re
import uuid
from flask import g
from app.common.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.extensions import db
from app.models import Client, StoredFile, Restaurant


def new_restaurant(client, actor_id=None):
    # The UUID suffix keeps generated public slugs unique even for identical names.
    prefix = re.sub(r"[^a-z0-9]+", "-", client.name.lower()).strip("-")[:50] or "restaurant"
    return Restaurant(id=uuid.uuid4(), client_id=client.id, slug=f"{prefix}-{client.id.hex}",
                      name=client.name[:60], added_by=actor_id, updated_by=actor_id)


def current_restaurant(*, write=False):
    user = g.user
    client = db.session.get(Client, user.client_id) if user.client_id else None
    if client is None or client.is_deleted:
        raise ForbiddenError("An active client account is required.")
    if write and not (user.is_admin or user.user_type == "owner"):
        raise ForbiddenError("Restaurant admin access required.")
    row = Restaurant.query.filter_by(client_id=client.id).first()
    if row is None:
        raise NotFoundError("Restaurant profile is not set up. Run database migrations.")
    return row


def owned_image(identifier, client_id):
    if identifier is None:
        return None
    row = StoredFile.query.filter_by(id=identifier, client_id=client_id).with_for_update().first()
    if row is None:
        raise NotFoundError("Image not found in your client account.")
    if not row.is_image:
        raise BadRequestError("Menu and cover images must reference an image file.")
    return row
