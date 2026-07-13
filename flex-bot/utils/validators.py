import re

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")

def validate_email(email: str) -> bool:
    """Validates if the provided string is a correctly formatted email."""
    if not email:
        return False
    return bool(EMAIL_REGEX.match(email))

def is_real_jpg(file_content: bytes) -> bool:
    """Checks if the file content starts with standard JPG/JPEG magic bytes (FF D8 FF)."""
    if len(file_content) < 3:
        return False
    return file_content[:3] == b"\xff\xd8\xff"
