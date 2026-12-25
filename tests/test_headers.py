"""The pages run our own scripts only, and the privacy page says so."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_no_script_from_another_server_runs():
    text = (ROOT / "public/_headers").read_text(encoding="utf-8")
    # A second block with the same path would take the place of the first one.
    blocks = [b for b in re.split(r"\n(?=/)", text) if b.startswith("/*\n")]
    assert len(blocks) == 1
    policy = re.search(r"^\s+Content-Security-Policy: (.+)$", blocks[0], re.M)
    assert policy, "no policy for all pages"
    scripts = next(p.strip() for p in policy[1].split(";") if p.strip().startswith("script-src "))
    assert set(scripts.split()[1:]) == {"'self'", "'unsafe-inline'", "'wasm-unsafe-eval'"}


def test_the_privacy_page_speaks_about_the_website_too():
    page = (ROOT / "src/content/docs/operations/privacy.mdx").read_text(encoding="utf-8")
    assert "no visitor counter runs on its pages" in page
