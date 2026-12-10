import io
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError
from werkzeug.datastructures import FileStorage
from PIL import Image as PillowImage
from app import create_app
from app.api.files.processing import process_file, HEIF_AVAILABLE
from app.common.exceptions import BadRequestError
from app.api.files.storage import StorageError, delete_file, upload_file


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(SUPABASE_URL="https://example.supabase.co",
                               SUPABASE_SERVICE_ROLE_KEY="server-only-key",
                               SUPABASE_STORAGE_BUCKET="restaurant-images")
        context = self.app.app_context()
        context.push()
        self.addCleanup(context.pop)

    @patch("app.api.files.storage.urlopen")
    def test_supabase_upload_uses_server_auth_and_stable_object_key(self, open_url):
        open_url.return_value.__enter__.return_value = MagicMock()
        upload_file("clients/client1/photo.webp", b"image", "restaurant-images", "image/webp")
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, "https://example.supabase.co/storage/v1/object/restaurant-images/clients/client1/photo.webp")
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer server-only-key")
        self.assertEqual(request.get_header("X-upsert"), "false")

    @patch("app.api.files.storage.urlopen")
    def test_delete_uses_supabase_remove_contract(self, open_url):
        delete_file("clients/client1/photo.webp", "restaurant-images")
        request = open_url.call_args.args[0]
        self.assertEqual(request.method, "DELETE")
        self.assertEqual(request.data, b'{"prefixes": ["clients/client1/photo.webp"]}')

    @patch("app.api.files.storage.urlopen")
    def test_provider_error_is_not_exposed(self, open_url):
        open_url.side_effect = HTTPError("https://example.supabase.co", 403, "server-only-key", {}, None)
        with self.assertRaises(StorageError) as raised:
            upload_file("test.webp", b"image", "restaurant-images", "image/webp")
        self.assertNotIn("server-only-key", str(raised.exception))

    @patch("app.api.files.storage.urlopen")
    def test_missing_config_fails_without_a_network_request(self, open_url):
        self.app.config["SUPABASE_SERVICE_ROLE_KEY"] = ""
        with self.assertRaisesRegex(StorageError, "not configured"):
            upload_file("test.webp", b"image", "restaurant-images", "image/webp")
        open_url.assert_not_called()

    def test_large_images_are_resized_and_metadata_removed(self):
        output = io.BytesIO()
        image = PillowImage.new("RGB", (2000, 1000), "green")
        exif = PillowImage.Exif()
        exif[270] = "private metadata"
        image.save(output, format="JPEG", exif=exif)
        result = process_file(FileStorage(stream=io.BytesIO(output.getvalue()), filename="test.jpg"))
        data, width, height = result["data"], result["width"], result["height"]
        self.assertEqual((width, height), (1600, 800))
        with PillowImage.open(io.BytesIO(data)) as result:
            self.assertEqual(result.format, "WEBP")
            self.assertFalse(result.getexif())

    def test_supported_raster_formats_become_webp(self):
        for format, extension in (("JPEG", "jpg"), ("PNG", "png"), ("GIF", "gif"), ("BMP", "bmp"),
                                  ("TIFF", "tiff"), ("AVIF", "avif"), ("WEBP", "webp"), ("ICO", "ico")):
            with self.subTest(format=format):
                output = io.BytesIO()
                PillowImage.new("RGB", (32, 32), "red").save(output, format=format)
                result = process_file(FileStorage(stream=io.BytesIO(output.getvalue()), filename=f"photo.{extension}"))
                self.assertTrue(result["is_image"])
                self.assertEqual(result["mime_type"], "image/webp")
                with PillowImage.open(io.BytesIO(result["data"])) as converted:
                    self.assertEqual(converted.format, "WEBP")

    def test_transparency_is_preserved(self):
        output = io.BytesIO()
        PillowImage.new("RGBA", (10, 10), (255, 0, 0, 0)).save(output, format="PNG")
        result = process_file(FileStorage(stream=io.BytesIO(output.getvalue()), filename="transparent.png"))
        with PillowImage.open(io.BytesIO(result["data"])) as converted:
            self.assertEqual(converted.convert("RGBA").getpixel((0, 0))[3], 0)

    def test_svg_is_rasterized_to_webp(self):
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100"><rect width="200" height="100" fill="red"/></svg>'
        result = process_file(FileStorage(stream=io.BytesIO(svg), filename="drawing.svg"))
        self.assertEqual((result["width"], result["height"]), (200, 100))
        with PillowImage.open(io.BytesIO(result["data"])) as image:
            self.assertEqual(image.format, "WEBP")

    def test_svg_rejects_external_resources_and_entities(self):
        for svg in (
            b'<svg xmlns="http://www.w3.org/2000/svg"><image href="file:///etc/passwd"/></svg>',
            b'<svg xmlns="http://www.w3.org/2000/svg"><style>@import "https://example.test/style";</style></svg>',
            b'<!DOCTYPE svg [<!ENTITY x SYSTEM "file:///etc/passwd">]><svg>&x;</svg>',
        ):
            with self.assertRaises(BadRequestError):
                process_file(FileStorage(stream=io.BytesIO(svg), filename="unsafe.svg"))

    def test_any_non_image_type_keeps_its_bytes(self):
        for name, data in (("report.pdf", b"%PDF-1.7 sample"), ("notes.txt", b"hello"),
                           ("archive.zip", b"PK\x03\x04sample"), ("unknown.custom", b"\x00\x01binary")):
            with self.subTest(name=name):
                result = process_file(FileStorage(stream=io.BytesIO(data), filename=name))
                self.assertEqual(result["data"], data)
                self.assertFalse(result["is_image"])
                self.assertIsNone(result["width"])

    def test_image_detection_does_not_rely_on_filename(self):
        output = io.BytesIO()
        PillowImage.new("RGB", (10, 10)).save(output, format="PNG")
        result = process_file(FileStorage(stream=io.BytesIO(output.getvalue()), filename="actually-an-image.bin"))
        self.assertTrue(result["is_image"])
        self.assertEqual(result["mime_type"], "image/webp")

    def test_documents_cannot_be_submitted_as_menu_images(self):
        with self.assertRaises(BadRequestError):
            process_file(FileStorage(stream=io.BytesIO(b"document"), filename="report.pdf"), image_only=True)

    def test_oversized_and_empty_uploads_are_rejected(self):
        for data in (b"", b"x" * 20_000_001):
            with self.assertRaises(BadRequestError):
                process_file(FileStorage(stream=io.BytesIO(data), filename="large.bin"))

    def test_heif_codec_failure_is_reported_without_breaking_other_uploads(self):
        if not HEIF_AVAILABLE:
            with self.assertRaisesRegex(BadRequestError, "native codec"):
                process_file(FileStorage(stream=io.BytesIO(b"heic"), filename="phone.heic"))
        else:
            output = io.BytesIO()
            PillowImage.new("RGB", (16, 16)).save(output, format="HEIF")
            result = process_file(FileStorage(stream=io.BytesIO(output.getvalue()), filename="phone.heic"))
            self.assertEqual(result["mime_type"], "image/webp")
