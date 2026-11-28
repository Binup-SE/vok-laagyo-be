"""DB helpers for superadmin auth + clients/users CRUD."""

from __future__ import annotations

from uuid import UUID

from app.common.password import check_password, hash_password
from app.extensions import db
from app.models import Client, SuperAdmin, User


def get_superadmin_by_email(email: str) -> SuperAdmin | None:
    return SuperAdmin.query.filter_by(email=email).first()


def create_superadmin(data: dict) -> tuple[SuperAdmin | None, str | None, str | None]:
    if get_superadmin_by_email(data["email"]) is not None:
        return None, "Superadmin already exists.", "USER_EXISTS"

    row = SuperAdmin(
        email=data["email"],
        password=hash_password(data["password"]),
        first_name=data.get("first_name"),
        last_name=data.get("last_name"),
        is_disabled=False,
        is_deleted=False,
    )
    db.session.add(row)
    db.session.commit()
    return row, None, None


def authenticate_superadmin(email: str, password: str) -> tuple[SuperAdmin | None, str | None, str | None]:
    row = get_superadmin_by_email(email)
    if row is None or row.is_deleted or row.is_disabled:
        return None, "Invalid email or password.", "INVALID_CREDENTIALS"
    if not check_password(password, row.password):
        return None, "Invalid email or password.", "INVALID_CREDENTIALS"
    return row, None, None


def list_clients(*, include_deleted: bool = False) -> list[Client]:
    query = Client.query
    if not include_deleted:
        query = query.filter_by(is_deleted=False)
    return query.order_by(Client.date_added.desc()).all()


def get_client(client_id: UUID) -> Client | None:
    return Client.query.filter_by(id=client_id, is_deleted=False).first()


def create_client(name: str) -> Client:
    client = Client(name=name, is_deleted=False)
    db.session.add(client)
    db.session.commit()
    return client


def update_client(client: Client, name: str) -> Client:
    client.name = name
    db.session.commit()
    return client


def soft_delete_client(client: Client) -> Client:
    client.is_deleted = True
    db.session.commit()
    return client


def list_client_users(client_id: UUID) -> list[User]:
    return (
        User.query.filter_by(client_id=client_id, is_deleted=False)
        .order_by(User.date_added.desc())
        .all()
    )


def get_client_user(user_id: UUID) -> User | None:
    return User.query.filter(
        User.id == user_id,
        User.client_id.isnot(None),
        User.is_deleted.is_(False),
    ).first()


def create_client_user(client_id: UUID, data: dict) -> tuple[User | None, str | None, str | None]:
    if User.query.filter_by(email=data["email"]).first() is not None:
        return None, "User already exists.", "USER_EXISTS"

    user = User(
        email=data["email"],
        password=hash_password(data["password"]),
        first_name=data.get("first_name"),
        last_name=data.get("last_name"),
        user_type=data["user_type"],
        is_admin=data["is_admin"],
        client_id=client_id,
        validated=True,
        is_deleted=False,
        is_disabled=False,
    )
    db.session.add(user)
    db.session.commit()
    return user, None, None


def update_client_user(user: User, data: dict) -> User:
    if "first_name" in data:
        user.first_name = data["first_name"]
    if "last_name" in data:
        user.last_name = data["last_name"]
    if "user_type" in data:
        user.user_type = data["user_type"]
    if "is_admin" in data:
        user.is_admin = data["is_admin"]
    if "is_disabled" in data:
        user.is_disabled = data["is_disabled"]
    if "password" in data:
        user.password = hash_password(data["password"])
    db.session.commit()
    return user


def soft_delete_client_user(user: User) -> User:
    user.is_deleted = True
    db.session.commit()
    return user
