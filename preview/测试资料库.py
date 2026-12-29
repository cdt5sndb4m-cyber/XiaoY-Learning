"""Public catalogue, all self-checks, migration and per-account HTTP regression."""
from collections import Counter
from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import tempfile
import urllib.error

import 构建资料库 as standalone
import 资料库 as shelf
from 测试图解回忆 import app, req, run, stop, actors, both, DAY


GET, POST = "/api/shelf", "/api/shelf/change"


def payload(t, seq, op, **changes):
    return dict(id=t["id"], edition=t["edition"], seq=seq, op=op, **changes)


def review(folder):
    data = shelf.catalog()
    topics = data["lessons"]
    assert all(n >= 10 for n in Counter(t["grade"] for t in topics).values())
    assert len({t["subject"] for t in topics}) >= 27 and len(data["grades"]) == 16
    assert len(data["routes"]) >= 32 and len(data["sources"]) >= 88
    assert {key for route in data["routes"] for key in route["lessons"]} == set(shelf.by_id())
    positions = Counter(tuple(q["answer"] for q in t["checks"]) for t in topics)
    assert len(positions) == 9 and max(positions.values()) < 2 * min(positions.values())
    assert len({t["title"] for t in topics}) == len(topics) >= 182
    assert sum(bool(s.get("original")) for s in data["sources"]) >= 14
    assert all(re.search("[一-鿿]", s["zh"]) and "https:" in s["url"] for s in data["sources"])
    assert all(t["checks"][0]["options"] != t["checks"][1]["options"] or
               t["checks"][0]["why"] != t["checks"][1]["why"] for t in topics)
    assert len(data["books"]) >= 16
    linked = {key for b in data["books"] for key in b["lessons"]}
    assert all(t["sources"] or t["id"] in linked for t in topics)
    assert standalone.reading(data) == standalone.READER.read_text(encoding="utf-8")
    assert standalone.sources(data) == standalone.INDEX.read_text(encoding="utf-8")
    index = standalone.sources(data)
    assert sum(bool(s.get("terms")) for s in data["sources"]) >= 44
    for s in data["sources"]:
        assert s["url"] in index and s["example"] in index
        assert ("terms" in s) == ("译" in s["kind"])
        assert all(f"{en}（{zh}）" in index for en, zh in s.get("terms", []))
    assert standalone.render(data) == standalone.OUTPUT.read_text(encoding="utf-8")
    page = standalone.render(data)
    embedded = page.split('id="shelf-data">')[1].split("</script>")[0]
    assert "<" not in embedded and json.loads(embedded) == data
    assert '<script src=' not in page and '<link rel="stylesheet"' not in page
    # The build only reads explicitly declared public data files.
    path = folder / "book"
    shutil.copytree(shelf.FOLDER, path)
    (path / "private.json").write_text("invalid", encoding="utf-8")
    assert shelf.build(path) == data
    original = topics[0]["edition"]

    def replace(file, change, bad=True):
        f = path / file
        raw = f.read_text(encoding="utf-8")
        items = json.loads(raw)
        change(items)
        f.write_text(shelf.encode(items), encoding="utf-8")
        try:
            result = shelf.build(path)
        except ValueError:
            assert bad
        else:
            assert not bad
            return result["lessons"][0]["edition"]
        finally:
            f.write_text(raw, encoding="utf-8")

    name = shelf.FILES[0]
    replace(name, lambda items: items[0].update(back="invalid"))
    replace(name, lambda items: items[0].update(sources=["invalid"]))
    replace(name, lambda items: items[0]["checks"][1].update(answer=True))
    replace(name, lambda items: items[0].update(note="private"))
    replace(name, lambda items: items.append(items[0]))
    replace("路线.json", lambda items: items[0]["lessons"].append("invalid"))
    replace("来源.json", lambda items: items[0].update(url="file:///sample"))
    replace("来源.json", lambda items: items[0].update(original=""))
    replace("来源.json", lambda items: items[0].update(example=items[0]["guide"]))
    replace("来源.json", lambda items: items[0].pop("terms"))
    replace("来源.json", lambda items: items[0]["terms"].pop())
    replace("来源.json", lambda items: items[0]["terms"].append(["word", "NO TRANSLATION"]))
    replace("来源.json", lambda items: items[0]["terms"].append(items[0]["terms"][0]))
    replace("读本.json", lambda items: items[0]["table"].append(["row"]))
    replace("读本.json", lambda items: items[0].update(lessons=["missing"]))
    replace("读本.json", lambda items: items.pop())
    assert replace(name, lambda items: items[0].update(idea="新版短课"), False) != original
    assert replace(name, lambda items: items[0]["sources"].append(data["sources"][0]["id"]), False) == original


def practice_all():
    with closing(sqlite3.connect(":memory:")) as c:
        c.executescript(shelf.SCHEMA)
        for i, t in enumerate(shelf.catalog()["lessons"]):
            for slot, q in enumerate(t["checks"]):
                p = payload(t, slot, "choose", slot=slot, answer=q["answer"])
                state = shelf.change(c, p, 1000+i, RuntimeError)["state"]
                assert state["quiz"][slot]["solved"] and state["quiz"][slot]["tries"] == 1
        assert c.execute("SELECT count(*) FROM shelf_event WHERE kind='first'").fetchone()[0] == len(shelf.by_id())*2
        # Revision changes carry only user writing and the bookmark, not practice history.
        old = shelf.empty_state() | dict(seq=5, pin=True, opened=90, due=200, note="这是旧版笔记", quiz=[{"solved": 110}, {}])
        c.execute("UPDATE shelf_item SET edition='old',seq=5,state=? WHERE lesson=?", (shelf.encode(old), t["id"]))
        carried = shelf.empty_state() | dict(pin=True, note=old["note"])
        assert shelf.records(c, 1200)["records"][t["id"]] == carried
        result = shelf.change(c, payload(t, 0, "open"), 1300, RuntimeError)
        assert result["state"] == carried | dict(seq=1, opened=1300)
        shelf.change(c, payload(t, 1, "note", value=""), 1301, RuntimeError)
        assert not shelf.records(c, 1301)["records"][t["id"]]["note"]


def http(base):
    now = int(datetime(2026, 12, 27, 15, 30, tzinfo=shelf.ZONE).timestamp())  # Sunday, UTC+8
    app.now = lambda: now
    t = shelf.by_id()["n3"]
    correct, second = [q["answer"] for q in t["checks"]]
    raw = payload(t, 0, "open")
    assert req(base, "/shelf-data.json", role=None) == shelf.catalog()
    assert "data-shelf-public" in req(base, "/shelf.html", role=None)
    for name in ("shelf.js", "shelf-host.js", "shelf-models.js", "shelf.css"):
        assert req(base, "/" + name, role=None)
    assert req(base, GET) == dict(clock=now, records={})
    for role in ("teacher", "super", "content", None):
        deny = 403 if role else 401
        req(base, GET, expected=deny, role=role)
        req(base, POST, raw, expected=deny, role=role)
    for bad in [dict(id=[]), dict(seq=True), dict(edition="old"), dict(op="unknown"), dict(extra=1),
                dict(op="schedule", value=True), dict(op="pin", value="true"), dict(op="note", value="一"*501),
                dict(op="note", value=1), dict(op="peek", slot=False), dict(op="choose", slot=1, answer=True),
                dict(op="choose", slot=2, answer=2), dict(op="choose", slot=1, answer=3)]:
        req(base, POST, raw | bad, expected=400)
    assert req(base, GET)["records"] == {}
    assert req(base, POST, raw)["overview"]["last"]["id"] == t["id"]
    private_text = "分母表示平均分成几份。\n<示例> 只留在这位学员的库里。"

    def race(i):
        try:
            req(base, POST, payload(t, 1, "note", value=private_text + str(i)))
            return 200
        except urllib.error.HTTPError as error:
            with error:
                return error.code

    assert sorted(both(race)) == [200, 409]
    saved = req(base, GET)["records"][t["id"]]
    assert saved["seq"] == 2 and saved["note"].startswith(private_text)
    req(base, POST, payload(t, 2, "pin", value=True))
    req(base, POST, payload(t, 3, "choose", slot=0, answer=(correct+1) % 3))
    req(base, POST, payload(t, 4, "choose", slot=0, answer=(correct+2) % 3))
    today = req(base, "/api/dashboard")["today"]
    assert today["practice"]["shelf"] == 1 and today["answers"] == 0
    close = {k: today[k] for k in ("day", "revision", "practice", "retells", "answers")}
    close.update(learned="我能先找整体。", question="切开的两块都算一半吗？")
    req(base, "/api/day/close", close)
    assert req(base, "/api/dashboard")["today"]["paused"]
    fixed = req(base, POST, payload(t, 5, "choose", slot=0, answer=correct))
    assert fixed["state"]["quiz"][0]["tries"] == 3
    assert not req(base, "/api/dashboard")["today"]["paused"]
    req(base, POST, payload(t, 6, "choose", slot=0, answer=correct), expected=400)
    plan = req(base, POST, payload(t, 6, "schedule", value=True))
    assert plan["overview"]["upcoming"] == now+DAY == plan["state"]["due"]
    req(base, POST, payload(t, 7, "schedule", value=True), expected=400)
    req(base, POST, payload(t, 7, "schedule", value=False))
    req(base, POST, payload(t, 8, "schedule", value=True))
    sunday = req(base, "/api/weekly", dict(offset=0))
    assert [row["kind"] for row in sunday["shelf"]] == ["fixed", "retry"] and not sunday["answers"]
    assert private_text[:8] not in shelf.encode(sunday)
    app.now = lambda: now+DAY-1
    assert not req(base, "/api/dashboard")["shelf"]["due"]
    app.now = lambda: now+DAY
    overview = req(base, "/api/dashboard")["shelf"]
    assert overview["due"] == 1 and overview["next"]["id"] == t["id"]
    first = req(base, POST, payload(t, 9, "choose", slot=1, answer=second))
    assert not first["state"]["due"] and not first["overview"]["next"]
    req(base, POST, payload(t, 10, "schedule", value=True), expected=400)
    alt = shelf.by_id()["n5"]
    req(base, POST, payload(alt, 0, "choose", slot=0, answer=alt["checks"][0]["answer"]))
    req(base, POST, payload(alt, 1, "schedule", value=True))
    peek = req(base, POST, payload(alt, 2, "peek", slot=1))
    assert not peek["state"]["due"] and not peek["overview"]["upcoming"]
    req(base, POST, payload(alt, 3, "choose", slot=1, answer=alt["checks"][1]["answer"]))
    monday = req(base, "/api/weekly", dict(offset=0))
    assert [row["kind"] for row in monday["shelf"]] == ["assisted", "first", "first"]
    assert req(base, "/api/weekly", dict(offset=1))["shelf"] == sunday["shelf"]
    assert not req(base, "/api/export")["results"]
    dashboard = req(base, "/api/dashboard")
    assert not dashboard["attempt_count"] and not dashboard["drafts"] and dashboard["questions"] == 30
    assert private_text[:8] not in shelf.encode(req(base, "/shelf-data.json", role=None))
    invite = req(base, "/api/account/invite", dict(role="learner"), role="super")
    peer = dict(username="reading_peer", password=secrets.token_urlsafe(18))
    req(base, "/api/account/setup", peer | dict(activation=invite["activation"]), role=None)
    actors.cookies[base, "peer"] = actors.call(base, "/api/login", peer, None)[1]["Set-Cookie"].split(";", 1)[0]
    assert req(base, GET, role="peer")["records"] == {}
    assert req(base, "/api/weekly", dict(offset=0), role="peer")["shelf"] == []
    req(base, POST, payload(t, 0, "note", value="另一份想法"), role="peer")
    records = req(base, GET)["records"]
    assert records[t["id"]]["note"] == saved["note"] and records[t["id"]]["pin"]
    snap = req(base, "/api/backup/create", dict(confirm=True), role="super")
    copy = req(base, "/api/backup/restore", dict(id=snap["id"], confirm=True), role="super")["copy"]
    return copy, records, monday["shelf"]


def main():
    with tempfile.TemporaryDirectory(prefix="xy-shelf-") as name:
        folder = Path(name)
        review(folder)
        practice_all()
        db = folder / "synthetic.sqlite3"
        old = app.now
        try:
            s, t, base = run(db)
            try:
                copy, records, history = http(base)
            finally:
                stop(s, t)
            restored = db.parent / "恢复副本" / copy / app.backup.BASE
            for role in ("super", "content", "learner", "teacher"):
                actors.creds[str(restored), role] = actors.creds[str(db), role]
            s, t, base = run(restored)
            try:
                assert req(base, GET)["records"] == records
                assert req(base, "/api/weekly", dict(offset=0))["shelf"] == history
            finally:
                stop(s, t)
        finally:
            app.now = old
    print("PASS 16 年级短课、来源、单文件一致性、全题自查、更新保留笔记、私有书架、冲突、隔天换题、收尾、周报和备份恢复。")


if __name__ == "__main__":
    main()
