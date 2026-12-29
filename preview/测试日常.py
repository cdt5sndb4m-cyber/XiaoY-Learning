"""Calendar, complete backup and fresh-copy recovery on temporary synthetic stores."""
import secrets
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Event
from unittest.mock import patch

import launch
import 启动中心 as center
import 测试鉴权 as actors
from 测试学习系统 import app,req,run,stop
from 测试制作 import file,review


def periods():
    monday=int(datetime(2026,12,21,tzinfo=app.weekly.ZONE).timestamp())
    def event(at,aid,qid,response=0,score=1,v=1):
        return dict(attempt_id=aid,submitted=monday+at,items=[dict(
            id=qid,version=v,course="测试",skill="比例",prompt="合成题",points=1,response=response,
            score=score,status="graded" if score is not None else "pending")])
    rows=[event(-1,"last-sun","q",score=0),event(0,"early","q"),event(6*86400+86399,"late","q"),
          event(1,"blank","b",response=" "),event(50,"short","s",response="简答",score=None),
          event(90,"tie1","g"),event(90,"tie2","g",score=0),event(129,"new","q",score=0,v=2),
          event(7*86400,"next","n"),event(-9,"old","old",score=0),
          event(-5,"fixed","old"),event(14,"repeat","old")]
    qs=[dict(id=k,version=2 if k=="q" else 1) for k in ("q","g","s","old","n")]
    d=app.weekly.report(rows,qs,1,monday+7*86400)
    assert d["start"]=="2026-12-21" and d["end"]=="2026-12-27"
    assert d["distinct"]==5
    assert (d["answers"],d["submitted"],d["active_days"])==(7,7,2)
    assert d["counts"]==dict(wrong=1,pending=1,recovered=1,correct=1,tied=1)
    recovered=next(x for x in d["evidence"] if x["status"]=="recovered")
    assert recovered["previous"]=="last-sun" and recovered["attempt_id"]=="late" and not recovered["current"]
    assert app.weekly.report(rows,qs,0,monday+7*86400)["answers"]==1


def contents(master):
    # Compare each column of each user table, including bytes; never log row content.
    out={}
    for name,path in app.backup.files(master):
        with app.backup.readonly(path) as db:
            tables=[row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            out[name]={table:db.execute('SELECT * FROM "'+table+'" ORDER BY rowid').fetchall() for table in tables}
    return out


def menu():
    # No actual service should be launched by this routing test.
    for answers,target in [
            (["0"],None),(["3","N","0"],None),(["ad",""],None),
            (["1"],("launch.py",)),(["2"],("launch.py","--recovery")),
            (["3","Y"],("launch.py","--lan-auto","--port","8878")),
            (["4","","0"],("升级演练.py",))]:
        with patch("builtins.input",side_effect=answers),patch("builtins.print"),patch.object(center,"run_script",return_value=0) as run:
            assert center.main()==0
            if target:run.assert_called_once_with(*target)
            else:run.assert_not_called()

    with patch("builtins.input",side_effect=["5","0"]),patch("builtins.print"),patch.object(center,"run_script") as run, \
         patch.object(center.webbrowser,"open",return_value=True) as show:
        assert center.main()==0
        run.assert_not_called()
        show.assert_called_once_with((center.ROOT/"小小Y自学资料库.html").as_uri(),new=2)
    with patch("builtins.input",side_effect=["5","0"]),patch("builtins.print"), \
         patch.object(center.webbrowser,"open",return_value=False):
        assert center.main()==0


def drain_requests():
    """Closing the test server must finish existing reads before removing either database."""
    with tempfile.TemporaryDirectory(prefix="xiaoy-drain-") as tmp:
        master=Path(tmp)/"dev.sqlite3"
        s,t,b=run(master)
        entered,release,closing,closed=Event(),Event(),Event(),Event()
        dashboard,server_close=app.dashboard,s.server_close
        def hold_read(*args,**kwargs):
            data=dashboard(*args,**kwargs)
            entered.set()
            assert release.wait(10),"测试没有及时放行正在执行的读取"
            return data
        def observe_close():
            closing.set()
            server_close()
            closed.set()
        with patch.object(app,"dashboard",hold_read),patch.object(s,"server_close",observe_close),ThreadPoolExecutor(2) as pool:
            stopping=None
            try:
                reading=pool.submit(req,b,"/api/dashboard")
                assert entered.wait(10),"没有进入首页读取"
                stopping=pool.submit(stop,s,t)
                assert closing.wait(5),"没有进入服务关闭阶段"
                assert not closed.wait(0.1),"请求尚未释放数据库，测试服务已经退出"
            finally:
                release.set()
                if stopping is None:stop(s,t)
            assert reading.result(timeout=10)["questions"]==30
            stopping.result(timeout=10)
            assert closed.is_set() and not t.is_alive()
        master.rename(Path(tmp)/"released.sqlite3")
        actors.paths[master].rename(Path(tmp)/"released-learner.sqlite3")
    print("PASS 关闭测试服务会等待首页读取完成，公共库和学员库均已释放。",flush=True)


def run_check():
    menu()
    periods()
    drain_requests()
    with tempfile.TemporaryDirectory(prefix="xiaoy-recovery-") as tmp:
        root=Path(tmp)
        master=root/"dev.sqlite3"
        s,t,b=run(master)
        def admin(op,body=None,status=200):
            return req(b,"/api/backup/"+op,body,expected=status,role="super")
        def author(op,data):
            return req(b,"/api/studio/"+op,data,role="content")
        try:
            assert launch.health(s.server_port) and not launch.health(s.server_port,True)
            for role in ("teacher","content","learner"):
                req(b,"/api/backup/list",expected=403,role=role)
                for op in ("create","verify","restore"):
                    req(b,"/api/backup/"+op,{"confirm":True},expected=403,role=role)
            for role in ("teacher","content","super"):
                req(b,"/api/weekly",{"offset":0},expected=403,role=role)
                req(b,"/api/checklist",expected=403,role=role)
            for x in (-1,53,True,"1",1.5):
                req(b,"/api/weekly",{"offset":x},expected=400)
            req(b,"/api/weekly",{"offset":0,"learner":"another"},expected=400)
            admin("create",{"confirm":False},400)
            admin("restore",{"confirm":True,"id":"../dev.sqlite3"},400)
            assert not admin("list")["archives"]
            # Published and unpublished course versions are both included.
            draft=author("inspect",file())
            p=author("preview",review(draft))
            author("publish",dict(ref=draft["ref"],ticket=p["ticket"],confirm=True))
            draft=author("inspect",file(title="未发布课程"))
            author("preview",review(draft))
            req(b,"/api/path/select",{"goal":"english"})
            def answer(i):
                paper=req(b,"/api/start",{"course":"基础英语","count":1})
                return req(b,"/api/submit",{"attempt_id":paper["attempt_id"],"answers":{"eng-001":i}})
            wrong=answer(1)
            good=answer(0)
            if app.learning.available():
                req(b,"/api/rate",dict(attempt_id=good["attempt_id"],question_id="eng-001",version=1,rating=3))
            pending=req(b,"/api/start",{"course":"逻辑与表达","count":1})
            req(b,"/api/submit",dict(attempt_id=pending["attempt_id"],answers={"logic-001":"仅本人和授权老师可见"}))
            packet=req(b,"/api/offline/create",{"course":"基础数学","count":1})["template"]
            packet["answers"]={"math-001":0}
            assert not req(b,"/api/import",packet)["duplicate"]
            waiting=req(b,"/api/offline/create",{"course":"方格实验","count":2})
            assert not waiting["missing_lecture"] and "方格实验" in waiting["worksheet"]
            paper=req(b,"/api/start",{"course":"基础英语","count":2})
            aid=paper["attempt_id"]
            req(b,"/api/draft/save",dict(attempt_id=aid,revision=0,position=1,answers={"eng-001":0}))
            summary=req(b,"/api/weekly",{"offset":0})
            assert summary["distinct"]==3 and summary["answers"]==4
            assert summary["counts"]["pending"]==1 and summary["counts"]["recovered"]==1
            assert "仅本人和授权老师可见" not in str(summary)
            invite=req(b,"/api/account/invite",{"role":"learner"},role="super")
            creds={"username":"peer","password":secrets.token_urlsafe(18)}
            req(b,"/api/account/setup",dict(creds,activation=invite["activation"]),role=None)
            actors.cookies[b,"peer"]=actors.call(b,"/api/login",creds,None)[1]["Set-Cookie"].split(";",1)[0]
            assert not req(b,"/api/weekly",{"offset":0},role="peer")["answers"]
            assert not req(b,"/api/offline/list",role="peer")
            req(b,"/api/offline/download",{"pack_id":packet["pack_id"]},expected=400,role="peer")
            # After a successful login, neither normal access nor another login
            # may re-create a missing store. Even a valid peer file must fail.
            own=actors.paths[master]
            peer=app.private_path(master,req(b,"/api/account/me",role="peer")["id"])
            parked=root/"learner-original.sqlite3"
            own.rename(parked)
            missing=req(b,"/api/dashboard",expected=400)
            assert "缺失" in missing["error"] and not own.exists()
            req(b,"/api/login",actors.creds[str(master),"learner"],expected=400,role=None)
            admin("create",{"confirm":True},400)
            assert not own.exists() and not admin("list")["archives"]
            peer.rename(own)
            try:
                assert "不匹配" in req(b,"/api/checklist",expected=400)["error"]
                assert "不匹配" in req(b,"/api/export",expected=400)["error"]
            finally:
                own.rename(peer)
                parked.rename(own)
            assert not req(b,"/api/checklist",role="peer")["items"]["submitted"]["count"]
            sheet=req(b,"/api/checklist")
            blank=req(b,"/api/checklist",role="peer")
            assert sheet["owner"]!=blank["owner"] and all(x["count"]==0 for x in blank["items"].values())
            assert "仅本人" not in str(sheet) and aid not in str(sheet) and "username" not in sheet
            assert sheet["items"]["drafts"]["count"]==1 and sheet["items"]["submitted"]["count"]==4
            assert sheet["items"]["pending"]["count"]==sheet["items"]["returns"]["count"]==1
            expected=contents(master)
            snap=admin("create",{"confirm":True})
            assert snap["databases"]==3
            bid=snap["id"]
            assert admin("list")["archives"]==[snap] and admin("verify",{"id":bid})==snap
            assert "peer" not in str(snap)
            # Change live data after creating the snapshot; recovery must not overwrite any of it.
            req(b,"/api/draft/discard",dict(attempt_id=aid,revision=1))
            current=req(b,"/api/checklist")
            assert [k for k,v in current["items"].items() if sheet["items"][k]!=v]==["drafts","versions"]
            result=admin("restore",dict(id=bid,confirm=True))
            assert not req(b,"/api/dashboard")["drafts"]
            away=root/"paused.sqlite3"
            master.rename(away)
            try:
                req(b,"/api/account/status",role=None,expected=500)
                req(b,"/api/dashboard",expected=500)
                assert not master.exists()
            finally:away.rename(master)
            assert app.backup.copies(root)==[(result["copy"],bid)]
            with patch("builtins.input",return_value="1"):
                copied=app.backup.choose_copy(root)
            assert contents(copied)==expected
            # Simulate a fresh install with only the exported backup available.
            fresh=root/"clean-install"
            shutil.copytree(app.backup.select(root,bid),fresh/"备份"/bid)
            with patch("builtins.input",return_value="B1"):
                rescued=app.backup.choose_copy(fresh)
            assert not (fresh/app.backup.BASE).exists()
            assert rescued.parent.parent==fresh/"恢复副本" and contents(rescued)==expected
            # Corrupt a temporary archive. The successful copy and live database remain independent.
            damaged=app.backup.select(root,bid)/app.backup.BASE
            with damaged.open("ab") as f:f.write(b"test")
            admin("verify",{"id":bid},400)
            admin("restore",dict(id=bid,confirm=True),400)
            assert len(app.backup.copies(root))==1 and contents(copied)==expected
            assert not req(b,"/api/dashboard")["drafts"]
        finally:stop(s,t)
        for role in ("super","learner","teacher","content"):
            for target in (copied,rescued):
                actors.creds[str(target),role]=actors.creds[str(master),role]
        s,t,b=run(rescued)
        try:
            assert launch.health(s.server_port,True)
            assert req(b,"/api/draft/open",dict(attempt_id=aid))["answers"]["eng-001"]==0
            assert req(b,"/api/import",packet)["duplicate"]
            assert not (fresh/app.backup.BASE).exists()
        finally:stop(s,t)
        s,t,b=run(copied)
        try:
            assert launch.health(s.server_port,True) and not launch.health(s.server_port)
            assert req(b,"/api/account/me")["recovery"]==result["copy"]
            restored=req(b,"/api/checklist")
            assert restored["owner"]==sheet["owner"] and restored["items"]==sheet["items"]
            assert req(b,"/api/weekly",{"offset":0})==summary
            assert req(b,"/api/dashboard")["path"]["goal"]=="english"
            assert req(b,"/api/draft/open",dict(attempt_id=aid))["position"]==1
            assert req(b,"/api/import",packet)["duplicate"]
            assert req(b,"/api/results/"+wrong["attempt_id"])["score"]==0
            assert [r["state"] for r in req(b,"/api/offline/list")]==["ready","returned"]
            assert req(b,"/api/offline/download",{"pack_id":waiting["pack_id"]})==waiting
            assert req(b,"/api/studio/draft",role="content")["draft"]["title"]=="未发布课程"
        finally:stop(s,t)
        with patch("builtins.input",return_value="1"):
            assert app.backup.choose_copy(root)==copied
            private=next(p for name,p in app.backup.files(copied) if name!=app.backup.BASE)
            private.rename(root/"detached.sqlite3")
            try:app.backup.choose_copy(root)
            except ValueError as exc:assert "缺少学员库" in str(exc)
            else:raise AssertionError("不能用空库替代丢失的学员库")
            assert not private.exists()
        detached=master.with_suffix(".detached")
        master.rename(detached)
        try:app.init_db(master)
        except ValueError as exc:assert "公共库缺失" in str(exc)
        else:raise AssertionError("公共库缺失时不应自动建立空库")
        assert not master.exists()
    print("PASS 启动中心、个人核对单与隔离、周报跨周、版本、空答和待批、三库逐表逐行比对、损坏和缺库拒绝、无原库恢复登录与离线回执。")


if __name__=="__main__":run_check()
