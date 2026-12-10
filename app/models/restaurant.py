"""Client-owned restaurant profiles, menu items, and uploaded image metadata."""
from __future__ import annotations

import uuid
from sqlalchemy import BigInteger, Boolean, CheckConstraint, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import BaseModel


DEFAULT_THEME = {"name": "Rose & Merlot", "canvas": "#FFFAFB", "surface": "#FAE5EC", "accent": "#803650"}


class Restaurant(BaseModel):
    __tablename__ = "restaurants"

    client_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("clients.id"), nullable=False, unique=True)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    tagline: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    location: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    headline: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    hero_image_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("files.id"))
    hero_image_alt: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    theme: Mapped[dict] = mapped_column(JSONB, nullable=False, default=lambda: dict(DEFAULT_THEME))
    promotion_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    promotion_headline: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    promotion_details: Mapped[str] = mapped_column(String(120), nullable=False, default="")

    hero_image = relationship("StoredFile", lazy="joined")
    items = relationship("MenuItem", lazy="selectin", order_by="MenuItem.display_order, MenuItem.date_added, MenuItem.id")


class MenuItem(BaseModel):
    __tablename__ = "menu_items"
    __table_args__ = (
        CheckConstraint("price > 0 AND price <= 100000000", name="ck_menu_items_price"),
        CheckConstraint("display_order >= 0", name="ck_menu_items_display_order"),
    )

    restaurant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("restaurants.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    price: Mapped[int] = mapped_column(BigInteger, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    image_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("files.id"))
    image_alt: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    vegetarian: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allergens: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    tag: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    image = relationship("StoredFile", lazy="joined")
