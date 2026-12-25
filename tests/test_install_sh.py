"""Regression tests for public/install.sh on brand-new Apple Silicon Macs.

Covers the three fresh-Mac traps:
  1. `curl ... | bash` pipes stdin (! -t 0): Homebrew's installer must receive
     `/dev/tty` (or fail cleanly with 2-step instructions if truly headless).
  2. Node.js Foundation .pkg prefers `sudo installer -pkg ... -target /`
     (works over SSH and avoids 6-screen GUI prompts) before falling back to
     `open -W`.
  3. First-time Homebrew installs persist `brew shellenv` to ~/.zprofile and
     print the PATH reload hint for the current Terminal tab.
  4. Both `.sha256` sidecars stay in sync with `public/install.sh`.

And what the installer says and asks:
  5. A failed `brew update` or `brew upgrade` is shown and never called current.
  6. The Hive is joined only with an invitation, and the default answer is no.
  7. Node.js is a pinned version with a pinned SHA-256.
  8. On a macOS older than the model library, the default for the engine is no.
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import re
import signal
import stat
import subprocess

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
INSTALL_SH = REPO / "public" / "install.sh"
SHA256_FILE = REPO / "public" / "install.sh.sha256"
SHA256_TXT = REPO / "public" / "install.sh.sha256.txt"


def test_install_sh_syntax_and_sha256_sidecars() -> None:
    res = subprocess.run(["bash", "-n", str(INSTALL_SH)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr

    actual = hashlib.sha256(INSTALL_SH.read_bytes()).hexdigest()
    for sidecar in (SHA256_FILE, SHA256_TXT):
        text = sidecar.read_text(encoding="utf-8").strip()
        assert text == f"{actual}  install.sh", f"{sidecar.name} out of sync with install.sh"


def test_install_sh_rewires_tty_for_homebrew_and_node_pkg() -> None:
    src = INSTALL_SH.read_text(encoding="utf-8")
    assert "export HOMEBREW_NO_ASK=1" in src
    assert '/bin/bash -c "$BREW_INSTALL_SCRIPT" < /dev/tty' in src
    assert 'sudo installer -pkg "$PKG_PATH" -target / < /dev/tty' in src
    assert 'eval "$(/opt/homebrew/bin/brew shellenv)"' in src
    assert "beta_feedback.yml" in src
    assert "sysctl -n hw.memsize" in src
    assert "needs a dedicated Signal number)? %s[y/N]" in src
    assert "Do you have an invitation? %s[y/N]" in src
    assert "encrypted Cloudflare R2 backups (%ssanctum onboard --recipe family%s)? %s[y/N]" in src
    assert "exec sanctum ui < /dev/tty" in src


def test_install_sh_piped_headless_without_sudo_fails_with_clear_fallback(
    tmp_path: pathlib.Path,
) -> None:
    """When piped (`curl | bash`) with no TTY and no cached sudo, exit cleanly with 2-step hint."""
    stub_bin = tmp_path / "bin"
    stub_bin.mkdir()

    def _stub(name: str, body: str) -> None:
        p = stub_bin / name
        p.write_text("#!/bin/bash\n" + body + "\n", encoding="utf-8")
        p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    _stub("uname", 'if [ "$1" = "-s" ]; then echo Darwin; else echo arm64; fi')
    _stub("sw_vers", "echo 15.4")
    _stub("curl", 'echo "echo stub-homebrew"')
    _stub("sudo", "exit 1")

    # Hide any host brew binary by using a minimal PATH (stub_bin + /usr/bin + /bin)
    # and skip the /opt/homebrew fallback via an isolated copy only if /opt/homebrew/bin/brew exists.
    script_text = INSTALL_SH.read_text(encoding="utf-8")
    isolated = tmp_path / "install-isolated.sh"
    isolated.write_text(
        script_text.replace("/opt/homebrew/bin/brew", str(tmp_path / "missing-brew")).replace(
            "/usr/local/bin/brew", str(tmp_path / "missing-local-brew")
        ),
        encoding="utf-8",
    )

    env = {
        "HOME": str(tmp_path / "home"),
        "PATH": f"{stub_bin}:/usr/bin:/bin",
        "SANCTUM_NO_TELEMETRY": "1",
        "TERM": "dumb",
    }
    os.makedirs(env["HOME"], exist_ok=True)

    # start_new_session=True detaches controlling terminal so `/dev/tty` is unavailable,
    # while piping the script into bash simulates `curl ... | bash`.
    proc = subprocess.run(
        ["/bin/bash"],
        input=isolated.read_text(encoding="utf-8"),
        capture_output=True,
        text=True,
        env=env,
        start_new_session=True,
        timeout=15,
    )
    assert proc.returncode == 1
    combined = proc.stdout + proc.stderr
    assert "interactive Terminal" in combined
    assert "curl -fsSLO https://sanctum.run/install.sh && bash install.sh" in combined
    assert "beta_feedback.yml" in combined


def test_install_sh_pins_a_node_26_version_and_its_sha256() -> None:
    src = INSTALL_SH.read_text(encoding="utf-8")
    version = re.search(r'^NODE_VERSION="v(26)\.(\d+)\.(\d+)"$', src, re.M)
    digest = re.search(r'^NODE_PKG_SHA256="([0-9a-f]{64})"$', src, re.M)
    assert version and digest, "the version and the SHA-256 must be 2 constants in the script"
    # v26.15.0 is a security release. Nothing older may come back.
    assert (int(version[2]), int(version[3])) >= (15, 0)
    # The checksum must not come from the same download as the package.
    assert "SHASUMS_URL" not in src
    assert '[ "$ACTUAL_SHA" != "$NODE_PKG_SHA256" ]' in src


class Mac:
    """A pretend new Mac: stub commands, a temporary home and a real terminal."""

    PKG_BYTES = b"FAKE_NODE_PKG_BYTES"

    def __init__(
        self,
        tmp_path: pathlib.Path,
        *,
        macos: str = "27.3",
        ram_gb: int = 32,
        cli_installed: bool = False,
        brew_update_rc: int = 0,
        brew_upgrade_rc: int = 0,
        invite_env: str = "",
        pkg_bytes: bytes = PKG_BYTES,
    ) -> None:
        self.home = tmp_path / "home"
        self.home.mkdir()
        self.brew_dir = tmp_path / "opt-homebrew" / "bin"
        self.local_bin = tmp_path / "usr-local" / "bin"
        self.stubs = tmp_path / "stubs"
        self.stubs.mkdir()
        self.trace = tmp_path / "trace.log"
        self.trace.write_text("", encoding="utf-8")
        self.invite_env = invite_env

        self._stub(self.stubs / "uname", 'if [ "$1" = "-s" ]; then echo Darwin; else echo arm64; fi')
        self._stub(self.stubs / "sw_vers", f"echo {macos}")
        self._stub(self.stubs / "sysctl", f"echo {ram_gb * 1024**3}")
        self._stub(self.stubs / "xcode-select", "echo /Library/Developer/CommandLineTools")
        self._stub(
            self.stubs / "pkgutil",
            'echo "Status: signed by a developer certificate issued by Apple for distribution"\n'
            'echo "1. Developer ID Installer: Node.js Foundation (HX7739G8FX)"',
        )
        self._stub(
            self.stubs / "codesign",
            'if [ "$1" = "--verify" ]; then exit 0; fi\n'
            'echo "Authority=Developer ID Application: Node.js Foundation (HX7739G8FX)"\n'
            'echo "TeamIdentifier=HX7739G8FX"',
        )
        self._stub(
            self.stubs / "sudo",
            f'echo "SUDO tty=$([ -t 0 ] && echo YES || echo NO) args=$*" >> "{self.trace}"\n'
            f'if [ "$1" = "installer" ]; then\n'
            f'  mkdir -p "{self.local_bin}"\n'
            f'  printf "#!/bin/bash\\necho v26.15.1\\n" > "{self.local_bin}/node"\n'
            f'  chmod 755 "{self.local_bin}/node"\n'
            f"fi\nexit 0",
        )
        self._stub(
            self.stubs / "brew-body",
            f"""if [ "$1" = "shellenv" ]; then
  echo 'export PATH="{self.brew_dir}:$PATH"'
  exit 0
fi
echo "BREW no_ask=${{HOMEBREW_NO_ASK:-unset}} args=$*" >> "{self.trace}"
if [ "$1" = "--version" ]; then echo "Homebrew 7.0.0"; exit 0; fi
if [ "$1" = "update" ]; then
  [ {brew_update_rc} -eq 0 ] || echo "fatal: unable to access the tap: Could not resolve host" >&2
  exit {brew_update_rc}
fi
if [ "$1" = "upgrade" ]; then
  [ {brew_upgrade_rc} -eq 0 ] || echo "Error: Failed to download resource sanctum-cli" >&2
  exit {brew_upgrade_rc}
fi
if [ "$1" = "install" ]; then cp "{self.stubs}/sanctum-body" "{self.brew_dir}/sanctum"; fi
exit 0""",
        )
        self._stub(
            self.stubs / "sanctum-body",
            f"""if [ "$1" = "--version" ]; then echo "sanctum 1.0.10"; exit 0; fi
echo "SANCTUM_CALLED tty=$([ -t 0 ] && echo YES || echo NO) invite=${{SANCTUM_HIVE_INVITE:-none}} args=$*" >> "{self.trace}"
exit 0""",
        )
        pkg = tmp_path / "node.pkg.bytes"
        pkg.write_bytes(pkg_bytes)
        homebrew_installer = f"""
if ! [ -t 0 ]; then
  echo "FATAL: Homebrew stdin is NOT a TTY!" >&2
  exit 42
fi
echo "HOMEBREW_INSTALLER_TTY=YES" >> "{self.trace}"
mkdir -p "{self.brew_dir}"
cp "{self.stubs}/brew-body" "{self.brew_dir}/brew"
"""
        self._stub(
            self.stubs / "curl",
            f"""url="${{@: -1}}"
out=""
prev=""
for a in "$@"; do
  if [ "$prev" = "-o" ]; then out="$a"; fi
  prev="$a"
done
echo "CURL $url" >> "{self.trace}"
case "$url" in
  *Homebrew/install*)
    cat <<'HBEOF'
{homebrew_installer}
HBEOF
    ;;
  *SHASUMS256.txt)
    # Older installers read the checksum from here. Give them a matching one.
    name="node-$(echo "$url" | sed -e 's|.*/dist/||' -e 's|/.*||').pkg"
    printf "%s  %s\\n" "$(shasum -a 256 "{pkg}" | cut -d" " -f1)" "$name" > "$out"
    ;;
  *node-v*.pkg)
    cp "{pkg}" "$out"
    ;;
esac
exit 0""",
        )
        if cli_installed:
            self.brew_dir.mkdir(parents=True, exist_ok=True)
            for name in ("brew", "sanctum"):
                (self.brew_dir / name).write_bytes((self.stubs / f"{name}-body").read_bytes())
                (self.brew_dir / name).chmod(0o755)

    @staticmethod
    def _stub(path: pathlib.Path, body: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/bash\n" + body + "\n", encoding="utf-8")
        path.chmod(0o755)

    def run(self, answers: bytes) -> tuple[int, str, str]:
        """Pipe the installer into bash on a real terminal. Return code, screen, trace."""
        import fcntl
        import pty
        import select
        import termios
        import time

        src = INSTALL_SH.read_text(encoding="utf-8")
        # The pretend package has its own checksum: put that one in place of the pin.
        src = re.sub(
            r'^NODE_PKG_SHA256="[0-9a-f]{64}"$',
            f'NODE_PKG_SHA256="{hashlib.sha256(self.PKG_BYTES).hexdigest()}"',
            src,
            flags=re.M,
        )
        for name in ("brew", "node"):
            src = src.replace(f"/usr/local/bin/{name}", str(self.local_bin / name))
        src = src.replace("/opt/homebrew/bin/brew", str(self.brew_dir / "brew"))

        master_fd, slave_fd = pty.openpty()

        def _preexec() -> None:
            os.setsid()
            fcntl.ioctl(slave_fd, termios.TIOCSCTTY, 0)

        env = {
            "HOME": str(self.home),
            "PATH": f"{self.stubs}:/usr/bin:/bin",
            "SANCTUM_NO_TELEMETRY": "1",
            "TERM": "dumb",
        }
        if self.invite_env:
            env["SANCTUM_HIVE_INVITE"] = self.invite_env
        proc = subprocess.Popen(
            ["/bin/bash"],
            stdin=subprocess.PIPE,
            stdout=slave_fd,
            stderr=slave_fd,
            preexec_fn=_preexec,
            env=env,
            close_fds=True,
        )
        os.close(slave_fd)
        assert proc.stdin is not None
        proc.stdin.write(src.encode("utf-8"))
        proc.stdin.close()
        os.write(master_fd, answers)

        output = bytearray()
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            r, _, _ = select.select([master_fd], [], [], 0.2)
            if r:
                try:
                    chunk = os.read(master_fd, 4096)
                    if not chunk:
                        break
                    output.extend(chunk)
                except OSError:
                    break
            if proc.poll() is not None and not r:
                break
        os.close(master_fd)
        screen = output.decode("utf-8", errors="replace")
        try:
            rc = proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(timeout=5)
            pytest.fail(f"the installer still waits for an answer:\n{screen[-800:]}")
        return rc, screen, self.trace.read_text(encoding="utf-8")


ENTER_FIVE_TIMES = b"\n" * 5


def test_install_sh_piped_in_real_pty_installs_brew_and_node_and_asks_before_the_rest(
    tmp_path: pathlib.Path,
) -> None:
    """`curl | bash` on a new Mac in a real terminal, with Enter as the only answer."""
    mac = Mac(tmp_path)
    # Hive, haus, Yoda, onboard, dashboard: Enter takes each default.
    rc, screen, trace = mac.run(ENTER_FIVE_TIMES)

    assert rc == 0, screen[-1000:]
    assert "HOMEBREW_INSTALLER_TTY=YES" in trace
    assert "BREW no_ask=1 args=install sanctum-haus/sanctum/sanctum-cli" in trace
    assert "SUDO tty=YES args=installer -pkg" in trace
    assert "SANCTUM_CALLED tty=YES invite=none args=haus install" in trace
    assert "args=yoda setup" not in trace
    assert "args=onboard" not in trace
    assert "SANCTUM_CALLED tty=YES invite=none args=ui" in trace
    assert "~15 GB" in screen
    assert "brew shellenv" in (mac.home / ".zprofile").read_text(encoding="utf-8")


def test_install_sh_does_not_join_the_hive_without_an_invitation(tmp_path: pathlib.Path) -> None:
    """Enter means no. The server refuses a Mac without an invitation, so do not ask it."""
    _, screen, trace = Mac(tmp_path).run(ENTER_FIVE_TIMES)
    assert "Do you have an invitation?" in screen
    assert "args=hive join" not in trace


def test_install_sh_yes_without_a_code_joins_nothing(tmp_path: pathlib.Path) -> None:
    # Hive=y, code=Enter, haus=n, Yoda, onboard, dashboard=n
    _, screen, trace = Mac(tmp_path).run(b"y\n\nn\n\n\nn\n")
    assert "args=hive join" not in trace
    assert "Nothing was sent." in screen


def test_install_sh_joins_the_hive_with_an_invitation(tmp_path: pathlib.Path) -> None:
    _, _, trace = Mac(tmp_path).run(b"y\nABCDEF-123456\nn\n\n\nn\n")
    assert "SANCTUM_CALLED tty=YES invite=ABCDEF-123456 args=hive join" in trace


def test_install_sh_invitation_from_the_environment_still_works(tmp_path: pathlib.Path) -> None:
    mac = Mac(tmp_path, invite_env="ABCDEF-123456")
    # Hive=Enter (the default is yes here), haus=n, Yoda, onboard, dashboard=n
    _, _, trace = mac.run(b"\nn\n\n\nn\n")
    assert "SANCTUM_CALLED tty=YES invite=ABCDEF-123456 args=hive join" in trace


@pytest.mark.parametrize(
    ("update_rc", "upgrade_rc", "said"),
    [
        (0, 1, "Error: Failed to download resource sanctum-cli"),
        (1, 0, "Could not resolve host"),
    ],
)
def test_install_sh_shows_a_failed_brew_upgrade(
    tmp_path: pathlib.Path, update_rc: int, upgrade_rc: int, said: str
) -> None:
    mac = Mac(tmp_path, cli_installed=True, brew_update_rc=update_rc, brew_upgrade_rc=upgrade_rc)
    rc, screen, trace = mac.run(b"n\nn\nn\nn\nn\n")
    assert rc == 0, screen[-1000:]
    assert "args=update" in trace
    assert "sanctum-cli current" not in screen
    assert "The update failed. This Mac still has sanctum 1.0.10." in screen
    assert said in screen
    assert "Try again: brew update && brew upgrade sanctum-haus/sanctum/sanctum-cli" in screen


def test_install_sh_calls_a_good_upgrade_current(tmp_path: pathlib.Path) -> None:
    _, screen, _ = Mac(tmp_path, cli_installed=True).run(b"n\nn\nn\nn\nn\n")
    assert "sanctum-cli current (sanctum 1.0.10)" in screen
    assert "The update failed" not in screen


def test_install_sh_stops_when_the_node_package_has_another_sha256(tmp_path: pathlib.Path) -> None:
    rc, screen, trace = Mac(tmp_path, pkg_bytes=b"NOT_THE_PACKAGE").run(ENTER_FIVE_TIMES)
    assert rc == 1
    assert "SHA-256 mismatch for node-v26" in screen
    assert "args=installer" not in trace


@pytest.mark.parametrize("macos", ["13.7", "14.8.2"])
def test_install_sh_engine_default_is_no_on_an_older_macos(
    tmp_path: pathlib.Path, macos: str
) -> None:
    """The model library needs macOS 15. Enter must not start a 15 GB download."""
    _, screen, trace = Mac(tmp_path, macos=macos).run(ENTER_FIVE_TIMES)
    assert f"This Mac runs macOS {macos}." in screen
    assert "args=haus install" not in trace


@pytest.mark.parametrize("macos", ["15.0", "15.7.3", "26.4", "27.3.1", "27.10", "28.0"])
def test_install_sh_engine_default_is_yes_from_macos_15(
    tmp_path: pathlib.Path, macos: str
) -> None:
    _, screen, trace = Mac(tmp_path, macos=macos).run(ENTER_FIVE_TIMES)
    assert "This Mac runs macOS" not in screen
    assert "args=haus install" in trace


@pytest.mark.parametrize(("ram_gb", "starts"), [(8, False), (16, True), (24, True), (0, True)])
def test_install_sh_engine_default_follows_the_memory(
    tmp_path: pathlib.Path, ram_gb: int, starts: bool
) -> None:
    """The script says that the model needs 16 GB. Enter must not start it on an 8 GB Mac.

    0 stands for a Mac that does not tell its memory: the default stays yes.
    """
    _, screen, trace = Mac(tmp_path, ram_gb=ram_gb).run(ENTER_FIVE_TIMES)
    assert ("args=haus install" in trace) is starts
    assert ("[y/N, the model needs 16 GB of memory]" in screen) is not starts
