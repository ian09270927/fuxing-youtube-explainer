"""Offline tests for the weekly index. Every remote call stays in memory."""
import base64
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import weekly


CHANNEL = "UC" + "a" * 22
OTHER = "UC" + "b" * 22
LONG, SHORT, EXTRA = ("x" * 11, "y" * 11, "z" * 11)


def metadata(vid):
    return dict(id=vid, channel_id=CHANNEL, availability="public", title="教學 " + vid,
                duration=30 if vid == SHORT else 600, upload_date="20240101",
                live_status="not_live", description="private-notes")


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


class WeeklyTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.cfg = dict(episodes=str(self.root), channel=CHANNEL, owner="example",
                        owner_id=101, repo="sample", repo_id=102,
                        gh=str(self.root / "gh"), yt_dlp=str(self.root / "yt-dlp"))
        # Even an accidental miss of the mock must not launch gh or yt-dlp.
        guard = patch.object(weekly.sp, "run", side_effect=AssertionError("external command"))
        guard.start()
        self.addCleanup(guard.stop)

    def receipt(self, name="private-episode", pair=(LONG, SHORT), channel=CHANNEL,
                kind="release/state.json", practice=False):
        ep = self.root / name
        write_json(ep / "profile.json", {"practice": practice})
        write_json(ep / kind, {"channel": channel, "long": {"id": pair[0]},
                               "short": {"id": pair[1]}, "note": "private-notes"})
        return ep


class PairTests(WeeklyTest):
    def test_sources_only_read_expected_receipts(self):
        valid = self.receipt("valid", kind="release/public-pair.json")
        self.receipt("unrecognized", kind="drafts/state.json")
        self.receipt("wrong-owner", channel=OTHER)
        self.receipt("practice", practice=True)
        self.receipt("duplicate", pair=(LONG, LONG))
        self.receipt("bad-id", pair=(LONG, "bad/id"))
        self.assertEqual(list(weekly.sources(self.root, CHANNEL)), [(valid, (LONG, SHORT))])

    def test_legacy_receipts_require_processed_public_pair(self):
        ep = self.root / "episode"
        receipt = ep / "YouTube發布/公開驗證.json"
        rows = [{"id": v, "status": {"uploadStatus": "processed", "privacyStatus": "public"}}
                for v in (LONG, SHORT)]
        write_json(receipt, rows)
        self.assertEqual(list(weekly.sources(self.root, CHANNEL)), [(ep, (LONG, SHORT))])
        for key, value in [("uploadStatus", "uploaded"), ("privacyStatus", "unlisted")]:
            changed = dict(rows[1], status={**rows[1]["status"], key: value})
            write_json(receipt, [rows[0], changed])
            self.assertEqual(list(weekly.sources(self.root, CHANNEL)), [])

    def test_both_videos_must_be_public_and_owned(self):
        self.receipt()
        invalid = [{"channel_id": OTHER}, {"availability": "private"}, {"availability": "unlisted"},
                   {"availability": None}, {"id": EXTRA}, {"live_status": "is_live"},
                   {"live_status": "is_upcoming"}, {"duration": 0}, {"title": ""}]
        for vid in (LONG, SHORT):
            for change in invalid:
                with self.subTest(vid=vid, change=change):
                    def lookup(_, current):
                        return {**metadata(current), **(change if current == vid else {})}
                    self.assertEqual(weekly.update(self.cfg, weekly.HEADER, lookup),
                                     (weekly.HEADER, 0, 1))

    def test_unavailable_metadata_is_not_published(self):
        self.receipt()
        unavailable = Mock(side_effect=OSError("offline"))
        self.assertEqual(weekly.update(self.cfg, weekly.HEADER, unavailable), (weekly.HEADER, 0, 1))

    def test_no_duplicates_or_mixed_pairs(self):
        self.receipt("a")
        self.receipt("b")
        self.receipt("c", pair=(EXTRA, SHORT))
        lookup = Mock(side_effect=lambda _, vid: metadata(vid))
        doc, added, skipped = weekly.update(self.cfg, weekly.HEADER, lookup)
        self.assertEqual((added, skipped, lookup.call_count), (1, 1, 2))
        self.assertEqual(doc.count("<!-- pair "), 1)
        self.assertNotIn(EXTRA, doc)
        lookup.reset_mock()
        self.assertEqual(weekly.update(self.cfg, doc, lookup), (doc, 0, 1))
        lookup.assert_not_called()

    def test_only_aggregate_stats_and_escaped_titles_reach_markdown(self):
        ep = self.receipt()
        (ep / "out").mkdir()
        (ep / "out/long.csv").write_text(
            "成片起秒,成片迄秒,出處\n0,200,private-source\n200,600,private-source\n", encoding="utf-8-sig")
        (ep / "out/short.csv").write_text("成片起秒,成片迄秒\n0,1\n", encoding="utf-8")
        title = f"測試 [link](https://example.invalid/) @mention\n<!-- pair {EXTRA} {EXTRA} --> <div>"
        lookup = lambda _, vid: dict(metadata(vid), title=title)
        doc, count, _ = weekly.update(self.cfg, weekly.HEADER, lookup)
        self.assertEqual(count, 1)
        self.assertIn("測試", doc)
        self.assertIn("https://youtu.be/" + LONG, doc)
        self.assertIn("https://www.youtube.com/shorts/" + SHORT, doc)
        self.assertEqual(doc.count("<!-- pair "), 1)
        self.assertEqual(doc.count("剪輯表 2 段"), 1)
        self.assertIn("300.0 秒", doc)
        for unsafe in ("private-", "[link]", "@mention", "https://example", "<div>", "剪輯表 1 段"):
            self.assertNotIn(unsafe, doc)


class SyncTests(WeeklyTest):
    def setUp(self):
        super().setUp()
        self.receipt()
        self.auth = {"login": self.cfg["owner"], "id": self.cfg["owner_id"]}
        self.repo = dict(id=self.cfg["repo_id"], full_name="example/sample", default_branch="main",
                         visibility="public", archived=False, permissions={"push": True})
        self.doc = weekly.HEADER
        self.sha = "1" * 40
        self.writes = []
        self.conflict = self.mismatch = False
        fake = patch.object(weekly, "run", side_effect=self.remote)
        fake.start()
        self.addCleanup(fake.stop)

    def remote(self, command, *args, payload=None, **kwargs):
        if command == self.cfg["yt_dlp"]:
            self.assertIn("--skip-download", args)
            return metadata(args[-1].split("v=")[-1])
        self.assertEqual(command, self.cfg["gh"])
        self.assertEqual(args[:3], ("api", "--hostname", "github.com"))
        route = args[3:]
        repo = "repos/example/sample"
        url = repo + "/contents/cases/weekly.md"
        if route == ("user",):
            return self.auth
        if route == (repo,):
            return self.repo
        if route == (url + "?ref=main",):
            return dict(type="file", path="cases/weekly.md", encoding="base64", sha=self.sha,
                        content=base64.b64encode(self.doc.encode()).decode())
        self.assertEqual(route, ("--method", "PUT", url, "--input", "-"))
        body = json.loads(payload)
        self.writes.append(body)
        self.assertEqual(body["branch"], "main")
        if self.conflict:
            self.sha = "2" * 40
            self.doc = weekly.HEADER + "\nEdited remotely.\n"
        if body["sha"] != self.sha:
            raise ValueError("stale file")
        self.doc = base64.b64decode(body["content"]).decode()
        self.sha = "3" * 40
        if self.mismatch:
            self.doc += "\nDifferent content.\n"
        return {"content": {"path": "cases/weekly.md"}}

    def test_wrong_account_or_repo_never_writes(self):
        for target, field, value in [(self.auth, "id", -1), (self.auth, "login", "other"),
                                     (self.repo, "id", -2), (self.repo, "visibility", "private"),
                                     (self.repo, "default_branch", "other")]:
            with self.subTest(field=field, value=value), patch.dict(target, {field: value}):
                with self.assertRaises(ValueError):
                    weekly.sync(self.cfg, "apply")
                self.assertEqual(self.writes, [])

    def test_check_is_read_only_and_apply_is_idempotent(self):
        before = self.sha
        plan = weekly.sync(self.cfg, "check")
        self.assertEqual(plan["new_pairs"], 1)
        self.assertFalse(plan["changed"])
        self.assertEqual(self.writes, [])
        result = weekly.sync(self.cfg, "apply")
        self.assertTrue(result["changed"])
        self.assertEqual(self.writes[0]["sha"], before)
        self.assertEqual(result["index_sha256"], plan["index_sha256"])
        self.assertFalse(weekly.sync(self.cfg, "apply")["changed"])
        self.assertEqual(len(self.writes), 1)

    def test_preview_uses_local_receipts_and_never_overwrites(self):
        preview = self.root / "preview.md"
        # Refuse all GitHub calls, even a read for the account name.
        with patch.object(weekly, "run", side_effect=self.remote) as invoke:
            result = weekly.sync(self.cfg, "preview", preview)
            self.assertFalse(result["changed"])
            self.assertIn(LONG, preview.read_text(encoding="utf-8"))
            preview.write_text("student notes", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                weekly.sync(self.cfg, "preview", preview)
            self.assertEqual(preview.read_text(encoding="utf-8"), "student notes")
            self.assertTrue(all(call.args[0] == self.cfg["yt_dlp"] for call in invoke.call_args_list))

    def test_unknown_index_format_is_preserved(self):
        self.doc = "# 手寫課堂筆記\n"
        with self.assertRaises(ValueError):
            weekly.sync(self.cfg, "apply")
        self.assertEqual(self.writes, [])

    def test_concurrent_commit_preserves_remote_and_does_not_retry(self):
        self.conflict = True
        with self.assertRaises(ValueError):
            weekly.sync(self.cfg, "apply")
        self.assertEqual(len(self.writes), 1)
        self.assertIn("Edited remotely.", self.doc)
        self.assertNotIn(LONG, self.doc)

    def test_changed_readback_fails_verification(self):
        self.mismatch = True
        with self.assertRaises(ValueError):
            weekly.sync(self.cfg, "apply")
        self.assertEqual(len(self.writes), 1)


if __name__ == "__main__":
    unittest.main()
