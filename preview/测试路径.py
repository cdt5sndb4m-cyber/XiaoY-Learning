"""Personal path checks through real HTTP APIs with disposable identities and files."""
from pathlib import Path
import secrets
import tempfile
from unittest.mock import patch

import 测试鉴权 as users
from 测试学习系统 import app, req, run, stop


def command(path):
    step=path["next"]
    return dict(goal=path["goal"],**{k:step[k] for k in ("action","question_id","version")})


def upgrade():
    """Create the pre-goal 0.6 schema in isolation, then open via the current server."""
    with tempfile.TemporaryDirectory(prefix="xiaoy-development-upgrade-") as tmp:
        db=Path(tmp)/"upgrade.sqlite3"
        def snapshot(expect_goal):
            with app.db_open(users.paths[db]) as c:
                names={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                assert ("learning_goal" in names)==expect_goal
                return {name:[tuple(r) for r in c.execute("SELECT * FROM "+name+" ORDER BY rowid")]
                        for name in ("attempt","practice_draft","review_card","review_event")}
        with patch.object(app.paths,"SCHEMA",""),patch.object(app.paths,"project",return_value={}):
            server,t,base=run(db)
            try:
                learner=req(base,"/api/account/me")["id"]
                quiz=req(base,"/api/start",{"course":"方格实验","count":1})
                q=quiz["questions"][0]
                saved=req(base,"/api/submit",dict(attempt_id=quiz["attempt_id"],answers={q["id"]:0}))
                assert saved["score"]==1
                if app.learning.available():
                    req(base,"/api/rate",dict(attempt_id=quiz["attempt_id"],question_id=q["id"],version=1,rating=3))
                paper=req(base,"/api/start",{"course":"基础英语","count":2})
                aid=paper["attempt_id"]
                req(base,"/api/draft/save",dict(attempt_id=aid,revision=0,position=1,answers={"eng-001":0}))
            finally:stop(server,t)
        before=snapshot(False)
        server,t,base=run(db)
        try:
            assert req(base,"/api/account/me")["id"]==learner
            assert req(base,"/api/dashboard")["path"]["goal"]=="free"
            draft=req(base,"/api/draft/open",{"attempt_id":aid})
            assert draft["answers"]["eng-001"]==0 and draft["position"]==1
            req(base,"/api/path/select",{"goal":"tile"})
            assert req(base,"/api/dashboard")["path"]["next"]["action"]=="换例应用"
            assert snapshot(True)==before
            with app.db_open(db) as c:
                assert not c.execute("SELECT 1 FROM sqlite_master WHERE name='learning_goal'").fetchone()
        finally:stop(server,t)
    print("PASS 临时 0.6 结构升级，账号、草稿、交卷、复习卡和评价记录保持一致。")


def due_retry():
    for grade in (1,3):
        check_due_retry(grade)


def check_due_retry(grade):
    """A missed scheduled review starts a new correction, even within the same second."""
    with tempfile.TemporaryDirectory() as tmp:
        server,t,base=run(Path(tmp)/"test.sqlite3")
        def start(action):
            path=req(base,"/api/dashboard")["path"]
            assert path["next"]["action"]==action
            return req(base,"/api/path/start",command(path))
        def submit(p,answer):
            return req(base,"/api/submit",dict(attempt_id=p["attempt_id"],revision=p["revision"],answers={qid:answer}))
        def save(p,answer):
            req(base,"/api/draft/save",dict(attempt_id=p["attempt_id"],revision=0,position=0,answers={qid:answer}))
        try:
            req(base,"/api/path/select",{"goal":"tile"})
            first=start("起点诊断")
            q,=first["questions"]
            qid=q["id"]
            rated=submit(first,1)
            assert rated["score"]==0
            if grade==3:
                rated=submit(start("错题回忆"),0)
                assert rated["items"][0]["recovered"]
            rating=dict(attempt_id=rated["attempt_id"],question_id=qid,version=q["version"],rating=grade)
            due=req(base,"/api/rate",rating)["due_at"]
            with (patch.object(app,"time") as clock,patch.object(app.learning,"time",clock),
                  patch.object(app.retention,"time",clock)):
                clock.time.return_value=due-1
                clock.time_ns.side_effect=lambda:clock.time()*10**9
                old=req(base,"/api/start",dict(course=q["course"],chapter=q["chapter"],count=1))
                assert old["questions"]==[q]
                save(old,0)
                clock.time.return_value=due
                if grade==1:
                    paper=start("到期回忆")
                else:
                    paper=req(base,"/api/retention/start",dict(attempt_id=rated["attempt_id"],plan_id=rated["attempt_id"],
                              question_id=qid,version=q["version"],due_at=due))
                assert not paper.get("answers") and submit(paper,1)["reviews"][0]["status"]=="wrong"
                previous=paper["attempt_id"]
                for i,answer in enumerate((1,1,0)):
                    action="错题回忆" if grade==3 and i==0 else "换种方法"
                    retry=start(action)
                    aid=retry["attempt_id"]
                    assert aid not in (old["attempt_id"],previous) and not retry.get("answers")
                    assert start(action)["attempt_id"]==aid
                    save(retry,answer)
                    resumed=start(action)
                    assert resumed["attempt_id"]==aid and resumed["answers"]=={qid:answer}
                    clock.time.return_value=due+i+1
                    result=submit(resumed,answer)
                    assert result["score"]==int(answer==0) and result["origin"]["attempt_id"]==previous
                    assert all(d["attempt_id"]!=aid for d in req(base,"/api/dashboard")["drafts"])
                    previous=aid
                assert result["items"][0]["recovered"]
                assert req(base,"/api/draft/open",{"attempt_id":old["attempt_id"]})["answers"]=={qid:0}
                assert req(base,"/api/results/"+paper["attempt_id"])["reviews"][0]["status"]=="wrong"
        finally:stop(server,t)


def main():
    if app.learning.available():due_retry()
    with tempfile.TemporaryDirectory(prefix="xiaoy_path_") as tmp:
        db=Path(tmp)/"test.sqlite3"
        server,t,base=run(db)

        def dashboard():
            return req(base,"/api/dashboard")
        def route():
            return dashboard()["path"]
        def select(goal):
            assert req(base,"/api/path/select",{"goal":goal})=={"goal":goal}
            return route()
        def expect(action):
            p=route()
            assert p["next"]["action"]==action,p["next"]
            return p
        def start(action):
            payload=command(expect(action))
            paper=req(base,"/api/path/start",payload)
            q,=paper["questions"]
            assert not {"answer","explanation","rubric","expected"}&q.keys()
            assert (q["id"],q["version"])==(payload["question_id"],payload["version"])
            return paper
        def submit(paper,answer):
            return req(base,"/api/submit",{"attempt_id":paper["attempt_id"],"revision":paper["revision"],
                       "answers":{paper["questions"][0]["id"]:answer}})
        def repeat(question):
            a=req(base,"/api/start",{"course":question["course"],"chapter":question["chapter"],"count":1})
            assert a["questions"]==[question]
            return a
        def grade(result,points):
            q=result["items"][0]
            users.grade(base,dict(schema_version=1,batch_id=secrets.token_hex(12),type="reviews",
                records=[dict(attempt_id=result["attempt_id"],question_id=q["id"],question_version=q["version"],
                              score=points,feedback="临时批改样例")]))
        try:
            assert req(base,"/api/health")["version"]==app.VERSION
            assert route()["goal"]=="free" and route()["next"] is None
            for role in ("teacher","content","super"):
                for op in ("select","start"):
                    req(base,"/api/path/"+op,{"goal":"both"},expected=403,role=role)
            req(base,"/api/path/select",{"goal":"unlisted"},expected=400)
            req(base,"/api/path/select",{"goal":"both","id":"another"},expected=400)
            goals=route()["goals"]
            assert len(goals)==8
            covered=set()
            for g in goals:
                p=select(g["id"])
                assert p["next"]["action"]=="起点诊断" and all(not s["ready"] for s in p["steps"])
                for step in p["steps"]:
                    assert step["source"]["quote"].startswith("定义："+step["name"])
                    assert len({e["id"] for e in step["evidence"]})==2
                    covered.add(step["id"])
            assert len(covered)==9
            assert dashboard()["attempt_count"]==0 and not dashboard()["drafts"]
            english=select("english")
            assert english["steps"][0]["id"] in english["steps"][1]["blocked"]
            # Another account on the same server must have a separate goal and attempt history.
            token=req(base,"/api/account/invite",{"role":"learner"},role="super")["activation"]
            account=dict(username="other-user",password=secrets.token_urlsafe(24))
            req(base,"/api/account/setup",dict(account,activation=token),role=None)
            users.cookies[base,"other"]=users.call(base,"/api/login",account,None)[1]["Set-Cookie"].split(";",1)[0]
            assert req(base,"/api/dashboard",role="other")["path"]["goal"]=="free"
            req(base,"/api/path/select",{"goal":"tile"},role="other")
            assert route()["goal"]=="english"
            # Revalidate the selected goal atomically. Retrying opens the same private paper.
            tile=select("tile")
            for stale in (command(english),dict(command(tile),question_id="eng-001"),dict(command(tile),version=True)):
                req(base,"/api/path/start",stale,expected=409)
            a=start("起点诊断")
            assert start("起点诊断")["attempt_id"]==a["attempt_id"] and len(dashboard()["drafts"])==1
            assert not submit(a,None)["items"][0]["rating_choices"]
            assert expect("起点诊断")["steps"][0]["state"]=="未测" and not req(base,"/api/export")["wrong"]
            a=start("起点诊断")
            q=a["questions"][0]
            submit(a,1)
            submit(start("错题回忆"),1)
            assert "连续错了 2 次" in expect("换种方法")["next"]["reason"]
            good=submit(start("换种方法"),0)
            assert expect("换例应用")["steps"][0]["evidence"][0]["recovered"]
            req(base,"/api/path/start",command(tile),expected=409)
            again=submit(repeat(q),0)
            assert expect("换例应用")["steps"][0]["correct"]==1
            assert req(base,"/api/dashboard",role="other")["path"]["steps"][0]["correct"]==0
            assert not req(base,"/api/dashboard",role="other")["drafts"]
            submit(start("换例应用"),1)
            assert expect("迁移自查")["steps"][0]["ready"]
            req(base,"/api/path/start",command(route()),expected=409)
            if app.learning.available():
                rating=dict(attempt_id=again["attempt_id"],question_id=q["id"],version=q["version"],rating=3)
                due=req(base,"/api/rate",rating)["due_at"]
                assert expect("迁移自查")["steps"][0]["evidence"][0]["due_at"]==due
                with app.db_open(users.paths[db]) as c:c.execute("UPDATE review_card SET due_at=0")
                assert expect("到期回忆")["next"]["question_id"]==q["id"]
                submit(start("到期回忆"),0)
                assert expect("迁移自查")["steps"][0]["ready"] and not dashboard()["learning"]["due"]
                bad=submit(repeat(q),1)
                again_due=req(base,"/api/rate",dict(rating,attempt_id=bad["attempt_id"],rating=1))
                waiting=expect("等待复习")["next"]
                assert not waiting["question_id"] and waiting["due_at"]==again_due["due_at"]
                with patch.object(app.learning,"SCHEDULER",None):
                    assert dashboard()["learning"]["scheduler"]=="unavailable"
                    assert expect("错题回忆")["next"]["question_id"]==q["id"]
                submit(repeat(q),0)
            # Grade a short answer twice, checking an older positive grade cannot hide new pending work.
            select("handoff")
            submit(start("起点诊断"),1)
            blank=submit(start("换例应用"),"  ")
            assert not blank["pending"] and not req(base,"/api/export")["pending"]
            pr=submit(start("换例应用"),"模拟交接一")
            assert not expect("等待批改")["next"]["question_id"]
            grade(pr,2)
            assert expect("迁移自查")["steps"][0]["ready"]
            pr2=submit(repeat(app.public_question(pr["items"][0])),"模拟交接二")
            assert expect("等待批改")["steps"][0]["correct"]==1
            assert dashboard()["learning"]["correct"]==3
            grade(pr2,1)
            assert expect("错题回忆")["next"]["question_id"]==pr2["items"][0]["id"]
            pr3=submit(start("错题回忆"),"已修订的交接内容")
            grade(pr3,2)
            assert expect("迁移自查")["steps"][0]["evidence"][1]["recovered"]
            # Select an earlier skill and demonstrate prerequisites clear after distinct answers.
            select("english")
            submit(start("起点诊断"),1)
            eng=submit(start("换例应用"),2)
            p=expect("起点诊断")
            assert p["steps"][0]["ready"] and p["steps"][1]["id"]==p["next"]["skill"]
            assert select("both")["next"]["question_id"]=="path.math.ten.check"
            if app.learning.available():
                # A due English review preempts a math error and a new English topic.
                math=start("起点诊断")
                mid=math["questions"][0]["id"]
                with app.db_open(db) as c:answer=next(x["answer"] for x in app.latest(c) if x["id"]==mid)
                submit(math,1 if answer==0 else 0)
                assert expect("错题回忆")["next"]["question_id"]==mid
                eid=eng["items"][0]["id"]
                rating=dict(attempt_id=eng["attempt_id"],question_id=eid,version=1,rating=3)
                due=req(base,"/api/rate",rating)["due_at"]
                # Advance to the real FSRS deadline without rewriting cards or review events.
                with (patch.object(app,"time") as clock,
                      patch.object(app.learning,"time",clock),
                      patch.object(app.retention,"time",clock)):
                    clock.time.return_value=due-1
                    clock.time_ns.side_effect=lambda:clock.time()*10**9
                    assert expect("错题回忆")["next"]["question_id"]==mid
                    old=repeat(app.public_question(eng["items"][0]))
                    saved=dict(attempt_id=old["attempt_id"],revision=0,position=0,answers={eid:2})
                    req(base,"/api/draft/save",saved)

                    clock.time.return_value=due
                    assert expect("到期回忆")["next"]["question_id"]==eid
                    paper=start("到期回忆")
                    assert paper["attempt_id"]!=old["attempt_id"] and not paper.get("answers")
                    assert start("到期回忆")["attempt_id"]==paper["attempt_id"]
                    assert submit(paper,2)["reviews"][0]["status"]=="correct"
                    original_draft=req(base,"/api/draft/open",{"attempt_id":old["attempt_id"]})
                    assert original_draft["answers"]==saved["answers"]
                submit(start("错题回忆"),answer)
                assert expect("换例应用")["next"]["question_id"]=="path.math.ten.apply"
            # Same timestamp in legacy data gives no ordering, hence no implied progress.
            one=good|{"submitted_at_ns":42}
            with app.account_db(db,req(base,"/api/account/me")) as c:
                app.paths.select(c,{"goal":"tile"})
                path=app.paths.project(c,app.latest(c),[one,one|{"attempt_id":"equal-time"}],app.validate_question)
                assert path["steps"][0]["evidence"][0]["state"]=="顺序待核"
                assert path["next"]["action"]=="等待核对" and not path["next"]["question_id"]
            with app.db_open(db) as c:original=next(x for x in app.latest(c) if x["id"]==q["id"])
            req(base,"/api/import",dict(schema_version=1,type="questions",batch_id="new-tile",
                records=[dict(original,version=2,prompt="新版诊断题")]),role="content")
            assert route()["error"] and not route()["next"]
            req(base,"/api/path/start",command(tile),expected=409)
            assert req(base,"/api/results/"+good["attempt_id"])["items"][0]["version"]==1
            assert select("english")["steps"][0]["ready"]
            with patch.object(app.paths,"read",side_effect=ValueError("bad config")):
                assert route()["error"] and select("free")["goal"]=="free"
            assert select("handoff")["steps"][0]["ready"]
        finally:stop(server,t)
        server,t,base=run(db)
        try:
            assert route()["goal"]=="handoff" and expect("迁移自查")["steps"][0]["ready"]
        finally:stop(server,t)
    print("PASS 8 个目标、9 个核心知识点、权限隔离、答卷与换题、错后恢复、待批与重评、过期推荐、版本变化和重启。")
    print("FSRS 到期、再次作答、降级","PASS" if app.learning.available() else "SKIP 缺少依赖")


if __name__=="__main__":
    upgrade()
    main()
