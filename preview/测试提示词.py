"""Use the studio and learning path on a fresh synthetic HTTP server."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

from 测试学习系统 import req, run, stop


ROOT = Path(__file__).resolve().parent
TITLE = "AI 提示词起步 · 用两张新卡试一试"
LECTURE = ROOT / "内容" / "提示词-用两张新卡试一试.md"


def publish(base):
    def studio(action, **fields):
        return req(base, "/api/studio/" + action, fields, role="content")

    original = req(base, "/api/courses")
    raw = LECTURE.read_bytes()
    digest = sha256(raw).hexdigest()
    draft = studio("inspect", title=TITLE, file=LECTURE.name, data=base64.b64encode(raw).decode())
    report = draft["report"]
    assert not draft["errors"] and report["sha256"] == digest
    assert not report["pendingLines"] and not report["skipped"]
    assert [u["line"] for u in draft["units"]] == [5, 16, 27]
    units = []
    for i, unit in enumerate(draft["units"]):
        assert unit["parents"] == ([draft["units"][i-1]["name"]] if i else [])
        path = LECTURE.with_name(f"提示词-{i+1}-{unit['name']}.json")
        text = path.read_text(encoding="utf8")
        pair = studio("questions", format="json", text=text)
        assert pair == json.loads(text)
        refs = {k: unit[k] for k in ("line", "goal_line", "level", "quote")}
        units.append(dict(**refs, checked=True, questions=pair))
    preview = studio("preview", ref=draft["ref"], sha256=digest, checked=True, units=units)
    questions = preview["questions"]
    assert len({q["id"] for q in questions}) == len({q["prompt"] for q in questions}) == 6
    assert all(q["type"] == "single" and q["points"] == q["version"] == 1 for q in questions)
    assert [q["answer"] for q in questions] == [1, 0, 2, 1, 0, 2]
    for i, q in enumerate(questions):
        unit = i // 2
        parents = [questions[2 * unit - 1]["id"]] if unit else []
        assert q["prerequisites"] == parents
        assert f"{LECTURE.name} v1 L{units[unit]['line']} " in q["source"]
    assert req(base, "/api/courses") == original
    result = studio("publish", ref=draft["ref"], ticket=preview["ticket"], confirm=True)
    assert result["count"] == 6 and result["revision"] == 1
    books = req(base, "/api/courses")
    assert [b for b in books if b["id"] != result["id"]] == original
    return result["id"], questions


def exercise(base):
    def dashboard():
        return req(base, "/api/dashboard")

    def steps():
        return dashboard()["path"]["steps"]

    before = dashboard()
    goal, questions = publish(base)
    assert dashboard()["questions"] == before["questions"] + 6
    assert dict(id=goal, title=TITLE) in dashboard()["path"]["goals"]
    req(base, "/api/path/select", dict(goal=goal))
    initial = steps()
    assert len(initial) == 3 and all(s["state"] == "未测" and not s["ready"] for s in initial)
    assert [s["blocked"] for s in initial] == [[], [initial[0]["id"]], [initial[1]["id"]]]
    book, = [b for b in req(base, "/api/courses") if b["id"] == goal]
    assert book["lecture"].strip() == LECTURE.read_text(encoding="utf8").strip()
    assert all(q["prompt"] not in str(book) for q in questions)
    lines = book["lecture"].splitlines()
    for s in initial:
        assert lines[s["source"]["line"]-1] == s["source"]["quote"]
    script = """
        const L = require('./界面/lecture.js');
        const cards = L.cards(L.parse(require('node:fs').readFileSync(0,'utf8')));
        process.stdout.write(JSON.stringify(cards));
    """
    cards = json.loads(subprocess.check_output(["node", "-e", script], cwd=ROOT,
                                               input=book["lecture"].encode()))
    assert sorted(c["line"] for c in cards) == [5, 6, 16, 17, 18, 27, 28, 29, 30]
    assert all(c["answer"] == lines[c["line"]-1] for c in cards)
    assert steps() == initial and dashboard()["attempt_count"] == before["attempt_count"]

    def answer(index, action, choice, score):
        nxt = dashboard()["path"]["next"]
        expected = questions[index]
        assert (nxt["action"], nxt["question_id"]) == (action, expected["id"])
        start = dict(goal=goal, action=action, question_id=nxt["question_id"], version=nxt["version"])
        paper = req(base, "/api/path/start", start)
        q, = paper["questions"]
        assert (q["id"], q["version"], q["course"]) == (expected["id"], 1, TITLE)
        assert q["prompt"] == expected["prompt"] and q["options"] == expected["options"]
        assert not {"answer", "explanation", "expected", "rubric"} & q.keys()
        result = req(base, "/api/submit", dict(attempt_id=paper["attempt_id"], answers={q["id"]: choice}))
        item, = result["items"]
        assert item["score"] == score and item["expected"] == expected["answer"]
        assert item["feedback"] == expected["explanation"] and item["source"] == expected["source"]
        return item

    for i, (wrong, correction) in enumerate([(2, "彩纸｜待查"), (0, "空着才"), (1, "纸盘｜6 个")]):
        assert correction in answer(2*i, "起点诊断", wrong, 0)["feedback"]
        assert steps()[i]["state"] == "待回顾"
        assert answer(2*i, "错题回忆", questions[2*i]["answer"], 1)["recovered"]
        step = steps()[i]
        assert step["correct"] == 1 and not step["ready"]
        assert step["evidence"][1]["state"] == "未测"
        if i < 2:
            assert steps()[i+1]["blocked"] == [step["id"]]
        answer(2*i+1, "换例应用", questions[2*i+1]["answer"], 1)
        assert steps()[i]["ready"] and steps()[i]["correct"] == 2
    assert dashboard()["path"]["next"]["action"] == "迁移自查"
    assert dashboard()["attempt_count"] == before["attempt_count"] + 9
    print("PASS 提示词起步 · 3 个知识点、9 张回忆卡、6 题，3 次诊断错答、3 次订正和 3 次换例。")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="prompt-cards-") as tmp:
        server, thread, url = run(Path(tmp) / "test.sqlite3")
        try:
            exercise(url)
        finally:
            stop(server, thread)
