from markdown_toc import build_toc


def test_builds_basic_toc_entries():
    markdown = "# Title\n\n## Install Guide\n\n### Usage API\n"

    assert build_toc(markdown) == [
        {"level": 1, "title": "Title", "slug": "title"},
        {"level": 2, "title": "Install Guide", "slug": "install-guide"},
        {"level": 3, "title": "Usage API", "slug": "usage-api"},
    ]


def test_respects_max_level():
    markdown = "# Title\n## Include\n### Skip\n"

    assert build_toc(markdown, max_level=2) == [
        {"level": 1, "title": "Title", "slug": "title"},
        {"level": 2, "title": "Include", "slug": "include"},
    ]


def test_disambiguates_duplicate_headings():
    markdown = "# API\n## API\n"

    assert build_toc(markdown) == [
        {"level": 1, "title": "API", "slug": "api"},
        {"level": 2, "title": "API", "slug": "api-2"},
    ]
