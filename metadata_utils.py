"""Shared metadata validation for Pinecone storage."""

import json

MAX_METADATA_BYTES = 40000


def validate_metadata_size(metadata):
    """Reject oversized metadata without truncating knowledge."""

    serialized = json.dumps(
        metadata,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )

    size = len(serialized.encode("utf-8"))

    if size > MAX_METADATA_BYTES:
        chunk_id = metadata.get("chunk_id", "unknown")

        raise ValueError(
            f"Metadata for chunk {chunk_id} exceeds "
            f"the application storage limit: "
            f"{size} bytes > {MAX_METADATA_BYTES} bytes"
        )

    return size


MAX_UPSERT_BYTES = 1500000
MAX_UPSERT_VECTORS = 100


def iter_upsert_batches(
    vectors,
    namespace="",
    max_bytes=MAX_UPSERT_BYTES,
    max_vectors=MAX_UPSERT_VECTORS,
):
    """Yield batches constrained by count and estimated JSON size."""

    if max_bytes <= 0 or max_vectors <= 0:
        raise ValueError("Batch limits must be positive")

    def json_size(value):
        return len(json.dumps(
            value,
            ensure_ascii=True,
            allow_nan=False,
        ).encode("utf-8"))

    overhead = json_size({
        "vectors": [],
        "namespace": namespace,
    })

    current_batch = []
    current_size = overhead

    for vector in vectors:
        vector_size = json_size(vector)

        if overhead + vector_size > max_bytes:
            raise ValueError(
                f"Vector {vector.get('id', 'unknown')} "
                "exceeds the application upsert size limit"
            )

        separator_size = 2 if current_batch else 0

        if current_batch and (
            len(current_batch) >= max_vectors
            or current_size + separator_size + vector_size > max_bytes
        ):
            yield current_batch
            current_batch = []
            current_size = overhead
            separator_size = 0

        current_batch.append(vector)
        current_size += separator_size + vector_size

    if current_batch:
        yield current_batch
