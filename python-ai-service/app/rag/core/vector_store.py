import hashlib

import chromadb

from app.config.settings import settings

_client = None
_collection = None


def get_client():
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=settings.CHROMA_DB_PATH)
    return _client


def get_collection():
    global _collection
    if _collection is None:
        _collection = get_client().get_or_create_collection(
            name=settings.CHROMA_COLLECTION_NAME
        )
    return _collection


def store_embeddings(
    embedded_chunks: list[dict], user_id: str | int | None = None
):
    if not embedded_chunks:
        return

    collection = get_collection()
    source = embedded_chunks[0]["source"]
    uid = str(
        user_id
        if user_id is not None
        else embedded_chunks[0].get("user_id", "")
    )
    scope = {"$and": [{"source": source}, {"user_id": uid}]}

    ids = []
    embeddings = []
    documents = []
    metadatas = []

    for chunk in embedded_chunks:
        original_id = str(
            chunk.get("id")
            or hashlib.sha256(
                (chunk["source"] + chunk["text"]).encode()
            ).hexdigest()
        )
        chunk_uid = str(
            user_id if user_id is not None else chunk.get("user_id", "")
        )
        ids.append(hashlib.sha256(f"{chunk_uid}:{original_id}".encode()).hexdigest())
        embeddings.append(chunk["embedding"])
        documents.append(chunk["text"])
        metadatas.append(
            {
                "source": chunk["source"],
                "user_id": chunk_uid,
                "chunk_id": original_id,
            }
        )

    # Read the previous IDs first, then upsert the replacement set. If the
    # upsert fails, the old vectors remain available instead of being lost.
    previous = collection.get(where=scope, include=["metadatas"])
    previous_ids = previous.get("ids") or []

    collection.upsert(
        ids=ids,
        embeddings=embeddings,
        documents=documents,
        metadatas=metadatas,
    )

    stale_ids = [existing_id for existing_id in previous_ids if existing_id not in ids]
    if stale_ids:
        collection.delete(ids=stale_ids)


def list_documents(user_id: str | int | None = None):
    collection = get_collection()
    result = (
        collection.get(where={"user_id": str(user_id)}, include=["metadatas"])
        if user_id is not None
        else collection.get(include=["metadatas"])
    )
    counts = {}
    for metadata in result.get("metadatas") or []:
        source = metadata.get("source")
        if source:
            counts[source] = counts.get(source, 0) + 1
    return [
        {"id": source, "filename": source, "chunks_created": count}
        for source, count in sorted(counts.items())
    ]


def delete_document(filename: str, user_id: str | int):
    get_collection().delete(
        where={"$and": [{"source": filename}, {"user_id": str(user_id)}]}
    )
