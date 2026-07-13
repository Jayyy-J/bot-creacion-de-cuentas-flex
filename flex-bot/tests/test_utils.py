import sys
import os

# Ensure flex-bot is in Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.crypto import encrypt_password, decrypt_password
from utils.validators import validate_email, is_real_jpg

def test_encryption_decryption():
    pwd = "MySecretPassword123!"
    enc = encrypt_password(pwd)
    assert isinstance(enc, bytes)
    assert enc != pwd.encode()

    dec = decrypt_password(enc)
    assert dec == pwd

def test_validate_email():
    assert validate_email("test@example.com") is True
    assert validate_email("user.name+tag@sub.domain.co") is True
    assert validate_email("invalid-email") is False
    assert validate_email("invalid@domain") is False
    assert validate_email("") is False

def test_is_real_jpg():
    # Valid JPG/JPEG header bytes (starts with FF D8 FF)
    valid_jpg = b"\xff\xd8\xff\xe0\x00\x10JFIF"
    invalid_jpg = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    assert is_real_jpg(valid_jpg) is True
    assert is_real_jpg(invalid_jpg) is False
    assert is_real_jpg(b"FFD8FF") is False  # text bytes, not raw hex bytes
