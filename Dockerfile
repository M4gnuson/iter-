FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home iter && chown iter /app
COPY backend/ backend/
USER iter
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host","0.0.0.0","--port","8100","--no-access-log"]
