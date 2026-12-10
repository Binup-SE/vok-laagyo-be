from uuid import UUID
from flask import Blueprint, g, request
from app.common.auth import authenticate_request
from app.common.exceptions import BadRequestError, NotFoundError
from app.common.response import Response
from app.extensions import db
from app.models import Client, MenuItem, Restaurant
from .helper import current_restaurant, owned_image
from .serializer import serialize_item, serialize_restaurant
from .validators import validate_item, validate_profile

restaurant_bp = Blueprint("restaurant", __name__)
public_restaurant_bp = Blueprint("public_restaurant", __name__)


@restaurant_bp.get("")
@authenticate_request
def get_profile():
    return Response.success(serialize_restaurant(current_restaurant()))


@restaurant_bp.patch("")
@authenticate_request
def update_profile():
    row = current_restaurant(write=True)
    data = validate_profile(request.get_json(silent=True))
    if "hero_image_id" in data:
        owned_image(data["hero_image_id"], row.client_id)
    if data.get("promotion_visible", row.promotion_visible) and not data.get("promotion_headline", row.promotion_headline):
        raise BadRequestError("A visible promotion needs a headline.")
    for key, value in data.items():
        setattr(row, key, value)
    row.updated_by = g.user.id
    db.session.commit()
    return Response.success(serialize_restaurant(row))


@restaurant_bp.get("/menu-items")
@authenticate_request
def list_items():
    row = current_restaurant()
    return Response.success([serialize_item(item) for item in row.items if not item.is_deleted])


@restaurant_bp.post("/menu-items")
@authenticate_request
def create_item():
    restaurant = current_restaurant(write=True)
    data = validate_item(request.get_json(silent=True), creating=True)
    # Serialize additions to enforce the existing 100-dish limit under concurrent requests.
    db.session.execute(db.select(Restaurant.id).where(Restaurant.id == restaurant.id).with_for_update())
    if MenuItem.query.filter_by(restaurant_id=restaurant.id, is_deleted=False).count() >= 100:
        raise BadRequestError("A restaurant supports up to 100 menu items.")
    owned_image(data.get("image_id"), restaurant.client_id)
    row = MenuItem(restaurant_id=restaurant.id, added_by=g.user.id, updated_by=g.user.id, **data)
    db.session.add(row)
    db.session.commit()
    return Response.success(serialize_item(row), status_code=201)


def get_item(identifier, restaurant):
    row = MenuItem.query.filter_by(id=identifier, restaurant_id=restaurant.id, is_deleted=False).first()
    if row is None:
        raise NotFoundError("Menu item not found.")
    return row


@restaurant_bp.patch("/menu-items/<uuid:item_id>")
@authenticate_request
def update_item(item_id: UUID):
    restaurant = current_restaurant(write=True)
    data = validate_item(request.get_json(silent=True))
    row = get_item(item_id, restaurant)
    if "image_id" in data:
        owned_image(data["image_id"], restaurant.client_id)
    for key, value in data.items():
        setattr(row, key, value)
    row.updated_by = g.user.id
    db.session.commit()
    return Response.success(serialize_item(row))


@restaurant_bp.delete("/menu-items/<uuid:item_id>")
@authenticate_request
def delete_item(item_id: UUID):
    row = get_item(item_id, current_restaurant(write=True))
    row.is_deleted = True
    row.updated_by = g.user.id
    db.session.commit()
    return Response.success({"id": str(row.id)})


@public_restaurant_bp.get("/<slug>/menu")
def public_menu(slug):
    row = Restaurant.query.join(Client, Client.id == Restaurant.client_id).filter(
        Restaurant.slug == slug, Client.is_deleted.is_(False)).first()
    if row is None:
        raise NotFoundError("Restaurant not found.")
    return Response.success(serialize_restaurant(row, public=True))
