from fastapi import APIRouter, Query

from app.core.llm import generate_answer
from ..core.document_service import load_and_chunk_documents
from ..core.embeddings import get_embedding_model
from ..core.semantic_cache import check_semantic_cache, add_to_semantic_cache
from ..db.chromaDB import get_chroma_client, get_chroma_collection, get_vector_store
from ..core.reranker import Reranker
from ..core.bm25 import (
    build_bm25_index_from_documents,
    ensure_bm25_index,
    hybrid_retrieve_with_scores,
)
import uuid
from openai import OpenAI
import os
from dotenv import load_dotenv
import requests
import json
from groq import Groq
from ..utils.validations import verify_llm_answer
from ..agents.human_agent import send_to_human_agent
import time
from ..utils.performance_reporter import PerformanceReporter

router = APIRouter()
reranker = Reranker()

load_dotenv()  

# Get API key
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

client = OpenAI(
    api_key=os.environ.get("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
)

# Initialize Groq client
groq_client = Groq()


@router.get("/documents/load")
def load_documents():
    chunks = load_and_chunk_documents()
    embedding_model = get_embedding_model()
    texts = [chunk["text"] for chunk in chunks]

    vector_store = get_vector_store(embedding_model)

    # Generate unique IDs for the texts
    ids = [str(uuid.uuid4()) for _ in chunks]

    metadatas = [chunk["metadata"] for chunk in chunks]

    vector_store.add_texts(texts=texts, metadatas=metadatas, ids=ids)

    # Build BM25 index for hybrid retrieval
    build_bm25_index_from_documents(texts, metadatas)

    return {
        "status": "success",
        "total_chunks": len(chunks),
        "vectors": len(texts),
        "sample": chunks[:2]
    }


@router.get("/documents/verify")
def verify_documents():
    collection = get_chroma_collection()
    
    all_docs = collection.get(include=["documents", "embeddings", "metadatas"])

    total_docs = len(all_docs["documents"])
    sample_docs = all_docs["documents"][:2]
    
    # Safely get embeddings
    raw_vectors = all_docs.get("embeddings", [])
    sample_vectors = [list(vec) for vec in raw_vectors[:2]]

    sample_metadata = all_docs["metadatas"][:2]

    return {
        "status": "success",
        "total_docs": total_docs,
        "sample_docs": sample_docs,
        "sample_vectors": sample_vectors,
        "sample_metadata": sample_metadata
    }


@router.get("/query")
def query_documents(
    user_query: str = Query(
        ...,
        description="Your search query"
    )
):

    # ==================================================
    # TOTAL TIMER
    # ==================================================

    total_start = time.perf_counter()

    metrics = {}

    llm_calls = 0

    embedding_model = get_embedding_model()

    # ==================================================
    # EMBEDDING
    # ==================================================

    start = time.perf_counter()

    query_vector = embedding_model.embed_query(
        user_query
    )

    metrics["Embedding"] = (
        time.perf_counter() - start
    )

    # ==================================================
    # SEMANTIC CACHE
    # ==================================================

    start = time.perf_counter()

    cache_hit, cached_answer = check_semantic_cache(
        query_vector
    )

    metrics["Cache Check"] = (
        time.perf_counter() - start
    )

    # ==================================================
    # CACHE HIT
    # ==================================================

    if cache_hit and cached_answer:

        total_time = (
            time.perf_counter() - total_start
        )

        result = {
            "query": user_query,
            "retrieved_docs": 0,
            "reranked_docs": 0,
            "llm_calls": 0,
            "cache_hit": True,
            "source": "semantic_cache",
            "verified_correct": True,
            "human_answer": None,
            "final_answer": cached_answer,
            "metrics": metrics,
            "total_time": total_time
        }

        # Write report
        PerformanceReporter.write(result)

        return result

    # ==================================================
    # VECTOR STORE
    # ==================================================

    vector_store = get_vector_store(
        embedding_model
    )

    collection = vector_store._collection

    # ==================================================
    # HYBRID RETRIEVAL
    # ==================================================

    start = time.perf_counter()

    bm25_index, bm25_documents, bm25_metadatas = (
        ensure_bm25_index(collection)
    )

    hybrid_results = hybrid_retrieve_with_scores(
        query=user_query,
        embedding_model=embedding_model,
        collection=collection,
        bm25=bm25_index,
        documents=bm25_documents,
        metadatas=bm25_metadatas,
        k=12,
        query_vector=query_vector,
    )

    metrics["Hybrid Retrieval"] = (
        time.perf_counter() - start
    )

    # ==================================================
    # RETRIEVED DOCUMENTS
    # ==================================================

    docs = [
        item["document"]
        for item in hybrid_results
    ]

    metas = [
        item.get("metadata", {})
        for item in hybrid_results
    ]

    top_before_rerank = docs[:3]

    # ==================================================
    # RERANKING
    # ==================================================

    start = time.perf_counter()

    reranked_docs = reranker.rerank(
        user_query,
        docs,
        top_k=3
    )

    metrics["Reranking"] = (
        time.perf_counter() - start
    )

    # ==================================================
    # METADATA
    # ==================================================

    metadata_map = {}

    for doc, meta in zip(
        docs,
        metas
    ):

        metadata_map.setdefault(
            doc,
            meta
        )

    top_metadatas = [
        metadata_map.get(
            doc,
            {}
        )
        for doc in reranked_docs[:3]
    ]

    # ==================================================
    # CONTEXT
    # ==================================================

    context_text = "\n\n".join(
        reranked_docs
    )

    # ==================================================
    # LLM
    # ==================================================

    start = time.perf_counter()

    try:

        llm_calls += 1

        llm_answer = generate_answer(
            user_query,
            context_text
        )

    except Exception as e:

        llm_answer = (
            f"Error calling LLM: {str(e)}"
        )

    metrics["LLM Generation"] = (
        time.perf_counter() - start
    )

    # ==================================================
    # VERIFICATION
    # ==================================================

    start = time.perf_counter()

    is_correct = verify_llm_answer(
        llm_answer,
        reranked_docs
    )

    metrics["Verification"] = (
        time.perf_counter() - start
    )

    # ==================================================
    # HUMAN AGENT
    # ==================================================

    human_answer = None

    if not is_correct:

        start = time.perf_counter()

        human_answer = send_to_human_agent(
            user_query,
            llm_answer,
            timeout=None
        )

        metrics["Human Agent"] = (
            time.perf_counter() - start
        )

    # ==================================================
    # FINAL ANSWER
    # ==================================================

    final_answer = (
        human_answer
        or llm_answer
    )

    # ==================================================
    # CACHE WRITE
    # ==================================================

    start = time.perf_counter()

    add_to_semantic_cache(
        query_vector,
        final_answer
    )

    metrics["Cache Write"] = (
        time.perf_counter() - start
    )

    # ==================================================
    # TOTAL TIME
    # ==================================================

    total_time = (
        time.perf_counter()
        - total_start
    )

    # ==================================================
    # RESULT
    # ==================================================

    result = {
        "query": user_query,

        "retrieved_docs": len(docs),

        "reranked_docs": len(
            reranked_docs
        ),

        "top_documents_before_rerank":
            top_before_rerank,

        "top_documents_after_rerank":
            reranked_docs,

        "top_metadatas":
            top_metadatas,

        "llm_answer":
            llm_answer,

        "final_answer":
            final_answer,

        "human_answer":
            human_answer,

        "verified_correct":
            is_correct,

        "cache_hit":
            False,

        "source":
            "rag",

        "llm_calls":
            llm_calls,

        "metrics":
            metrics,

        "total_time":
            total_time
    }

    # ==================================================
    # WRITE PERFORMANCE REPORT
    # ==================================================

    PerformanceReporter.write(
        result
    )

    return result