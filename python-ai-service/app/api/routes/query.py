import logging
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException
from starlette.concurrency import run_in_threadpool

from app.api.dependencies.auth import verify_api_key
from app.api.metrics import REQUEST_LATENCY_SECONDS
from app.models.request import QueryRequest
from app.models.response import QueryResponse
from app.rag.core.retriever import retrieve_relevant_chunks
from app.rag.llm.generator import generate_answer
from app.rag.memory.conversation import (
    append_turn,
    format_history,
    get_history,
)
from app.rag.reranker.cross_encoder import rerank_chunks
from app.services.cache import get_cached_response, set_cached_response

log = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/",
    response_model=QueryResponse,
    dependencies=[Depends(verify_api_key)],
)
async def query_documents(
    request: QueryRequest, x_user_id: str | None = Header(default=None)
):
    if not x_user_id:
        raise HTTPException(status_code=400, detail="Missing X-User-Id")

    # Clients should send a stable session_id for multi-turn chat. For older
    # clients that omit it, isolate this request instead of grouping unrelated
    # questions by their text.
    session = request.session_id or uuid.uuid4().hex
    conversation_key = f"{x_user_id}:{session}"

    try:
        history = get_history(conversation_key)
        # A follow-up depends on its chat, so only first questions use the cache.
        if not history:
            cached = get_cached_response(request.question, request.top_k, x_user_id)
            if cached is not None:
                append_turn(conversation_key, request.question, cached["answer"])
                return QueryResponse(**cached)

        with REQUEST_LATENCY_SECONDS.time():
            chunks = await run_in_threadpool(
                retrieve_relevant_chunks,
                request.question,
                max(request.top_k, 12),
                x_user_id,
            )
            chunks = rerank_chunks(request.question, chunks, request.top_k)
            if not chunks:
                raise HTTPException(
                    status_code=404, detail="No relevant documents found"
                )

            answer = await run_in_threadpool(
                generate_answer,
                request.question,
                chunks,
                format_history(history),
            )
            data = {
                "answer": answer,
                "sources": sorted({chunk["source"] for chunk in chunks}),
                "question": request.question,
            }
            if not history:
                set_cached_response(request.question, request.top_k, data, x_user_id)
            append_turn(conversation_key, request.question, answer)
            return QueryResponse(**data)
    except HTTPException:
        raise
    except Exception as exc:
        log.exception("RAG query failed")
        error_text = str(exc).lower()
        status = (
            503
            if any(
                marker in error_text
                for marker in (
                    "rate limit",
                    "timeout",
                    "connection",
                    "temporarily unavailable",
                )
            )
            else 502
        )
        detail = (
            "AI service temporarily unavailable"
            if status == 503
            else "Unable to generate an answer at this time"
        )
        raise HTTPException(status_code=status, detail=detail) from exc