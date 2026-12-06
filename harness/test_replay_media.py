import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from harness.replay_overlay import write_overlay
from harness.replay_upload import upload_replay


class ReplayMediaTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.result = {
            "schema": "atl-result/0",
            "duration": {"ticks": 50, "time_limit_ticks": 75},
            "sides": {"a": {"remaining_permille": 500}, "b": {"remaining_permille": 750}},
        }
        self.telemetry = {"schema": "atl-strength/1", "samples": [
            {"tick": 0, "remaining_permille": {"a": 1000, "b": 1000}},
            {"tick": 25, "remaining_permille": {"a": 750, "b": 900}},
            {"tick": 50, "remaining_permille": {"a": 500, "b": 750}},
        ]}

    def test_overlay_tracks_model_labels_timer_and_strength(self):
        file = self.directory / "overlay.ass"
        write_overlay(self.result, self.telemetry, {"a": "Model One", "b": "Model Two"}, file)
        output = file.read_text(encoding="utf-8")
        self.assertIn("Model One", output)
        self.assertIn("Model Two", output)
        self.assertIn("0:00:01.00,0:00:02.00", output)
        self.assertIn("00:02", output)
        self.assertIn("l 200 0 200 13", output)

    def test_overlay_rejects_missing_final_telemetry(self):
        self.telemetry["samples"].pop()
        with self.assertRaisesRegex(ValueError, "match the result"):
            write_overlay(self.result, self.telemetry, {"a": "First", "b": "Second"}, self.directory / "overlay.ass")

    def test_upload_streams_video_and_refuses_redirects(self):
        file = self.directory / "replay.mp4"
        file.write_bytes(b"test video")
        with patch("harness.replay_upload.http.client.HTTPSConnection") as connect:
            client = connect.return_value
            response = client.getresponse.return_value.__enter__.return_value
            response.status = 200
            client.request.side_effect = lambda method, path, body, headers: self.assertEqual(body.read(), b"test video")
            upload_replay(file, "https://storage.example/replay.mp4?signature=secret")
            args = client.request.call_args.args
            self.assertEqual(args[:2], ("PUT", "/replay.mp4?signature=secret"))
            self.assertEqual(args[3], {"Content-Type": "video/mp4", "Content-Length": "10"})
            client.close.assert_called_once()
            response.status = 307
            with self.assertRaisesRegex(RuntimeError, "HTTP 307"):
                upload_replay(file, "https://storage.example/replay.mp4?signature=secret")
            self.assertEqual(connect.call_count, 2)
