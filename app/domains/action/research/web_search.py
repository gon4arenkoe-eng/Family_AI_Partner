class WebSearchProvider:
    """Provider-agnostic boundary. Real provider binding is configured later."""

    def search(self, query: str) -> list[dict]:
        return [
            {
                "title": "synthetic research result",
                "snippet": f"Gate-safe result for: {query}",
                "source": "synthetic://phase6",
            }
        ]
