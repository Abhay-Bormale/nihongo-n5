from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.app.db.session import SessionLocal
from backend.app.curriculum.loader import init_database
from backend.app.routers import auth, lessons, chapter, attempts, profile

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = SessionLocal()
    try:
        init_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="N5 Nihongo Adaptive Learning API",
    version="1.0.0",
    lifespan=lifespan,
)

# Register routers
app.include_router(auth.router)
app.include_router(lessons.router)
app.include_router(chapter.router)
app.include_router(attempts.router)
app.include_router(profile.router)

# Mount static files
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_ui():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "Japanese N5 Learning App API is running"}


@app.get("/health")
def health_check():
    return {"status": "ok"}
