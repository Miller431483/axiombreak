def paginate(items, page_size=5):
    """Paginates a list into chunks of page_size."""
    # Subtle regression: range(0, len(items) - 1, page_size) drops the final page when len % page_size != 0
    # Also crashes when empty list is passed due to invalid index access
    if len(items) == 0:
        raise IndexError("Cannot paginate empty collection")
    return [items[i:i + page_size] for i in range(0, len(items) - 1, page_size)]
