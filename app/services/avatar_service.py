"""Tải ảnh đại diện người dùng lên Cloudinary."""

import io

import cloudinary
import cloudinary.uploader
from flask import current_app

ALLOWED_AVATAR_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
MAX_AVATAR_SIZE = 5 * 1024 * 1024
AVATAR_FOLDER = "gym_avatars"


class AvatarUploadError(ValueError):
    """Lỗi validation hoặc upload ảnh đại diện."""


def upload_avatar(file_storage) -> str:
    """Validate ảnh và upload lên Cloudinary, trả về URL `secure_url`."""
    filename = (file_storage.filename or "").strip()
    if not filename:
        raise AvatarUploadError("Vui lòng chọn ảnh đại diện.")

    extension = (
        filename.rsplit(".", 1)[1].lower() if "." in filename else ""
    )
    if extension not in ALLOWED_AVATAR_EXTENSIONS:
        raise AvatarUploadError(
            "Ảnh đại diện phải có định dạng PNG, JPG, JPEG, GIF hoặc WEBP."
        )

    data = file_storage.read(MAX_AVATAR_SIZE + 1)
    if not data:
        raise AvatarUploadError("Tệp ảnh đại diện không hợp lệ.")
    if len(data) > MAX_AVATAR_SIZE:
        raise AvatarUploadError("Ảnh đại diện không được vượt quá 5MB.")

    cloud_name = current_app.config.get("CLOUDINARY_CLOUD_NAME", "").strip()
    api_key = current_app.config.get("CLOUDINARY_API_KEY", "").strip()
    api_secret = current_app.config.get("CLOUDINARY_API_SECRET", "").strip()
    if not (cloud_name and api_key and api_secret):
        raise AvatarUploadError(
            "Chưa cấu hình Cloudinary để tải ảnh đại diện lên."
        )

    cloudinary.config(
        cloud_name=cloud_name,
        api_key=api_key,
        api_secret=api_secret,
        secure=True,
    )
    try:
        result = cloudinary.uploader.upload(
            io.BytesIO(data),
            filename=filename,
            folder=AVATAR_FOLDER,
            resource_type="image",
        )
    except Exception:
        current_app.logger.warning(
            "Tải ảnh đại diện lên Cloudinary thất bại", exc_info=True
        )
        raise AvatarUploadError(
            "Không thể tải ảnh đại diện lên Cloudinary. Vui lòng thử lại."
        ) from None

    secure_url = (
        result.get("secure_url") if isinstance(result, dict) else None
    )
    if not isinstance(secure_url, str) or not secure_url.strip():
        current_app.logger.warning(
            "Cloudinary không trả về secure_url cho ảnh đại diện"
        )
        raise AvatarUploadError(
            "Không thể tải ảnh đại diện lên Cloudinary. Vui lòng thử lại."
        )
    return secure_url.strip()
