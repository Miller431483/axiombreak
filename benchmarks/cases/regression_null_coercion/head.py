def extract_username(user_dict):
    """Refactored username extraction."""
    # Subtle regression: removed null-guard check! Crashes with AttributeError if user_dict is None
    return user_dict.get("username", "anonymous")
