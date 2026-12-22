"""Single-origin production build for FastAPI."""

from fastapi.staticfiles import StaticFiles
from .main import app

app.mount("/", StaticFiles(directory="dist", html=True), name="web")
