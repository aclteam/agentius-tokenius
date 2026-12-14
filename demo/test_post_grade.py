import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import post_grade as pg


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = pg.main(args)
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


class BuildTests(unittest.TestCase):
    def cmd(self, **kw):
        base = dict(preset="gritty", letterbox=False, fade_in=0, fade_out=0, music=None, music_volume=0.6,
                    duration=20.0, has_source_audio=False)
        base.update(kw)
        return pg.build_command(Path("in.mp4"), Path("out.mp4"), **base)

    def test_timing_preserved(self):
        c = self.cmd(fade_out=1)
        self.assertEqual(c[c.index("-fps_mode") + 1], "passthrough")
        for bad in ("-r", "-t", "-ss", "-to", "-shortest"):
            self.assertNotIn(bad, c)
        graph = c[c.index("-filter_complex") + 1]
        for bad in ("setpts", "fps=", "trim", "tpad"):
            self.assertNotIn(bad, graph)

    def test_presets(self):
        self.assertIn("noise", self.cmd()[self.cmd().index("-filter_complex") + 1])
        clean = self.cmd(preset="clean")
        g = clean[clean.index("-filter_complex") + 1]
        self.assertNotIn("noise", g)
        self.assertNotIn("gblur", g)
        self.assertIn("gblur", self.cmd()[self.cmd().index("-filter_complex") + 1])

    def test_letterbox_bar_even_and_keeps_size(self):
        self.assertEqual(pg.letterbox_bar(720), 92)
        g = self.cmd(letterbox=True)
        self.assertIn("drawbox=x=0:y=0:w=iw:h=92", g[g.index("-filter_complex") + 1])

    def test_fades(self):
        g = self.cmd(fade_in=1.5, fade_out=2)
        graph = g[g.index("-filter_complex") + 1]
        self.assertIn("fade=t=in:st=0:d=1.5", graph)
        self.assertIn("fade=t=out:st=18.000:d=2", graph)

    def test_music_without_source_audio(self):
        c = self.cmd(music=Path("m.mp3"))
        graph = c[c.index("-filter_complex") + 1]
        self.assertIn("m.mp3", c)
        self.assertIn("atrim=0:20.000", graph)
        self.assertNotIn("sidechaincompress", graph)
        self.assertIn("[a]", c)

    def test_music_ducks_under_source_audio(self):
        c = self.cmd(music=Path("m.mp3"), has_source_audio=True)
        self.assertIn("sidechaincompress", c[c.index("-filter_complex") + 1])

    def test_no_music_copies_source_audio(self):
        c = self.cmd(has_source_audio=True)
        self.assertIn("0:a", c)
        self.assertEqual(c[c.index("-c:a") + 1], "copy")


class CliTests(unittest.TestCase):
    def test_dry_run_prints_and_does_not_spawn(self):
        with mock.patch.object(pg.subprocess, "run") as m:
            code, out, _ = run(["a.mp4", "b.mp4", "--dry-run", "--duration", "12", "--preset", "clean"])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("ffmpeg "))
        m.assert_not_called()

    def test_letterbox_with_overlay_refused(self):
        code, _, err = run(["a.mp4", "b.mp4", "--letterbox", "--has-overlay", "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("HUD", err)

    def test_same_file_refused(self):
        self.assertEqual(run(["a.mp4", "a.mp4", "--dry-run"])[0], 2)

    def test_fades_longer_than_video(self):
        self.assertEqual(run(["a.mp4", "b.mp4", "--dry-run", "--duration", "3", "--fade-in", "2", "--fade-out", "2"])[0], 2)

    def test_missing_music_refused(self):
        self.assertEqual(run(["a.mp4", "b.mp4", "--music", "/nonexistent/x.mp3"])[0], 2)

    def test_real_run_uses_partial_then_renames(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d, "in.mp4"), Path(d, "out.mp4")
            src.write_bytes(b"x")

            def fake_run(cmd, **kw):
                Path(cmd[-1]).write_bytes(b"video")
                return subprocess.CompletedProcess(cmd, 0)

            with mock.patch.object(pg.shutil, "which", return_value="/bin/x"), \
                 mock.patch.object(pg, "probe", return_value={"duration": 5.0, "height": 720, "audio": False}), \
                 mock.patch.object(pg.subprocess, "run", side_effect=fake_run) as m:
                code, _, _ = run([str(src), str(dst)])
            self.assertEqual(code, 0)
            self.assertEqual(dst.read_bytes(), b"video")
            self.assertFalse(Path(d, "out.mp4.partial.mp4").exists())
            m.assert_called_once()

    def test_failure_cleans_partial(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d, "in.mp4"), Path(d, "out.mp4")
            src.write_bytes(b"x")

            def boom(cmd, **kw):
                Path(cmd[-1]).write_bytes(b"half")
                raise subprocess.CalledProcessError(1, cmd)

            with mock.patch.object(pg.shutil, "which", return_value="/bin/x"), \
                 mock.patch.object(pg, "probe", return_value={"duration": 5.0, "height": 720, "audio": False}), \
                 mock.patch.object(pg.subprocess, "run", side_effect=boom):
                code, _, _ = run([str(src), str(dst)])
            self.assertEqual(code, 1)
            self.assertEqual(list(Path(d).glob("out*")), [])


if __name__ == "__main__":
    unittest.main()
