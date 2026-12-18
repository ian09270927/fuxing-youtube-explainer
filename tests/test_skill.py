"""Offline safeguards. Run from the repository root with python -m unittest discover -s tests."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import install

sys.path.insert(0, str(ROOT / install.NAME / "scripts"))
import publish
import start
import voice

FIRST = "a" * 11
SECOND = "b" * 11
CHANNEL = "UC" + "x" * 22
OTHER = "UC" + "y" * 22


class Sources(unittest.TestCase):
    def test_normalize_and_remove_tracking(self):
        watch = "https://www.youtube.com/watch?v=" + FIRST
        for url in (
            "https://youtu.be/" + FIRST + "?si=example",
            watch + "&list=example&t=50",
            "https://www.youtube.com/shorts/" + FIRST,
            f"[{watch}](https://youtu.be/{FIRST})",
        ):
            with self.subTest(url=url):
                self.assertEqual(start.canonical(url), watch)

    def test_reject_ambiguous_and_unknown_links(self):
        for url in (
            f"[https://youtu.be/{FIRST}](https://youtu.be/{SECOND})",
            f"https://www.youtube.com/watch?v={FIRST}&v={SECOND}",
            "https://www.youtube.com/playlist?list=example",
            "https://www.youtube.com.example.org/watch?v=" + FIRST,
            "https://example.org@youtube.com/watch?v=" + FIRST,
            "http://youtu.be/" + FIRST,
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                start.canonical(url)


class LocalFiles(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.project = self.root / "學生自用"

    def test_installer_copies_only_manifest_and_preserves_existing_files(self):
        target = self.root / "skills"
        with redirect_stdout(StringIO()):
            install.install(target)
        skill = target / install.NAME
        found = {p.relative_to(skill).as_posix() for p in skill.rglob("*") if p.is_file()}
        self.assertEqual(found, set(install.FILES))
        for rel in found:
            self.assertEqual((skill / rel).read_bytes(), (ROOT / install.NAME / rel).read_bytes())
        modified = skill / "SKILL.md"
        modified.write_text("student edit", encoding="utf-8")
        with self.assertRaises(ValueError):
            install.install(target)
        self.assertEqual(modified.read_text("utf-8"), "student edit")

    def test_new_project_has_no_account_and_cannot_overwrite(self):
        start.create(self.project)
        config = publish.read(self.project / "profile.json")
        for key in ("creator", "channel_name", "channel_id", "voice_name", "voice_id"):
            self.assertEqual(config[key], "")
        with self.assertRaises(ValueError):
            publish.profile(self.project)
        with self.assertRaises(FileExistsError):
            start.create(self.project)

    def test_practice_rejects_upload_and_paid_voice_without_network(self):
        start.create(self.project, practice=True)
        config = publish.read(self.project / "profile.json")
        config.update(channel_id=CHANNEL, channel_name="Demo", voice_id="demo", voice_name="Demo")
        start.save(self.project / "profile.json", config)
        (self.project / "scripts/long.txt").write_text("練習", encoding="utf-8")
        with self.assertRaises(ValueError):
            publish.profile(self.project)
        args = SimpleNamespace(project=self.project, kind="long", generate=True,
                               voices=False, confirm_voice="demo")
        with patch.object(voice, "request") as request, patch.object(
            voice.shutil, "which", return_value="ffmpeg"
        ), redirect_stdout(StringIO()):
            with self.assertRaises(ValueError):
                voice.run(args)
            request.assert_not_called()

    def test_missing_practice_flag_cannot_enable_billing(self):
        start.create(self.project)
        config = dict(voice_name="Demo", voice_id="demo")
        start.save(self.project / "profile.json", config)
        (self.project / "scripts/long.txt").write_text("測試", encoding="utf-8")
        args = SimpleNamespace(project=self.project, kind="long", generate=True,
                               voices=False, confirm_voice="demo")
        with patch.object(voice, "request") as request, patch.object(
            voice.shutil, "which", return_value="ffmpeg"
        ), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(ValueError, "未標示正式單集"):
                voice.run(args)
            request.assert_not_called()

    def test_voice_preview_stays_offline(self):
        start.create(self.project)
        (self.project / "scripts/short.txt").write_text("短片", encoding="utf-8")
        args = SimpleNamespace(project=self.project, kind="short", generate=False, voices=False)
        with patch.object(voice, "request") as request, redirect_stdout(StringIO()):
            voice.run(args)
            request.assert_not_called()
        self.assertFalse(any((self.project / "audio").iterdir()))


class ChannelChecks(unittest.TestCase):
    def test_name_and_id_must_both_match(self):
        expected = dict(channel_id=CHANNEL, channel_name="Demo")
        api = MagicMock()
        result = api.channels.return_value.list.return_value.execute
        for cid, name in ((OTHER, "Demo"), (CHANNEL, "Other"), (CHANNEL, "Demo")):
            result.return_value = {"items": [{
                "id": cid, "snippet": {"title": name},
                "contentDetails": {"relatedPlaylists": {"uploads": "uploads"}},
            }]}
            with self.subTest(cid=cid, name=name), redirect_stdout(StringIO()):
                if cid == CHANNEL and name == "Demo":
                    self.assertEqual(publish.channel_check(api, expected), "uploads")
                else:
                    with self.assertRaises(ValueError):
                        publish.channel_check(api, expected)

    def test_wrong_video_order_stops_before_remote_lookup(self):
        api = MagicMock()
        state = {"channel": CHANNEL, "long": {"id": FIRST}, "short": {"id": SECOND}}
        with self.assertRaises(ValueError):
            publish.inspect(api, {}, state, publish=True, confirmed=[SECOND, FIRST])
        self.assertEqual(api.mock_calls, [])

    def test_different_video_owner_fails_before_update(self):
        api = MagicMock()
        api.videos.return_value.list.return_value.execute.return_value = {
            "items": [{"snippet": {"channelId": OTHER}}]
        }
        with self.assertRaises(ValueError):
            publish.get_item(api, CHANNEL, FIRST)
        api.videos.return_value.update.assert_not_called()


if __name__ == "__main__":
    unittest.main()
