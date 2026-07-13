from cryptography.fernet import Fernet
import logging
from config import FERNET_KEY

logger = logging.getLogger(__name__)

# Initialize Fernet suite
_fernet = None
if FERNET_KEY:
    try:
        _fernet = Fernet(FERNET_KEY.encode() if isinstance(FERNET_KEY, str) else FERNET_KEY)
    except Exception as e:
        logger.error(f"Error initializing Fernet with FERNET_KEY: {e}")
        # fallback to generate one so it does not crash on import in tests
        _fernet = Fernet(Fernet.generate_key())
else:
    # Generate a dummy key for testing/fallback
    _fernet = Fernet(Fernet.generate_key())

def encrypt_password(password: str) -> bytes:
    """Encrypts a string password and returns bytes."""
    return _fernet.encrypt(password.encode("utf-8"))

def decrypt_password(encrypted_bytes: bytes) -> str:
    """Decrypts bytes password back to string."""
    try:
        return _fernet.decrypt(encrypted_bytes).decode("utf-8")
    except Exception as e:
        logger.error(f"Decryption failed: {e}")
        return ""
