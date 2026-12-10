import io
import uuid
from flask import Blueprint, current_app, g, request, send_file
from app.api.restaurant.helper import current_restaurant
from app.api.restaurant.serializer import serialize_file
from app.common.auth import authenticate_request
from app.common.exceptions import BadRequestError, ConflictError, NotFoundError
from app.common.response import Response
from app.extensions import db
from app.models import StoredFile, MenuItem, Restaurant
from .processing import process_file
from .storage import delete_file, download_file, upload_file, StorageError

files_bp = Blueprint("files", __name__)


def own_file(identifier, client_id, *, lock=False):
    query = StoredFile.query.filter_by(id=identifier, client_id=client_id)
    row = (query.with_for_update() if lock else query).first()
    if row is None:
        raise NotFoundError("File not found in your client account.")
    return row


@files_bp.get("")
@authenticate_request
def list_files():
    restaurant = current_restaurant()
    rows = StoredFile.query.filter_by(client_id=restaurant.client_id).order_by(StoredFile.date_added.desc()).all()
    return Response.success([serialize_file(row) for row in rows])


@files_bp.post("")
@authenticate_request
def upload():
    restaurant = current_restaurant(write=True)
    file = request.files.get("file")
    if file is None:
        raise BadRequestError("Upload a file in the file field.")
    purpose = request.form.get("purpose", "file")
    if purpose not in {"file", "image"}:
        raise BadRequestError("Choose file or image as the upload purpose.")
    legacy_image_route = (request.blueprint or "").rsplit(".", 1)[-1] == "legacy_images"
    result = process_file(file, image_only=purpose == "image" or legacy_image_route)
    data = result.pop("data")
    is_image = result["is_image"]
    bucket = current_app.config["SUPABASE_STORAGE_BUCKET" if is_image else "SUPABASE_PRIVATE_STORAGE_BUCKET"]
    if not is_image and (not bucket or bucket == current_app.config["SUPABASE_STORAGE_BUCKET"]):
        raise StorageError("Configure a separate private Supabase bucket for general files.")
    identifier = uuid.uuid4()
    storage_key = f"clients/{restaurant.client_id}/files/{identifier}.{'webp' if is_image else 'bin'}"
    row = StoredFile(id=identifier, client_id=restaurant.client_id, storage_key=storage_key,
                     bucket_name=bucket, size_bytes=len(data), added_by=g.user.id, updated_by=g.user.id, **result)
    db.session.add(row)
    db.session.flush()
    upload_file(storage_key, data, bucket, "image/webp" if is_image else "application/octet-stream")
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        try:
            delete_file(storage_key, bucket)
        except Exception:
            current_app.logger.error("Could not remove an orphaned file: %s", identifier)
        raise
    return Response.success(serialize_file(row), status_code=201)


@files_bp.get("/<uuid:file_id>/download")
@authenticate_request
def download(file_id):
    row = own_file(file_id, current_restaurant().client_id)
    response = send_file(io.BytesIO(download_file(row.storage_key, row.bucket_name)),
                         mimetype="application/octet-stream", as_attachment=True,
                         download_name=(row.original_name.rsplit(".", 1)[0] + ".webp") if row.is_image else row.original_name, max_age=0)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "sandbox"
    return response


@files_bp.delete("/<uuid:file_id>")
@authenticate_request
def delete(file_id):
    row = own_file(file_id, current_restaurant(write=True).client_id, lock=True)
    if Restaurant.query.filter_by(hero_image_id=row.id).first() or MenuItem.query.filter_by(image_id=row.id).first():
        raise ConflictError("This file is still referenced by a restaurant or menu item.")
    db.session.delete(row)
    db.session.flush()
    delete_file(row.storage_key, row.bucket_name)
    db.session.commit()
    return Response.success({"id": str(file_id)})
