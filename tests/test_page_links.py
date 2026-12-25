"""scripts/contrib-check.py, rule `page-link`: each link opens a page, seen as a browser sees it."""
import importlib.util
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("contrib_check", ROOT / "scripts" / "contrib-check.py")
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)


def errors(path: pathlib.Path) -> list[str]:
    report = check.Report()
    check.check_page_links(path, path.relative_to(check.ROOT), path.read_text(encoding="utf-8"), report)
    return report.errors


@pytest.fixture
def installation(tmp_path, monkeypatch):
    """A small site. The test writes its page /getting-started/installation/."""
    docs = tmp_path / "src/content/docs"
    pages = ("index", "agents/index", "agents/yoda", "getting-started/quick-start", "getting-started/installation")
    for name in [f"src/content/docs/{page}.mdx" for page in pages] + ["src/pages/app.astro", "public/install.sh"]:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).touch()
    (tmp_path / "public/_redirects").write_text("# moved\n/guides/old /agents/yoda/ 301\n")
    monkeypatch.setattr(check, "ROOT", tmp_path)
    monkeypatch.setattr(check, "DOCS", docs)
    check.site_addresses.cache_clear()
    yield docs / "getting-started/installation.mdx"
    check.site_addresses.cache_clear()


@pytest.mark.parametrize("link", [
    "/", "/agents/", "/agents/yoda/", "/agents/yoda", "/agents/yoda/#who", "/getting-started/quick-start/?a=b",
    "../quick-start/", "/app/", "/install.sh", "/guides/old/", "#a-heading", "https://example.org/x/", "mailto:a@b.c",
])
def test_a_link_that_works_is_no_error(installation, link):
    installation.write_text(f"[text]({link})")
    assert errors(installation) == []


@pytest.mark.parametrize(("link", "opens", "write"), [
    ("./quick-start/", "/getting-started/installation/quick-start/", "/getting-started/quick-start/"),
    ("./quick-start.mdx#start", "/getting-started/installation/quick-start.mdx/", "/getting-started/quick-start/"),
    ("../agents/yoda", "/getting-started/agents/yoda/", "/agents/yoda/"),
    ("/agents/qui-gon/", "/agents/qui-gon/", "the full address of a page, such as /agents/yoda/"),
    ("/Agents/yoda/", "/Agents/yoda/", "the full address of a page, such as /agents/yoda/"),
])
def test_a_dead_link_is_an_error_with_the_right_address(installation, link, opens, write):
    where = "src/content/docs/getting-started/installation.mdx"
    said = f"[page-link] '{link}' opens {opens} in a browser, and there is no such page — write {write}"
    for line, text in ((3, f"---\ntitle: x\nlink: {link}\n---"), (2, f"\n[`a`]({link})"), (1, f'<a href="{link}">')):
        installation.write_text(text)
        assert errors(installation) == [f"{where}:{line}: {said}"]


def test_code_and_pictures_are_no_links(installation):
    installation.write_text("```\n[a](./b/)\n```\n`[a](./b/)` ![a](./images/b.png) [![a](./images/b.png)](/agents/)")
    assert errors(installation) == []


def test_the_gate_of_the_site_asks_for_links(installation):
    installation.write_text("---\ntitle: a\ndescription: b\n---\n[a](./b/)")
    report = check.Report()
    check.check_page(installation, report)
    assert [e for e in report.errors if "[page-link] './b/'" in e]


def test_no_page_of_this_site_has_a_dead_link():
    assert [e for page in sorted(check.DOCS.rglob("*.mdx")) for e in errors(page)] == []
