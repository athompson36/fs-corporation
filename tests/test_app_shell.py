"""Plain-language app shell on the CEO desk and the phone (ADR-093)."""
from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

from company.service import DESK_HTML

ROOT = Path(__file__).resolve().parents[1]
HQ = ROOT / "assets" / "hq"
PHONE = ROOT / "companion" / "src" / "phone"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class AppShellTests(unittest.TestCase):
    def test_desk_loads_the_shell_after_the_existing_scripts(self):
        self.assertIn('href="/static/hq/app-shell.css"', DESK_HTML)
        order = [DESK_HTML.index(f'src="/static/hq/{name}"') for name in (
            "desk-features.js", "ota-ui.js", "app-shell.js", "app-pages.js", "app-money.js")]
        self.assertEqual(order, sorted(order))
        for name in ("app-shell.css", "app-shell.js", "app-pages.js", "app-money.js", "fonts/inter-latin.woff2"):
            self.assertTrue((HQ / name).is_file(), name)

    def test_every_detailed_page_shows_a_panel_that_exists(self):
        js = _read(HQ / "app-money.js")
        tools = js[js.index("Object.assign(tools, {"):js.index("function advanced()")]
        ids = [i for group in re.findall(r"\[('[^\]]+')\]", tools) for i in re.findall(r"'([^']+)'", group)]
        self.assertGreaterEqual(len(ids), 23)
        for required in ("repository-work", "office-metrics", "ota-updates-panel"):
            self.assertIn(required, ids)
        for panel in ids:
            self.assertIn(f'id="{panel}"', DESK_HTML)

    def test_loading_message_never_counts_as_the_page(self):
        js = _read(HQ / "app-shell.js")
        self.assertRegex(js, r"delete main\.dataset\.at;[^\n]*\n\s*main\.innerHTML = `[^`]*One moment")

    def test_desk_shell_has_no_outside_addresses_or_keys(self):
        for name in ("app-shell.js", "app-pages.js", "app-investments.js", "app-money.js"):
            js = _read(HQ / name)
            self.assertNotRegex(js, r"https?://(?!127\.0\.0\.1|localhost|www\.w3\.org)[a-z0-9.-]+/[^'\"` ]*\.js")
            self.assertNotRegex(js, r"\b(sk|ghp|AIza)[-_A-Za-z0-9]{20,}")

    def test_saved_links_to_the_earlier_desk_still_work(self):
        js = _read(HQ / "app-shell.js")
        sitemap = DESK_HTML[DESK_HTML.index('id="sidebar"'):]
        for anchor in set(re.findall(r'<a href="(#[a-z-]+)"', sitemap)):
            self.assertIn(f"'{anchor}': '", js)

    def test_staff_card_button_opens_the_person_page_outside_the_office(self):
        self.assertIn("global.openWorkerCard = (id) =>", _read(HQ / "app-pages.js"))

    def test_v043_boardroom_audio_wizard_kickoff_and_desktop_mode_integrated(self):
        css = _read(HQ / "app-shell.css")
        self.assertIn(".hq-3d-hud-panel:not(#meeting-panel)", css)
        self.assertIn("#meeting-panel:not([hidden])", css)
        self.assertIn("#hq-audio-popover:not([hidden])", css)
        pages = _read(HQ / "app-pages.js")
        self.assertIn("project_kickoff", pages)
        self.assertIn("meetings/decisions/", pages)
        self.assertIn("act: 'boardroom'", pages)
        self.assertIn("act: 'soundToggle'", pages)
        self.assertIn("act: 'wizard'", pages)
        self.assertIn("run-queued", pages)
        money = _read(HQ / "app-money.js")
        self.assertIn("local-desktop", money)
        self.assertIn("ota-updates-panel", money)

    def test_app_shell_js_passes_node_syntax_check(self):
        for name in ("app-shell.js", "app-pages.js", "app-investments.js", "app-money.js"):
            res = subprocess.run(
                ["node", "--check", str(HQ / name)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, f"node --check failed for {name}: {res.stderr}")

    def test_phone_keeps_every_detailed_panel(self):
        app = _read(ROOT / "companion" / "src" / "App.tsx")
        for tab in ("dashboard", "projects", "organization", "corporate", "workers",
                    "finance", "decisions", "inbox", "diagnostics", "settings"):
            self.assertIn(f'tab === "{tab}"', app)
        self.assertIn("<Phone", app)

    def test_phone_tells_signed_out_from_offline_and_handles_kickoffs(self):
        self.assertIn('startsWith("401")', _read(ROOT / "companion" / "src" / "App.tsx"))
        self.assertIn("This phone was signed out", _read(PHONE / "Phone.tsx"))
        self.assertIn("project_kickoff", _read(PHONE / "data.ts"))
        self.assertIn("decideMeetingKickoff", _read(PHONE / "Pages.tsx"))

    def test_audit_regressions_net_spend_task_count_audio_mount_and_sse_unload(self):
        pages = _read(HQ / "app-pages.js")
        phone_data = _read(PHONE / "data.ts")
        shell = _read(HQ / "app-shell.js")
        world = _read(HQ / "world-engine.js")
        css = _read(HQ / "app-shell.css")
        # Positive billed_adjustment_cents must be subtracted (never double-negated)
        self.assertNotIn("-Number(f.billed_adjustment_cents", pages)
        self.assertNotIn("-Number(f?.billed_adjustment_cents", phone_data)
        # Queued tasks already included in d.tasks must not be double-counted
        self.assertIn("queuedInTasks", pages)
        self.assertIn("queuedInTasks", phone_data)
        # Audio toolbar uses FSHqAudio.getState().muted and subscribes
        self.assertNotIn("FSHqAudio.isMuted", pages)
        self.assertIn("FSHqAudio.getState", pages)
        self.assertIn("FSHqAudio.subscribe", pages)
        # Dialog close only returns panels mounted inside the dialog, never page mounts like #hq-stage
        self.assertIn("function giveBack(scopeHost)", shell)
        self.assertIn("giveBack(host);", shell)
        # Browser tab close aborts SSE cleanly
        self.assertIn("window.addEventListener('pagehide', cleanupStream)", world)
        self.assertIn("window.addEventListener('beforeunload', cleanupStream)", world)
        # Programmatic h1 focus never shows legacy box-shadow ring
        self.assertIn("#fs-app h1:focus,#fs-app h1:focus-visible{outline:0;box-shadow:none}", css)


if __name__ == "__main__":
    unittest.main()
