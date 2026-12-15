FROM node:24-alpine AS frontend
WORKDIR /build
COPY package*.json tsconfig.json vite.config.ts index.html ./
COPY public public
COPY src src
RUN npm ci && npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt alembic.ini ./
COPY backend backend
COPY migrations migrations
COPY --from=frontend /build/dist dist
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home iter \
    && chmod -R a+rX backend migrations alembic.ini dist && chown iter /app
USER iter
ENV PORT=8100 PYTHONDONTWRITEBYTECODE=1
CMD ["sh","-c","python -m alembic upgrade head && exec python -m uvicorn backend.serve:app --host 0.0.0.0 --port $PORT --no-access-log"]
