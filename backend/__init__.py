"""Load Compose secrets before SQLAlchemy and Alembic initialise."""

import os
from pathlib import Path
from urllib.parse import quote

if os.getenv("ITER_HOME") == "1":
    root = Path("/run/secrets")
    password = (root / "db_password").read_text().strip()
    if not password:
        raise RuntimeError("Missing database password")
    os.environ["DATABASE_URL"] = f"postgresql://iter:{quote(password, safe='')}@db/iter"
    for name in (
        "GROQ_API_KEY",
        "STEAM_API_KEY",
        "STEAM_ENCRYPTION_KEY",
        "GC_REFRESH_TOKEN",
    ):
        secret = (root / name.lower()).read_text().strip()
        if secret:
            os.environ[name] = secret
    if not os.getenv("STEAM_ENCRYPTION_KEY"):
        raise RuntimeError("Missing encryption key")
    if os.getenv("PRODUCTION") == "1" and not os.getenv("PUBLIC_URL", "").startswith(
        "https://"
    ):
        raise RuntimeError("PUBLIC_URL must use HTTPS")
