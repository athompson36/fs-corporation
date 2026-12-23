"""Regression tests for 3D Campus Audio Controls, Worker Action SFX & Multi-Voice Speech (ADR-092)."""
from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from company.core import Company
from company.service import create_app

ROOT = Path(__file__).resolve().parents[1]


class HqAudioAndVoicesTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "company.db"
        self.company = Company(str(self.db_path))
        self.token = "owner-audio-test-token"
        self.company.register_identity("human-ceo", "owner", self.token, ["*"])
        self.company.bootstrap_starter_workspace("human-ceo")
        self.client = TestClient(create_app(self.company, desktop_mode=True))

    def tearDown(self):
        self.company.close()
        self._tmp.cleanup()

    def test_desk_serves_audio_controls_and_hq_audio_bundle(self):
        desk = self.client.get("/desk")
        self.assertEqual(desk.status_code, 200)
        html = desk.text
        for marker in (
            'id="hq-audio-toggle"',
            'id="hq-audio-mixer-btn"',
            'id="hq-audio-popover"',
            'id="hq-sfx-enabled"',
            'id="hq-voice-enabled"',
            'id="hq-audio-volume"',
            'id="hq-audio-cast-list"',
            '/static/hq/hq-audio.js',
        ):
            self.assertIn(marker, html)

        js_resp = self.client.get("/static/hq/hq-audio.js")
        self.assertEqual(js_resp.status_code, 200)
        js_text = js_resp.text
        for symbol in (
            "FSHqAudio",
            "playEffect",
            "playForEvent",
            "registerEmployees",
            "getVoiceProfile",
            "speakEmployee",
            "toggleMuted",
            "footstep",
            "typing",
            "meeting_chime",
            "deliverable",
            "qc_pass",
            "hire_fanfare",
        ):
            self.assertIn(symbol, js_text)

    def test_audio_js_modules_pass_node_syntax_check(self):
        for rel in (
            "assets/hq/hq-audio.js",
            "assets/hq/world-3d.js",
            "assets/hq/world-engine.js",
            "assets/hq/boardroom.js",
        ):
            res = subprocess.run(
                ["node", "--check", str(ROOT / rel)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, f"node --check failed for {rel}: {res.stderr}")


if __name__ == "__main__":
    unittest.main()
