def sanitize_tag(tag):
    """Trims and downcases a tag. Buggy in base: crashes with IndexError on empty string."""
    tag = tag.strip().lower()
    # Bug in base: directly indexes tag[0] without checking len
    if tag[0] == "#":
        tag = tag[1:]
    return tag
