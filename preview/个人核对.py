"""Read-only comparison of one learner's saved work. No answers leave this module."""
import hashlib
import json
import time


def encoded(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf8")


def inventory(db,*,legacy=False):
    """Call inside a consistent read transaction. Older stores have no draft table."""
    hashes={}
    counts={}
    def add(key,row):
        hashes[key].update(encoded(row)+b"\n")
        counts[key]+=1

    for key in ("versions","submitted","graded","pending","drafts","cards","events","packs","returns"):
        hashes[key]=hashlib.sha256()
        counts[key]=0

    versions={}
    def remember(raw):
        for q in json.loads(raw):
            k=(q["id"],q["version"])
            value=hashlib.sha256(encoded(q)).hexdigest()
            if versions.setdefault(k,value)!=value:
                raise ValueError("同一题目版本存在不同快照，请保留原库并核对。")

    for row in db.execute("SELECT * FROM main.attempt WHERE result IS NOT NULL ORDER BY id"):
        aid,_,_,_,_,snapshot,_,result=row
        remember(snapshot)
        add("submitted",tuple(row))
        for x in json.loads(result)["items"]:
            if x["type"]=="short" and str(x.get("response") or "").strip():
                add("pending" if x["status"]=="pending" else "graded",(aid,x))
    if not legacy:
        for row in db.execute("""SELECT d.*,a.mode,a.course,a.started,a.snapshot FROM main.practice_draft d
                              JOIN main.attempt a ON a.id=d.attempt_id ORDER BY d.attempt_id"""):
            remember(row[-1])
            add("drafts",tuple(row))
    for row in db.execute("SELECT * FROM main.review_card ORDER BY question_id,version"):
        add("cards",tuple(row))
    for row in db.execute("SELECT * FROM main.review_event ORDER BY attempt_id,question_id,version"):
        add("events",tuple(row))
    for pid,created,course,chapter,snapshot,digest,receipt in db.execute(
            "SELECT id,created,course,chapter,snapshot,answer_digest,receipt FROM main.offline_pack ORDER BY id"):
        remember(snapshot)
        add("packs",(pid,created,course,chapter,snapshot))
        if receipt is not None:
            add("returns",(pid,digest,receipt))
    for k in sorted(versions):
        add("versions",(k,versions[k]))
    return {k:dict(count=counts[k],sha256=h.hexdigest()) for k,h in hashes.items()}


def report(db,learner_id,version):
    owner=hashlib.sha256(("xiaoy.check/1/"+learner_id).encode()).hexdigest()
    return dict(format="xiaoy.check/1",version=version,generated=int(time.time()),
                owner=owner,items=inventory(db))
