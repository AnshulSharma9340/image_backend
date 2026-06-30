"""
FastAPI application entrypoint for the Campaign Platform.
Production‑ready: rate limiting, secure, observable.
"""
from dotenv import load_dotenv
load_dotenv()  # Load .env before any other imports

import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from prompt_builder.router import router as prompt_router

# ────────────────────────────────────────────────────────────────
# 1. Logging configuration
# ────────────────────────────────────────────────────────────────
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_FILE = os.getenv("LOG_FILE", "")

log_handlers = [logging.StreamHandler()]
if LOG_FILE:
    log_handlers.append(logging.FileHandler(LOG_FILE))

logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=log_handlers,
)

logger = logging.getLogger(__name__)

# ────────────────────────────────────────────────────────────────
# 2. Rate limiter
# ────────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address, default_limits=["10/minute"])

# ────────────────────────────────────────────────────────────────
# 3. ASGI Lifespan
# ────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application starting up...")
    yield
    logger.info("Application shutting down...")

# ────────────────────────────────────────────────────────────────
# 4. FastAPI app instantiation
# ────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Campaign Platform – Prompt Builder",
    version="2.1.0",
    description="Generates premium marketing prompts for FLUX image generation with guardrails.",
    lifespan=lifespan,
)

# Attach limiter to app state
app.state.limiter = limiter
app.add_exception_handler(429, _rate_limit_exceeded_handler)

# ────────────────────────────────────────────────────────────────
# 5. Static files for uploaded images
# ────────────────────────────────────────────────────────────────
os.makedirs("temp_uploads", exist_ok=True)
app.mount("/static/temp_uploads", StaticFiles(directory="temp_uploads"), name="temp_uploads")

# ────────────────────────────────────────────────────────────────
# 6. Middleware
# ────────────────────────────────────────────────────────────────
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "*").split(",")
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)

# ────────────────────────────────────────────────────────────────
# 7. Routers & endpoints
# ────────────────────────────────────────────────────────────────
app.include_router(prompt_router, prefix="/api/campaigns", tags=["prompt"])

@app.get("/", include_in_schema=False)
async def root():
    return {"message": "Campaign Platform API is running."}

@app.get("/health", include_in_schema=False)
async def health():
    return {"status": "ok"}

# ────────────────────────────────────────────────────────────────
# 8. Global exception handler
# ────────────────────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    job_id = getattr(request.state, "job_id", None)
    logger.exception(f"Unhandled exception (job_id={job_id}): {exc}")
    detail = f"Internal server error. Reference ID: {job_id}" if job_id else "Internal server error"
    return JSONResponse(status_code=500, content={"detail": detail})