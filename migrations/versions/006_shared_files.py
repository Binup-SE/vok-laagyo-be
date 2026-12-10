"""Generalize uploaded images into shared file metadata without changing IDs.

Revision ID: 006_shared_files
Revises: 50e4d30c9b97
"""
from alembic import op
import sqlalchemy as sa
from flask import current_app

revision = "006_shared_files"
down_revision = "50e4d30c9b97"
branch_labels = None
depends_on = None


def upgrade():
    op.rename_table("images", "files")
    op.drop_constraint("ck_images_dimensions", "files", type_="check")
    op.alter_column("files", "width", nullable=True)
    op.alter_column("files", "height", nullable=True)
    op.add_column("files", sa.Column("original_name", sa.String(255), nullable=True))
    op.add_column("files", sa.Column("bucket_name", sa.String(100), nullable=True))
    op.add_column("files", sa.Column("is_image", sa.Boolean(), nullable=True))
    op.execute(sa.text("""UPDATE files SET
        original_name = left(regexp_replace(storage_key, '^.*/', ''), 255),
        bucket_name = :bucket, is_image = true""").bindparams(
            bucket=current_app.config["SUPABASE_STORAGE_BUCKET"]))
    for column in ("original_name", "bucket_name", "is_image"):
        op.alter_column("files", column, nullable=False)
    op.create_check_constraint("ck_files_size", "files", "size_bytes > 0")
    op.create_check_constraint("ck_files_dimensions", "files", """
        (is_image AND mime_type = 'image/webp' AND width IS NOT NULL AND height IS NOT NULL AND width > 0 AND height > 0)
        OR (NOT is_image AND width IS NULL AND height IS NULL)
    """)
    for column in ("client_id", "added_by", "updated_by"):
        op.execute(sa.text(f"ALTER INDEX ix_images_{column} RENAME TO ix_files_{column}"))
    for suffix in ("pkey", "storage_key_key", "client_id_fkey"):
        op.execute(sa.text(f"ALTER TABLE files RENAME CONSTRAINT images_{suffix} TO files_{suffix}"))


def downgrade():
    if op.get_bind().execute(sa.text("SELECT EXISTS (SELECT 1 FROM files WHERE NOT is_image)")).scalar():
        raise RuntimeError("Cannot downgrade while general file records exist; export/migrate them first.")
    op.drop_constraint("ck_files_dimensions", "files", type_="check")
    op.drop_constraint("ck_files_size", "files", type_="check")
    for column in ("original_name", "bucket_name", "is_image"):
        op.drop_column("files", column)
    op.alter_column("files", "width", nullable=False)
    op.alter_column("files", "height", nullable=False)
    op.create_check_constraint("ck_images_dimensions", "files", "size_bytes > 0 AND width > 0 AND height > 0")
    for column in ("client_id", "added_by", "updated_by"):
        op.execute(sa.text(f"ALTER INDEX ix_files_{column} RENAME TO ix_images_{column}"))
    for suffix in ("pkey", "storage_key_key", "client_id_fkey"):
        op.execute(sa.text(f"ALTER TABLE files RENAME CONSTRAINT files_{suffix} TO images_{suffix}"))
    op.rename_table("files", "images")
