def retrieve_document_chunks(query: str) -> list[dict]:
    return [{"query": query, "content": "Synthetic local document result.", "read_only": True}]
