FROM node:22-alpine AS frontend
WORKDIR /src
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-alpine3.24
WORKDIR /app
RUN apk upgrade --no-cache
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=frontend /src/dist ./dist
ENV MINESWEEPER_FRONTEND_DIST=/app/dist
RUN addgroup -S -g 10001 minesweeper \
    && adduser -S -D -H -u 10001 -G minesweeper minesweeper
USER 10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
