"""End-to-end regression tests with invented inputs only."""
import argparse
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "creator-rsi"
EXAMPLE = ROOT / "examples" / "loop"
sys.path.insert(0, str(SKILL))
import review
import styles


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.groups = review.snapshots(EXAMPLE / "videos.csv")
        self.plans = review.check_plans(json.loads((EXAMPLE / "plans.json").read_text(encoding="utf-8")))
        self.key, self.videos = next(iter(self.groups.items()))

    def decisions(self):
        return review.review_plans(self.key, self.videos, self.plans)[1]

    def test_readme_example(self):
        actual = subprocess.check_output([sys.executable, str(SKILL / "review.py"),
                                          str(EXAMPLE / "videos.csv"), "--plans",
                                          str(EXAMPLE / "plans.json")], encoding="utf-8")
        self.assertEqual(actual, (EXAMPLE / "review.md").read_text(encoding="utf-8"))
        self.assertIn("优先试「桌面布光」", actual)
        self.assertIn("暂停沿用", actual)
        self.assertIn("优先试「声音处理」", review.report(self.groups, self.plans, "每千播放新增关注"))

    def test_primary_and_secondary_metrics_change_advice(self):
        def result():
            return self.decisions()["桌面布光"]["show-result"][0][0]
        self.assertIn("暂停", result())
        self.videos["A3"]["完播率"] = 25
        self.assertIn("本次达标", result())
        self.videos["A3"]["2秒跳出率"] = 44
        self.assertIn("主指标未达标", result())

    def test_no_verdict_without_adoption_or_suitable_controls(self):
        r = self.videos["A3"]
        for field, value in [("已执行", "否"), ("已执行", ""), ("完播率", None), ("时长秒", 60),
                             ("方向", "另一个方向"), ("发布时间", self.videos["A2"]["发布时间"])]:
            with self.subTest(field=field, value=value):
                original, r[field] = r[field], value
                self.assertEqual(self.decisions(), {})
                r[field] = original
        del self.videos["A1"]
        self.assertEqual(self.decisions(), {})

    def test_unobserved_outcomes_are_excluded(self):
        self.plans[0]["登记时间"] = "2026-04-10T10:00:00+08:00"
        self.assertFalse(self.decisions())
        for other in [("其他", "示例账号", 72), ("演示站", "其他", 72), ("演示站", "示例账号", 24)]:
            self.assertFalse(review.review_plans(other, self.videos, self.plans)[1])
        self.assertFalse(any("A3" in line for line in review.diagnose(self.videos["A2"], self.videos.values())))

    def test_failed_repeat_cannot_be_ignored(self):
        self.videos["A4"] = dict(self.videos["A3"], 作品ID="A4", 完播率=30,
                                 发布时间=review.stamp("2026-05-02T10:00:00+08:00"))
        self.assertIn("结果不一致", review.report(self.groups, self.plans, "播放量"))

    def test_question_reuse_and_tied_topics(self):
        self.videos["A1"]["标题"] = self.videos["A3"]["观众问题"]
        self.videos["B1"]["播放量"] = 12500
        self.videos["B2"]["播放量"] = 12500
        output = review.report(self.groups, [], "播放量")
        self.assertEqual(output.count("优先试"), 2)
        self.assertNotIn("备选题「怎么保留桌面上的光斑？", output)
        self.assertIn("备选题「怎么拍出黑背景？", output)
        self.assertIn("缺同组建议记录", output)

    def test_singleton_and_missing_values(self):
        single = [self.videos["A1"]]
        self.assertIn("暂不推荐", "".join(review.recommend(single, "播放量", {})))
        single[0]["完播率"] = None
        self.assertIn("无法按此目标推荐", "".join(review.recommend(single, "完播率", {})))

    def test_bom_percent_zero_views_and_duplicate_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "videos.csv"
            lines = (EXAMPLE / "videos.csv").read_text(encoding="utf-8").splitlines()
            first = lines[1].replace("12500,46%,29%,25", "0,0%,,0")
            file.write_text(lines[0] + "\n" + first, encoding="utf-8-sig")
            row = review.snapshots(file)[self.key]["A1"]
            self.assertEqual(row["2秒跳出率"], 0)
            self.assertIsNone(row["完播率"])
            self.assertIsNone(row["每千播放新增关注"])
            second = first.replace(",A1,", ",X,")
            for other in [first, second.replace("0%", "101%"), second.replace("0%", "NaN"),
                          second.replace("+08:00", ""), second.replace(",6,", ",50,")]:
                with self.subTest(row=other):
                    file.write_text("\n".join([lines[0], first, other]), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        review.snapshots(file)

    def test_malformed_plans_rejected(self):
        for change in [dict(至少改善=0), dict(对照作品=["A1", "A1"]), dict(指标="完播率")]:
            with self.assertRaises(ValueError):
                review.check_plans([{**self.plans[0], **change}])
        with self.assertRaises(ValueError):
            review.check_plans(self.plans * 2)


class StyleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.args = argparse.Namespace(id="cut", title="前后对比", tags=["转场"],
                                       note="<script>alert(1)</script>", source=None, tutorial=None)

    def test_add_edit_find_and_rebuild(self):
        with redirect_stdout(io.StringIO()):
            styles.save(self.folder, self.args)
            styles.build(self.folder)
            note = self.folder / "cut" / "style.md"
            original = note.read_bytes()
            with self.assertRaises(FileExistsError):
                styles.save(self.folder, self.args)
            self.assertEqual(note.read_bytes(), original)
            with note.open("a", encoding="utf-8") as f:
                f.write("\n![3 秒](3.jpg)\n")
            with self.assertRaises(ValueError):
                styles.build(self.folder)
            (note.parent / "3.jpg").touch()
            styles.build(self.folder)
            page = (self.folder / "index.html").read_text(encoding="utf-8")
            self.assertIn("cut/3.jpg", page)
            self.assertNotIn("<script>alert", page)
            output = subprocess.check_output([sys.executable, str(SKILL / "styles.py"),
                                              "--library", str(self.folder), "find", "转场"], encoding="utf-8")
            self.assertIn("cut", output)

    def test_duplicate_and_signed_sources_not_saved(self):
        with redirect_stdout(io.StringIO()):
            self.args.source = "https://example.org/clip"
            styles.save(self.folder, self.args)
            self.args.id = "other"
            for address in [self.args.source, "https://example.org/?token=private", "file:///demo"]:
                self.args.source = address
                with self.assertRaises(ValueError):
                    styles.save(self.folder, self.args)
            self.assertFalse((self.folder / "other").exists())

    def test_existing_index_is_preserved(self):
        path = self.folder / "index.html"
        path.write_text("keep", encoding="utf-8")
        with self.assertRaises(ValueError):
            styles.build(self.folder)
        self.assertEqual(path.read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
