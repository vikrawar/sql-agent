"""FastAPI entrypoint: HTML UI, static assets, and the JSON query API."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.agent import run_natural_language_query
from app.config import Settings, repo_root
from app.database import bundled_seed_path, ensure_bootstrap, get_database_path
from app.schemas import QueryRequest, QueryResponse

@asynccontextmanager
async def _lifespan(app: FastAPI):
    settings = Settings()
    database_path = get_database_path(settings)
    ensure_bootstrap(database_path, bundled_seed_path())
    app.state.settings = settings
    app.state.database_path = database_path
    yield


app = FastAPI(
    title="Self-correcting SQL agent",
    version="0.1.0",
    lifespan=_lifespan,
)

_templates = Jinja2Templates(directory=str(repo_root() / "templates"))
_app_static = repo_root() / "static"
app.mount("/static", StaticFiles(directory=str(_app_static)), name="static")


@app.get("/", response_class=HTMLResponse)
async def serve_index(request: Request) -> HTMLResponse:
    """Render the single-page UI shell."""
    return _templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"request": request},
    )


@app.post("/api/query", response_model=QueryResponse)
async def query_natural_language(payload: QueryRequest, request: Request) -> QueryResponse:
    """Turn a natural language question into SQL, execute it, and return rows or status."""
    settings: Settings = request.app.state.settings
    database_path: Path = request.app.state.database_path
    return run_natural_language_query(settings, database_path, payload.question)
