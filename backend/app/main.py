from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api.routes import router
from app.core.database import Base, engine, ensure_new_columns, make_legacy_inventory_columns_optional
from app.models import inventory  # noqa: F401

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Restaurant Inventory API", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router, prefix="/api")


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    ensure_new_columns(engine)
    make_legacy_inventory_columns_optional(engine)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/{path:path}", include_in_schema=False)
def frontend(path: str):
    static_root = STATIC_DIR.resolve()
    if not static_root.is_dir() or path == "api" or path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Not found")

    requested_file = (static_root / path).resolve()
    if static_root not in requested_file.parents and requested_file != static_root:
        raise HTTPException(status_code=404, detail="Not found")
    if requested_file.is_file():
        return FileResponse(requested_file)

    index_file = static_root / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    raise HTTPException(status_code=404, detail="Not found")
