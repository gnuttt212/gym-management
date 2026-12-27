def escape_like(value: str) -> str:
    """Thoát ký tự đại diện LIKE để tìm kiếm theo chuỗi người dùng nhập."""
    return (
        value.replace('\\', '\\\\')
        .replace('%', '\\%')
        .replace('_', '\\_')
    )
