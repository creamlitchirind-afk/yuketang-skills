# -*- coding: utf-8 -*-
"""D4 本地端到端测试：基线 -> 变化 -> 新基线无重复增量。仅用虚拟数据。"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

TRACK = os.path.dirname(os.path.abspath(__file__))
REPORT = os.path.join(TRACK, "report_xt.py")


def course(cid, title, status="进行中"):
    return {"clazzid": cid, "courseid": "course-" + cid, "cpi": "cpi-" + cid, "title": title, "status": status}


def state_v1():
    return {
        "courses": [course("c1", "课程甲"), course("c2", "课程乙"), course("c3", "课程丙")],
        "scan": {
            "c1": {
                "chapter": {"done": 1, "total": 3},
                "work": {
                    "progress": "0/1",
                    "rows": [{"t": "作业一", "s": "未交"}],
                    "unsub": ["作业一"],
                },
                "materials": {
                    "rows": [
                        {"dataId": "m1", "name": "课件.pdf", "size": "1KB", "folder": False},
                        {"dataId": "old", "name": "旧资料.docx", "size": "1KB", "folder": False},
                    ]
                },
                "study": {"task": [1, 3]},
            },
            "c2": {"work": {"rows": [], "unsub": []}, "materials": {"rows": []}},
            "c3": {"work": {"rows": [], "unsub": []}, "materials": {"rows": []}},
        },
        "scores": {
            "c1": {"task": [1, 3], "points": 1},
            "c2": {"task": [0, 0], "points": 0},
            "c3": {"task": [0, 0], "points": 0},
        },
    }


def state_v2():
    st = copy.deepcopy(state_v1())
    st["courses"][1]["status"] = "已结束"
    st["courses"] = [st["courses"][0], st["courses"][1], course("c4", "课程丁")]
    c1 = st["scan"]["c1"]
    c1["chapter"]["done"] = 2
    c1["study"]["task"] = [2, 3]
    c1["work"] = {
        "progress": "1/2",
        "rows": [{"t": "作业一", "s": "已完成"}, {"t": "作业三", "s": "未交"}],
        "unsub": ["作业三"],
    }
    c1["materials"]["rows"] = [
        {"dataId": "m1", "name": "课件.pdf", "size": "2KB", "folder": False},
        {"dataId": "m2", "name": "新增资料.docx", "size": "3KB", "folder": False},
    ]
    st["scores"]["c1"]["task"] = [2, 3]
    st["scan"]["c4"] = {"work": {"rows": [], "unsub": []}, "materials": {"rows": []}}
    st["scores"]["c4"] = {"task": [0, 0], "points": 0}
    return st


class ReportXtEndToEndTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="xt_d4_test_")
        self.base = self.tmp.name
        self.env = os.environ.copy()
        self.env["XT_WATCH_DIR"] = self.base
        self.env["PYTHONUTF8"] = "1"

    def tearDown(self):
        self.tmp.cleanup()

    def write_state(self, state):
        with open(os.path.join(self.base, "xt_state.json"), "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)

    def run_report(self, final=False):
        cmd = [sys.executable, REPORT]
        if final:
            cmd.append("--final")
        cp = subprocess.run(cmd, cwd=TRACK, env=self.env, text=True, encoding="utf-8",
                            capture_output=True, check=True)
        return cp.stdout

    def read_baseline(self):
        with open(os.path.join(self.base, "baseline_xt.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_baseline_changes_and_no_duplicate_alarm(self):
        self.write_state(state_v1())
        first = self.run_report(final=True)
        self.assertIn("首次基线", first)
        self.assertNotIn("新增课程：课程甲", first)
        baseline_1 = self.read_baseline()
        self.assertIn("courses", baseline_1)
        self.assertIn("materials", baseline_1["items"]["c1"])
        self.assertIn("work_rows", baseline_1["items"]["c1"])

        self.write_state(state_v2())
        baseline_before_preview = self.read_baseline()
        second = self.run_report(final=False)
        expected = [
            "新增课程：课程丁",
            "课程本次未出现：课程丙",
            "课程状态：课程乙（进行中→已结束）",
            "【课程甲】新增资料：新增资料.docx",
            "【课程甲】资料本次未出现：旧资料.docx",
            "【课程甲】资料变化：课件.pdf（大小 1KB→2KB）",
            "【课程甲】新增作业：作业三（未交）",
            "【课程甲】作业状态：作业一（未交→已完成）",
            "【课程甲】章节任务点：1/3→2/3",
        ]
        for text in expected:
            self.assertIn(text, second)
        self.assertEqual(self.read_baseline(), baseline_before_preview, "预览不得改写基线")

        self.run_report(final=True)
        third = self.run_report(final=False)
        self.assertIn("- 无变化", third)
        self.assertNotIn("新增资料：新增资料.docx", third)


if __name__ == "__main__":
    unittest.main(verbosity=2)
