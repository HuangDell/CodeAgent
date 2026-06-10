import re


def slugify_title(title):
    text = title.lower().strip()
    text = re.sub(r"[^a-z0-9\s]", "", text)
    text = re.sub(r"\s+", "-", text)
    return text.strip("-")
