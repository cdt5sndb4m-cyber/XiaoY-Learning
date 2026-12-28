"""Synthetic application checks with HTTP, temporary accounts and real grading."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import secrets
import tempfile
import 测试鉴权 as actors
from 测试学习系统 import app, req, run, stop
from 测试知识点 import practice


def fixtures(b):
    qs=[]
    for course in ("独立","简答","空答","过期","先练","离线","旧版","草稿","同题","先交","考试","同时"):
        prefix=f"case{len(qs):03d}"
        def item(suffix,prompt):
            return dict(id=prefix+suffix,version=1,course=course,chapter="入门",skill="比较",
                prompt=course+" "+prompt,source="合成",type="single",difficulty="入门",points=2,
                options=["甲","乙"],answer=0,explanation="合成示例")
        left=item("a","先看甲")
        right=item("b","再看乙")
        if course=="简答":right.update(type="short",options=[],answer=None,rubric="说明原因")
        if course=="同题":right.update(prompt=left["prompt"].replace(" ","　 "))
        qs.extend([left,right,dict(item("c","不同章节"),chapter="其他")])
    req(b,"/api/import",dict(schema_version=1,type="questions",batch_id="transfer",records=qs),role="content")
    return qs


def correct(b,course):
    original=practice(b,course,[1])
    fixed=practice(b,course,[0])
    assert "application" not in original["items"][0]
    return fixed["items"][0]["application"]


def supplemental():
    pack=json.loads((Path(__file__).parent/"内容"/"举一反三补充题.json").read_text(encoding="utf-8"))
    originals=json.loads((Path(__file__).parent/"内容"/"示例题库.json").read_text(encoding="utf-8-sig"))["records"]
    pairs={q["id"]:q for q in pack["records"]}
    assert len(pairs)==len(pack["records"])==len(originals)==12
    for q in originals:
        follow=pairs["xyapply."+q["id"]]
        assert app.application.group(follow)==app.application.group(q)
        assert app.application.stem(follow)!=app.application.stem(q)
    with tempfile.TemporaryDirectory(prefix="xiaoy-pairs-") as tmp:
        db=Path(tmp)/"pairs.sqlite3"
        s,t,b=run(db)
        try:
            def cards():
                return {g["application"]["source"]["question_id"]:g["application"]
                        for g in req(b,"/api/skills",{"weeks":4})["groups"]}
            def grade(r,score):
                for q in r["items"]:
                    if q["type"]=="short":
                        actors.grade(b,dict(schema_version=1,type="reviews",batch_id=secrets.token_hex(12),records=[
                           dict(attempt_id=r["attempt_id"],question_id=q["id"],question_version=1,
                                score=score,feedback="合成验收")]))
            for course,wrong,right in [
                ("基础英语",[1,False,[2]],[0,True,[0,1]]),("基础数学",[0,False,0],[1,True,1]),
                ("逻辑与表达",["初答",0],["订正",2]),("学习方法",[[2],"初答"],[[0,1],"订正"]),
                ("数据分析入门",[True,0],[False,1])]:
                grade(practice(b,course,wrong),2)
                grade(practice(b,course,right),10)
            assert len(cards())==12 and all(c["state"]=="missing" for c in cards().values())
            req(b,"/api/import",pack,expected=403)
            for role in ("super","teacher","learner"):
                req(b,"/api/course/import",{"course_id":"apply_basics"},expected=403,role=role)
            assert req(b,"/api/course/import",{"course_id":"apply_basics"},role="content")["count"]==12
            assert req(b,"/api/import",pack,role="content")["duplicate"]
            assert req(b,"/api/dashboard")["questions"]==42
            for src,card in cards().items():
                assert card["state"]=="ready" and card["target"]["question_id"]=="xyapply."+src
                paper=req(b,"/api/skills/apply",app.application.command(card))
                q=paper["questions"][0]
                assert "answer" not in q and "rubric" not in q and "explanation" not in q
                value=pairs[q["id"]]["answer"] if q["type"]!="short" else "合成作答"
                r=req(b,"/api/submit",dict(attempt_id=paper["attempt_id"],answers={q["id"]:value}))
                if q["type"]=="short":
                    assert r["application"]["state"]=="pending"
                    grade(r,10)
                else:assert r["application"]["state"]=="passed"
            assert len(cards())==12 and all(c["state"]=="passed" for c in cards().values())
        finally:stop(s,t)
    print("PASS 12 个基础知识点各配一道不同题，内容管理员导入去重，10 道客观题及 2 道简答全流程。")


def main():
    supplemental()
    with tempfile.TemporaryDirectory(prefix="xiaoy-apply-") as tmp:
        db=Path(tmp)/"test.sqlite3"
        s,t,b=run(db)
        def apply(cmd,status=200,role="learner"):
            return req(b,"/api/skills/apply",cmd,expected=status,role=role)
        def card(course):
            groups=req(b,"/api/skills",{"weeks":4})["groups"]
            return next(g for g in groups if g["course"]==course)["application"]
        def finish(p,a):
            return req(b,"/api/submit",dict(attempt_id=p["attempt_id"],revision=p["revision"],
                        answers={p["questions"][0]["id"]:a}))
        def update(course):
            old=next(q for q in qs if q["course"]==course and q["id"].endswith("b"))
            req(b,"/api/import",dict(schema_version=1,type="questions",batch_id=old["id"]+"v2",
                records=[dict(old,version=2,prompt=course+" 更新题面")]),role="content")
        command=app.application.command
        try:
            qs=fixtures(b)
            assert correct(b,"基础英语")["state"]=="missing"
            assert correct(b,"同题")["state"]=="missing"
            initial=correct(b,"方格实验")
            assert initial["state"]=="ready" and initial==card("方格实验")
            assert initial["target"].keys()=={"question_id","version"}
            cmd=command(initial)
            assert cmd["target_id"]!=cmd["question_id"]
            for role in ("teacher","content","super"):apply(cmd,403,role)
            invite=req(b,"/api/account/invite",{"role":"learner"},role="super")
            peer={"username":"transfer_peer","password":secrets.token_urlsafe(20)}
            req(b,"/api/account/setup",peer|{"activation":invite["activation"]},role=None)
            actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
            apply(cmd,409,"peer")
            for bad in ({"version":True},{"target_version":True},{"answers":{}}):apply(cmd|bad,400)
            for bad in ({"target_id":cmd["question_id"]},{"attempt_id":"unknown"},{"target_id":"eng-002"},{"version":2}):
                apply(cmd|bad,409)
            with ThreadPoolExecutor(2) as pool:
                a,other=pool.map(apply,[cmd,cmd])
            assert a["attempt_id"]==other["attempt_id"] and a["reused"]!=other["reused"]
            assert a["application"] and len(a["questions"])==1 and a["questions"][0]["id"]==cmd["target_id"]
            assert not {"answer","rubric","explanation","expected","feedback"}&a["questions"][0].keys()
            req(b,"/api/draft/save",dict(attempt_id=a["attempt_id"],revision=0,position=0,answers={cmd["target_id"]:0}))
            assert card("方格实验")["state"]=="draft"
            saved=apply(cmd)
            assert saved["answers"]=={cmd["target_id"]:0}
            result=finish(saved,1)
            assert result["application"]["state"]=="passed"
            assert finish(saved,0)["duplicate"] and card("方格实验")["state"]=="passed"
            apply(cmd,409)
            repeat=practice(b,"方格实验",[0])
            assert card("方格实验")["source"]==initial["source"]
            assert repeat["items"][0]["application"]["target"]["attempt_id"]==result["attempt_id"]
            req(b,"/api/results/"+result["attempt_id"],expected=400,role="peer")
            # The first failure cannot become a pass just by retrying the very same item.
            fail=finish(apply(command(correct(b,"独立"))),1)
            assert fail["application"]["state"]=="failed"
            assert card("独立")["state"]=="failed"
            practice(b,"独立",[None,0])
            assert card("独立")["state"]=="used"
            assert req(b,"/api/results/"+fail["attempt_id"])["application"]["state"]=="failed"
            blank=finish(apply(command(correct(b,"空答"))),None)
            assert blank["application"]["state"]=="blank" and card("空答")["state"]=="blank"
            essay=finish(apply(command(correct(b,"简答"))),"我的判断依据")
            assert card("简答")["state"]=="pending" and essay["application"]["state"]=="pending"
            actors.grade(b,dict(schema_version=1,type="reviews",batch_id="teacher-check",records=[dict(
                attempt_id=essay["attempt_id"],question_id=essay["items"][0]["id"],question_version=1,score=2,feedback="说明完整")]))
            assert card("简答")["state"]=="passed"
            stale=command(correct(b,"过期"))
            update("过期");apply(stale,409)
            assert card("过期")["target"]["version"]==2
            previous=finish(apply(command(correct(b,"旧版"))),0)
            update("旧版")
            assert req(b,"/api/results/"+previous["attempt_id"])["application"]["state"]=="archived"
            assert card("旧版")["state"]=="used"
            practice(b,"先练",[0,None])
            assert correct(b,"先练")["state"]=="used"
            for course,mode in (("草稿","practice"),("考试","exam")):
                req(b,"/api/start",dict(course=course,count=2,mode=mode))
                assert correct(b,course)["state"]=="used"
            req(b,"/api/offline/create",dict(course="离线",count=2))
            assert correct(b,"离线")["state"]=="used"
            concurrent=apply(command(correct(b,"先交")))
            practice(b,"先交",[None,0])
            assert finish(concurrent,0)["application"]["state"]=="changed"
            tied=finish(apply(command(correct(b,"同时"))),0)
            other=practice(b,"同时",[None,0])
            with app.db_open(actors.paths[db]) as c:
                raw=c.execute("SELECT result FROM attempt WHERE id=?",(other["attempt_id"],)).fetchone()[0]
                stored=json.loads(raw)
                stored.update(submitted_at_ns=tied["submitted_at_ns"],submitted=tied["submitted"])
                c.execute("UPDATE attempt SET result=? WHERE id=?",(app.j(stored),other["attempt_id"]))
            assert req(b,"/api/results/"+tied["attempt_id"])["application"]["state"]=="changed"
            snap=req(b,"/api/backup/create",{"confirm":True},role="super")
            restored=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")
        finally:stop(s,t)
        copy=db.parent/"恢复副本"/restored["copy"]/app.backup.BASE
        for role in ("super","learner","teacher","content"):
            actors.creds[str(copy),role]=actors.creds[str(db),role]
        s,t,b=run(copy)
        try:
            assert card("方格实验")==result["application"]
            assert card("简答")["state"]=="passed" and card("独立")["state"]=="used"
        finally:stop(s,t)
    print("PASS 换题检验、首次答对与再订正、空答待批、题干查重、草稿考试与离线包、过期双端及恢复隔离。")


if __name__=="__main__":main()
