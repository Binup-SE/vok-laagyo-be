"""Prove existing image IDs, storage keys, and restaurant references survive migration."""
import unittest
import uuid
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from flask_migrate import upgrade
from app import create_app
from app.config import Config
from app.extensions import db


class FileMigrationTests(unittest.TestCase):
    def test_existing_image_references_are_preserved(self):
        schema = "test_file_migration_" + uuid.uuid4().hex
        url = make_url(Config.SQLALCHEMY_DATABASE_URI)
        if url.host and url.host.endswith(".neon.tech"):
            url = url.set(host=url.host.replace("-pooler.", "."))
        engine = create_engine(url)
        with engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))

        class TestConfig(Config):
            SQLALCHEMY_DATABASE_URI = url
            SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {"options": f"-csearch_path={schema}"}}

        app = create_app(TestConfig)
        try:
            with app.app_context():
                upgrade(revision="50e4d30c9b97")
                client_id, image_id, restaurant_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
                db.session.execute(text("INSERT INTO clients (id, name, is_deleted) VALUES (:id, 'Migration test', false)"), {"id": client_id})
                db.session.execute(text("""INSERT INTO images
                    (id, client_id, storage_key, mime_type, size_bytes, width, height)
                    VALUES (:id, :client, 'existing/photo.webp', 'image/webp', 100, 20, 10)"""), {"id": image_id, "client": client_id})
                db.session.execute(text("""INSERT INTO restaurants
                    (id, client_id, slug, name, tagline, location, headline, hero_image_id,
                     hero_image_alt, theme, promotion_visible, promotion_headline, promotion_details)
                    VALUES (:id, :client, 'test', 'Test', '', '', '', :image, '', '{}'::jsonb, false, '', '')"""),
                                   {"id": restaurant_id, "client": client_id, "image": image_id})
                db.session.commit()
                upgrade(revision="006_shared_files")
                row = db.session.execute(text("""SELECT f.id, f.storage_key, f.is_image, f.original_name,
                    f.bucket_name, r.hero_image_id FROM files f JOIN restaurants r ON r.hero_image_id=f.id""")).one()
                self.assertEqual(row.id, image_id)
                self.assertEqual(row.hero_image_id, image_id)
                self.assertEqual(row.storage_key, "existing/photo.webp")
                self.assertTrue(row.is_image)
                self.assertEqual(row.original_name, "photo.webp")
                self.assertEqual(row.bucket_name, app.config["SUPABASE_STORAGE_BUCKET"])
                db.session.remove()
                db.engine.dispose()
        finally:
            with app.app_context():
                db.session.remove()
                db.engine.dispose()
            assert schema.startswith("test_file_migration_") and len(schema) == 52
            with engine.begin() as connection:
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            engine.dispose()
