"""Check the counting lesson via the existing local studio, reader and learner path."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

from 测试学习系统 import req, run, stop


ROOT = Path(__file__).resolve().parent
TITLE = "数感起步 · 一颗一声"
LECTURE = ROOT / "内容" / "数感-一颗一声.md"


def exercise(base):
    def studio(action, **data):
        return req(base, "/api/studio/" + action, data, role="content")

    def dashboard():
        return req(base, "/api/dashboard")

    before = dashboard()
    original = req(base, "/api/courses")
    raw = LECTURE.read_bytes()
    digest = sha256(raw).hexdigest()
    draft = studio("inspect", title=TITLE, file=LECTURE.name, data=base64.b64encode(raw).decode())
    report = draft["report"]
    assert not draft["errors"] and report["sha256"] == digest
    assert not report["pendingLines"] and not report["skipped"]
    first, second = draft["units"]
    assert [first["line"], second["line"]] == [5, 22]
    assert not first["parents"] and second["parents"] == [first["name"]]
    units = []
    for i, unit in enumerate(draft["units"], 1):
        text = LECTURE.with_name(f"数感-{i}-{unit['name']}.json").read_text(encoding="utf8")
        pair = studio("questions", format="json", text=text)
        assert pair == json.loads(text)
        refs = {k: unit[k] for k in ("line", "goal_line", "level", "quote")}
        units.append(dict(**refs, checked=True, questions=pair))
    preview = studio("preview", ref=draft["ref"], sha256=digest, units=units, checked=True)
    questions = preview["questions"]
    assert [q["options"][q["answer"]] for q in questions] == [
        "4 颗", "篮里 0 只，盘里 1 只", "再放一支，报「三」就停", "袋里 1 个，摊上 2 个",
    ]
    assert len({q["id"] for q in questions}) == len({q["prompt"] for q in questions}) == 4
    for i, q in enumerate(questions):
        assert q["type"] == "single" and q["points"] == q["version"] == 1
        assert q["prerequisites"] == ([] if i < 2 else [questions[1]["id"]])
        assert f"{LECTURE.name} v1 L{units[i // 2]['line']} " in q["source"]
        assert digest[:12] in q["source"]
    assert req(base, "/api/courses") == original
    result = studio("publish", ref=draft["ref"], ticket=preview["ticket"], confirm=True)
    goal = result["id"]
    assert result["revision"] == 1 and result["count"] == 4
    books = req(base, "/api/courses")
    assert [b for b in books if b["id"] != goal] == original
    book, = [b for b in books if b["id"] == goal]
    assert book["lecture"].strip() == raw.decode().strip()
    assert all(q["prompt"] not in str(book) for q in questions)
    assert dashboard()["questions"] == before["questions"] + 4
    assert dict(id=goal, title=TITLE) in dashboard()["path"]["goals"]
    req(base, "/api/path/select", dict(goal=goal))

    def steps():
        return dashboard()["path"]["steps"]

    initial = steps()
    assert all(s["state"] == "未测" and not s["ready"] for s in initial)
    assert initial[1]["blocked"] == [initial[0]["id"]]
    lines = book["lecture"].splitlines()
    for step in initial:
        src = step["source"]
        assert lines[src["line"] - 1] == src["quote"]
    script = """
        const L = require('./界面/lecture.js');
        const doc = L.parse(require('node:fs').readFileSync(0, 'utf8'));
        process.stdout.write(JSON.stringify(L.cards(doc)));
    """
    cards = json.loads(subprocess.check_output(["node", "-e", script], cwd=ROOT,
                                               input=book["lecture"].encode()))
    assert sorted(c["line"] for c in cards) == [5, 6, 22, 23, 24]
    assert all(c["answer"] == lines[c["line"] - 1] for c in cards)
    assert steps() == initial and dashboard()["attempt_count"] == before["attempt_count"]

    def answer(index, action, choice, score):
        expected = questions[index]
        nxt = dashboard()["path"]["next"]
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

    for i, (wrong, clue) in enumerate([(0, "挨着的"), (2, "四支")]):
        assert clue in answer(2*i, "起点诊断", wrong, 0)["feedback"]
        assert steps()[i]["state"] == "待回顾"
        assert answer(2*i, "错题回忆", questions[2*i]["answer"], 1)["recovered"]
        step = steps()[i]
        assert step["correct"] == 1 and not step["ready"] and step["evidence"][1]["state"] == "未测"
        if i == 0:
            assert steps()[1]["blocked"] == [step["id"]]
        answer(2*i+1, "换例应用", questions[2*i+1]["answer"], 1)
        assert steps()[i]["ready"] and steps()[i]["correct"] == 2
    assert dashboard()["path"]["next"]["action"] == "迁移自查"
    assert dashboard()["attempt_count"] == before["attempt_count"] + 6
    print("PASS 数感起步 · 2 个知识点、5 张原文卡、4 题、2 次错后订正和 2 次独立换例。")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="counting-") as tmp:
        server, thread, url = run(Path(tmp) / "test.sqlite3")
        try:
            exercise(url)
        finally:
            stop(server, thread)
