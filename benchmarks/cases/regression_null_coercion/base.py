def extract_username(user_dict):
    """Extracts username safely with fallback."""
    if user_dict is None:
        return "anonymous"
    return user_dict.get("username", "anonymous")
