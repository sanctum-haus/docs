#!/usr/bin/env python3
"""The user pages promise only what a new install does.

Each rule holds sentences that were on the site and that the download did not keep.
When a release makes one of them true, change the page and its rule in the same commit.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS = REPO_ROOT / "src" / "content" / "docs"

# The pages that a new user reads before and after the install.
USER_PAGES = (
    "src/content/docs/index.mdx",
    "src/content/docs/index-qc.mdx",
    "src/content/docs/qc.mdx",
    "src/content/docs/getting-started/*.mdx",
    "src/content/docs/qc/*.mdx",
    "src/content/docs/operations/backup-restore.mdx",
    "src/content/docs/operations/privacy.mdx",
    "src/content/docs/operations/security.mdx",
    "src/content/docs/operations/upgrade-path.mdx",
    "src/content/docs/guides/agents.mdx",
    "src/content/docs/architecture/sanctum-cli.mdx",
    "src/content/docs/reference/sanctum-cli.mdx",
    "src/content/docs/reference/sanctum-yaml.mdx",
    "src/components/*.astro",
    "src/pages/app.astro",
    "astro.config.mjs",
)

# name: (sentences that must not come back, what a new install does)
RULES = {
    "filter": (
        r"behind (?:a )?local PII|PII anonymization layer first|fully armed"
        r"|scrubbed from all external|proxy local qui anonymise|filtre local qui anonymise"
        r"|anonymisation locale des PII|PII filtrées|finds most personal data",
        "The privacy filter covers OpenRouter only. Claude and Gemini get the words as written.",
    ),
    "backup": (
        r"haus\.sanctum\.backup\b|daily backup (?:completes|lives|uses)|Automated daily backups"
        r"|backing up your life nightly|Forever, automatic|backup quotidien passe"
        r"|backup pis son canari roulent tu-seuls",
        "The daily backup starts after a yes. Its job is haus.sanctum.daily-backup.",
    ),
    "backup limits": (
        r"Nothing (?:repeats (?:it|the backup)|makes the second one) for you|There is no schedule yet"
        r"|\*\*No (?:schedule|cleaning)\.\*\*|command stops after 30 minutes|Rien le refait tu-seul"
        r"|starts from the defaults|with the same recipe counts too",
        "`sanctum backup schedule` repeats the backup, keeps the earlier options and removes only its own.",
    ),
    "second file": (
        r"which second file goes with it|Copy the address of the backup next to it|need both files"
        r"|Garde une copie de `~/\.sanctum/instance\.yaml`",
        "The file of `sanctum keys backup` also holds the address of the backup.",
    ),
    "certificates": (
        r"valid for 365 days|No command in this version renews them",
        "With the local engine, the certificates are renewed 30 days before the end.",
    ),
    "way back": (
        r"There is no undo command|cannot go back to an older one",
        "`sanctum haus rollback` takes the engine back.",
    ),
    "wizard": (
        r"take choice 2|prends le choix 2|say no to the Firewalla|dis non au pont Firewalla"
        r"|(?:says|asks for|dit) [\"«] ?Object Read & Write",
        "The wizard asks for an API key only, skips a Firewalla, and names the right R2 permission.",
    ),
    "local chat": (
        r"does not (?:reach|go to) the local model|se rend pas au modèle local|127\.0\.0\.1:8900",
        "`sanctum chat` asks the local model until the user gives a Claude or a Gemini key.",
    ),
    "messages": (
        r"nothing (?:writes to|pages|sends) you|Y t'écrit pas encore",
        "The daily backup shows a message on the screen when it needs the user.",
    ),
    "repair": (
        r"Self-healing at 2 AM|### Self-Healing Watchdog|Auto-guérison (?:à 2h|intégrée)",
        "macOS starts a crashed service again. sanctumd repairs nothing on a new install.",
    ),
    "post-quantum": (
        r"post-quantum (?:cryptography )?across the board|zero classical fallback",
        "Only the line from the router to the local model refuses a classical key exchange.",
    ),
    "macos": (
        r"macOS 27\.3|macOS 2[67] (?:or later|ou plus)",
        "The local model needs the macOS version in src/data/facts.yaml, and that is 15.",
    ),
    "app": (
        r"Touch ID dashboard / Holocron app|Pair every Apple screen in 60 seconds"
        r"|Jumelle chaque écran Apple en 60 secondes",
        "The Sanctum App cannot be downloaded.",
    ),
    "phone home": (
        r"phoning home to exactly nobody|No phone-home|Zero Cloud Telemetry|Zéro télémétrie cloud",
        "The installer and the version check call hive.sanctum.run. The privacy page has the list.",
    ),
    "login": (
        r"with no login and no manual unlock|reviennent sans login manuel",
        "The services are user agents: they start after the login.",
    ),
    "logs": (
        r"with bounded rotation|sanctum logs list|Nothing removes old l(?:ines|ogs)"
        r"|Rien efface les vieilles lignes|looks in another folder",
        "With the local engine, a .log file over 10 MB starts again. The option is `--list`.",
    ),
    "keys": (
        r"monthly rotation job|Secrets chiffrés en rotation|aes-256-cbc",
        "Nothing changes the keys on a schedule. The keys file uses AES-256-GCM.",
    ),
    "time": (
        r"(?:30|thirty)[- ]min(?:ute)?s? (?:Hub )?Quick Start|\(30 min\)|about (?:30|thirty) minutes"
        r"|Thirty minutes from now|environ 30 minutes|Total time: ~3-5 minutes",
        "The model is 5.5 to 20 GB. Nobody knows how long that takes on your line.",
    ),
    "hive": (
        r"Only after you join with an invitation",
        "The Mac sends its line first. Without an invitation, the server refuses it after that.",
    ),
    "usage log": (
        r"The file never leaves your Mac|never leaves the machine",
        "The operator recipe puts ~/.sanctum, with cli.jsonl in it, in the encrypted backup.",
    ),
    "firewalla": (
        r"network and screen-time commands|drop the hammer on screen-time"
        r"|Commands for a Firewalla that you own|Des commandes pour un Firewalla à toi",
        "The download does not start the bridge that talks to a Firewalla.",
    ),
    "home assistant": (
        r"talk to each other, to your Firewalla and to your Home Assistant"
        r"|engine does not (?:use it|work with (?:it|them)) yet|moteur s'en sert pas encore",
        "The engine sends its alerts through your Home Assistant. It does nothing else with it.",
    ),
    "subscription": (
        r"sanctum chat -p claude` is now \$0",
        "The program that uses a Claude subscription is not in the download.",
    ),
    "yoda": (
        r"\(/architecture/yoda-chat/\) has the pairing steps",
        "That page describes the maintainers' own haus. `sanctum yoda setup` has the steps.",
    ),
    "whole list": (
        r"lists every address|has the whole list|whole list is on",
        "The privacy page groups the addresses. It does not name each one.",
    ),
    "uninstall": (
        r"\b3 things stay",
        "The models, Node.js, the fonts, signal-cli and OpenClaw stay too.",
    ),
    "dry run": (
        r"list of files without a copy",
        "`backup run --dry-run` prints the folders and the size, not the names of the files.",
    ),
    "update": (
        r"or with a red panel",
        "When step 1 or 2 fails, the command stops with a red line and shows no panel.",
    ),
    "1 model": (
        r"all on the model of this Mac|same model on this Mac writes|share the same local model"
        r"|1 local model answers for|tous su le modèle de ton Mac|partagent le même modèle local",
        "With 64 GB of memory, the model for code writes the text of Qui-Gon.",
    ),
    "commands": (
        r"sanctum deadman \[status|sanctum bridge \"|sanctum node \[adopt\|status"
        r"|sanctum tailnet \[status|for the full 39|something is wrong or `-v`"
        r"|sanctum screen-time assign",
        "Version 1.0.24 does not have these commands.",
    ),
    "yes": (
        r"onboard --recipe family --yes",
        "With --yes, onboarding skips the copy of the key and the chapters You, Your AI and Your Network.",
    ),
    "demo": (
        r'data-cb-copy="sanctum gtm|<code>sanctum gtm'
        r"|test it on your own Apple Silicon|le tester su ton propre Mac",
        "`sanctum gtm` needs a program of the maintainers, and a new install has no Lean law to test.",
    ),
    "retention": (
        r"No command in this version applies it|has its own fixed numbers",
        "The daily backup keeps the numbers of cli.cloud_backup.retention.",
    ),
}


def user_pages() -> list[Path]:
    return sorted({p for pattern in USER_PAGES for p in REPO_ROOT.glob(pattern)})


class SiteSaysWhatShipsTests(unittest.TestCase):
    def assert_page_says(self, page: str, *facts: tuple[str, str]) -> None:
        text = (DOCS / page).read_text(encoding="utf-8")
        for words, reason in facts:
            with self.subTest(page=page, words=words):
                self.assertIn(words, text, reason)

    def test_no_user_page_makes_an_old_promise_again(self) -> None:
        texts = {p: p.read_text(encoding="utf-8").splitlines() for p in user_pages()}
        self.assertGreater(len(texts), 25, "the list of user pages is too short")
        for name, (pattern, truth) in RULES.items():
            with self.subTest(rule=name):
                hits = [
                    f"{p.relative_to(REPO_ROOT)}:{n}: {m.group(0)}"
                    for p, lines in texts.items()
                    for n, line in enumerate(lines, start=1)
                    for m in re.finditer(pattern, line, re.IGNORECASE)
                ]
                self.assertEqual(hits, [], f"{truth} Found: {hits}")

    def test_the_backup_key_is_told_where_the_backup_is_made(self) -> None:
        for page in (
            "getting-started/quick-start.mdx",
            "getting-started/installation.mdx",
            "getting-started/installation-family-pass.mdx",
            "operations/backup-restore.mdx",
            "operations/privacy.mdx",
            "qc/demarrage-rapide.mdx",
        ):
            with self.subTest(page=page):
                text = (DOCS / page).read_text(encoding="utf-8")
                self.assertIn("sanctum keys backup ", text)

    def test_the_privacy_page_names_each_thing_that_leaves(self) -> None:
        self.assert_page_says(
            "operations/privacy.mdx",
            ("cloud setup --backend github", "That copy of the dotfiles is not encrypted."),
            ("| `sanctum update`, ", "It asks for the list of the newest versions."),
            ("speed.cloudflare.com", "`sanctum net speedtest` uses it."),
            ("PyPI", "Homebrew gets the parts of the formula there."),
            ("Each Mac may join the Hive, and nobody joins without a yes.", "The Hive is open since December 26, 2026."),
            ("if you finished onboarding, and which command sent it", "Both are in the line."),
            ("For the first 10 Macs", "The public page shows more about those."),
            ("sanctum bug-report --no-open", "GitHub gets the text when the form opens."),
            ("`orbi-admin`", "Onboarding keeps the password of the router."),
            ("Home Assistant", "Its owner token is a file in ~/.sanctum/secrets."),
            ("`rclone.conf`", "The sign-in to Google Drive is in that file."),
        )

    def test_your_own_key_is_enough_for_chat_and_code(self) -> None:
        # sanctum_cli/commands/chat.py: the engine counts only when no key of the user is set up.
        for page, words in (
            ("getting-started/quick-start.mdx", "also work without the local model"),
            ("getting-started/installation.mdx", "work without the local engine"),
            ("getting-started/requirements.mdx", "do not need the local engine"),
            ("getting-started/troubleshooting.mdx", "`there is no model on this Mac yet`"),
            ("operations/privacy.mdx", "also work without the local engine"),
            ("qc/demarrage-rapide.mdx", "marchent aussi sans le modèle local"),
        ):
            text = (DOCS / page).read_text(encoding="utf-8")
            with self.subTest(page=page):
                self.assertIn(words, text)
                self.assertNotRegex(text, r"need the local engine too|veulent aussi le moteur local")

    def test_the_words_of_a_free_gemini_key(self) -> None:
        # https://aistudio.google.com/docs/terms, "Unpaid Services"
        for page, words in (
            ("getting-started/quick-start.mdx", "With a free Gemini key, Google can use your words"),
            ("operations/privacy.mdx", "With a free key, [Google can use your words]"),
            ("qc/demarrage-rapide.mdx", "Avec une clé Gemini gratis, Google peut prendre tes mots"),
        ):
            with self.subTest(page=page):
                self.assertIn(words, (DOCS / page).read_text(encoding="utf-8"))

    def test_onboarding_is_told_with_its_questions(self) -> None:
        for page, *words in (
            ("getting-started/quick-start.mdx", "phone number for alerts", "copy of your backup key"),
            ("getting-started/installation.mdx", "phone number for alerts", "copy of the backup key"),
            ("qc/demarrage-rapide.mdx", "numéro de téléphone pour les alertes", "copie de ta clé"),
        ):
            self.assert_page_says(page, *((w, "sanctum onboard asks for it.") for w in words))

    def test_the_wizard_is_told_with_what_each_answer_gives(self) -> None:
        # onboard.py: the subscription is offered only when a proxy answers on port 3456, and
        # nothing in the download listens there. The bridge for a Firewalla is not there either.
        for page, claude, home in (
            ("quick-start", "takes your own Anthropic API key", "alerts of the local engine to your phone"),
            ("installation", "takes your own Anthropic API key", "alerts of the local engine to your phone"),
            (
                "installation-family-pass",
                "takes your own Anthropic API key",
                "alerts of the local engine to your phone",
            ),
            ("../qc/demarrage-rapide", "prend ta propre clé API", "alertes du moteur local su ton cell"),
        ):
            self.assert_page_says(
                f"getting-started/{page}.mdx",
                (claude, "Without the API key, the wizard cannot turn Claude on."),
                (home, "That is all that the engine does with a Home Assistant."),
            )
        for page, words in (
            ("getting-started/quick-start.mdx", "A Firewalla is skipped"),
            ("getting-started/installation.mdx", "It skips a Firewalla"),
            ("qc/demarrage-rapide.mdx", "Pour un Firewalla, y'a pas de question"),
        ):
            self.assert_page_says(page, (words, "The bridge is not in the download."))

    def test_the_daily_backup_is_told_with_its_switch(self) -> None:
        for page in (
            "getting-started/quick-start.mdx",
            "getting-started/troubleshooting.mdx",
            "operations/backup-restore.mdx",
            "operations/upgrade-path.mdx",
            "qc/demarrage-rapide.mdx",
            "reference/sanctum-cli.mdx",
        ):
            self.assert_page_says(
                page, ("sanctum backup schedule --on", "After an update, nothing else starts it.")
            )
        for page in ("getting-started/troubleshooting.mdx", "operations/backup-restore.mdx"):
            self.assert_page_says(page, ("sanctum backup schedule --off", "This is the switch."))

    def test_the_reader_with_an_old_version_finds_the_way(self) -> None:
        # update.py of 1.0.22 ends before the new version runs. 1.0.21 and older look for a formula
        # that Homebrew does not have any more.
        for page in ("getting-started/troubleshooting.mdx", "operations/upgrade-path.mdx"):
            self.assert_page_says(
                page,
                ("`sanctum update` 2 times", "1 run brings only the new command line."),
                ("1.0.21 or older", "`sanctum update` stops there."),
            )

    def test_the_reader_sees_the_advice_before_the_installer_asks(self) -> None:
        # Question 4 of the installer starts the onboarding that the page explains further down.
        for page, words in (
            ("getting-started/quick-start.mdx", "Read that part before you say yes"),
            ("getting-started/installation-family-pass.mdx", "you read step 5"),
            ("qc/demarrage-rapide.mdx", "Lis c'te partie-là avant de dire oui"),
        ):
            self.assert_page_says(page, (words, "The advice for the wizard is in that step."))

    def test_the_bug_report_is_told_with_the_moment_that_github_gets_it(self) -> None:
        for page in (
            "getting-started/quick-start.mdx",
            "getting-started/first-run.mdx",
            "getting-started/troubleshooting.mdx",
            "qc/demarrage-rapide.mdx",
        ):
            self.assert_page_says(
                page, ("sanctum bug-report --no-open", "GitHub gets the text when the form opens.")
            )

    def test_the_yoda_page_says_what_to_run_on_your_own_mac(self) -> None:
        self.assert_page_says(
            "architecture/yoda-chat.mdx",
            ("sanctum yoda setup", "The page describes the maintainers' own haus."),
        )

    def test_the_backup_page_says_what_is_left_out_and_what_is_readable(self) -> None:
        self.assert_page_says(
            "operations/backup-restore.mdx",
            ("`node_modules`", "Each recipe skips some folder names, also in your Documents."),
            ("`build`", "Each recipe skips some folder names, also in your Documents."),
        )

    def test_the_reader_with_a_new_mac_needs_only_the_key_file(self) -> None:
        for page, words in (
            ("operations/backup-restore.mdx", "brings back the address of the backup"),
            ("getting-started/quick-start.mdx", "the address of your backup"),
            ("getting-started/installation-family-pass.mdx", "The address of the backup is in it too"),
            ("qc/demarrage-rapide.mdx", "la clé du backup, son adresse"),
        ):
            self.assert_page_says(page, (words, "`sanctum keys restore` puts the address back."))
        self.assert_page_says(
            "operations/backup-restore.mdx",
            ("your copy of `instance.yaml`", "A file of 1.0.22 or older has no address."),
        )

    def test_the_page_in_the_browser_is_told_with_the_way_out(self) -> None:
        # sanctum_cli/commands/ui_cmd.py: serve_forever() keeps the terminal busy.
        for page in (
            "getting-started/quick-start.mdx",
            "getting-started/installation-family-pass.mdx",
            "qc/demarrage-rapide.mdx",
        ):
            self.assert_page_says(page, ("Control-C", "`sanctum ui` holds the window until then."))

    def test_the_app_page_says_that_there_is_no_download(self) -> None:
        text = (REPO_ROOT / "src/pages/app.astro").read_text(encoding="utf-8")
        self.assertIn("You cannot download the app yet.", text)
        self.assertIn("L'app se télécharge pas encore.", text)

    def test_the_site_and_the_installer_name_the_same_macos(self) -> None:
        facts = (REPO_ROOT / "src/data/facts.yaml").read_text(encoding="utf-8")
        script = (REPO_ROOT / "public/install.sh").read_text(encoding="utf-8")
        site = re.search(r'^\s+macos:\s*"([\d.]+)"', facts, re.MULTILINE)
        installer = re.search(r'^BRAIN_MIN_MACOS="([\d.]+)"', script, re.MULTILINE)
        self.assertIsNotNone(site, "no brain.macos in src/data/facts.yaml")
        self.assertIsNotNone(installer, "no BRAIN_MIN_MACOS in public/install.sh")
        self.assertEqual(f"{site.group(1)}.0", installer.group(1))  # the page says 15, the script compares 15.0

    def test_the_site_and_the_installer_name_the_same_memory(self) -> None:
        facts = (REPO_ROOT / "src/data/facts.yaml").read_text(encoding="utf-8")
        script = (REPO_ROOT / "public/install.sh").read_text(encoding="utf-8")
        brain = facts.split("\nbrain:", 1)[1]
        site = re.search(r"^\s+memory_gb:\s*(\d+)", brain, re.MULTILINE)
        installer = re.search(r"^BRAIN_MIN_RAM_GB=(\d+)", script, re.MULTILINE)
        self.assertIsNotNone(site, "no brain.memory_gb in src/data/facts.yaml")
        self.assertIsNotNone(installer, "no BRAIN_MIN_RAM_GB in public/install.sh")
        self.assertEqual(site.group(1), installer.group(1))



class TheCounterShowsItsCode(unittest.TestCase):
    """The privacy page says that everybody can read the program of the counter."""

    def test_the_file_on_the_site_is_the_program_that_runs(self) -> None:
        root = Path(__file__).resolve().parent.parent
        program = (root / "workers/hive-pulse/src/index.js").read_bytes()
        shown = (root / "public/source/hive-pulse.txt").read_bytes()
        self.assertEqual(
            shown, program,
            "run: cp workers/hive-pulse/src/index.js public/source/hive-pulse.txt",
        )


if __name__ == "__main__":
    unittest.main()
