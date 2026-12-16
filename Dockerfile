FROM node:24-bookworm-slim AS node
FROM python:3.12-slim
RUN --mount=type=bind,from=node,source=/usr/local,target=/runtime \
    --mount=type=bind,source=.,target=/source \
    mkdir /app && cd /app && cp -R /source/. . \
    && cp /runtime/bin/node /usr/local/bin/ \
    && node /runtime/bin/npm ci --prefix gc --ignore-scripts --omit=dev && node gc/test.cjs \
    && node /runtime/bin/npm ci && node /runtime/bin/npm run build \
    && node /runtime/bin/npm cache clean --force && rm -rf node_modules src public \
    && pip install --no-cache-dir -r requirements.txt && useradd --create-home iter \
    && chmod -R a+rX backend migrations alembic.ini dist gc && mkdir /ipc /inbox && chown iter /app /ipc /inbox
USER iter
ENV PORT=8100 PYTHONDONTWRITEBYTECODE=1
CMD ["sh","-c","cd /app && python -m alembic upgrade head && exec python -m uvicorn backend.serve:app --host 0.0.0.0 --port $PORT --no-access-log"]
