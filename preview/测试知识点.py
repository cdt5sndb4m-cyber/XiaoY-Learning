"""Weak-skill evidence, edition boundaries and practice with disposable learners."""
import datetime as dt
import json
from pathlib import Path
import secrets
import tempfile

from 测试学习系统 import app,req,run,stop
import 测试鉴权 as actors


def practice(base,course,answers):
    paper=req(base,"/api/start",dict(course=course,count=len(answers)))
    payload={q["id"]:v for q,v in zip(paper["questions"],answers)}
    return req(base,"/api/submit",dict(attempt_id=paper["attempt_id"],answers=payload))


def seed(db,base):
    # Two different mistakes on one concept, one of them repeated across weeks.
    old=practice(base,"方格实验",[1,0])
    stamp=dt.datetime.now(app.weekly.ZONE)-dt.timedelta(days=7)
    with app.db_open(actors.paths[db]) as c:
        aid=old["attempt_id"]
        rec=json.loads(c.execute("SELECT result FROM attempt WHERE id=?",(aid,)).fetchone()[0])
        rec.update(submitted=int(stamp.timestamp()),submitted_at_ns=int(stamp.timestamp()*10**9))
        c.execute("UPDATE attempt SET result=? WHERE id=?",(app.j(rec),aid))
    recent=practice(base,"方格实验",[1,None])
    practice(base,"基础英语",[1,False])
    practice(base,"基础英语",[0,False])
    practice(base,"基础数学",[0,True])
    return old,recent


def payload(x):
    return {k:x[k] for k in ("offset","start","attempt_id","question_id","version")}|dict(
        target_version=x["version"],latest=x["target"]["latest"])


def boundaries():
    monday=dt.datetime(2026,12,21,tzinfo=app.weekly.ZONE)
    now=int(monday.timestamp())
    def q(qid,chapter="同章",course="同课",version=1):
        return dict(id=qid,course=course,chapter=chapter,skill="同名点",version=version,source="模拟",prompt="测试")
    def r(item,t,score=0,response=False):
        return dict(submitted=now+t,attempt_id=secrets.token_hex(5),items=[dict(item,points=1,
            response=response,score=score,status="pending" if score is None else "graded")])
    a,b,c,d,e,f=q("a"),q("b","另章"),q("c",course="另课"),q("d"),q("e"),q("f")
    records=[r(a,-21*86400),r(a,-21*86400-1),r(a,-1),r(a,0,1),r(b,0),r(c,-2),
             r(d,-1),r(d,0,None,"回答"),r(e,0),r(e,0,1),r(f,-2,1),r(f,-1,0,[]),
             r(q("retired"),0),r(q("old"),0),r(q("past"),-77*86400),r(q("past"),-77*86400-1)]
    qs=[a,b,c,d,e,f,q("old",version=2),q("past")]
    four=app.weekly.skills(records,qs,{},4,now)
    assert four["start"]=="2026-11-30" and len(four["groups"])==3
    group=next(g for g in four["groups"] if g["course"]=="同课" and g["chapter"]=="同章")
    assert (group["graded"],group["missed"],group["errors"],group["repeated"])==(4,3,4,1)
    assert (group["correct"],group["pending"],group["tied"],group["wrong"])==(1,1,1,0)
    assert len(four["archived"])==2 and all("target" not in row for row in group["rows"]+four["archived"])
    assert len(app.weekly.skills(records,qs,{},1,now)["groups"])==2
    twelve=app.weekly.skills(records,qs,{},12,now)
    assert next(row for g in twelve["groups"] for row in g["rows"] if row["question_id"]=="past")["errors"]==1


def main():
    boundaries()
    with tempfile.TemporaryDirectory(prefix="xiaoy-skill-") as tmp:
        db=Path(tmp)/"synthetic.sqlite3"
        s,t,b=run(db)
        try:
            def report(n=4,role="learner"):return req(b,"/api/skills",{"weeks":n},role=role)
            def tile(n=4):return next(g for g in report(n)["groups"] if g["skill"]=="整格数")
            assert not report()["groups"]
            for bad in ({},{"weeks":True},{"weeks":2},{"weeks":"4"},{"weeks":1,"owner":"peer"}):
                req(b,"/api/skills",bad,expected=400)
            for role in ("super","teacher","content"):
                req(b,"/api/skills",{"weeks":1},role=role,expected=403)
            old,recent=seed(db,b)
            g=tile()
            assert (g["missed"],g["errors"],g["repeated"],g["wrong"])==(2,3,1,2)
            assert tile(1)["missed"]==1 and tile(1)["repeated"]==0
            first,second=g["rows"]
            assert [h["attempt_id"] for h in first["history"]]==[recent["attempt_id"],old["attempt_id"]]
            assert first["offset"]==0 and second["offset"]==1
            def clean(obj):
                if isinstance(obj,list):return all(clean(x) for x in obj)
                if isinstance(obj,dict):return not (set(obj)&{"response","expected","answer","rubric","feedback","explanation"}) and all(clean(v) for v in obj.values())
                return True
            assert clean(g)
            invite=req(b,"/api/account/invite",{"role":"learner"},role="super")
            peer={"username":"skill_peer","password":secrets.token_urlsafe(20)}
            req(b,"/api/account/setup",peer|{"activation":invite["activation"]},role=None)
            actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
            assert not report(role="peer")["groups"]
            req(b,"/api/weekly/retry",payload(first),role="peer",expected=409)
            paper=req(b,"/api/weekly/retry",payload(first))
            assert tile()["rows"][0]["target"]["resume"]
            req(b,"/api/submit",dict(attempt_id=paper["attempt_id"],answers={first["question_id"]:0}))
            req(b,"/api/weekly/retry",payload(first),expected=409)
            assert tile()["correct"]==1 and tile()["wrong"]==1
            other=req(b,"/api/weekly/retry",payload(second))
            assert other["questions"][0]["id"]==second["question_id"]
            req(b,"/api/submit",dict(attempt_id=other["attempt_id"],answers={second["question_id"]:1}))
            assert tile()["wrong"]==0 and tile()["correct"]==2 and tile()["repeated"]==1
            with app.db_open(db) as c:q=next(q for q in app.latest(c) if q["id"]==first["question_id"])
            req(b,"/api/import",dict(schema_version=1,type="questions",batch_id="test-v2",
                records=[dict(q,version=2,prompt="新版测试题")]),role="content")
            practice(b,"方格实验",[1])
            assert tile()["repeated"]==0 and tile()["wrong"]==1
            archived=report()["archived"]
            assert len(archived)==1 and archived[0]["errors"]==2 and "target" not in archived[0]
            assert report()["dashboard"]["attempt_count"]==8
        finally:stop(s,t)
    print("PASS 知识点分组、跨周边界、同题与多题、空答和待批、跨周练习、重试、版本与身份隔离。")


if __name__=="__main__":main()
