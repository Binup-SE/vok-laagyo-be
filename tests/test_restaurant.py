"""Integration checks in an isolated PostgreSQL schema; never truncate application data.

Run: .venv/Scripts/python -m unittest discover -s tests -v
"""
import io
import re
import unittest
import uuid
from unittest.mock import patch
from PIL import Image as PillowImage
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from app import create_app
from app.config import Config
from app.extensions import db
from app.models import Client, StoredFile, MenuItem, Restaurant, User
from app.api.restaurant.helper import new_restaurant
from app.common.auth import create_access_token
from app.api.files.storage import StorageError


class RestaurantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = "test_restaurant_" + uuid.uuid4().hex
        assert re.fullmatch(r"test_restaurant_[a-f0-9]{32}", cls.schema)
        url = make_url(Config.SQLALCHEMY_DATABASE_URI)
        if url.host and url.host.endswith(".neon.tech"):
            url = url.set(host=url.host.replace("-pooler.", "."))
        cls.admin_engine = create_engine(url)
        with cls.admin_engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{cls.schema}"'))
        cls.addClassCleanup(cls.cleanup_schema)

        class TestConfig(Config):
            SQLALCHEMY_DATABASE_URI = url
            SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {"options": f"-csearch_path={cls.schema}"}}
            SUPABASE_URL = "https://example.supabase.co"
            SUPABASE_SERVICE_ROLE_KEY = "test-service-role-key"

        cls.app = create_app(TestConfig)
        cls.app.config["TESTING"] = True
        with cls.app.app_context():
            db.create_all()

    @classmethod
    def cleanup_schema(cls):
        if hasattr(cls, "app"):
            with cls.app.app_context():
                db.session.remove()
                db.engine.dispose()
        assert re.fullmatch(r"test_restaurant_[a-f0-9]{32}", cls.schema)
        with cls.admin_engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{cls.schema}" CASCADE'))
        cls.admin_engine.dispose()

    def setUp(self):
        self.context = self.app.app_context()
        self.context.push()
        self.addCleanup(self.context.pop)
        db.session().expire_on_commit = False
        for model in (MenuItem, Restaurant, StoredFile, User, Client):
            db.session.query(model).delete()
        self.clients = [Client(name="First restaurant"), Client(name="Second restaurant")]
        db.session.add_all(self.clients)
        db.session.flush()
        self.restaurants = [new_restaurant(client) for client in self.clients]
        self.users = [User(email=f"owner{i}@example.test", client_id=client.id, user_type="owner")
                      for i, client in enumerate(self.clients)]
        self.staff = User(email="staff@example.test", client_id=self.clients[0].id, user_type="staff")
        db.session.add_all([*self.restaurants, *self.users, self.staff])
        db.session.commit()
        self.http = self.app.test_client()
        self.headers = self.auth(self.users[0])

    def auth(self, user):
        return {"X-Access-Token": create_access_token(email=user.email, user_id=user.id, client_id=user.client_id)}

    def create_item(self, **changes):
        return self.http.post("/api/restaurant/menu-items", headers=self.headers,
                              json={"name": "Pizza", "price": 78000, "category": "Pizza", **changes})

    def image(self, client_index=0):
        row = StoredFile(client_id=self.clients[client_index].id, storage_key=f"test/{uuid.uuid4()}.webp",
                    mime_type="image/webp", size_bytes=100, width=20, height=20, is_image=True, original_name="test.png", bucket_name="restaurant-images")
        db.session.add(row)
        db.session.commit()
        return row

    def test_authentication_and_staff_permissions(self):
        self.assertEqual(self.http.get("/api/restaurant").status_code, 401)
        staff = self.auth(self.staff)
        self.assertEqual(self.http.get("/api/restaurant", headers=staff).status_code, 200)
        self.assertEqual(self.http.patch("/api/restaurant", headers=staff, json={"name": "Changed"}).status_code, 403)
        self.assertEqual(self.http.post("/api/restaurant/menu-items", headers=staff, json={}).status_code, 403)

    def test_profile_is_persisted_and_public(self):
        response = self.http.patch("/api/restaurant", headers=self.headers,
                                   json={"name": "New name", "location": "Lalitpur"})
        self.assertEqual(response.status_code, 200)
        slug = response.json["data"]["slug"]
        db.session.expire_all()
        public = self.http.get(f"/api/public/restaurants/{slug}/menu")
        self.assertEqual(public.json["data"]["name"], "New name")
        self.assertNotIn("client_id", public.json["data"])
        self.assertEqual(self.clients[0].name, "First restaurant")

    def test_visibility_soft_delete_and_client_isolation(self):
        visible = self.create_item(visible=True).json["data"]
        self.create_item(name="Hidden")
        slug = self.restaurants[0].slug
        self.assertEqual(len(self.http.get(f"/api/public/restaurants/{slug}/menu").json["data"]["items"]), 1)
        other = self.auth(self.users[1])
        path = f"/api/restaurant/menu-items/{visible['id']}"
        self.assertEqual(self.http.patch(path, headers=other, json={"price": 500}).status_code, 404)
        self.assertEqual(self.http.delete(path, headers=other).status_code, 404)
        self.assertEqual(self.http.delete(path, headers=self.headers).status_code, 200)
        self.assertEqual(self.http.get(f"/api/public/restaurants/{slug}/menu").json["data"]["items"], [])
        self.assertEqual(self.http.get("/api/restaurant/menu-items", headers=self.headers).json["data"][0]["name"], "Hidden")

    def test_cannot_attach_other_clients_image(self):
        foreign = str(self.image(1).id)
        self.assertEqual(self.create_item(image_id=foreign).status_code, 404)
        self.assertEqual(self.http.patch("/api/restaurant", headers=self.headers,
                                        json={"hero_image_id": foreign}).status_code, 404)

    def test_invalid_prices_categories_theme_and_bodies(self):
        for value in (-1, 0, True, 1.5, 100_000_001):
            self.assertEqual(self.create_item(price=value).status_code, 400)
        self.assertEqual(self.create_item(category="All dishes").status_code, 400)
        self.assertEqual(self.http.patch("/api/restaurant", headers=self.headers, json=[]).status_code, 400)
        self.assertEqual(self.http.patch("/api/restaurant", headers=self.headers,
                                        json={"theme": {"name": "Bad", "canvas": "#000000", "surface": "#000000", "accent": "#FFFFFF"}}).status_code, 400)

    def test_deleted_client_is_not_public_or_editable(self):
        slug = self.restaurants[0].slug
        self.clients[0].is_deleted = True
        db.session.commit()
        self.assertEqual(self.http.get(f"/api/public/restaurants/{slug}/menu").status_code, 404)
        self.assertEqual(self.http.get("/api/restaurant", headers=self.headers).status_code, 403)

    @patch("app.api.files.routes.upload_file")
    def test_upload_validates_bytes_and_returns_image_id(self, upload):
        output = io.BytesIO()
        PillowImage.new("RGB", (50, 30), "red").save(output, format="PNG")
        result = self.http.post("/api/files", headers=self.headers,
                                data={"file": (io.BytesIO(output.getvalue()), "test.png")})
        self.assertEqual(result.status_code, 201)
        row = result.json["data"]
        self.assertEqual(row["mime_type"], "image/webp")
        self.assertEqual(row["width"], 50)
        self.assertIn("/storage/v1/object/public/restaurant-images/clients/", row["url"])
        self.assertTrue(upload.called)
        self.assertEqual(self.create_item(image_id=row["id"]).status_code, 201)
        with patch("app.api.files.routes.delete_file") as delete:
            self.assertEqual(self.http.delete(f"/api/files/{row['id']}", headers=self.headers).status_code, 409)
            delete.assert_not_called()

    @patch("app.api.files.routes.upload_file")
    def test_fake_image_is_rejected_before_upload(self, upload):
        result = self.http.post("/api/files", headers=self.headers,
                                data={"file": (io.BytesIO(b"not an image"), "dish.png")})
        self.assertEqual(result.status_code, 400)
        upload.assert_not_called()

    @patch("app.api.files.routes.upload_file", side_effect=StorageError("Storage unavailable"))
    def test_failed_storage_upload_does_not_leave_an_image_record(self, upload):
        output = io.BytesIO()
        PillowImage.new("RGB", (10, 10)).save(output, format="PNG")
        result = self.http.post("/api/files", headers=self.headers,
                                data={"file": (io.BytesIO(output.getvalue()), "dish.png")})
        self.assertEqual(result.status_code, 503)
        self.assertEqual(StoredFile.query.count(), 0)

    @patch("app.api.files.routes.delete_file")
    def test_unused_image_can_be_deleted_by_its_owner(self, delete):
        image = self.image()
        path = f"/api/files/{image.id}"
        self.assertEqual(self.http.delete(path, headers=self.auth(self.users[1])).status_code, 404)
        delete.assert_not_called()
        self.assertEqual(self.http.delete(path, headers=self.headers).status_code, 200)
        delete.assert_called_once()

    @patch("app.api.files.routes.upload_file")
    @patch("app.api.files.routes.delete_file")
    def test_failed_database_commit_cleans_up_uploaded_file(self, delete, upload):
        output = io.BytesIO()
        PillowImage.new("RGB", (10, 10)).save(output, format="PNG")
        with patch.object(db.session, "commit", side_effect=RuntimeError("simulated database failure")):
            with self.assertRaises(RuntimeError):
                self.http.post("/api/files", headers=self.headers,
                               data={"file": (io.BytesIO(output.getvalue()), "dish.png")})
        upload.assert_called_once()
        delete.assert_called_once()
        self.assertEqual(StoredFile.query.count(), 0)

    @patch("app.api.files.routes.upload_file")
    def test_general_upload_is_private_and_cannot_be_attached_as_an_image(self, upload):
        response = self.http.post("/api/files", headers=self.headers,
                                  data={"file": (io.BytesIO(b"%PDF-1.7 sample"), "report.pdf")})
        self.assertEqual(response.status_code, 201)
        file = response.json["data"]
        self.assertEqual(file["original_name"], "report.pdf")
        self.assertFalse(file["is_image"])
        self.assertIsNone(file["url"])
        self.assertEqual(upload.call_args.args[2:], ("restaurant-files", "application/octet-stream"))
        self.assertEqual(self.create_item(image_id=file["id"]).status_code, 400)
        self.assertEqual(self.http.patch("/api/restaurant", headers=self.headers,
                                        json={"hero_image_id": file["id"]}).status_code, 400)
        self.assertEqual(len(self.http.get("/api/files", headers=self.headers).json["data"]), 1)
        self.assertEqual(self.http.get("/api/files", headers=self.auth(self.users[1])).json["data"], [])

    @patch("app.api.files.routes.download_file", return_value=b"private document")
    def test_download_requires_ownership_and_forces_attachment(self, download):
        row = StoredFile(client_id=self.clients[0].id, storage_key="private/document.bin", bucket_name="restaurant-files",
                         original_name="document.html", mime_type="text/html", size_bytes=16, is_image=False)
        db.session.add(row)
        db.session.commit()
        path = f"/api/files/{row.id}/download"
        self.assertEqual(self.http.get(path).status_code, 401)
        self.assertEqual(self.http.get(path, headers=self.auth(self.users[1])).status_code, 404)
        download.assert_not_called()
        result = self.http.get(path, headers=self.headers)
        self.assertEqual(result.data, b"private document")
        self.assertIn("attachment", result.headers["Content-Disposition"])
        self.assertEqual(result.headers["Content-Type"], "application/octet-stream")
        self.assertEqual(result.headers["X-Content-Type-Options"], "nosniff")

    @patch("app.api.files.routes.upload_file")
    def test_legacy_image_endpoint_stays_image_only(self, upload):
        result = self.http.post("/api/images", headers=self.headers,
                                data={"file": (io.BytesIO(b"%PDF-1.7"), "report.pdf")})
        self.assertEqual(result.status_code, 400)
        upload.assert_not_called()


if __name__ == "__main__":
    unittest.main()
