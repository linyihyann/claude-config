"""check_mutation_schedules.py 的測試：python -m unittest hooks/test_check_mutation_schedules.py

依據：firmware-workflow #17 的驗收條件。fetch 用假的 GitLab API 回應。
"""
import json
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_mutation_schedules as chk  # noqa: E402

TAIPEI = timezone(timedelta(hours=8))
NOW = datetime(2026, 11, 30, 9, 0, tzinfo=TAIPEI)


def schedule(active=True, description="每日 test:mutation", last_pipeline=None):
    """last_pipeline：GitLab 在排程回應裡附的、這個排程自己最近一次建出的 pipeline；沒跑過時是 None。"""
    return {"id": 5, "active": active, "description": description,
            "cron": "0 17 * * *", "next_run_at": "2026-11-30T17:03:00.000Z",
            "last_pipeline": last_pipeline}


def pipeline(status="success", created_at="2026-11-29T09:00:00.000Z", pid=100):
    return {"id": pid, "status": status, "created_at": created_at}


def job(status="success", name="test:mutation"):
    return {"name": name, "status": status}


def make_fetch(responses):
    """responses：{路徑裡的片段: 回應或 Exception}，依序比對。"""
    def fetch(path):
        for key, value in responses.items():
            if key in path:
                if isinstance(value, Exception):
                    raise value
                return value
        raise AssertionError("沒有預期這個路徑：" + path)
    return fetch


def run_one(sched, pipelines, jobs):
    """pipelines：[] 表示排程沒跑過；否則第一筆是排程的 last_pipeline。"""
    sched = dict(sched, last_pipeline=pipelines[0] if pipelines else None)
    fetch = make_fetch({"pipeline_schedules/5": sched, "/jobs": jobs})
    return chk.check_project("basestation", "Enni/proj", 5, fetch, NOW)


class MarkerTest(unittest.TestCase):
    def test_valid_marker_is_parsed(self):
        self.assertEqual(chk.parse_marker("[暫停 至 2026-12-15] 測試花太多時間"),
                         (datetime(2026, 12, 15).date(), "測試花太多時間"))

    def test_malformed_markers_are_none(self):
        for text in ["", "每日 job [暫停 至 2026-12-15] 原因",
                     "[暫停 至 2026-13-40] 原因", "[暫停 至 12-15] 原因",
                     "[暫停] 原因", "暫停 至 2026-12-15 原因"]:
            self.assertIsNone(chk.parse_marker(text), text)


class PausedScheduleTest(unittest.TestCase):
    def test_inactive_without_marker_alerts(self):
        result = run_one(schedule(active=False), [pipeline()], [job()])
        self.assertEqual(len(result["alerts"]), 1)
        self.assertIn("停用", result["alerts"][0])
        self.assertIn("沒有", result["alerts"][0])

    def test_inactive_with_malformed_marker_alerts_like_no_marker(self):
        result = run_one(schedule(active=False, description="[暫停 至 2026-13-40] 原因"),
                         [pipeline()], [job()])
        self.assertEqual(len(result["alerts"]), 1)
        self.assertIn("沒有", result["alerts"][0])

    def test_marker_valid_on_its_last_day(self):
        result = run_one(schedule(active=False, description="[暫停 至 2026-11-30] 測試太久"),
                         [pipeline()], [job()])
        self.assertEqual(result["alerts"], [])
        self.assertTrue(any("2026-11-30" in n and "測試太久" in n for n in result["notes"]))

    def test_marker_expired_the_day_after(self):
        result = run_one(schedule(active=False, description="[暫停 至 2026-11-29] 測試太久"),
                         [pipeline()], [job()])
        self.assertEqual(len(result["alerts"]), 1)
        self.assertIn("過期", result["alerts"][0])

    def test_long_reason_is_shortened_in_the_note(self):
        long_reason = "原因" * 30
        result = run_one(schedule(active=False, description=f"[暫停 至 2026-12-15] {long_reason}"),
                         [pipeline()], [job()])
        self.assertEqual(result["alerts"], [])
        self.assertTrue(any("…" in n and long_reason not in n for n in result["notes"]))

    def test_valid_marker_still_shows_last_pipeline_without_alert(self):
        result = run_one(schedule(active=False, description="[暫停 至 2026-12-15] 原因"),
                         [pipeline(status="canceled")], [job(status="canceled")])
        self.assertEqual(result["alerts"], [])
        self.assertTrue(any("canceled" in n for n in result["notes"]))


class ActiveScheduleTest(unittest.TestCase):
    def test_healthy_schedule_has_no_alert_and_shows_status(self):
        result = run_one(schedule(), [pipeline(created_at="2026-11-29T09:00:00.000Z")], [job()])
        self.assertEqual(result["alerts"], [])
        joined = "\n".join(result["notes"])
        self.assertIn("success", joined)
        self.assertIn("1 天", joined)

    def test_two_days_old_is_not_stale(self):
        result = run_one(schedule(), [pipeline(created_at="2026-11-28T01:00:00.000Z")], [job()])
        self.assertEqual(result["alerts"], [])

    def test_more_than_two_days_old_is_stale(self):
        result = run_one(schedule(), [pipeline(created_at="2026-11-27T09:00:00.000Z")], [job()])
        self.assertEqual(len(result["alerts"]), 1)
        self.assertIn("超過 2 天", result["alerts"][0])

    def test_no_scheduled_pipeline_alerts(self):
        result = run_one(schedule(), [], [])
        self.assertEqual(len(result["alerts"]), 1)
        self.assertIn("沒有", result["alerts"][0])

    def test_canceled_pipeline_alerts(self):
        result = run_one(schedule(), [pipeline(status="canceled")], [job(status="canceled")])
        self.assertTrue(any("canceled" in a for a in result["alerts"]))

    def test_failed_pipeline_alerts(self):
        result = run_one(schedule(), [pipeline(status="failed")], [job(status="failed")])
        self.assertTrue(any("failed" in a for a in result["alerts"]))

    def test_canceled_mutation_job_is_not_counted_as_run(self):
        result = run_one(schedule(), [pipeline(status="success")], [job(status="canceled")])
        self.assertTrue(any("不算跑過" in a for a in result["alerts"]))

    def test_pipeline_without_mutation_job_is_noted(self):
        result = run_one(schedule(), [pipeline()], [job(name="build:app")])
        self.assertTrue(any("沒有 test:mutation" in n for n in result["notes"]))


class ScheduleIdTest(unittest.TestCase):
    """同一個專案有兩個排程（controller 的 7 與 10）時，各自只看自己的 pipeline。"""

    def test_schedule_never_run_is_not_judged_by_another_schedules_pipeline(self):
        fetch = make_fetch({
            "pipeline_schedules/10": schedule(last_pipeline=None),
            "/jobs": [job()],
        })
        result = chk.check_project("controller-security", "Enni/proj", 10, fetch, NOW)
        self.assertEqual(len(result["alerts"]), 1)
        self.assertIn("沒有", result["alerts"][0])

    def test_jobs_come_from_the_schedules_own_pipeline(self):
        fetch = make_fetch({
            "pipeline_schedules/7": schedule(last_pipeline=pipeline(pid=1644)),
            "pipelines/1644/jobs": [job(status="success")],
        })
        result = chk.check_project("controller", "Enni/proj", 7, fetch, NOW)
        self.assertEqual(result["alerts"], [])
        self.assertTrue(any("test:mutation success" in n for n in result["notes"]))


class ApiFailureTest(unittest.TestCase):
    def test_api_error_reports_check_failed_not_ok(self):
        fetch = make_fetch({"pipeline_schedules/5": RuntimeError("Connection refused")})
        result = chk.check_project("basestation", "Enni/proj", 5, fetch, NOW)
        self.assertEqual(len(result["alerts"]), 1)
        self.assertIn("這次沒檢查成功", result["alerts"][0])
        self.assertIn("Connection refused", result["alerts"][0])

    def test_missing_field_reports_check_failed(self):
        bad = {"id": 5, "description": "x"}  # 沒有 active
        result = run_one(bad, [pipeline()], [job()])
        self.assertEqual(len(result["alerts"]), 1)
        self.assertIn("這次沒檢查成功", result["alerts"][0])

    def test_one_project_failure_does_not_stop_the_others(self):
        fetch = make_fetch({
            "bootloader/pipeline_schedules/6": RuntimeError("timeout"),
            "pipeline_schedules": schedule(last_pipeline=pipeline()),
            "/jobs": [job()],
        })
        results = chk.check_all(fetch, NOW)
        by_name = {r["name"]: r for r in results}
        self.assertEqual(set(by_name), {"basestation", "bootloader", "controller", "controller-security"})
        self.assertIn("這次沒檢查成功", by_name["bootloader"]["alerts"][0])
        self.assertEqual(by_name["basestation"]["alerts"], [])
        self.assertEqual(by_name["controller"]["alerts"], [])


class RenderTest(unittest.TestCase):
    def test_render_lists_every_project_and_marks_alerts(self):
        results = [{"name": "basestation", "alerts": ["排程停用，描述沒有暫停標記"], "notes": ["最近一次 success"]},
                   {"name": "bootloader", "alerts": [], "notes": ["暫停至 2026-12-15：原因"]}]
        text = chk.render(results)
        self.assertIn("basestation", text)
        self.assertIn("bootloader", text)
        self.assertIn("排程停用，描述沒有暫停標記", text)

    def test_hook_json_is_session_start_context(self):
        payload = json.loads(chk.hook_json("內容"))
        self.assertEqual(payload["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertEqual(payload["hookSpecificOutput"]["additionalContext"], "內容")


if __name__ == "__main__":
    unittest.main()
