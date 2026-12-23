import re
from dataclasses import dataclass

from app.db import get_db_pool
from app.services.embeddings import EmbeddingProvider, format_pgvector

RRF_K = 60


@dataclass(frozen=True)
class RetrievedChunk:
    runbook_id: str
    title: str
    chunk_index: int
    content: str
    rrf_score: float


def chunk_markdown(markdown_text: str, max_chars: int = 600) -> list[str]:
    """Splits Markdown by '##' headings, falling back to paragraph splits if long."""
    sections = re.split(r"(?m)^(?=##\s+)", markdown_text.strip())
    chunks: list[str] = []
    for section in sections:
        cleaned = section.strip()
        if not cleaned:
            continue
        if len(cleaned) <= max_chars:
            chunks.append(cleaned)
            continue
        for para in cleaned.split("\n\n"):
            p = para.strip()
            if p:
                chunks.append(p)
    return chunks


UPSERT_CHUNK_SQL = """
INSERT INTO runbook_chunks (runbook_id, title, chunk_index, content, embedding)
VALUES (%s, %s, %s, %s, %s::vector)
ON CONFLICT (runbook_id, chunk_index) DO UPDATE
SET title     = EXCLUDED.title,
    content   = EXCLUDED.content,
    embedding = EXCLUDED.embedding;
"""

HYBRID_RRF_SQL = """
WITH fts AS (
    SELECT
        id,
        ROW_NUMBER() OVER (
            ORDER BY ts_rank_cd(tsv, websearch_to_tsquery('english', %s)) DESC
        ) AS fts_rank
    FROM runbook_chunks
    WHERE tsv @@ websearch_to_tsquery('english', %s)
    LIMIT 20
),
vec AS (
    SELECT
        id,
        ROW_NUMBER() OVER (ORDER BY embedding <=> %s::vector ASC) AS vec_rank
    FROM runbook_chunks
    WHERE embedding IS NOT NULL
    ORDER BY embedding <=> %s::vector ASC
    LIMIT 20
)
SELECT
    rc.runbook_id,
    rc.title,
    rc.chunk_index,
    rc.content,
    (
        COALESCE(1.0 / (%s + fts.fts_rank), 0.0) +
        COALESCE(1.0 / (%s + vec.vec_rank), 0.0)
    ) AS rrf_score
FROM fts
FULL OUTER JOIN vec ON fts.id = vec.id
JOIN runbook_chunks rc ON rc.id = COALESCE(fts.id, vec.id)
ORDER BY rrf_score DESC
LIMIT %s;
"""


async def ingest_runbook(
    runbook_id: str,
    title: str,
    markdown_text: str,
    embedder: EmbeddingProvider,
) -> int:
    chunks = chunk_markdown(markdown_text)
    pool = get_db_pool()
    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                # Remove stale trailing chunks if an updated runbook shrank
                await cur.execute(
                    "DELETE FROM runbook_chunks WHERE runbook_id = %s AND chunk_index >= %s",
                    (runbook_id, len(chunks)),
                )
                for idx, content in enumerate(chunks):
                    vec = await embedder.embed(f"{title}\n{content}")
                    await cur.execute(
                        UPSERT_CHUNK_SQL,
                        (runbook_id, title, idx, content, format_pgvector(vec)),
                    )
    return len(chunks)


async def hybrid_search_runbooks(
    query: str,
    embedder: EmbeddingProvider,
    top_k: int = 3,
) -> list[RetrievedChunk]:
    vec = await embedder.embed(query)
    vec_literal = format_pgvector(vec)

    pool = get_db_pool()
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                HYBRID_RRF_SQL,
                (query, query, vec_literal, vec_literal, RRF_K, RRF_K, top_k),
            )
            rows = await cur.fetchall()

    return [
        RetrievedChunk(
            runbook_id=row[0],
            title=row[1],
            chunk_index=row[2],
            content=row[3],
            rrf_score=float(row[4]),
        )
        for row in rows
    ]