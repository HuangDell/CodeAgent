import re


def build_toc(markdown, max_level=3):
    """Build a table of contents from markdown headings."""
    toc = []
    for line in markdown.splitlines():
        if not line.startswith("#"):
            continue
        level = len(line) - len(line.lstrip("#"))
        if level > max_level:
            continue
        title = line.lstrip("#").strip()
        toc.append({"level": level, "title": title, "slug": _slug(title)})
    return toc


def _slug(title):
    slug = re.sub(r"[^a-z0-9 ]+", "", title.lower())
    return "-".join(slug.split())
