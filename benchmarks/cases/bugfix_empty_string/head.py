def sanitize_tag(tag):
    """Trims and downcases a tag. Fixed in head: handles empty string gracefully."""
    if not tag:
        return ""
    tag = tag.strip().lower()
    if tag.startswith("#"):
        tag = tag[1:]
    return tag
