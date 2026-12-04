# Stage 1: build the React frontend (no local Node.js required)
FROM node:20-alpine AS web

WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# Stage 2: Python runtime with the prebuilt frontend
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY server/requirements.txt ./server/requirements.txt
RUN pip install --no-cache-dir -r server/requirements.txt

COPY server/ ./server/
COPY --from=web /app/web/dist ./web/dist

WORKDIR /app/server
EXPOSE 8000

CMD ["python", "docker_entrypoint.py"]