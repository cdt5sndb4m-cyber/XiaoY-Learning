"""Exercise the optional equal-groups lesson through the studio and learner HTTP routes."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import tempfile

from 测试学习系统 import req, run, stop


CONTENT = Path(__file__).resolve().parent / "内容"
TITLE = "乘法起步 · 一盘一圈"


def publish(base):
    def studio(action, **data):
        return req(base, "/api/studio/" + action, data, role="content")

    original = req(base, "/api/courses")
    lecture = CONTENT / "乘法起步-一盘一圈.md"
    raw = lecture.read_bytes()
    digest = sha256(raw).hexdigest()
    draft = studio("inspect", file=lecture.name, title=TITLE, data=base64.b64encode(raw).decode())
    report = draft["report"]
    assert not draft["errors"] and report["sha256"] == digest
    assert not report["pendingLines"] and not report["skipped"]
    first, second = draft["units"]
    assert (first["line"], second["line"]) == (5, 15)
    assert not first["parents"] and second["parents"] == [first["name"]]
    units = []
    for i, unit in enumerate(draft["units"], 1):
        text = (CONTENT / f"乘法起步-{i}-{unit['name']}.json").read_text(encoding="utf8")
        pair = studio("questions", format="json", text=text)
        assert pair == json.loads(text)
        refs = {key: unit[key] for key in ("line", "goal_line", "level", "quote")}
        units.append(dict(**refs, checked=True, questions=pair))
    preview = studio("preview", ref=draft["ref"], sha256=digest, checked=True, units=units)
    questions = preview["questions"]
    assert [q["options"][q["answer"]] for q in questions] == [
        "4 袋，每袋 2 颗", "从 4 棵的盆挪到 2 棵的盆",
        "4 + 4 + 4 = 12，4 × 3 = 12", "共需 15 颗，再领 3 颗",
    ]
    assert len({q["id"] for q in questions}) == len({q["prompt"] for q in questions}) == 4
    assert all(q["prerequisites"] == [questions[1]["id"]] for q in questions[2:])
    assert req(base, "/api/courses") == original
    result = studio("publish", ref=draft["ref"], ticket=preview["ticket"], confirm=True)
    goal = result["id"]
    assert result["revision"] == 1 and result["count"] == 4
    books = req(base, "/api/courses")
    assert [c for c in books if c["id"] != goal] == original
    book, = [c for c in books if c["id"] == goal]
    assert book["lecture"].strip() == raw.decode().strip()
    assert all(q["prompt"] not in str(book) for q in questions)
    return goal, questions


def exercise(base):
    def dashboard():
        return req(base, "/api/dashboard")

    def steps():
        return dashboard()["path"]["steps"]

    before = dashboard()
    goal, questions = publish(base)
    assert dashboard()["questions"] == before["questions"] + 4
    assert dict(id=goal, title=TITLE) in dashboard()["path"]["goals"]
    req(base, "/api/path/select", dict(goal=goal))
    first, second = steps()
    assert second["blocked"] == [first["id"]]
    assert all(s["state"] == "未测" and not s["ready"] for s in (first, second))
    book = next(c for c in req(base, "/api/courses") if c["id"] == goal)
    for step in (first, second):
        src = step["source"]
        assert book["lecture"].splitlines()[src["line"] - 1] == src["quote"]
    assert steps() == [first, second] and dashboard()["attempt_count"] == before["attempt_count"]

    def answer(index, action, choice, score):
        nxt = dashboard()["path"]["next"]
        expected = questions[index]
        assert (nxt["action"], nxt["question_id"]) == (action, expected["id"])
        start = dict(goal=goal, action=action, question_id=nxt["question_id"], version=nxt["version"])
        paper = req(base, "/api/path/start", start)
        q, = paper["questions"]
        assert q["course"] == TITLE and q["id"] == expected["id"] and q["version"] == 1
        assert not {"answer", "explanation", "expected", "rubric"} & q.keys()
        assert q["prompt"] == expected["prompt"] and q["options"] == expected["options"]
        result = req(base, "/api/submit", dict(attempt_id=paper["attempt_id"], answers={q["id"]: choice}))
        item, = result["items"]
        assert item["score"] == score and item["expected"] == expected["answer"]
        assert item["feedback"] == expected["explanation"] and item["source"] == expected["source"]
        return item

    assert "说反了" in answer(0, "起点诊断", 0, 0)["feedback"]
    assert steps()[0]["state"] == "待回顾"
    assert answer(0, "错题回忆", 1, 1)["recovered"]
    assert steps()[0]["correct"] == 1 and steps()[1]["blocked"]
    answer(1, "换例应用", 2, 1)
    assert steps()[0]["ready"] and not steps()[1]["blocked"]
    assert "盒数" in answer(2, "起点诊断", 1, 0)["feedback"]
    assert answer(2, "错题回忆", 0, 1)["recovered"]
    assert not steps()[1]["ready"]
    answer(3, "换例应用", 1, 1)
    assert all(s["ready"] and s["correct"] == 2 for s in steps())
    assert dashboard()["path"]["next"]["action"] == "迁移自查"
    assert dashboard()["attempt_count"] == before["attempt_count"] + 6
    print("PASS 乘法起步 v1 · 2 个知识点、4 道题、2 次错后订正和 2 次独立换例，共 6 次交卷。")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="equal-groups-") as tmp:
        server, thread, url = run(Path(tmp) / "test.sqlite3")
        try:
            exercise(url)
        finally:
            stop(server, thread)
