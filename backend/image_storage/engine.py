"""
Image Storage Service – saves base64 uploads locally and returns URLs.
Handles missing base64 padding gracefully.
"""
import io
import base64
import uuid
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

UPLOAD_DIR = Path("temp_uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

class ImageStorageEngine:
    async def save_base64_image(self, base64_data: str, filename: str, content_type: str) -> str:
        """Decode a data URI, save to disk, return a file path (or URL)."""
        # Split at the first comma
        try:
            header, encoded = base64_data.split(",", 1)
        except ValueError:
            raise ValueError("Invalid data URI format (missing comma)")

        # Fix missing base64 padding
        missing_padding = len(encoded) % 4
        if missing_padding:
            encoded += "=" * (4 - missing_padding)

        try:
            img_bytes = base64.b64decode(encoded)  # validate=True is too strict for real images
        except Exception as e:
            logger.error(f"Base64 decode failed: {e}")
            raise ValueError(f"Invalid base64 data: {e}")

        # Fix svg+xml -> svg, jpeg -> jpg kept as-is
        raw_ext = content_type.split("/")[-1] if "/" in content_type else "png"
        ext_map = {"svg+xml": "svg", "jpeg": "jpg"}
        ext = ext_map.get(raw_ext, raw_ext)
        unique_name = f"{uuid.uuid4()}.{ext}"
        file_path = UPLOAD_DIR / unique_name

        with open(file_path, "wb") as f:
            f.write(img_bytes)

        logger.info(f"Saved image to {file_path}")
        return f"/static/temp_uploads/{unique_name}"

    async def save_image_bytes(self, file_data: bytes, filename: str, content_type: str) -> str:
        """Save raw bytes to disk and return the public URL path."""
        # Determine extension
        raw_ext = content_type.split("/")[-1] if "/" in content_type else "png"
        ext_map = {"svg+xml": "svg", "jpeg": "jpg"}
        ext = ext_map.get(raw_ext, raw_ext)
        unique_name = f"{uuid.uuid4()}.{ext}"
        file_path = UPLOAD_DIR / unique_name

        with open(file_path, "wb") as f:
            f.write(file_data)

        logger.info(f"Saved image bytes to {file_path}")
        return f"/static/temp_uploads/{unique_name}"