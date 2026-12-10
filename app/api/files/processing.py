"""Keep general files intact; rasterize recognized image formats to static WebP."""
import io
import math
import mimetypes
import re
import warnings
import xml.etree.ElementTree as ET
from pathlib import PurePosixPath
from PIL import Image, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener
from resvg_py import svg_to_bytes
from app.common.exceptions import BadRequestError

try:
    register_heif_opener()
    HEIF_AVAILABLE = True
except ImportError:
    # Some Windows application-control policies block the optional native HEIF codec.
    HEIF_AVAILABLE = False
Image.init()
MAX_FILE_BYTES = 20_000_000
MAX_IMAGE_BYTES = 5_000_000
MAX_PIXELS = 20_000_000
IMAGE_EXTENSIONS = {ext for ext, format in Image.registered_extensions().items() if format in Image.OPEN and format != "MPEG"} | {".svg", ".svgz", ".heic", ".heif"}


def original_name(filename):
    name = PurePosixPath((filename or "upload").replace("\\", "/")).name
    return re.sub(r"[\x00-\x1f\x7f]", "", name)[:255] or "upload"


def rasterize_svg(data):
    # SVG is rendered without scripts, local/remote assets, CSS imports, or XML entities.
    if re.search(br"<!\s*(?:DOCTYPE|ENTITY)", data, re.I):
        raise BadRequestError("SVG XML entities and document declarations are not supported.")
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise BadRequestError("This SVG image could not be read.") from None
    if root.tag.split("}")[-1].lower() != "svg":
        raise BadRequestError("This is not an SVG image.")
    nodes = list(root.iter())
    if len(nodes) > 10_000:
        raise BadRequestError("This SVG image is too complex.")
    for node in nodes:
        if node.tag.split("}")[-1].lower() in {"script", "foreignobject"}:
            raise BadRequestError("SVG scripts and embedded HTML are not supported.")
        for key, value in node.attrib.items():
            if key.split("}")[-1].lower() == "href" and not value.startswith("#"):
                raise BadRequestError("SVG images must not reference external or embedded files.")
        content = " ".join([node.text or "", *node.attrib.values()])
        if re.search(r"@import", content, re.I) or any(not url.strip().strip("\"'").startswith("#") for url in re.findall(r"url\s*\((.*?)\)", content, re.I)):
            raise BadRequestError("SVG images must not load external resources.")
    try:
        viewbox = [float(v) for v in re.split(r"[\s,]+", root.get("viewBox", "").strip()) if v]
        if len(viewbox) == 4:
            width, height = viewbox[2:]
        else:
            width, height = (float(re.sub(r"px$", "", root.get(key, default)))
                             for key, default in (("width", "300"), ("height", "150")))
        if not all(math.isfinite(v) and v > 0 for v in (width, height)) or width * height > MAX_PIXELS:
            raise ValueError()
        scale = min(1, 1600 / max(width, height))
        return svg_to_bytes(svg_string=ET.tostring(root, encoding="unicode"),
                            width=max(1, round(width * scale)), height=max(1, round(height * scale)),
                            skip_system_fonts=True)
    except (ValueError, RuntimeError, OverflowError):
        raise BadRequestError("This SVG image has unsupported dimensions or could not be rendered.") from None


def encode_webp(data):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as source:
                if source.width * source.height > MAX_PIXELS:
                    raise BadRequestError("Choose an image under 20 megapixels.")
                # Static menu/file preview: animated and multi-page images use their first frame.
                source.seek(0)
                source.load()
                image = ImageOps.exif_transpose(source).convert("RGBA")
                image.thumbnail((1600, 1600))
                output = io.BytesIO()
                image.save(output, format="WEBP", quality=80, exif=b"", icc_profile=None)
                return output.getvalue(), image.width, image.height
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombWarning, Image.DecompressionBombError):
        raise BadRequestError("This image is damaged or its format cannot be converted to WebP.") from None


def process_file(file, *, image_only=False):
    name = original_name(file.filename)
    data = file.read(MAX_FILE_BYTES + 1)
    if not data or len(data) > MAX_FILE_BYTES:
        raise BadRequestError("Choose a non-empty file under 20 MB (images under 5 MB).")
    extension = PurePosixPath(name).suffix.lower()
    if extension in {".heic", ".heif", ".heics", ".heifs", ".hif"} and not HEIF_AVAILABLE:
        raise BadRequestError("HEIC/HEIF conversion is unavailable on this server because its native codec could not load. Use another image format or install an approved HEIF codec.")
    looks_svg = extension == ".svg" or file.mimetype == "image/svg+xml" or bool(re.match(br"\s*(?:<\?xml[^>]*>\s*)?<svg(?:\s|>)", data[:1024], re.I))
    is_image = looks_svg
    if not looks_svg:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(data)) as image:
                    is_image = image.format != "MPEG"
                    if image.width * image.height > MAX_PIXELS:
                        raise BadRequestError("Choose an image under 20 megapixels.")
        except UnidentifiedImageError:
            pass
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombWarning, Image.DecompressionBombError):
            raise BadRequestError("This image could not be read safely.") from None
    if is_image:
        if len(data) > MAX_IMAGE_BYTES:
            raise BadRequestError("Choose an image under 5 MB.")
        converted, width, height = encode_webp(rasterize_svg(data) if looks_svg else data)
        return dict(data=converted, original_name=name, mime_type="image/webp", is_image=True, width=width, height=height)
    if image_only or file.mimetype.startswith("image/") or extension in IMAGE_EXTENSIONS:
        raise BadRequestError("This image is damaged or its format cannot be converted to WebP.")
    # Non-image content is never executed/rendered; it is served only as an authenticated attachment.
    mime_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
    return dict(data=data, original_name=name, mime_type=mime_type[:100], is_image=False, width=None, height=None)
