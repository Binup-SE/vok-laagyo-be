"""superadmins table in vok_laagyo

Revision ID: 004_superadmins
Revises: 003_clients_users_updates
Create Date: 2026-11-21

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "004_superadmins"
down_revision: Union[str, None] = "003_clients_users_updates"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "superadmins",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password", sa.String(length=255), nullable=False),
        sa.Column("first_name", sa.String(length=255), nullable=True),
        sa.Column("last_name", sa.String(length=255), nullable=True),
        sa.Column(
            "is_disabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("added_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "date_added",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "date_updated",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_superadmins_email", "superadmins", ["email"], unique=True)
    op.create_index("ix_superadmins_added_by", "superadmins", ["added_by"], unique=False)
    op.create_index(
        "ix_superadmins_updated_by", "superadmins", ["updated_by"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_superadmins_updated_by", table_name="superadmins")
    op.drop_index("ix_superadmins_added_by", table_name="superadmins")
    op.drop_index("ix_superadmins_email", table_name="superadmins")
    op.drop_table("superadmins")
