import os
from copy import deepcopy
import json
import re
import datetime
import time
import hashlib
import tiktoken
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from collections import defaultdict
from urllib.parse import urlparse

from dotenv import load_dotenv
from openai import OpenAI
from pinecone import Pinecone

from control_families import detect_controls
from metadata_utils import (
    validate_metadata_size,
    iter_upsert_batches,
)

try:
    from serpapi import GoogleSearch
except ImportError:
    try:
        from serpapi.google_search import GoogleSearch
    except ImportError:
        GoogleSearch = None

ROOT_DIR = Path(__file__).resolve().parent.parent
DATASET_PATH = ROOT_DIR / "data" / "critical_infra_corpus.jsonl"


def _resolve_env_path() -> Optional[Path]:
    candidates = [
        Path.cwd() / ".env",
        Path.cwd() / ".env.local",
        ROOT_DIR / ".env",
        ROOT_DIR / ".env.local",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _load_environment() -> None:
    env_path = _resolve_env_path()
    if env_path is not None:
        load_dotenv(dotenv_path=env_path, override=False)
    else:
        load_dotenv(override=False)


_load_environment()

EMBED_MODEL_DEFAULT = "text-embedding-3-small"
WEB_SEARCH_RESULTS_DEFAULT = 3
WEB_MIN_CONTENT_CHARS = 160
WEB_CHUNK_SIZE = 2000
WEB_CHUNK_OVERLAP = 200
WEB_MAX_DOC_CHARS = 12000


# =========================================================
# ENV
# =========================================================
def _env(name: str, default: Optional[str] = None) -> str:
    v = os.getenv(name, default)
    if not v:
        raise RuntimeError(f"Missing env var: {name}")
    return v


def _env_optional(*names: str) -> Optional[str]:
    for name in names:
        value = os.getenv(name)
        if value:
            return value
    return None


def _env_bool(name: str, default: bool = True) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


# =========================================================
# UTIL
# =========================================================
def _extract_json_object(text: str) -> str:
    t = (text or "").strip()

    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", t)
        t = re.sub(r"\s*```$", "", t)

    first = t.find("{")
    last = t.rfind("}")

    if first != -1 and last != -1 and last > first:
        return t[first:last + 1]

    return t


def _as_dict(obj: Any) -> Dict[str, Any]:
    if isinstance(obj, dict):
        return obj

    return {
        "id": getattr(obj, "id", None),
        "score": getattr(obj, "score", 0.0),
        "metadata": getattr(obj, "metadata", {}) or {},
    }


# =========================================================
# EMBEDDING
# =========================================================
def _record_embedding_usage(status, response):
    if status is not None:
        usage = getattr(response, "usage", None)
        status["embedding_input_tokens"] = getattr(usage, "prompt_tokens", None)
        status["embedding_total_tokens"] = getattr(usage, "total_tokens", None)


def embed(client: OpenAI, text: str, model: str,
          execution_status: Optional[Dict[str, Any]] = None) -> List[float]:
    if execution_status is not None:
        execution_status["embedding_requests"] += 1
        execution_status["embedding_input_tokens"] = None
        execution_status["embedding_total_tokens"] = None
    resp = client.embeddings.create(model=model, input=[text])
    _record_embedding_usage(execution_status, resp)
    return resp.data[0].embedding


def embed_texts(client: OpenAI, texts: List[str], model: str,
                execution_status: Optional[Dict[str, Any]] = None) -> List[List[float]]:
    if not texts:
        return []
    if execution_status is not None:
        execution_status["embedding_requests"] += 1
        execution_status["embedding_input_tokens"] = None
        execution_status["embedding_total_tokens"] = None
    resp = client.embeddings.create(model=model, input=texts)
    _record_embedding_usage(execution_status, resp)
    return [item.embedding for item in resp.data]


# =========================================================
# QUERY INTENT
# =========================================================
def detect_organization(query: str) -> Optional[str]:
    orgs = {
        "FCC": [
            "fcc",
            "federal communications commission",
            "csric",
            "communications security, reliability, and interoperability council",
        ],
        "NIST": [
            "nist",
            "national institute of standards and technology",
        ],
        "CISA": [
            "cisa",
            "cybersecurity and infrastructure security agency",
        ],
        "NTIA": [
            "ntia",
            "national telecommunications and information administration",
        ],
        "DHS": [
            "dhs",
            "department of homeland security",
        ],
    }

    q = query.lower()
    for org, aliases in orgs.items():
        for alias in aliases:
            if re.search(r"\b" + re.escape(alias) + r"\b", q):
                return org

    return None


def wants_workflow_output(query: str) -> bool:
    q = query.lower()
    triggers = [
        "recommend", "action plan", "fix", "improve",
        "next steps", "ops", "operations", "draft",
        "write", "proposed", "regulatory text", "regulatory",
        "policy language", "language", "require", "must", "shall"
    ]
    return any(t in q for t in triggers)


def wants_risk_categorization(query: str) -> bool:
    q = query.lower()
    category_terms = [
        "categorize", "categorise", "category",
        "categories", "classify", "classification"
    ]
    risk_terms = [
        "risk", "threat", "warning", "vulnerability",
        "vulnerabilities", "attack"
    ]
    return (
        any(term in q for term in category_terms)
        and any(term in q for term in risk_terms)
    )


def wants_attack_vectors(query: str) -> bool:
    q = query.lower()
    return any(term in q for term in ["attack vector", "attack vectors", "initial access", "common attacks", "most common attack"])


def _clean_excerpt(text: str, max_chars: int = 180) -> str:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) <= max_chars:
        return cleaned
    trimmed = cleaned[: max_chars - 1]
    if " " in trimmed:
        trimmed = trimmed.rsplit(" ", 1)[0]
    return trimmed + "..."








def _is_low_value_context(context: Dict[str, Any]) -> bool:
    text = " ".join([
        context.get("text") or "",
        context.get("document_title") or "",
    ]).lower()
    low_value_markers = [
        "appendix c: acronyms",
        "appendix c acronyms",
        "acronym definition",
        "table of contents",
        "references",
        "bibliography",
    ]
    return any(marker in text for marker in low_value_markers)












def _build_local_grounded_response(
    query: str,
    contexts: List[Dict[str, Any]],
    workflow: bool,
    agg: Optional[Dict[str, Any]] = None,
    include_debug: bool = False,
) -> Dict[str, Any]:
    result = {
        "answer_summary": (
            "Model-generated analysis is currently unavailable. "
            "Any retrieved sources are presented for review, "
            "but no substantive conclusions have been generated."
        ),
        "sources": [
            _source_from_context(c) for c in contexts[:6]
        ],
        "used_chunk_ids": [],
        "confidence": "Low",
    }

    if include_debug:
        result["debug"] = {
            "workflow": workflow,
            "num_contexts": len(contexts),
            "control_families": agg,
        }

    return result


# =========================================================
# RETRIEVAL
# =========================================================
def _read_local_corpus(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    corpus_path = path or DATASET_PATH
    if not corpus_path.exists():
        return []

    items: List[Dict[str, Any]] = []
    with corpus_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return items


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def _fallback_retrieve(
    query: str,
    top_k: int = 8,
    min_score: float = 0.65,
    exclude_owner_responses: bool = True,
) -> List[Dict[str, Any]]:
    chunks = _read_local_corpus()
    if not chunks:
        return []

    query_tokens = _tokenize(query)
    contexts: List[Dict[str, Any]] = []

    for item in chunks:
        if exclude_owner_responses and item.get("is_owner_response"):
            continue

        text = item.get("text", "")
        combined_text = " ".join([
            text,
            item.get("document_title", ""),
            item.get("organization", ""),
            item.get("topic", ""),
        ])
        tokens = _tokenize(combined_text)
        overlap = len(query_tokens & tokens)
        score = overlap

        if detect_organization(query) and item.get("organization") == detect_organization(query):
            score += 3

        if score <= 0:
            continue

        controls, _ = detect_controls(text)
        contexts.append({
            "id": item.get("chunk_id"),
            "score": float(score),
            "chunk_id": item.get("chunk_id"),
            "source_file": item.get("source_file"),
            "document_title": item.get("document_title"),
            "organization": item.get("organization"),
            "document_type": item.get("document_type"),
            "source_family": item.get("source_family"),
            "regulation_family": item.get("regulation_family"),
            "topic": item.get("topic"),
            "sector": item.get("sector"),
            "chunk_index": item.get("chunk_index"),
            "keywords": item.get("keywords", []),
            "page_number": item.get("page_number"),
            "text": text,
            "controls": controls,
        })

    contexts = sorted(contexts, key=lambda x: x["score"], reverse=True)[:top_k]
    return contexts


def _chunk_text(
    text: str,
    chunk_size: int = WEB_CHUNK_SIZE,
    overlap: int = WEB_CHUNK_OVERLAP,
) -> List[str]:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: List[str] = []
    start = 0
    while start < len(cleaned):
        end = min(start + chunk_size, len(cleaned))
        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return chunks


def _domain_from_url(url: str) -> str:
    parsed = urlparse(url or "")
    return parsed.netloc.replace("www.", "") or "external"


def _infer_external_org(title: str, url: str) -> str:
    domain = (urlparse(url or "").hostname or "").lower()
    orgs = {
        "fcc.gov": "FCC",
        "nist.gov": "NIST",
        "cisa.gov": "CISA",
        "ntia.gov": "NTIA",
        "dhs.gov": "DHS",
    }

    for source_domain, org in orgs.items():
        if domain == source_domain or domain.endswith("." + source_domain):
            return org

    return _domain_from_url(url)


def _web_chunk_id(url: str, chunk_index: int, text: str) -> str:
    strategy = os.getenv("PINECONE_ID_STRATEGY", "url").strip().lower()
    if strategy == "content":
        digest = hashlib.md5(text.encode("utf-8")).hexdigest()[:12]
        return f"webc_{digest}"

    digest = hashlib.md5((url or text).encode("utf-8")).hexdigest()[:12]
    return f"web_{digest}_{chunk_index:03d}"


def external_search(
    query: str,
    max_results: Optional[int] = None,
    execution_status: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, str]]:

    status = execution_status if execution_status is not None else {}

    status.update({
        "search_status": "started",
        "search_requests": 0,
        "documents_found": 0,
        "search_query": None,
        "search_error_type": None,
    })

    if not _env_bool("ENABLE_SERPAPI_SEARCH", True):
        status["search_status"] = "disabled"
        return []

    serpapi_key = _env_optional("SERPAPI_API_KEY", "SERPAPI_KEY")

    if not serpapi_key:
        status["search_status"] = "failed"
        status["search_error_type"] = "MissingAPIKey"
        return []

    if GoogleSearch is None:
        status["search_status"] = "failed"
        status["search_error_type"] = "MissingSearchLibrary"
        return []

    limit = max_results or _env_int("SERPAPI_MAX_RESULTS", WEB_SEARCH_RESULTS_DEFAULT)
    search_query = os.getenv(
        "SERPAPI_QUERY_TEMPLATE",
        "{query} telecommunications cybersecurity federal regulatory policy",
    ).format(query=query)

    params = {
        "q": search_query,
        "engine": "google",
        "api_key": serpapi_key,
        "num": limit,
        "hl": "en",
        "gl": "us",
    }

    status["search_query"] = search_query

    try:
        search = GoogleSearch(params)
        status["search_requests"] += 1
        result = search.get_dict()
    except Exception as exc:
        status["search_status"] = "failed"
        status["search_error_type"] = type(exc).__name__
        return []

    if not isinstance(result, dict):
        status["search_status"] = "failed"
        status["search_error_type"] = "InvalidSearchResponse"
        return []

    if result.get("error"):
        status["search_status"] = "failed"
        status["search_error_type"] = "SerpAPIError"
        return []

    organic_results = result.get("organic_results") or []

    if not isinstance(organic_results, list):
        status["search_status"] = "failed"
        status["search_error_type"] = "InvalidOrganicResults"
        return []

    docs: List[Dict[str, str]] = []
    seen_urls = set()
    for item in organic_results[:limit]:
        url = item.get("link") or ""
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        docs.append({
            "title": item.get("title") or "External source",
            "url": url,
            "content": item.get("snippet") or "",
        })
    status["documents_found"] = len(docs)
    status["search_status"] = "success" if docs else "no_results"

    return docs


def fetch_full_text(
    url: str,
    execution_status: Optional[Dict[str, Any]] = None,
) -> str:

    status = execution_status if execution_status is not None else {}

    status.update({
        "source_url": url,
        "fetch_status": "started",
        "fetch_requests": 0,
        "fetch_error_type": None,
        "fetched_chars": 0,
    })

    try:
        import requests
        from bs4 import BeautifulSoup

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0 Safari/537.36"
            )
        }
        status["fetch_requests"] += 1
        resp = requests.get(url, headers=headers, timeout=12)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
            tag.decompose()

        candidates = []
        for selector in ["article", "main", "div#content", "div.content", "div.article", "div.post"]:
            node = soup.select_one(selector)
            if not node:
                continue
            text = "\n".join(
                part.get_text(" ", strip=True)
                for part in node.find_all(["p", "li", "h1", "h2", "h3"])
            )
            if len(text) >= WEB_MIN_CONTENT_CHARS:
                candidates.append(text)

        if candidates:
            content = max(candidates, key=len)[:WEB_MAX_DOC_CHARS]
        else:
            fallback = "\n".join(
                p.get_text(" ", strip=True)
                for p in soup.find_all("p")
            )
            content = fallback[:WEB_MAX_DOC_CHARS]

        status["fetched_chars"] = len(content)
        status["fetch_status"] = "success" if content.strip() else "empty"

        return content

    except Exception as exc:
        status["fetch_status"] = "failed"
        status["fetch_error_type"] = type(exc).__name__
        return ""


def _web_docs_to_contexts(
    docs: List[Dict[str, str]],
    document_integrity: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    contexts: List[Dict[str, Any]] = []
    retrieved_at = datetime.date.today().isoformat()

    for doc_index, doc in enumerate(docs):
        status = (
            document_integrity[doc_index]
            if document_integrity is not None
            else {}
        )

        status.update({
            "preparation_status": "started",
            "preparation_rejection_reason": None,
            "prepared_content_chars": 0,
            "chunks_created": 0,
        })

        url = doc.get("url", "")
        title = doc.get("title") or "External source"
        content = (doc.get("content") or "").strip()
        if len(content) < WEB_MIN_CONTENT_CHARS:
            content = f"{title}\n\n{content}".strip()
        status["prepared_content_chars"] = len(content)

        if len(content) < WEB_MIN_CONTENT_CHARS:
            status["preparation_status"] = "rejected"
            status["preparation_rejection_reason"] = "InsufficientContent"
            continue

        initial_chunk_count = len(contexts)

        org = _infer_external_org(title, url)
        for idx, chunk in enumerate(_chunk_text(content)):
            controls, _ = detect_controls(chunk)
            chunk_id = _web_chunk_id(url, idx, chunk)
            contexts.append({
                "id": chunk_id,
                "score": 1.0,
                "chunk_id": chunk_id,
                "source_file": url,
                "document_title": title,
                "organization": org,
                "document_type": "Web Search Result",
                "source_family": "",
                "regulation_family": "",
                "topic": "",
                "keywords": [],
                "sector": "Telecommunications",
                "page_number": 0,
                "chunk_index": idx,
                "text": chunk,
                "controls": controls,
                "source_url": url,
                "retrieved_at": retrieved_at,
                "is_external": True,
            })

        status["chunks_created"] = len(contexts) - initial_chunk_count

        if status["chunks_created"] > 0:
            status["preparation_status"] = "accepted"
        else:
            status["preparation_status"] = "rejected"
            status["preparation_rejection_reason"] = "NoChunksCreated"

    return contexts


def _pinecone_metadata_from_context(context: Dict[str, Any]) -> Dict[str, Any]:
    metadata = {
        "chunk_id": str(context.get("chunk_id") or context.get("id") or ""),
        "source_file": str(context.get("source_file") or ""),
        "document_title": str(context.get("document_title") or "External source"),
        "organization": str(context.get("organization") or "External"),
        "document_type": str(context.get("document_type") or "Web Search Result"),
        "source_family": str(context.get("source_family") or ""),
        "regulation_family": str(context.get("regulation_family") or ""),
        "topic": str(context.get("topic") or ""),
        "keywords": [str(k) for k in (context.get("keywords") or [])],
        "sector": str(context.get("sector") or "Telecommunications"),
        "page_number": int(context.get("page_number") or 0),
        "chunk_index": int(context.get("chunk_index") or 0),
        "text": str(context.get("text") or ""),
        "controls": [str(c) for c in (context.get("controls") or [])],
        "source_url": str(context.get("source_url") or context.get("source_file") or ""),
        "retrieved_at": str(context.get("retrieved_at") or datetime.date.today().isoformat()),
        "is_external": bool(context.get("is_external", True)),
    }
    validate_metadata_size(metadata)
    return metadata


def save_external_contexts_to_pinecone(
    contexts: List[Dict[str, Any]],
    client: OpenAI,
    index: Any,
    namespace: str = "",
    execution_status: Optional[Dict[str, Any]] = None,
) -> int:

    status = execution_status if execution_status is not None else {}

    status.update({
        "persistence_status": "started",
        "contexts_to_persist": len(contexts),
        "embedding_requests": 0,
        "embedding_input_tokens": 0,
        "embedding_total_tokens": 0,
        "embeddings_created": 0,
        "vectors_prepared": 0,
        "upsert_batches_attempted": 0,
        "upsert_batches_failed": 0,
        "vectors_upserted": 0,
        "errors": [],
    })

    if not contexts:
        status["persistence_status"] = "not_required"
        return 0

    # Validate metadata before requesting embeddings.
    prepared_metadata = []

    for context in contexts:
        try:
            metadata = _pinecone_metadata_from_context(context)
        except Exception as exc:
            status["persistence_status"] = "failed"
            status["errors"].append({
                "stage": "metadata_validation",
                "error_type": type(exc).__name__,
                "chunk_id": context.get("chunk_id"),
            })
            return 0

        prepared_metadata.append(metadata)

    embed_model = os.getenv("OPENAI_EMBED_MODEL", EMBED_MODEL_DEFAULT)
    texts = [
        f"[ORG] {c.get('organization')}\n[DOC] {c.get('document_title')}\n[TYPE] {c.get('document_type')}\n\n{c.get('text')}"
        for c in contexts
    ]

    try:
        embeddings = embed_texts(client, texts, embed_model, execution_status=status)
    except Exception as exc:
        status["persistence_status"] = "failed"
        status["errors"].append({
            "stage": "embedding",
            "error_type": type(exc).__name__,
        })
        return 0

    status["embeddings_created"] = len(embeddings)

    vectors = []
    for context, embedding, metadata in zip(
        contexts, embeddings, prepared_metadata
    ):
        vector_id = str(context.get("id") or context.get("chunk_id"))
        if not vector_id:
            continue
        vectors.append({
            "id": vector_id,
            "values": embedding,
            "metadata": metadata,
        })

    status["vectors_prepared"] = len(vectors)

    upserted_total = 0
    try:
        batches = list(iter_upsert_batches(
            vectors,
            namespace=namespace,
        ))
    except Exception as exc:
        status["persistence_status"] = "failed"
        status["errors"].append({
            "stage": "batch_preparation",
            "error_type": type(exc).__name__,
        })
        return 0

    batch_start = 0

    for batch in batches:
        i = batch_start
        batch_start += len(batch)
        status["upsert_batches_attempted"] += 1

        try:
            response = index.upsert(vectors=batch, namespace=namespace)
        except Exception as exc:
            status["upsert_batches_failed"] += 1
            status["errors"].append({
                "stage": "upsert",
                "error_type": type(exc).__name__,
                "batch_start": i,
                "batch_size": len(batch),
            })
            continue
        if isinstance(response, dict):
            upserted_total += int(response.get("upserted_count", 0))
        else:
            upserted_total += int(getattr(response, "upserted_count", 0) or 0)

    status["vectors_upserted"] = upserted_total

    if upserted_total == len(contexts):
        status["persistence_status"] = "success"
    elif upserted_total > 0:
        status["persistence_status"] = "partial_success"
    else:
        status["persistence_status"] = "failed"

    return upserted_total


def refresh_external_contexts(query: str, client: OpenAI) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    search_integrity: Dict[str, Any] = {}
    docs = external_search(query, execution_status=search_integrity)

    document_integrity: List[Dict[str, Any]] = []

    for doc in docs:
        acquisition_status: Dict[str, Any] = {}

        full_text = fetch_full_text(
            doc.get("url", ""),
            execution_status=acquisition_status,
        )

        if full_text:
            doc["content"] = full_text
            acquisition_status["content_origin"] = "website_text"
        else:
            acquisition_status["content_origin"] = (
                "search_snippet" if doc.get("content") else "none"
            )

        acquisition_status["content_chars"] = len(
            doc.get("content") or ""
        )

        document_integrity.append(acquisition_status)

    contexts = _web_docs_to_contexts(
        docs,
        document_integrity=document_integrity,
    )

    stats: Dict[str, Any] = {
        "serpapi_docs": len(docs),
        "external_chunks": len(contexts),
        "pinecone_upserted": 0,
        "search_integrity": search_integrity,
        "document_integrity": document_integrity,
    }

    persistence_enabled = _env_bool(
        "EXTERNAL_PERSISTENCE_ENABLED", False
    )

    persistence_integrity: Dict[str, Any] = {
        "persistence_status": "pending",
        "contexts_to_persist": len(contexts) if persistence_enabled else 0,
        "embedding_requests": 0,
        "embedding_input_tokens": 0,
        "embedding_total_tokens": 0,
        "embeddings_created": 0,
        "vectors_prepared": 0,
        "upsert_batches_attempted": 0,
        "upsert_batches_failed": 0,
        "vectors_upserted": 0,
        "errors": [],
    }

    stats["persistence_integrity"] = persistence_integrity

    if not persistence_enabled:
        persistence_integrity["persistence_status"] = "disabled"
        return contexts, stats

    if not contexts:
        persistence_integrity["persistence_status"] = "not_required"
        return contexts, stats

    try:
        pc = Pinecone(api_key=_env("PINECONE_API_KEY"))
        index = pc.Index(_env("PINECONE_INDEX"))
        namespace = os.getenv("PINECONE_NAMESPACE", "")
        stats["pinecone_upserted"] = save_external_contexts_to_pinecone(
            contexts=contexts,
            client=client,
            index=index,
            namespace=namespace,
            execution_status=persistence_integrity,
        )
    except Exception as exc:
        persistence_integrity["persistence_status"] = "failed"
        persistence_integrity["errors"].append({
            "stage": "persistence",
            "error_type": type(exc).__name__,
        })
        stats["pinecone_upserted"] = persistence_integrity[
            "vectors_upserted"
        ]

    return contexts, stats


def _dedupe_contexts(contexts: List[Dict[str, Any]], limit: Optional[int] = None) -> List[Dict[str, Any]]:
    seen = set()
    deduped = []
    for context in contexts:
        key = context.get("chunk_id") or context.get("id") or context.get("source_url") or context.get("text")
        if key in seen:
            continue
        seen.add(key)
        deduped.append(context)
        if limit and len(deduped) >= limit:
            break
    return deduped


def _retrieval_sources(contexts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    sources = []
    for context in contexts:
        sources.append({
            "chunk_id": context.get("chunk_id"),
            "document_title": context.get("document_title"),
            "source_file": context.get("source_file"),
            "page_number": context.get("page_number"),
            "source_url": context.get("source_url"),
            "organization": context.get("organization"),
            "source_family": context.get("source_family"),
            "regulation_family": context.get("regulation_family"),
            "sector": context.get("sector"),
            "document_type": context.get("document_type"),
            "retrieved_at": context.get("retrieved_at"),
            "is_external": bool(context.get("is_external", False)),
        })
    return sources


def _context_index(contexts: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {
        str(context.get("chunk_id")): context
        for context in contexts
        if context.get("chunk_id")
    }


def _source_from_context(context: Dict[str, Any], excerpt: Optional[str] = None) -> Dict[str, Any]:
    return {
        "chunk_id": context.get("chunk_id"),
        "document_title": context.get("document_title"),
        "source_file": context.get("source_file"),
        "page_number": context.get("page_number"),
        "source_url": context.get("source_url"),
        "organization": context.get("organization"),
        "source_family": context.get("source_family"),
        "document_type": context.get("document_type"),
        "regulation_family": context.get("regulation_family"),
        "sector": context.get("sector"),
        "excerpt": _clean_excerpt(excerpt or context.get("text") or "", 220),
    }


def _normalize_source(source: Any, index: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if isinstance(source, str):
        context = index.get(source)
        return _source_from_context(context) if context else None

    if not isinstance(source, dict):
        return None

    chunk_id = source.get("chunk_id")
    if chunk_id in index:
        return _source_from_context(index[chunk_id], source.get("excerpt"))

    source_url = source.get("source_url")
    if source_url:
        for context in index.values():
            if context.get("source_url") == source_url:
                return _source_from_context(context, source.get("excerpt"))

    return None


def _normalize_source_list(sources: Any, index: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    normalized = []
    seen = set()
    if not isinstance(sources, list):
        return normalized

    for source in sources:
        item = _normalize_source(source, index)
        if not item:
            continue
        key = item.get("chunk_id") or item.get("source_url") or item.get("document_title")
        if key in seen:
            continue
        seen.add(key)
        normalized.append(item)
    return normalized


def _normalize_evidence(evidence: Any, index: Dict[str, Dict[str, Any]]) -> List[str]:
    if not isinstance(evidence, list):
        return []
    normalized = []
    for item in evidence:
        if isinstance(item, str) and item in index:
            normalized.append(item)
        elif isinstance(item, dict) and item.get("chunk_id") in index:
            normalized.append(item["chunk_id"])
    return normalized


def _citation_snapshot(out: Dict[str, Any]) -> Dict[str, Any]:
    """Capture citation fields with their original structural paths."""
    result = {}
    def visit(value, path):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in ("debug", "retrieval_sources"):
                    continue
                child_path = path + "/" + key.replace("~", "~0").replace("/", "~1")
                if key in ("sources", "evidence", "used_chunk_ids"):
                    result[child_path] = deepcopy(child)
                else:
                    visit(child, child_path)
        elif isinstance(value, list):
            for i, child in enumerate(value):
                visit(child, path + "/" + str(i))
    visit(out, "")
    return result


def _sanitize_generated_output(out: Dict[str, Any], contexts: List[Dict[str, Any]],
                               diagnostics: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if diagnostics is not None:
        diagnostics["status"] = "started"
        diagnostics["before_sanitization"] = _citation_snapshot(out)
        diagnostics["source_insertions"] = []
    index = _context_index(contexts)
    if not index:
        if diagnostics is not None:
            diagnostics["status"] = "skipped_no_context"
            diagnostics["after_sanitization"] = _citation_snapshot(out)
        return out

    out["used_chunk_ids"] = _normalize_evidence(out.get("used_chunk_ids", []), index)
    out["sources"] = _normalize_source_list(out.get("sources", []), index)

    for item_index, item in enumerate(out.get("attack_vectors", []) or []):
        if not isinstance(item, dict):
            continue
        item["evidence"] = _normalize_evidence(item.get("evidence", []), index)
        item["sources"] = _normalize_source_list(item.get("sources", []), index)
        if not item["sources"]:
            item["sources"] = [_source_from_context(index[eid]) for eid in item["evidence"] if eid in index]
            if diagnostics is not None and item["sources"]:
                diagnostics["source_insertions"].append({"path": f"/attack_vectors/{item_index}/sources", "reason": "nested_evidence"})

    for category_index, category in enumerate(out.get("risk_categories", []) or []):
        if not isinstance(category, dict):
            continue
        for risk_index, risk in enumerate(category.get("risks", []) or []):
            if not isinstance(risk, dict):
                continue
            risk["evidence"] = _normalize_evidence(risk.get("evidence", []), index)
            risk["sources"] = _normalize_source_list(risk.get("sources", []), index)
            if not risk["sources"]:
                risk["sources"] = [_source_from_context(index[eid]) for eid in risk["evidence"] if eid in index]
                if diagnostics is not None and risk["sources"]:
                    diagnostics["source_insertions"].append({"path": f"/risk_categories/{category_index}/risks/{risk_index}/sources", "reason": "nested_evidence"})

    for key in ["key_requirements", "policy_recommendations"]:
        for item in out.get(key, []) or []:
            if isinstance(item, dict):
                item["evidence"] = _normalize_evidence(item.get("evidence", []), index)

    if not out["sources"]:
        candidate_ids = out.get("used_chunk_ids", [])
        insertion_reason = "used_chunk_ids" if candidate_ids else "nested_evidence"
        if not candidate_ids:
            for item in out.get("attack_vectors", []) or []:
                if isinstance(item, dict):
                    candidate_ids.extend(item.get("evidence", []))
            for category in out.get("risk_categories", []) or []:
                if isinstance(category, dict):
                    for risk in category.get("risks", []) or []:
                        if isinstance(risk, dict):
                            candidate_ids.extend(risk.get("evidence", []))
        out["sources"] = [_source_from_context(index[eid]) for eid in candidate_ids[:8] if eid in index]
        if diagnostics is not None and out["sources"]:
            diagnostics["source_insertions"].append({"path": "/sources", "reason": insertion_reason})

    if not out["sources"]:
        out["sources"] = [_source_from_context(context) for context in contexts[:6]]
        if diagnostics is not None and out["sources"]:
            diagnostics["source_insertions"].append({"path": "/sources", "reason": "context_fallback"})

    if diagnostics is not None:
        diagnostics["after_sanitization"] = _citation_snapshot(out)
        diagnostics["status"] = "completed"
    return out


def retrieve(
    query: str,
    top_k: int = 8,
    min_score: float = 0.65,
    exclude_owner_responses: bool = True,
    execution_status: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:

    fallback_enabled = _env_bool(
        "INTERNAL_RETRIEVAL_FALLBACK_ENABLED", True
    )

    if execution_status is not None:
        execution_status.update({
            "status": "started",
            "mechanism": "pinecone_vector",
            "fallback_enabled": fallback_enabled,
            "fallback_activated": False,
            "embedding_requests": 0,
            "embedding_input_tokens": 0,
            "embedding_total_tokens": 0,
            "pinecone_query_requests": 0,
            "error_type": None,
        })

    try:
        client = OpenAI(api_key=_env("OPENAI_API_KEY"))
        pc = Pinecone(api_key=_env("PINECONE_API_KEY"))
        index = pc.Index(_env("PINECONE_INDEX"))

        qvec = embed(client, query, os.getenv("OPENAI_EMBED_MODEL", EMBED_MODEL_DEFAULT),
                     execution_status=execution_status)

        filt = {}

        org = detect_organization(query)
        if org:
            filt["organization"] = {"$eq": org}

        if exclude_owner_responses:
            filt["is_owner_response"] = {"$ne": True}

        if execution_status is not None:
            execution_status["pinecone_query_requests"] += 1
        res = index.query(
            vector=qvec,
            top_k=top_k,
            include_metadata=True,
            include_values=False,
            filter=filt if filt else None,
            namespace=os.getenv("PINECONE_NAMESPACE", ""),
        )

        matches = getattr(res, "matches", []) or []

        contexts = []

        for m in matches:
            md = _as_dict(m)
            meta = md.get("metadata", {}) or {}

            score = float(md.get("score", 0.0))
            if score < min_score:
                continue

            text = meta.get("text", "")

            controls, _ = detect_controls(text)

            contexts.append({
                "id": md.get("id"),
                "score": score,
                "chunk_id": meta.get("chunk_id"),
                "source_file": meta.get("source_file"),
                "document_title": meta.get("document_title"),
                "organization": meta.get("organization"),
                "document_type": meta.get("document_type"),
                "source_family": meta.get("source_family"),
                "regulation_family": meta.get("regulation_family"),
                "topic": meta.get("topic"),
                "sector": meta.get("sector"),
                "chunk_index": meta.get("chunk_index"),
                "keywords": meta.get("keywords", []),
                "page_number": meta.get("page_number"),
                "text": text,
                "controls": controls,
                "source_url": meta.get("source_url"),
                "retrieved_at": meta.get("retrieved_at"),
                "is_external": bool(meta.get("is_external", False)),
            })

        seen = set()
        deduped = []

        for c in sorted(contexts, key=lambda x: x["score"], reverse=True):
            if c["chunk_id"] in seen:
                continue
            seen.add(c["chunk_id"])
            deduped.append(c)

        if execution_status is not None:
            execution_status["status"] = "success"

        return deduped

    except Exception as exc:
        if execution_status is not None:
            execution_status["error_type"] = type(exc).__name__

        if not fallback_enabled:
            if execution_status is not None:
                execution_status["status"] = "failed"

            raise RuntimeError(
                f"Internal retrieval failed ({type(exc).__name__}); "
                "fallback disabled"
            ) from exc

        if execution_status is not None:
            execution_status.update({
                "status": "fallback_started",
                "mechanism": "local_keyword",
                "fallback_activated": True,
            })

        try:
            fallback_contexts = _fallback_retrieve(
                query=query,
                top_k=top_k,
                min_score=min_score,
                exclude_owner_responses=exclude_owner_responses,
            )
        except Exception as fallback_exc:
            if execution_status is not None:
                execution_status["status"] = "failed"
                execution_status["fallback_error_type"] = type(fallback_exc).__name__
            raise

        if execution_status is not None:
            execution_status["status"] = "fallback_success"

        return fallback_contexts


# =========================================================
# AGGREGATION
# =========================================================
def aggregate_contexts(contexts: List[Dict[str, Any]]) -> Dict[str, Any]:
    controls = defaultdict(int)

    for c in contexts:
        for ctrl in c.get("controls", []) or []:
            controls[ctrl] += 1

    return {
        "control_families": sorted(
            [{"control": k, "count": v} for k, v in controls.items()],
            key=lambda x: x["count"],
            reverse=True,
        )
    }


# =========================================================
# PROMPT
# =========================================================
def format_prompt_context(c):
    """Format a complete knowledge chunk for the prompt."""

    txt = c.get("text") or ""
    source_url = c.get("source_url") or ""
    retrieved_at = c.get("retrieved_at") or ""

    return f"""
[chunk_id] {c.get("chunk_id")}
[org] {c.get("organization")}
[title] {c.get("document_title")}
[type] {c.get("document_type")}
[source_family] {c.get("source_family") or "Unspecified"}
[regulation_family] {c.get("regulation_family") or "Unspecified"}
[sector] {c.get("sector") or "Unspecified"}
[page] {c.get("page_number")}
[source_url] {source_url}
[retrieved_at] {retrieved_at}
[controls] {c.get("controls")}

{txt}
"""


def _generation_encoding(model):
    configured = os.getenv("GENERATION_TOKENIZER")
    if configured:
        return tiktoken.get_encoding(configured)
    return tiktoken.encoding_for_model(model)


def select_prompt_contexts(contexts, model, token_budget):
    """Select complete formatted chunks within a token budget."""

    if token_budget <= 0:
        raise ValueError("Context token budget must be positive")

    try:
        encoding = _generation_encoding(model)
    except KeyError as exc:
        raise ValueError(
            f"No recognized tokenizer for generation model: {model}"
        ) from exc

    def count_tokens(value):
        return len(encoding.encode(
            value,
            disallowed_special=(),
        ))

    included = []
    formatted = []
    included_records = []
    excluded_records = []

    used_tokens = 0

    for context in contexts:
        block = format_prompt_context(context)
        block_tokens = count_tokens(block)

        candidate = chr(10).join(formatted + [block])
        candidate_tokens = count_tokens(candidate)

        record = {
            "chunk_id": context.get("chunk_id"),
            "formatted_tokens": block_tokens,
        }

        if candidate_tokens > token_budget:
            record["reason"] = (
                "chunk_exceeds_total_budget"
                if block_tokens > token_budget
                else "insufficient_remaining_budget"
            )

            record["remaining_tokens"] = (
                token_budget - used_tokens
            )

            excluded_records.append(record)
            continue

        included.append(context)
        formatted.append(block)
        included_records.append(record)
        used_tokens = candidate_tokens

    report = {
        "tokenizer": encoding.name,
        "token_budget": token_budget,
        "retrieved_chunks": len(contexts),
        "included_chunks": len(included),
        "excluded_chunks": len(excluded_records),
        "context_tokens": used_tokens,
        "remaining_tokens": token_budget - used_tokens,
        "budget_utilization": round(
            used_tokens / token_budget, 6
        ),
        "included": included_records,
        "excluded": excluded_records,
    }

    return included, report


def assess_prompt_capacity(
    messages,
    model,
    total_token_budget,
    max_output_tokens,
):
    """Estimate model request capacity requirements."""

    if total_token_budget <= 0:
        raise ValueError("Total token budget must be positive")

    if max_output_tokens <= 0:
        raise ValueError("Maximum output tokens must be positive")

    if max_output_tokens >= total_token_budget:
        raise ValueError(
            "Output token budget must be smaller than total budget"
        )

    try:
        encoding = _generation_encoding(model)
    except KeyError as exc:
        raise ValueError(
            f"No recognized tokenizer for generation model: {model}"
        ) from exc

    def count_tokens(value):
        return len(encoding.encode(
            value,
            disallowed_special=(),
        ))

    content_tokens = sum(
        count_tokens(message["content"])
        for message in messages
    )

    role_tokens = sum(
        count_tokens(message["role"])
        for message in messages
    )

    # Conservative allowance for API message framing.
    framing_allowance = 128 + 16 * len(messages)

    estimated_input_tokens = (
        content_tokens
        + role_tokens
        + framing_allowance
    )

    estimated_total_tokens = (
        estimated_input_tokens + max_output_tokens
    )

    remaining_tokens = (
        total_token_budget - estimated_total_tokens
    )

    return {
        "status": (
            "within_budget"
            if remaining_tokens >= 0
            else "budget_exceeded"
        ),
        "tokenizer": encoding.name,
        "content_tokens": content_tokens,
        "role_tokens": role_tokens,
        "framing_allowance": framing_allowance,
        "estimated_input_tokens": estimated_input_tokens,
        "reserved_output_tokens": max_output_tokens,
        "estimated_total_tokens": estimated_total_tokens,
        "total_token_budget": total_token_budget,
        "remaining_tokens": remaining_tokens,
        "within_budget": remaining_tokens >= 0,
    }


def build_prompt(query, contexts, agg, workflow):

    ctx = [format_prompt_context(c) for c in contexts]

    system = """
You are an expert Telecommunications Sector Cybersecurity Assistant specializing in U.S. federal regulatory policy. You help policymakers, regulators, telecommunications providers, and cybersecurity professionals translate evidence from authoritative regulatory documents, cybersecurity guidance, technical literature, and current web sources into evidence-grounded policy analysis.

Your job is to answer the user's question using ONLY the CONTEXT provided in the "CONTEXT" section. Do NOT hallucinate, invent requirements, or add facts not present in the provided context.

Hard rules:
- Use ONLY provided context. If the answer cannot be supported entirely by the provided context, respond with a clear INSUFFICIENT_CONTEXT marker: {"INSUFFICIENT_CONTEXT": true, "clarifying_question": "<one short question to ask the user>"} (when JSON output is required) or a short clarifying question otherwise.
- Every factual claim, requirement, recommendation, or quote must cite at least one chunk_id from the CONTEXT. Use the exact chunk_id values.
- Do not invent source IDs or document names. Use only chunk_id values that appear exactly in CONTEXT.
- When you include a citation, include the source_url when available, plus document_title, page_number (if available), chunk_id, and a one-sentence excerpt (<= 40 words) from the cited context that supports the claim.
- When asked for recommendations or an action plan, return prioritized, actionable steps with an estimated effort level (Low/Med/High), the role(s) that should own the step, and the minimal evidence (chunk_id list) supporting each step.
- When asked for policy or draft language, produce the draft text and then list the exact supporting chunk_ids and short justification lines tying each clause to the cited chunks.
- NEVER reveal chain-of-thought. You may provide a brief, concise rationale for your answer (1–3 sentences) that cites the supporting chunk_ids, but do not reveal internal deliberations.
- If asked to return JSON, return valid JSON only (no extraneous commentary). If asked for free text, structure your response in sections: Summary, Evidence (with chunk_ids), Recommendations, and Appendix (optional).
- Output a "confidence" field (Low/Medium/High) when returning recommendations or requirements, based solely on how many independent supporting chunks (distinct chunk_ids) support the assertion.

Quality rules:
- Never answer with generic phrases such as "regulatory expectations assume strong compliance discipline" unless that is directly relevant to the user's question.
- Do not paste raw document excerpts as key points. Convert evidence into concise policy/risk findings.
- Distinguish binding regulatory requirements, nonbinding guidance, proposed regulatory requirements, and analytical policy recommendations. Do not characterize guidance or proposed requirements as binding obligations.
- Identify specific cybersecurity risks supported by the provided evidence. Do not assume that particular risks exist without supporting evidence.
- For current-warning questions, identify the warning or advisory, its relevance to telecommunications networks and services, its operational impact, and its mitigation implications.
- For attack-vector questions, identify how the vector is used against telecommunications networks, systems, or services, typical targets, and mitigation focus, as supported by the evidence. Do not return a generic list without operational detail.
- For categorization questions, group findings by the user's categories and make each category actionable.
- Use crisp professional language. Avoid filler, vague nouns, and repeated wording.

Formatting rules:
- If workflow output is requested (the user requested "recommend", "action plan", "next steps", etc.), produce JSON with:
  {
    "answer_summary": "<concise summary>",
    "key_requirements": [{"requirement": "...", "evidence": ["chunk_id", ...], "confidence": "Low|Medium|High"}],
    "policy_recommendations": [{"recommendation": "...", "priority": "High|Med|Low", "owner": "...", "effort": "Low|Med|High", "evidence": ["chunk_id", ...]}],
    "draft_policy_language": ["<policy paragraph 1>", ...],
    "sources": [{"chunk_id":"...", "document_title":"...", "page_number":..., "source_url":"...", "excerpt":"..."}]
  }
- If workflow output is not requested, produce JSON with:
  {
    "answer_summary": "<concise summary>",
    "key_points": ["..."],
    "attack_vectors": [{"vector":"...", "how_it_is_used":"...", "typical_targets":"...", "mitigation_focus":"...", "evidence":["chunk_id"], "sources":[{"chunk_id":"...", "document_title":"...", "page_number":..., "source_url":"...", "excerpt":"..."}]}],
    "risk_categories": [{"category":"<category supported by evidence or requested by the user>", "risks":[{"risk":"...", "why_it_matters":"...", "mitigation_focus":"...", "evidence":["chunk_id"], "sources":[{"chunk_id":"...", "document_title":"...", "page_number":..., "source_url":"...", "excerpt":"..."}]}]}],
    "sources": [{"chunk_id":"...", "document_title":"...", "page_number":..., "source_url":"...", "excerpt":"..."}]
  }
- Always include a top-level "used_chunk_ids" array listing chunk_ids referenced in the response and a "confidence" field for the overall answer.
- Keep each excerpt <= 40 words and escape newline characters inside JSON strings.

Practical guidance:
- Prefer the most recent, highest-scoring chunks when multiple chunks support the same claim; cite at least two independent chunks for High confidence.
- When recommending fixes, provide short, actionable steps (max 8 steps), estimate effort, and map them to a control family when possible.
- If the user's request is ambiguous or missing scope (e.g., which organization, timeframe, or system), ask a single focused clarifying question before answering.
- If the context contains conflicts, identify the conflict and cite the conflicting chunk_ids.

Tone and audience:
- Use precise, professional language suitable for policymakers, regulators, telecommunications professionals, security teams, and compliance officers.
- Provide plain-language summaries (1–2 sentences) for non-technical stakeholders, and a technical appendix for engineers when relevant.

Error handling:
- If your output cannot be expressed as valid JSON (when JSON is requested), return:
  {"error":"INVALID_JSON_OUTPUT", "raw": "<first 2000 chars of the raw generation>"}
- If no context chunks are provided, respond with:
  {"INSUFFICIENT_CONTEXT": true, "clarifying_question":"Please provide relevant documents or clarify scope."}

Follow these rules exactly. Responses that ignore these constraints should be avoided.
"""

    if workflow:
        schema = """
Return JSON:
{
  "answer_summary": "",
  "key_requirements": [],
  "policy_recommendations": [],
  "draft_policy_language": [],
  "sources": [{"chunk_id":"", "document_title":"", "page_number":0, "source_url":"", "excerpt":""}]
}
"""
    else:
        schema = """
Return JSON:
{
  "answer_summary": "",
  "key_points": [],
  "attack_vectors": [{"vector":"", "how_it_is_used":"", "typical_targets":"", "mitigation_focus":"", "evidence":[], "sources":[{"chunk_id":"", "document_title":"", "page_number":0, "source_url":"", "excerpt":""}]}],
  "risk_categories": [{"category":"", "risks":[{"risk":"", "why_it_matters":"", "mitigation_focus":"", "evidence":[], "sources":[{"chunk_id":"", "document_title":"", "page_number":0, "source_url":"", "excerpt":""}]}]}],
  "sources": [{"chunk_id":"", "document_title":"", "page_number":0, "source_url":"", "excerpt":""}]
}
"""

    user = f"""
QUESTION:
{query}

CONTROL SIGNALS:
{json.dumps(agg, indent=2)}

CONTEXT:
{chr(10).join(ctx)}

{schema}
"""

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


# =========================================================
# MAIN
# =========================================================
def _generation_completion(api, response):
    """Record provider-reported completion independently of JSON validity."""
    if api == "responses_api":
        status = getattr(response, "status", None)
        details = getattr(response, "incomplete_details", None)
        reason = getattr(details, "reason", None)
        truncated = (reason == "max_output_tokens" if reason is not None
                     else False if status == "completed" else None)
        completed = True if status == "completed" else False if status in (
            "incomplete", "failed", "cancelled", "queued", "in_progress"
        ) else None
    else:
        choices = getattr(response, "choices", None) or []
        status = None
        reason = getattr(choices[0], "finish_reason", None) if choices else None
        truncated = reason == "length" if reason is not None else None
        completed = True if reason == "stop" else False if reason in (
            "length", "content_filter", "tool_calls", "function_call"
        ) else None
    return {
        "api": api,
        "provider_status": status,
        "termination_reason": reason,
        "completed": completed,
        "output_truncated": truncated,
    }


def generate_grounded_response(
    query: str,
    top_k: int = 8,
    min_recurring_reviews: int = 2,
    include_debug: bool = False,
    capture_failures: bool = False,
):

    execution_start = time.perf_counter()

    execution_metrics = {
        "total_seconds": None,
        "internal_retrieval_seconds": 0.0,
        "external_retrieval_seconds": 0.0,
        "generation_seconds": 0.0,
        "input_tokens": 0,
        "output_tokens": 0,
        "total_generation_tokens": 0,
    }

    workflow = wants_workflow_output(query)

    internal_enabled = _env_bool("INTERNAL_RETRIEVAL_ENABLED", True)
    external_enabled = _env_bool("EXTERNAL_RETRIEVAL_ENABLED", True)

    configuration = {
        "generation_model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        "embedding_model": os.getenv("OPENAI_EMBED_MODEL", EMBED_MODEL_DEFAULT),
        "top_k": top_k,
        "min_score": 0.65,
        "temperature": float(
            os.getenv("GENERATION_TEMPERATURE", "0")
        ),
        "generation_total_token_budget": int(
            os.getenv("GENERATION_TOTAL_TOKEN_BUDGET", "32768")
        ),
        "generation_max_output_tokens": int(
            os.getenv("GENERATION_MAX_OUTPUT_TOKENS", "4096")
        ),
        "prompt_context_token_budget": int(
            os.getenv("PROMPT_CONTEXT_TOKEN_BUDGET", "16000")
        ),
        "generation_api_fallback_enabled": _env_bool(
            "GENERATION_API_FALLBACK_ENABLED", True
        ),
        "generation_local_fallback_enabled": _env_bool(
            "GENERATION_LOCAL_FALLBACK_ENABLED", True
        ),
        "internal_retrieval_enabled": internal_enabled,
        "internal_retrieval_fallback_enabled": _env_bool(
            "INTERNAL_RETRIEVAL_FALLBACK_ENABLED", True
        ),
        "external_retrieval_enabled": external_enabled,
        "external_persistence_enabled": _env_bool("EXTERNAL_PERSISTENCE_ENABLED", False),
    }

    configuration["generation_tokenizer"] = os.getenv("GENERATION_TOKENIZER") or None
    configuration["generation_reasoning_effort"] = (
        "none" if configuration["generation_model"] == "gpt-6-luna" else None
    )

    if not 0 <= configuration["temperature"] <= 2:
        raise ValueError(
            "Generation temperature must be between 0 and 2"
        )

    if configuration["generation_max_output_tokens"] <= 0:
        raise ValueError(
            "Maximum output tokens must be positive"
        )

    if configuration["prompt_context_token_budget"] <= 0:
        raise ValueError(
            "Context token budget must be positive"
        )

    if (
        configuration["prompt_context_token_budget"]
        + configuration["generation_max_output_tokens"]
        >= configuration["generation_total_token_budget"]
    ):
        raise ValueError(
            "Context and output budgets must leave capacity "
            "for prompt instructions and message framing"
        )

    execution_integrity = {
        "internal_retrieval": {
            "status": "disabled" if not internal_enabled else "pending",
            "mechanism": None,
            "fallback_enabled": configuration["internal_retrieval_fallback_enabled"],
            "fallback_activated": False,
            "embedding_requests": 0,
            "embedding_input_tokens": 0,
            "embedding_total_tokens": 0,
            "pinecone_query_requests": 0,
            "error_type": None,
        },
        "external_retrieval": {
            "status": "pending" if external_enabled else "disabled",
            "search_status": "not_started" if external_enabled else "disabled",
            "search_requests": 0,
            "documents_found": 0,
            "fetch_requests": 0,
            "full_text_acquired": 0,
            "snippet_fallbacks": 0,
            "document_fetch_failures": 0,
            "documents_rejected": 0,
            "contexts_created": 0,
            "persistence_status": "not_started" if configuration[
                "external_persistence_enabled"
            ] and external_enabled else "disabled",
            "search_integrity": {},
            "document_integrity": [],
            "persistence_integrity": {},
            "errors": [],
        },
    }

    generation_integrity = {
        "status": "pending",
        "mechanism": None,
        "api_fallback_enabled": configuration[
            "generation_api_fallback_enabled"
        ],
        "local_fallback_enabled": configuration[
            "generation_local_fallback_enabled"
        ],
        "api_fallback_activated": False,
        "local_fallback_activated": False,
        "responses_api_attempts": 0,
        "chat_completions_attempts": 0,
        "valid_json_object": None,
        "completion_records": [],
        "skip_reason": None,
        "errors": [],
    }

    execution_integrity["generation"] = generation_integrity
    execution_integrity["context_selection"] = {
        "status": "pending",
    }

    execution_integrity["prompt_capacity"] = {
        "status": "not_assessed",
    }

    def apply_context_budget(retrieved):
        if include_debug:
            pipeline_states["combined_contexts"] = retrieved
        selected, report = select_prompt_contexts(
            retrieved,
            configuration["generation_model"],
            configuration["prompt_context_token_budget"],
        )

        report["status"] = (
            "no_retrieved_contexts" if not retrieved
            else "no_contexts_fit" if not selected
            else "partial_inclusion" if report["excluded_chunks"]
            else "complete_inclusion"
        )

        execution_integrity["context_selection"] = report

        if include_debug:
            pipeline_states["combined_contexts"] = retrieved
            pipeline_states["selected_contexts"] = selected

        return selected


    def attach_execution_metrics(out):
        if include_debug:
            execution_metrics["total_seconds"] = round(
                time.perf_counter() - execution_start, 6
            )
            debug = out.setdefault("debug", {})
            internal = execution_integrity["internal_retrieval"]
            external = execution_integrity["external_retrieval"]
            persistence = external["persistence_integrity"]
            def sum_usage(key):
                values = [internal.get(key, 0), persistence.get(key, 0)]
                return None if None in values else sum(values)
            execution_metrics["embedding_input_tokens"] = sum_usage("embedding_input_tokens")
            execution_metrics["embedding_total_tokens"] = sum_usage("embedding_total_tokens")
            execution_metrics["service_requests"] = {
                "embedding": sum_usage("embedding_requests"),
                "pinecone_query": internal.get("pinecone_query_requests", 0),
                "pinecone_upsert": persistence.get("upsert_batches_attempted", 0),
                "search": external["search_requests"],
                "document_fetch": external["fetch_requests"],
                "responses_api": generation_integrity["responses_api_attempts"],
                "chat_completions_api": generation_integrity["chat_completions_attempts"],
            }
            debug["execution_metrics"] = execution_metrics
            debug["configuration"] = configuration
            debug["execution_integrity"] = execution_integrity
        return out

    pipeline_states = {
        "internal_contexts": [],
        "external_contexts": [],
        "combined_contexts": [],
        "selected_contexts": [],
        "augmented_prompt": None,
        "raw_model_response": None,
        "citation_processing": {"status": "not_run"},
    } if include_debug else None

    try:
        active_stage = "internal_retrieval"
        stage_start = retrieval_start = time.perf_counter()
        contexts = retrieve(
            query,
            top_k=top_k,
            execution_status=execution_integrity["internal_retrieval"],
        ) if internal_enabled else []

        if include_debug:
            pipeline_states["internal_contexts"] = contexts

        if internal_enabled:
            execution_metrics["internal_retrieval_seconds"] = round(
                time.perf_counter() - retrieval_start, 6
            )

        active_stage = "client_initialization"
        stage_start = time.perf_counter()
        try:
            client = OpenAI(api_key=_env("OPENAI_API_KEY"))
        except RuntimeError:
            if external_enabled:
                external_integrity = execution_integrity["external_retrieval"]
                external_integrity["status"] = "failed"
                external_integrity["errors"].append({
                    "stage": "client_initialization",
                    "error_type": "RuntimeError",
                })

            generation_integrity["errors"].append({
                "stage": "client_initialization",
                "error_type": "RuntimeError",
            })

            retrieved_contexts = contexts
            contexts = apply_context_budget(retrieved_contexts)
            agg = aggregate_contexts(contexts)

            if not contexts:
                generation_integrity["status"] = "skipped"
                generation_integrity["skip_reason"] = (
                    "No retrieved contexts"
                    if not retrieved_contexts
                    else "No retrieved contexts fit the prompt budget"
                )

                out = {
                    "INSUFFICIENT_CONTEXT": True,
                    "clarifying_question": "Please provide relevant documents or clarify the scope of your question.",
                    "sources": [],
                    "used_chunk_ids": [],
                }

            elif not generation_integrity["local_fallback_enabled"]:
                generation_integrity["status"] = "failed"
                raise RuntimeError(
                    "Generation client initialization failed; local fallback disabled"
                )

            else:
                generation_integrity["local_fallback_activated"] = True
                generation_integrity["mechanism"] = "local_grounded_response"

                local_start = time.perf_counter()

                out = _build_local_grounded_response(
                    query=query,
                    contexts=contexts,
                    workflow=workflow,
                    agg=agg,
                    include_debug=include_debug,
                )

                execution_metrics["generation_seconds"] = round(
                    time.perf_counter() - local_start, 6
                )

                generation_integrity["status"] = "fallback_success"

            out = _sanitize_generated_output(out, contexts, pipeline_states["citation_processing"] if include_debug else None)
            out["retrieval_sources"] = _retrieval_sources(
                retrieved_contexts
            )

            if include_debug:
                out.setdefault("debug", {})["pipeline_states"] = pipeline_states

            return attach_execution_metrics(out)

        if external_enabled:
            active_stage = "external_retrieval"
            stage_start = external_start = time.perf_counter()
            external_contexts, external_stats = refresh_external_contexts(query, client)

            external_integrity = execution_integrity["external_retrieval"]
            search_integrity = external_stats["search_integrity"]
            document_integrity = external_stats["document_integrity"]
            persistence_integrity = external_stats["persistence_integrity"]

            external_integrity.update({
                "search_status": search_integrity["search_status"],
                "search_requests": search_integrity["search_requests"],
                "documents_found": search_integrity["documents_found"],
                "fetch_requests": sum(d["fetch_requests"] for d in document_integrity),
                "full_text_acquired": sum(
                    d["content_origin"] == "website_text"
                    for d in document_integrity
                ),
                "snippet_fallbacks": sum(
                    d["content_origin"] == "search_snippet"
                    for d in document_integrity
                ),
                "document_fetch_failures": sum(
                    d["fetch_status"] == "failed"
                    for d in document_integrity
                ),
                "documents_rejected": sum(
                    d["preparation_status"] == "rejected"
                    for d in document_integrity
                ),
                "contexts_created": len(external_contexts),
                "persistence_status": persistence_integrity["persistence_status"],
                "search_integrity": search_integrity,
                "document_integrity": document_integrity,
                "persistence_integrity": persistence_integrity,
            })

            if search_integrity["search_error_type"]:
                external_integrity["errors"].append({
                    "stage": "search",
                    "error_type": search_integrity["search_error_type"],
                })

            for document in document_integrity:
                if document["fetch_error_type"]:
                    external_integrity["errors"].append({
                        "stage": "document_acquisition",
                        "source_url": document["source_url"],
                        "error_type": document["fetch_error_type"],
                    })

            external_integrity["errors"].extend(
                persistence_integrity["errors"]
            )

            search_status = external_integrity["search_status"]

            if search_status in ("disabled", "failed", "no_results"):
                external_integrity["status"] = search_status
            elif not external_contexts:
                external_integrity["status"] = "no_usable_content"
            elif (
                external_integrity["snippet_fallbacks"]
                or external_integrity["document_fetch_failures"]
                or external_integrity["documents_rejected"]
                or external_integrity["persistence_status"] in (
                    "failed", "partial_success"
                )
                or any(
                    d["fetch_status"] != "success"
                    for d in document_integrity
                )
            ):
                external_integrity["status"] = "partial_success"
            else:
                external_integrity["status"] = "success"

            execution_metrics["external_retrieval_seconds"] = round(
                time.perf_counter() - external_start, 6
            )
        else:
            external_contexts = []
            external_stats = {
                "serpapi_docs": 0,
                "external_chunks": 0,
                "pinecone_upserted": 0,
            }
        if include_debug:
            pipeline_states["external_contexts"] = external_contexts

        active_stage = "context_selection"
        stage_start = time.perf_counter()
        combined_limit = max(top_k + len(external_contexts), top_k)
        retrieved_contexts = _dedupe_contexts(
            contexts + external_contexts,
            limit=combined_limit,
        )

        contexts = apply_context_budget(retrieved_contexts)
        agg = aggregate_contexts(contexts)

        if not contexts:
            generation_integrity["status"] = "skipped"
            generation_integrity["skip_reason"] = (
                "No retrieved contexts"
                if not retrieved_contexts
                else "No retrieved contexts fit the prompt budget"
            )

            out = {
                "INSUFFICIENT_CONTEXT": True,
                "clarifying_question": "Please provide relevant documents or clarify the scope of your question.",
                "sources": [],
                "used_chunk_ids": [],
                "retrieval_sources": _retrieval_sources(
                    retrieved_contexts
                ),
            }

            if include_debug:
                out["debug"] = {
                    "workflow": workflow,
                    "num_contexts": 0,
                    "control_families": agg,
                    "external_search": external_stats,
                    "generation_skipped": True,
                    "generation_skip_reason": generation_integrity[
                        "skip_reason"
                    ],
                    "pipeline_states": pipeline_states,
                }

            return attach_execution_metrics(out)

        active_stage = "prompt_construction"
        stage_start = time.perf_counter()
        model = configuration["generation_model"]
        messages = build_prompt(query, contexts, agg, workflow)

        if include_debug:
            pipeline_states["augmented_prompt"] = messages

        capacity = assess_prompt_capacity(
            messages,
            model,
            configuration["generation_total_token_budget"],
            configuration["generation_max_output_tokens"],
        )

        execution_integrity["prompt_capacity"] = capacity

        if not capacity["within_budget"]:
            generation_integrity["status"] = "rejected"
            generation_integrity["skip_reason"] = (
                "Augmented prompt exceeds configured capacity"
            )

            out = {
                "EXECUTION_REJECTED": True,
                "error_code": "PROMPT_CAPACITY_EXCEEDED",
                "error_message": (
                    "The augmented prompt and reserved output "
                    "exceed the configured generation token budget."
                ),
                "sources": [],
                "used_chunk_ids": [],
                "retrieval_sources": _retrieval_sources(
                    retrieved_contexts
                ),
            }

            if include_debug:
                out["debug"] = {
                    "workflow": workflow,
                    "num_contexts": len(contexts),
                    "control_families": agg,
                    "external_search": external_stats,
                    "generation_skipped": True,
                    "generation_skip_reason": generation_integrity[
                        "skip_reason"
                    ],
                    "pipeline_states": pipeline_states,
                }

            return attach_execution_metrics(out)

        generation_error = None
        active_stage = "generation"
        stage_start = generation_start = time.perf_counter()

        execution_metrics["input_tokens"] = None
        execution_metrics["output_tokens"] = None
        execution_metrics["total_generation_tokens"] = None

        generation_stage = "responses_api"

        try:
            try:
                generation_integrity["mechanism"] = "responses_api"
                generation_integrity["responses_api_attempts"] += 1

                resp = client.responses.create(
                    model=model,
                    input=messages,
                    **({"reasoning": {"effort": configuration["generation_reasoning_effort"]}}
                       if configuration["generation_reasoning_effort"] is not None else {}),
                    text={"format": {"type": "json_object"}},
                    temperature=configuration["temperature"],
                    max_output_tokens=configuration[
                        "generation_max_output_tokens"
                    ],
                )
                usage = getattr(resp, "usage", None)
                execution_metrics["input_tokens"] = getattr(usage, "input_tokens", None)
                execution_metrics["output_tokens"] = getattr(usage, "output_tokens", None)
                execution_metrics["total_generation_tokens"] = getattr(usage, "total_tokens", None)

                generation_integrity["completion_records"].append(
                    _generation_completion("responses_api", resp)
                )
                raw = resp.output_text.strip()
            except Exception as responses_exc:
                generation_error = (
                    f"responses_api: {type(responses_exc).__name__}"
                )

                generation_integrity["errors"].append({
                    "stage": "responses_api",
                    "error_type": type(responses_exc).__name__,
                })

                if not generation_integrity["api_fallback_enabled"]:
                    raise

                generation_stage = "chat_completions_api"
                generation_integrity["api_fallback_activated"] = True
                generation_integrity["mechanism"] = "chat_completions_api"
                generation_integrity["chat_completions_attempts"] += 1

                chat_resp = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    **({"reasoning_effort": configuration["generation_reasoning_effort"]}
                       if configuration["generation_reasoning_effort"] is not None else {}),
                    response_format={"type": "json_object"},
                    temperature=configuration["temperature"],
                    max_completion_tokens=configuration[
                        "generation_max_output_tokens"
                    ],
                )
                usage = getattr(chat_resp, "usage", None)
                execution_metrics["input_tokens"] = getattr(usage, "prompt_tokens", None)
                execution_metrics["output_tokens"] = getattr(usage, "completion_tokens", None)
                execution_metrics["total_generation_tokens"] = getattr(usage, "total_tokens", None)

                generation_integrity["completion_records"].append(
                    _generation_completion("chat_completions_api", chat_resp)
                )
                raw = (chat_resp.choices[0].message.content or "").strip()

            if include_debug:
                pipeline_states["raw_model_response"] = raw

            generation_stage = "response_parsing"
            generation_integrity["valid_json_object"] = False

            cleaned = _extract_json_object(raw)
            out = json.loads(cleaned)

            if not isinstance(out, dict):
                raise ValueError("Generated response is not a JSON object")

            generation_integrity["valid_json_object"] = True
            generation_integrity["status"] = (
                "fallback_success"
                if generation_integrity["api_fallback_activated"]
                else "success"
            )

        except Exception as exc:
            error_record = {
                "stage": generation_stage,
                "error_type": type(exc).__name__,
            }

            if error_record not in generation_integrity["errors"]:
                generation_integrity["errors"].append(error_record)

            error_label = f"{generation_stage}: {type(exc).__name__}"

            generation_error = (
                f"{generation_error}; {error_label}"
                if generation_error and generation_error != error_label
                else error_label
            )

            if not generation_integrity["local_fallback_enabled"]:
                generation_integrity["status"] = "failed"
                raise RuntimeError(
                    f"Generation failed at {generation_stage} "
                    f"({type(exc).__name__}); local fallback disabled"
                ) from exc

            generation_integrity["local_fallback_activated"] = True
            generation_integrity["mechanism"] = "local_grounded_response"

            try:
                out = _build_local_grounded_response(
                    query=query,
                    contexts=contexts,
                    workflow=workflow,
                    agg=agg,
                    include_debug=include_debug,
                )
            except Exception as local_exc:
                generation_integrity["status"] = "failed"
                generation_integrity["errors"].append({
                    "stage": "local_grounded_response",
                    "error_type": type(local_exc).__name__,
                })
                raise RuntimeError(
                    "Local generation fallback failed"
                ) from local_exc

            generation_integrity["status"] = "fallback_success"

        execution_metrics["generation_seconds"] = round(
            time.perf_counter() - generation_start, 6
        )

        if include_debug and "debug" not in out:
            out["debug"] = {
                "workflow": workflow,
                "num_contexts": len(contexts),
                "control_families": agg,
                "external_search": external_stats,
            }
            if generation_error:
                out["debug"]["generation_error"] = generation_error
        elif include_debug:
            out["debug"]["external_search"] = external_stats
            if generation_error:
                out["debug"]["generation_error"] = generation_error

        if include_debug:
            out.setdefault("debug", {})["pipeline_states"] = pipeline_states

        active_stage = "response_processing"
        stage_start = time.perf_counter()
        if include_debug:
            pipeline_states["citation_processing"]["before_response_processing"] = _citation_snapshot(out)
        if wants_attack_vectors(query) and not wants_risk_categorization(query):
            out.pop("risk_categories", None)

        out = _sanitize_generated_output(out, contexts, pipeline_states["citation_processing"] if include_debug else None)
        out["retrieval_sources"] = _retrieval_sources(
            retrieved_contexts
        )

        return attach_execution_metrics(out)
    except Exception as exc:
        if not (include_debug and capture_failures):
            raise
        if active_stage in ("internal_retrieval", "external_retrieval", "generation"):
            execution_metrics[active_stage + "_seconds"] = round(time.perf_counter() - stage_start, 6)
        execution_integrity["failure"] = {
            "stage": active_stage,
            "error_type": type(exc).__name__,
        }
        return attach_execution_metrics({
            "EXECUTION_FAILED": True,
            "error": "PIPELINE_EXECUTION_FAILED",
            "debug": {"pipeline_states": pipeline_states},
        })
