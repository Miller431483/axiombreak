def paginate(items, page_size=5):
    """Paginates a list into chunks of page_size."""
    if not items:
        return []
    return [items[i:i + page_size] for i in range(0, len(items), page_size)]
