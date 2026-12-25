"""The styles of the site: what a reader on a phone would notice first."""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "src/styles/custom.css").read_text()


def rules(selector):
    """The bodies of all rules whose selector list ends with this selector."""
    bare = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    return [body for heads, body in re.findall(r"([^{}]+)\{([^{}]*)\}", bare) if any(h.strip().endswith(selector) for h in heads.split(","))]


def test_a_wide_table_scrolls_and_is_never_cut_off():
    tables = rules(" table")
    assert tables, "custom.css has a rule for tables"
    for body in tables:
        assert not re.search(r"overflow(-x)?\s*:\s*(hidden|clip)", body), body
