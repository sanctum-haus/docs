"""Every <Fact name="..."> in a page is on the facts sheet. The build stops at an unknown one, after the merge."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KNOWN = re.compile(r"^\s*'([a-z_]+\.[a-z0-9_]+)':", re.MULTILINE)
USED = re.compile(r"""<Fact\s+name=["']([^"']+)["']|\bfact\(\s*["']([^"']+)["']""")


def test_each_fact_in_a_page_is_on_the_sheet() -> None:
    names = set(KNOWN.findall((ROOT / "src/lib/facts.mjs").read_text(encoding="utf-8")))
    assert "hub.price" in names, "the search no longer finds the names in facts.mjs"
    used = {}
    for page in sorted((ROOT / "src").rglob("*.mdx")) + sorted((ROOT / "src").rglob("*.astro")):
        for found in USED.finditer(page.read_text(encoding="utf-8")):
            used.setdefault(found[1] or found[2], page.relative_to(ROOT).as_posix())
    assert len(used) > 10, "the search no longer finds the names in the pages"
    assert {name: page for name, page in used.items() if name not in names} == {}
