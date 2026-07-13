import os

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
DATABASE_URL = os.getenv("DATABASE_URL", "mysql://root:root@localhost:3306/flex_db")
FERNET_KEY = os.getenv("FERNET_KEY", "")
FOTOS_PATH = os.getenv("FOTOS_PATH", "/data/fotos")
SESSION_TIMEOUT_SECONDS = int(os.getenv("SESSION_TIMEOUT_SECONDS", "600"))
