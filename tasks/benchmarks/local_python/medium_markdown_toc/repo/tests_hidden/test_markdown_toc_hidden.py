from markdown_toc import build_toc


def test_ignores_headings_inside_fenced_code_blocks():
    markdown = """# Real

```python
# Not a heading
```

## Also Real
"""

    assert build_toc(markdown) == [
        {"level": 1, "title": "Real", "slug": "real"},
        {"level": 2, "title": "Also Real", "slug": "also-real"},
    ]


def test_disambiguates_duplicate_slugs():
    markdown = "# API!\n## API\n## API?\n"

    assert build_toc(markdown) == [
        {"level": 1, "title": "API!", "slug": "api"},
        {"level": 2, "title": "API", "slug": "api-2"},
        {"level": 2, "title": "API?", "slug": "api-3"},
    ]
