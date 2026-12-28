"""Optional souvenir of a completed manipulation. These are ungraded self-practices."""
from datetime import datetime
from pathlib import Path
import json
from 学习周报 import ZONE

SCHEMA="""
CREATE TABLE IF NOT EXISTS picture_lab(
 lesson TEXT NOT NULL, edition INTEGER NOT NULL, snapshot TEXT NOT NULL,
 initial TEXT NOT NULL, final TEXT NOT NULL, hint TEXT NOT NULL,
 finished INTEGER NOT NULL, PRIMARY KEY(lesson,edition)
);
CREATE TABLE IF NOT EXISTS picture_lab_variant(
 lesson TEXT NOT NULL, edition INTEGER NOT NULL, snapshot TEXT NOT NULL,
 initial TEXT NOT NULL, final TEXT NOT NULL, hint TEXT NOT NULL,
 finished INTEGER NOT NULL, PRIMARY KEY(lesson,edition),
 FOREIGN KEY(lesson,edition) REFERENCES picture_lab(lesson,edition) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS picture_lab_variant_time ON picture_lab_variant(finished);
CREATE VIEW IF NOT EXISTS picture_lab_events AS
 SELECT *,0 AS variant,rowid AS seq FROM picture_lab UNION ALL
 SELECT *,1 AS variant,rowid AS seq FROM picture_lab_variant;
CREATE INDEX IF NOT EXISTS picture_lab_time ON picture_lab(finished);
"""


def require(ok,message="请选择本人的小实验和当前版本。"):
    if not ok:raise ValueError(message)


def catalogue():
    return json.loads(Path(__file__).with_name("动手实验.json").read_text(encoding="utf-8"))


def valid(s,v):
    # Rebuild the legal state space instead of trusting a client-provided score.
    if not isinstance(v,list) or len(v)!=len(s["goal"]) or not all(type(n) is int for n in v):
        return False
    kind=s["kind"]
    if kind=="balance":return min(v)>=0 and sum(v)==sum(s["start"])
    if kind=="order":return sorted(v)==list(range(len(v)))
    if kind in ("tiles","letters"):return all(n in (0,1) for n in v)
    if kind in ("talk","rows","shapes","memory"):return all(0<=n<len(s["options"]) for n in v)
    limit=s.get("limit")
    return limit is not None and 0<=v[0]<=limit


def packed(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"))


def item(row):
    return dict(lesson=row["lesson"],edition=row["edition"],finished=row["finished"],variant=bool(row["variant"]),
                adjusted=row["initial"]!=row["final"],hint=row["hint"])


def recent(c):
    return [item(row) for row in c.execute("SELECT * FROM picture_lab_events ORDER BY finished DESC,variant DESC,seq DESC")]


def week(c,report):
    start=int(datetime.fromisoformat(report["start"]).replace(tzinfo=ZONE).timestamp())
    end=int(datetime.fromisoformat(report["end"]).replace(tzinfo=ZONE).timestamp())+86400
    return [item(row) for row in c.execute(
        """SELECT * FROM picture_lab_events WHERE finished>=? AND finished<?
           ORDER BY finished DESC,variant DESC,seq DESC""",(start,end))]


def lookup(c,p):
    require(isinstance(p.get("lesson"),str) and 0<len(p["lesson"])<=120 and
            type(p.get("edition")) is int and 0<p["edition"]<2**31 and type(p.get("variant",False)) is bool)
    return c.execute("SELECT * FROM picture_lab_events WHERE lesson=? AND edition=? AND variant=?",
                     (p["lesson"],p["edition"],int(p.get("variant",False)))).fetchone()


def record(row):
    return item(row)|dict(snapshot=json.loads(row["snapshot"]),initial=json.loads(row["initial"]),
                          final=json.loads(row["final"]))


def open_record(c,p):
    require(set(p)-{"variant"}=={"lesson","edition"})
    row=lookup(c,p)
    require(row,"这项实验还没有保存。")
    detail=record(row)
    if row["variant"]:
        detail["previous"]=record(lookup(c,p|dict(variant=False)))
    return detail


def store(c,p,now,conflict):
    require(set(p)-{"variant"}=={"lesson","edition","initial","final","hint"})
    row=lookup(c,p)
    data=catalogue()
    variant=p.get("variant",False)
    group="variants" if variant else "list"
    s=next((e for e in data[group] if e["lesson"]==p["lesson"]),None)
    if not s or p["edition"]!=data["edition"]:raise conflict("实验已更新，请刷新后再试。")
    first,last=p["initial"],p["final"]
    require(valid(s,first) and valid(s,last) and last==s["goal"],"请在操作区完成实验后再保存。")
    require(p["hint"] in ("none","before","after") and (first!=last or p["hint"]!="after"))
    if row:
        # Each comparison keeps the first voluntarily saved record, even if two tabs race.
        return dict(created=False,record=item(row))
    if variant:
        source=lookup(c,p|dict(variant=False))
        require(source is not None,"请先保存同一知识点的原实验。")
        if source["finished"]>now:raise conflict("请核对设备时间后再保存。")
        if json.loads(source["snapshot"]) not in data["list"]:
            raise conflict("原实验已经更新，请回看原记录。")
    table="picture_lab_variant" if variant else "picture_lab"
    c.execute(f"INSERT INTO {table} VALUES(?,?,?,?,?,?,?)",
              (s["lesson"],p["edition"],packed(s),packed(first),packed(last),p["hint"],now))
    return dict(created=True,record=item(lookup(c,p)))
