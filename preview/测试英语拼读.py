"""Publish the original starter lesson on a disposable server, then use its learner path."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import tempfile

from 测试学习系统 import req, run, stop


MATERIAL = Path(__file__).resolve().parent / "内容"
TITLE = "英语拼读起步 · 四张字母卡"


def exercise(base):
    def studio(op, data):
        return req(base, "/api/studio/" + op, data, role="content")

    def dashboard():
        return req(base, "/api/dashboard")

    before = dashboard()
    file = MATERIAL / "拼读-四张字母卡.md"
    raw = file.read_bytes()
    digest = sha256(raw).hexdigest()
    draft = studio("inspect", dict(title=TITLE, file=file.name, data=base64.b64encode(raw).decode()))
    assert not draft["errors"] and draft["report"]["sha256"] == digest
    assert not draft["report"]["pendingLines"] and not draft["report"]["skipped"]
    first, second = draft["units"]
    assert [first["line"], second["line"]] == [5, 19]
    assert not first["parents"] and second["parents"] == [first["name"]]
    units = []
    for i, unit in enumerate(draft["units"], 1):
        text = (MATERIAL / f"拼读-{i}-{unit['name']}.json").read_text(encoding="utf8")
        pair = studio("questions", dict(format="json", text=text))
        assert pair == json.loads(text)
        refs = {k: unit[k] for k in ("line", "goal_line", "level", "quote")}
        units.append(dict(**refs, checked=True, questions=pair))
    preview = studio("preview", dict(ref=draft["ref"], sha256=digest, checked=True, units=units))
    questions = preview["questions"]
    assert [q["options"][q["answer"]] for q in questions] == [
        "/m/", "s，直接从窄缝送气发 /s/", "mat  /mæt/", "/sæm/"
    ]
    assert all(q["prerequisites"] == [questions[1]["id"]] for q in questions[2:])
    assert not any(c["title"] == TITLE for c in req(base, "/api/courses"))
    published = studio("publish", dict(ref=draft["ref"], ticket=preview["ticket"], confirm=True))
    goal = published["id"]
    assert published["count"] == 4 and published["revision"] == 1
    assert dashboard()["questions"] == before["questions"] + 4
    assert dict(id=goal, title=TITLE) in dashboard()["path"]["goals"]
    req(base, "/api/path/select", dict(goal=goal))

    def steps():
        return dashboard()["path"]["steps"]

    initial = steps()
    assert all(s["state"] == "未测" and not s["ready"] for s in initial)
    assert initial[1]["blocked"] == [initial[0]["id"]]
    assert all(e["state"] == "未测" for s in initial for e in s["evidence"])
    book = next(c for c in req(base, "/api/courses") if c["id"] == goal)
    assert book["lecture"].strip() == raw.decode().strip() and "Sam" not in book["lecture"]
    assert all(q["prompt"] not in str(book) for q in questions)
    for step in initial:
        src = step["source"]
        assert book["lecture"].splitlines()[src["line"] - 1] == src["quote"]
    assert steps() == initial and dashboard()["attempt_count"] == 0

    def answer(index, action, choice, score):
        nxt = dashboard()["path"]["next"]
        expected = questions[index]
        assert nxt["action"] == action and nxt["question_id"] == expected["id"]
        start = dict(goal=goal, action=action, question_id=nxt["question_id"], version=nxt["version"])
        paper = req(base, "/api/path/start", start)
        q, = paper["questions"]
        assert q["id"] == expected["id"] and q["version"] == 1
        assert not {"answer", "explanation", "expected", "rubric"} & q.keys()
        assert q["prompt"] == expected["prompt"] and q["options"] == expected["options"]
        result = req(base, "/api/submit", dict(attempt_id=paper["attempt_id"], answers={q["id"]: choice}))
        item, = result["items"]
        assert item["score"] == score and item["expected"] == expected["answer"]
        assert item["feedback"] == expected["explanation"]
        assert f"{file.name} v1 L{units[index // 2]['line']} " in item["source"]
        assert digest[:12] in item["source"]
        return item

    wrong = answer(0, "起点诊断", 0, 0)
    assert "/em/ 是字母名" in wrong["feedback"] and steps()[0]["state"] == "待回顾"
    answer(0, "错题回忆", 1, 1)
    assert steps()[0]["correct"] == 1 and steps()[1]["blocked"]
    answer(1, "换例应用", 2, 1)
    assert not steps()[1]["blocked"] and steps()[1]["state"] == "未测"
    answer(2, "起点诊断", 0, 1)
    assert not steps()[1]["ready"]
    final = answer(3, "换例应用", 1, 1)
    assert "Sam" in final["prompt"] and final["options"][final["expected"]] == "/sæm/"
    assert [s["correct"] for s in steps()] == [2, 2]
    assert dashboard()["path"]["next"]["action"] == "迁移自查"
    assert dashboard()["attempt_count"] == 5
    print("PASS 内容管理员发布 2 个知识点、4 题。合成学员从未测到错后重试、换例和迁移自查，共 5 次交卷。")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="phonics-") as tmp:
        server, thread, url = run(Path(tmp) / "test.sqlite3")
        try:
            exercise(url)
        finally:
            stop(server, thread)
