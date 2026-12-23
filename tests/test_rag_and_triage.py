import httpx
import pytest

from app.services.rag import RetrievedChunk, chunk_markdown
from app.services.triage import (
    LLMProvider,
    TriageDecision,
    run_guardrailed_triage,
)


class StaticDecisionProvider(LLMProvider):
    def __init__(self, decision: TriageDecision) -> None:
        self.decision = decision

    async def triage(
        self,
        subject: str,
        body: str,
        customer_tier: str | None,
        chunks: list[RetrievedChunk],
    ) -> TriageDecision:
        return self.decision


class RaisingProvider(LLMProvider):
    def __init__(self, error: httpx.HTTPError) -> None:
        self.error = error

    async def triage(
        self,
        subject: str,
        body: str,
        customer_tier: str | None,
        chunks: list[RetrievedChunk],
    ) -> TriageDecision:
        raise self.error


def retrieved_chunk(runbook_id: str = "RB-001") -> RetrievedChunk:
    return RetrievedChunk(
        runbook_id=runbook_id,
        title="Test runbook",
        chunk_index=0,
        content="Test runbook content",
        rrf_score=0.95,
    )


def make_decision(
    *,
    cited_runbook_id: str | None = "RB-001",
    confidence: float = 0.90,
) -> TriageDecision:
    return TriageDecision(
        severity="P2",
        route_team="platform-sre",
        draft_response="Follow the retrieved runbook.",
        cited_runbook_id=cited_runbook_id,
        confidence=confidence,
    )


def test_chunk_markdown_splits_sections_drops_empty_and_splits_oversized_section() -> None:
    markdown = (
        "\n\n"
        "## Alpha\n"
        "Short section.\n"
        "\n\n"
        "## Long section\n"
        "First paragraph is deliberately longer than the limit.\n\n"
        "Second paragraph is also intentionally separate.\n"
        "\n\n"
    )

    chunks = chunk_markdown(markdown, max_chars=40)

    assert chunks[0] == "## Alpha\nShort section."
    assert len(chunks) == 3
    assert chunks[1].startswith("## Long section\n")
    assert "First paragraph" in chunks[1]
    assert chunks[2] == "Second paragraph is also intentionally separate."
    assert all(chunk.strip() for chunk in chunks)


@pytest.mark.asyncio
async def test_guardrailed_triage_happy_path() -> None:
    chunks = [retrieved_chunk()]

    result = await run_guardrailed_triage(
        "SSO outage",
        "Customers cannot log in.",
        "enterprise",
        chunks,
        StaticDecisionProvider(make_decision(confidence=0.75)),
    )

    assert result.triage_mode == "llm"
    assert result.fallback_reason is None
    assert result.decision.cited_runbook_id == "RB-001"
    assert result.decision.confidence >= 0.75


@pytest.mark.asyncio
async def test_guardrailed_triage_hallucinated_citation_fallback() -> None:
    result = await run_guardrailed_triage(
        "SSO outage",
        "Customers cannot log in.",
        "enterprise",
        [retrieved_chunk("RB-001")],
        StaticDecisionProvider(make_decision(cited_runbook_id="RB-999")),
    )

    assert result.triage_mode == "fallback"
    assert result.fallback_reason == "hallucinated_citation"
    assert result.decision.cited_runbook_id is None
    assert result.decision.severity == "P1"
    assert result.decision.route_team == "platform-sre"


@pytest.mark.asyncio
async def test_guardrailed_triage_low_confidence_fallback() -> None:
    result = await run_guardrailed_triage(
        "SSO outage",
        "Customers cannot log in.",
        "enterprise",
        [retrieved_chunk("RB-001")],
        StaticDecisionProvider(make_decision(confidence=0.60)),
    )

    assert result.triage_mode == "fallback"
    assert result.fallback_reason == "low_confidence:0.60"
    assert result.decision.cited_runbook_id is None
    assert result.decision.severity == "P1"
    assert result.decision.route_team == "platform-sre"


@pytest.mark.asyncio
async def test_guardrailed_triage_provider_error_fallback() -> None:
    result = await run_guardrailed_triage(
        "SSO outage",
        "Customers cannot log in.",
        "enterprise",
        [retrieved_chunk("RB-001")],
        RaisingProvider(httpx.ReadTimeout("timeout")),
    )

    assert result.triage_mode == "fallback"
    assert result.fallback_reason == "provider_error:ReadTimeout"
    assert result.decision.cited_runbook_id is None
    assert result.decision.severity == "P1"
    assert result.decision.route_team == "platform-sre"

