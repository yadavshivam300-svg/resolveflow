from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel

from app.config import get_settings
from app.services.embeddings import (
    EmbeddingProvider,
    GeminiEmbeddingProvider,
    MockEmbeddingProvider,
)
from app.services.rag import hybrid_search_runbooks, ingest_runbook

router = APIRouter(tags=["runbooks"])


def get_embedding_provider() -> EmbeddingProvider:
    settings = get_settings()
    if settings.embedding_provider == "gemini" and settings.gemini_api_key:
        return GeminiEmbeddingProvider(api_key=settings.gemini_api_key)
    return MockEmbeddingProvider()


class RunbookIngestResponse(BaseModel):
    runbook_id: str
    title: str
    chunks_stored: int


class RunbookSearchHit(BaseModel):
    runbook_id: str
    title: str
    chunk_index: int
    content: str
    rrf_score: float


@router.post("/ingest/runbooks", response_model=RunbookIngestResponse)
async def upload_runbook(
    runbook_id: str = Form(..., min_length=1, max_length=64),
    title: str = Form(..., min_length=1, max_length=255),
    file: UploadFile = File(...),
) -> RunbookIngestResponse:
    if not file.filename or not file.filename.lower().endswith(".md"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Expected a .md runbook file",
        )
    text = (await file.read()).decode("utf-8-sig")
    count = await ingest_runbook(runbook_id.strip(), title.strip(), text, get_embedding_provider())
    return RunbookIngestResponse(runbook_id=runbook_id.strip(), title=title.strip(), chunks_stored=count)


@router.post("/ingest/runbooks/seed", response_model=list[RunbookIngestResponse])
async def seed_local_runbooks() -> list[RunbookIngestResponse]:
    runbooks_dir = Path("data/runbooks")
    if not runbooks_dir.exists():
        raise HTTPException(status_code=404, detail="data/runbooks directory not found")

    embedder = get_embedding_provider()
    results: list[RunbookIngestResponse] = []
    for path in sorted(runbooks_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8-sig")
        runbook_id = path.stem.split("_")[0].upper()  # e.g., RB-001
        first_line = text.splitlines()[0].lstrip("# ").strip() if text.splitlines() else path.stem
        count = await ingest_runbook(runbook_id, first_line, text, embedder)
        results.append(RunbookIngestResponse(runbook_id=runbook_id, title=first_line, chunks_stored=count))
    return results


@router.get("/runbooks/search", response_model=list[RunbookSearchHit])
async def search_runbooks(
    q: str = Query(..., min_length=2),
    top_k: int = Query(default=3, ge=1, le=10),
) -> list[RunbookSearchHit]:
    hits = await hybrid_search_runbooks(q, get_embedding_provider(), top_k=top_k)
    return [
        RunbookSearchHit(
            runbook_id=h.runbook_id,
            title=h.title,
            chunk_index=h.chunk_index,
            content=h.content,
            rrf_score=round(h.rrf_score, 6),
        )
        for h in hits
    ]