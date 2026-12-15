"""Single-origin production build for the private Cloud preview."""

from fastapi.staticfiles import StaticFiles
from .main import app

app.mount("/", StaticFiles(directory="dist", html=True), name="web")
