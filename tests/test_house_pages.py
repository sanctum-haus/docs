"""The pages about our own haus: they say so, and they name the jobs that run today.

On 2026-08-24 every job of the haus moved from com.sanctum.NAME to haus.sanctum.NAME. For 4 months
61 pages still said the old name, so each command on them failed. A name of the old kind is
allowed in 3 cases only: a dated field note, a record of that time, and a line of history below.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "src" / "content" / "docs"
OLD = re.compile(r"com\.sanctum(?:\.[A-Za-z0-9_-]+)*")

# Whole pages that record how it was at their date.
RECORDS = {
    "guides/gemma4-training.mdx",
    "operations/mbp-reboot-runbook.mdx",
    "operations/mtls-migration.mdx",
    "operations/operational-history.mdx",
    "operations/runtime-drift-audit.mdx",
    "reference/launchagents-audit.mdx",
}

# The satellite kept the old names: its 7 jobs really run under them.
SATELLITE = {
    "com.sanctum." + name
    for name in ("ahsoka-brain", "chalet-watchdog", "colima", "firewalla-bridge", "ha-doctor", "logtrim", "screen-time")
}

# Lines that tell of a job that is gone, under the name it had.
HISTORY = {
    "architecture/hybrid-sidecar.mdx": {"openclaw.docker-startup"},
    "architecture/kickstart-is-not-a-heal.mdx": {"evil"},
    "architecture/node-topology.mdx": {"claude-cli-proxy", "pressure-valve"},
    "architecture/port-summary.mdx": {"lmstudio-bridge"},
    "architecture/sanctum-mlx.mdx": {"coder-plain-bridge", "lmstudio-bridge", "mlx", "mlx-coder", "server-mlx"},
    "architecture/satellite-runtime.mdx": {"bootstrap", "heartbeat", "skills-sync", "upgrade-sentinel"},
    "architecture/services.mdx": {"dench", "dench-proxy", "ha-tunnel", "lmstudio-bridge", "mlx-coder"},
    "guides/home-assistant.mdx": {"openclaw.docker-startup", "orbstack-engine-autostart"},
    "operations/naming.mdx": {"screenCalendarHours"},
    "reference/launchagents-catalog.mdx": {
        "firewalla", "ha-tunnel", "idle-mlx", "lmstudio-bridge", "lmstudio-guardian", "network-control-tunnel", "xtts-server",
    },
}


def living_pages():
    for path in sorted(DOCS.rglob("*.mdx")):
        page = path.relative_to(DOCS).as_posix()
        if page not in RECORDS and not re.match(r"operations/20\d\d-", page):
            yield page, path.read_text(encoding="utf-8")


def old_names(page: str, text: str) -> list[str]:
    allowed = SATELLITE | {"com.sanctum." + name for name in HISTORY.get(page, ())}
    return [
        f"{page}:{number}: {name}"
        for number, line in enumerate(text.splitlines(), 1)
        for name in OLD.findall(line)
        if name.removesuffix(".plist") not in allowed
    ]


def test_no_living_page_names_a_job_by_its_old_name():
    found = [hit for page, text in living_pages() for hit in old_names(page, text)]
    assert not found, "write haus.sanctum.NAME:\n" + "\n".join(found)


def test_the_check_sees_an_old_name():
    line = "launchctl kickstart -k gui/$(id -u)/com.sanctum.proxyd"
    assert old_names("operations/verify.mdx", line) == ["operations/verify.mdx:1: com.sanctum.proxyd"]
    assert old_names("operations/verify.mdx", line.replace("com.", "haus.")) == []


def test_each_line_of_history_is_still_there():
    """An exception that nobody needs any more would hide the next mistake."""
    text = dict(living_pages())
    unused = [
        f"{page}: com.sanctum.{name}"
        for page, names in HISTORY.items()
        for name in names
        if not re.search(re.escape(f"com.sanctum.{name}") + r"(?![A-Za-z0-9_-])", text.get(page, ""))
    ]
    assert not unused, unused


def test_the_lists_of_the_haus_line_name_real_pages():
    """src/routeData.ts puts 1 line above the pages about our haus. A page that moves must move there too."""
    source = (ROOT / "src" / "routeData.ts").read_text(encoding="utf-8")
    ids = re.findall(r"^\t'([a-z0-9/-]+)',$", source, re.MULTILINE)
    assert len(ids) >= 15
    missing = [page for page in ids if not (DOCS / f"{page}.mdx").is_file()]
    assert not missing, missing
    assert "routeMiddleware: './src/routeData.ts'" in (ROOT / "astro.config.mjs").read_text(encoding="utf-8")


def test_the_line_leads_to_the_table():
    source = (ROOT / "src" / "routeData.ts").read_text(encoding="utf-8")
    assert "/getting-started/what-is-sanctum/#what-you-get-today-and-what-we-run" in source
    table = (DOCS / "getting-started" / "what-is-sanctum.mdx").read_text(encoding="utf-8")
    assert "\n## What you get today, and what we run\n" in table
