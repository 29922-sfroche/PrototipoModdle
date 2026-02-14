# backend/DESDECERO/src/main.py

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

from src.api.router_frames import router as frames_router

app = FastAPI(
    title="Attention Monitor API",
    version="2.0.0",
    description="Microservicio para procesar frames y calcular métricas de atención en tiempo real."
)

# ==============================
# CORS
# ==============================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==============================
# API ROUTERS (🔴 SIEMPRE PRIMERO)
# ==============================
app.include_router(
    frames_router,
    prefix="",
    tags=["frames-processing"]
)

# ==============================
# SERVIR FRONTEND (🔴 SIEMPRE AL FINAL)
# ==============================
FRONTEND_DIST = os.path.join(os.path.dirname(__file__), "frontend_dist")

if os.path.exists(FRONTEND_DIST):
    app.mount(
        "/",
        StaticFiles(directory=FRONTEND_DIST, html=True),
        name="frontend"
    )
