"""Public Chinese self-study catalogue and private, ungraded practice records."""
from datetime import datetime
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from 学习周报 import ZONE


FOLDER = Path(__file__).resolve().parent / "资料库"
GRADES = "一年级 二年级 三年级 四年级 五年级 六年级 七年级 八年级 九年级 高一 高二 高三 大一 大二 大三 大四".split()
FILES = [f"{i:02}-{label}.json" for i, label in enumerate(GRADES, 1)]
DAY = 24 * 60 * 60

SCHEMA = """
CREATE TABLE IF NOT EXISTS shelf_item(
    lesson TEXT NOT NULL, edition TEXT NOT NULL, seq INTEGER NOT NULL,
    touched INTEGER NOT NULL, state TEXT NOT NULL, PRIMARY KEY(lesson,edition)
);
CREATE TABLE IF NOT EXISTS shelf_event(
    lesson TEXT NOT NULL, edition TEXT NOT NULL, slot INTEGER NOT NULL,
    kind TEXT NOT NULL, stamp INTEGER NOT NULL, title TEXT NOT NULL,
    PRIMARY KEY(lesson,edition,slot,kind)
);
CREATE INDEX IF NOT EXISTS shelf_event_time ON shelf_event(stamp);
"""


def ensure(test, message="资料库操作无效，请刷新后再试。"):
    if not test:
        raise ValueError(message)


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def valid_text(value, limit=500):
    return isinstance(value, str) and 0 < len(value.strip()) <= limit and all(
        ch.isprintable() or ch in "\n\t" for ch in value
    )


def check_texts(row, keys):
    for key in keys.split():
        ensure(valid_text(row[key]), f"{row.get('id', '?')} 的 {key} 缺少有效文字。")


def validate(shelf):
    """Validate every public field before building either delivery format."""
    topics, readings, paths = shelf["lessons"], shelf["sources"], shelf["routes"]
    books = shelf["books"]
    for entries in (topics, readings, paths, books):
        ids = [row["id"] for row in entries]
        ensure(ids and len(set(ids)) == len(ids), "条目编号重复或清单为空。")
        ensure(all(re.fullmatch(r"[a-z][a-z0-9-]{0,36}", key) for key in ids), "条目编号无效。")
    source_ids = {r["id"] for r in readings}
    ensure(len({r["url"] for r in readings}) == len(readings), "重复的来源网址。")
    for s in readings:
        check_texts(s, "title author kind url zh guide example")
        expected = {"id", "title", "author", "kind", "url", "zh", "guide", "example"}
        ensure(s["example"] != s["guide"] and re.search("[一-鿿]", s["example"]), "请给阅读任务补充中文参考解答。")
        if s["kind"] in {"英汉节译", "英文要点中译"}:
            expected.add("terms")
            terms = s.get("terms")
            ensure(type(terms) is list and len(terms) >= 2 and all(
                type(pair) is list and len(pair) == 2 and
                valid_text(pair[0], 64) and re.search("[a-zA-Z]", pair[0]) and
                valid_text(pair[1], 64) and re.search("[一-鿿]", pair[1])
                for pair in terms
            ) and len({pair[0].casefold() for pair in terms}) == len(terms), "请提供至少两个不同的英汉词义对照。")
        if s["kind"] == "英汉节译":
            expected.add("original")
            check_texts(s, "original")
            ensure(len(s["original"].split()) <= 25, "节译原句过长。")
        ensure(s["kind"] in {"英汉节译", "英文要点中译", "中文互动", "中文原页", "古文原页", "中文图解"})
        ensure(set(s) == expected, "来源字段不完整或多余。")
        url = urlsplit(s["url"])
        ensure(url.scheme == "https" and url.hostname and not url.username and not url.password,
               "请提供经过人工复核的 HTTPS 来源页。")
    seen = set()
    for item in topics:
        name = item["id"]
        ensure(set(item) - {"back"} == set("id grade subject title idea keys steps pitfall checks ask sources".split()),
               f"{name} 课程字段不符。")
        check_texts(item, "title subject idea pitfall ask")
        ensure(type(item["grade"]) is int and 1 <= item["grade"] <= len(GRADES))
        for field in ("steps", "keys"):
            values = item[field]
            ensure(type(values) is list and len(values) == len(set(values)) == 3 and
                   all(valid_text(x) for x in values), f"{name} 的三步内容不完整。")
        if "back" in item:
            ensure(item["back"] in seen, f"{name} 的回看链接须指向之前的课程。")
        seen.add(name)
        refs = item["sources"]
        ensure(type(refs) is list and len(set(refs)) == len(refs) and set(refs) <= source_ids,
               f"{name} 的来源编号有误。")
        checks = item["checks"]
        ensure(type(checks) is list and len(checks) == 2 and checks[0]["prompt"] != checks[1]["prompt"],
               f"{name} 需要两道不同的自查题。")
        for q in checks:
            ensure(set(q) == {"prompt", "options", "answer", "why"})
            check_texts(q, "prompt why")
            options = q["options"]
            ensure(type(options) is list and len(options) == len(set(options)) == 3 and
                   all(valid_text(x) for x in options), f"{name} 的选项不完整。")
            ensure(type(q["answer"]) is int and 0 <= q["answer"] < 3, f"{name} 的答案编号无效。")
    ensure({s for t in topics for s in t["sources"]} == source_ids, "存在未关联课程的来源。")
    linked = set()
    grades = {t["id"]: t["grade"] for t in topics}
    for book in books:
        ensure(set(book) == set("id grade title lead lessons sections table prompt hint solution retell".split()))
        check_texts(book, "title lead prompt hint solution retell")
        grade, refs = book["grade"], book["lessons"]
        ensure(type(grade) is int and 1 <= grade <= len(GRADES))
        ensure(type(refs) is list and len(refs) >= 2 and len(set(refs)) == len(refs) and
               set(refs) <= seen and grades.get(refs[0]) == grade, "读本关联短课或年级无效。")
        linked.update(refs)
        for key, width in (("sections", 2), ("table", 3)):
            rows = book[key]
            ensure(type(rows) is list and len(rows) >= 3 and all(
                type(row) is list and len(row) == width and all(valid_text(cell) for cell in row)
                for row in rows), f"{book['id']} 正文或表格不完整。")
    ensure({book["grade"] for book in books} == set(range(1, len(GRADES)+1)), "每个年级至少需要一篇读本。")
    ensure(all(t["sources"] or t["id"] in linked for t in topics), "短课缺少延伸材料或配套读本。")
    for path in paths:
        check_texts(path, "title goal")
        ensure(set(path) == {"id", "title", "goal", "lessons"})
        seq = path["lessons"]
        ensure(len(seq) >= 3 and len(seq) == len(set(seq)) and set(seq) <= seen,
               "路线包含重复或缺失的课程。")


def build(folder=FOLDER):
    # Never scan arbitrary user files. Only named, reviewed course packs are eligible.
    def read(name):
        return json.loads((folder / name).read_text(encoding="utf-8"))

    topics = []
    for grade, name in enumerate(FILES, 1):
        rows = read(name)
        ensure(rows and all(t["grade"] == grade for t in rows), f"请检查 {name} 的年级。")
        topics.extend(rows)
    shelf = {"grades": GRADES, "lessons": topics, "sources": read("来源.json"),
             "routes": read("路线.json"), "books": read("读本.json")}
    validate(shelf)
    for t in topics:
        # Navigation and source-link maintenance do not reset a learner's answers.
        core = {k: v for k, v in t.items() if k not in ("back", "sources")}
        t["edition"] = sha256(encode(core).encode("utf8")).hexdigest()[:20]
    return shelf


@lru_cache(maxsize=1)
def catalog():
    try:
        return build()
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, IndexError) as exc:
        raise ValueError("资料库校验失败，请检查内置资料文件并重启。") from exc


@lru_cache(maxsize=1)
def by_id():
    return {t["id"]: t for t in catalog()["lessons"]}


def empty_state():
    return {"seq": 0, "pin": False, "opened": 0, "due": 0, "note": "", "quiz": [{}, {}]}


def inherited(raw):
    # A correction to the lesson should not discard a learner's writing.
    # Only the personal bookmark and note follow the lesson across revisions.
    previous = json.loads(raw)
    return empty_state() | {"pin": previous["pin"], "note": previous["note"]}


def current(db):
    rows = db.execute("SELECT lesson,edition,state FROM shelf_item ORDER BY touched DESC,rowid DESC")
    selected, previous = set(), {}
    for key, edition, raw in rows:
        item = by_id().get(key)
        if not item:
            continue
        if item["edition"] == edition:
            selected.add(key)
            yield item, json.loads(raw)
        else:
            previous.setdefault(key, raw)
    for key, raw in previous.items():
        if key not in selected:
            carried = inherited(raw)
            if carried["pin"] or carried["note"]:
                yield by_id()[key], carried


def records(db, stamp):
    return {"clock": stamp, "records": {item["id"]: state for item, state in current(db)}}


def overview(db, stamp):
    """Small dashboard payload, never learner text or answer choices."""
    due, upcoming, recent = [], [], []
    latest = 0
    try:
        for t, state in current(db):
            entry = {"id": t["id"], "title": t["title"]}
            if state["due"] and state["due"] <= stamp:
                due.append((state["due"], entry))
            elif state["due"]:
                upcoming.append(state["due"])
            # Second-resolution ties cannot be ordered by edits or insertion order.
            if state["opened"] > latest:
                latest = state["opened"]
                recent.clear()
            if latest and state["opened"] == latest:
                recent.append(entry)
    except ValueError:
        # A damaged optional public catalogue must not prevent ordinary study.
        return {"unavailable": True}
    return {"due": len(due), "upcoming": min(upcoming, default=None), "next": min(due, key=lambda x: x[0])[1] if due else None,
            "last": recent[0] if len(recent) == 1 else None,
            "tied": {"opened": latest, "items": recent} if len(recent) > 1 else None}


FIELDS = {"open": set(), "pin": {"value"}, "note": {"value"}, "schedule": {"value"},
          "peek": {"slot"}, "choose": {"slot", "answer"}}


def change(db, p, stamp, conflict):
    """Called inside the learner database's IMMEDIATE transaction."""
    op = p.get("op")
    ensure(isinstance(op, str) and op in FIELDS)
    ensure(set(p) == {"id", "edition", "seq", "op"} | FIELDS[op])
    ensure(isinstance(p["id"], str) and type(p["seq"]) is int and p["seq"] >= 0)
    t = by_id().get(p["id"])
    ensure(t and t["edition"] == p["edition"], "这节资料已更新，请刷新后重新打开。")
    pair = (t["id"], t["edition"])
    row = db.execute("SELECT seq,state FROM shelf_item WHERE lesson=? AND edition=?", pair).fetchone()
    if row:
        state = json.loads(row[1])
    else:
        older = db.execute("SELECT state FROM shelf_item WHERE lesson=? ORDER BY touched DESC,rowid DESC LIMIT 1",
                           (t["id"],)).fetchone()
        state = inherited(older[0]) if older else empty_state()
    if p["seq"] != state["seq"]:
        raise conflict("另一页已有更新。已保留先保存的记录，请刷新后再试。")
    if op == "open":
        state["opened"] = stamp
    elif op == "pin":
        ensure(type(p["value"]) is bool)
        state["pin"] = p["value"]
    elif op == "note":
        value = p["value"]
        ensure(value == "" or valid_text(value, 500), "笔记请保留在 500 字以内。")
        state["note"] = value.strip()
    elif op == "schedule":
        ensure(type(p["value"]) is bool)
        first, other = state["quiz"]
        if p["value"]:
            ensure(first.get("solved") and not other and not state["due"], "先完成自查，再为未看的换题约时间。")
            state["due"] = stamp + DAY
        else:
            state["due"] = 0
    else:
        slot = p["slot"]
        ensure(type(slot) is int and slot in (0, 1))
        q = t["checks"][slot]
        history = state["quiz"][slot]
        ensure(not history.get("solved"), "首次完成的结果已保存。可在本页重练。")
        if slot == 1:
            state["due"] = 0
        if op == "peek":
            history["peek"] = True
        else:
            answer = p["answer"]
            ensure(type(answer) is int and 0 <= answer < len(q["options"]), "请选择一个选项。")
            correct = answer == q["answer"]
            first = "first" not in history
            if first:
                history.update(first=answer, firstAt=stamp, assisted=bool(history.get("peek")))
            history.update(last=answer, tries=history.get("tries", 0) + 1)
            if correct:
                history["solved"] = stamp
            # One first event, and at most one later correction, per question and edition.
            if first or correct:
                kind = ("assisted" if history["assisted"] else "first") if correct and first else (
                    "fixed" if correct else "retry")
                db.execute("INSERT INTO shelf_event VALUES(?,?,?,?,?,?)", (*pair, slot, kind, stamp, t["title"]))
    state["seq"] += 1
    db.execute("""INSERT INTO shelf_item VALUES(?,?,?,?,?)
                  ON CONFLICT(lesson,edition) DO UPDATE SET
                  seq=excluded.seq,touched=excluded.touched,state=excluded.state""",
               (*pair, state["seq"], stamp, encode(state)))
    return {"clock": stamp, "state": state, "overview": overview(db, stamp)}


def week(db, report):
    start = int(datetime.fromisoformat(report["start"]).replace(tzinfo=ZONE).timestamp())
    end = int(datetime.fromisoformat(report["end"]).replace(tzinfo=ZONE).timestamp()) + DAY
    rows = db.execute("""SELECT lesson,edition,slot,kind,stamp,title FROM shelf_event
                         WHERE stamp>=? AND stamp<? ORDER BY stamp DESC,rowid DESC""", (start, end))
    return [{"id": key, "edition": rev, "slot": slot, "kind": kind, "stamp": stamp, "title": title}
            for key, rev, slot, kind, stamp, title in rows]
