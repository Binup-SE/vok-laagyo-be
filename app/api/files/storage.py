"""Server-only Supabase Storage REST calls; application records remain in our Postgres."""
import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen
from flask import current_app
from app.common.exceptions import AppError


class StorageError(AppError):
    status_code = 503
    key = "STORAGE_UNAVAILABLE"


def storage_request(method, path, data=None, content_type="application/json"):
    cfg = current_app.config
    base = cfg["SUPABASE_URL"]
    key = cfg["SUPABASE_SERVICE_ROLE_KEY"]
    if not base or not key or not cfg["SUPABASE_STORAGE_BUCKET"]:
        raise StorageError("File storage is not configured. Set the backend Supabase environment variables.")
    if urlparse(base).scheme != "https":
        raise StorageError("Supabase storage requires an HTTPS project URL.")
    request = Request(f"{base}/storage/v1/object/{path}", data=data, method=method,
                      headers={"apikey": key, "Authorization": f"Bearer {key}",
                               "Content-Type": content_type, "x-upsert": "false",
                               "Cache-Control": "max-age=31536000"})
    try:
        with urlopen(request, timeout=30) as response:
            result = response.read(20_000_001)
            if len(result) > 20_000_000:
                raise StorageError("The stored file exceeds the download limit.")
            return result
    except (HTTPError, URLError, TimeoutError, OSError):
        # Never expose provider responses, signed headers or credentials to the browser.
        raise StorageError("File storage could not be reached. Check the Supabase buckets and backend configuration.") from None


def upload_file(storage_key, data, bucket_name, mime_type):
    bucket = quote(bucket_name, safe="")
    storage_request("POST", f"{bucket}/{quote(storage_key, safe='/')}", data, mime_type)


def delete_file(storage_key, bucket_name):
    bucket = quote(bucket_name, safe="")
    storage_request("DELETE", bucket, json.dumps({"prefixes": [storage_key]}).encode(), "application/json")


def download_file(storage_key, bucket_name):
    bucket = quote(bucket_name, safe="")
    return storage_request("GET", f"authenticated/{bucket}/{quote(storage_key, safe='/')}")
