# =====================================
# 1️⃣ BUILD FRONTEND (React + Vite)
# =====================================
FROM node:20-alpine AS frontend-build
WORKDIR /app

# Instalar dependencias del frontend
COPY frontend/package*.json ./
RUN npm install

# Copiar código del frontend y construir
COPY frontend/ .
RUN npm run build


# =====================================
# 2️⃣ BACKEND (FastAPI + MediaPipe)
# =====================================
FROM python:3.10-slim

ENV DEBIAN_FRONTEND=noninteractive
WORKDIR /app

# Dependencias del sistema (MediaPipe + OpenCV)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libsm6 \
    libxext6 \
    libgl1 \
    libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

# Dependencias Python
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Código backend
COPY backend/src ./src

# ✅ Frontend compilado (Vite usa outDir = build)
COPY --from=frontend-build /app/build ./src/frontend_dist

# Puerto único
EXPOSE 8000

# Arranque FastAPI
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]

