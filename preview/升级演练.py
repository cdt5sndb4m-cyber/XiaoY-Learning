"""Windows synthetic upgrade rehearsal. No source argument and no live store access."""
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import patch
import json
import os
import secrets
import shutil
import sqlite3
import sys
import tempfile
import threading

import 个人核对 as audit

ROOT=Path(__file__).resolve().parent
TOOLS=ROOT/"演练工具"


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def fingerprint(folder):
    import hashlib
    def digest(path):
        with path.open("rb") as f:
            return hashlib.file_digest(f,"sha256").hexdigest()
    return {p.relative_to(folder).as_posix():digest(p) for p in folder.rglob("*") if p.is_file()}


@contextmanager
def reader(path):
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        yield db


def legacy_fixture(root):
    # This script runs in its own process. The two app versions use identical
    # module names, so restore the import state before loading the development app.
    require((TOOLS/"合成演练.py").is_file(),"缺少演练工具，请下载完整仓库。")
    with patch.dict(sys.modules),patch.object(sys,"path",[str(TOOLS),*sys.path]):
        import 合成演练 as demo
        mig=demo.mig
        require(mig.ROOT==TOOLS and demo.old.ROOT==ROOT.parent,"旧版程序路径不匹配。")
        require(mig.app.learning.available() and demo.old.learning.available(),"请先按仓库说明在根目录安装可选 FSRS 依赖。")
        for name in ("离线迁移","旧版表结构","学习系统","学习反馈","账号","课程离线"):
            shutil.copyfile(TOOLS/(name+".py"),root/(name+".py"))
        # The legacy preflight hashes its own six files in ROOT. Only the
        # scratch copies and the newly generated synthetic package are writable.
        with patch.object(mig,"ROOT",root):
            source=root/"input"
            facts=demo.create(source)
            original=fingerprint(source)
            args=("input","isolated")
            def blocked(fn,expected):
                try:fn()
                except mig.Blocked as exc:
                    require(expected in str(exc),"未在预期的环节拦截。"+str(exc))
                else:raise ValueError("异常输入未被拦截。")
                require(not (root/"isolated").exists(),"失败后不能留下目标库。")
            for file,reason in [("claims.json","本人认领"),("proofs.json","批次")]:
                path=source/file
                saved=path.read_bytes()
                data=json.loads(saved)
                if file=="claims.json":data["mappings"][1]["owner_confirmed"]=False
                else:data.pop()
                try:
                    demo.save(source,file,data)
                    blocked(lambda:mig.dry_run(*args),reason)
                finally:path.write_bytes(saved)
            require(fingerprint(source)==original,"合成输入在预检后发生变化。")
            plan=mig.dry_run(*args)
            blocked(lambda:mig.apply(*args,"0"*64),"计划")
            require(len(plan["plan"]["mappings"])==3 and len(plan["plan"]["versions"])==4,"旧库清点不符。")
            print("1/4  3 个合成账号、4 个题目版本。归属未确认、缺少批次原文、过期计划均已拦截。",flush=True)
            codes={key:secrets.token_urlsafe(24) for key in (demo.SUPER,demo.NEW,demo.OTHER,demo.THIRD)}
            result=mig.apply(*args,plan["plan_sha256"],lambda a:codes[a["id"]])
            require(result["status"]=="STAGED" and result["plan_sha256"]==plan["plan_sha256"],"分库计划未完成。")
            require(fingerprint(source)==original,"合成源文件已变化。")
            return demo,original,plan["plan"],result["files_sha256"],facts,codes


def compare_rows(before,after,tables):
    with reader(before) as a, reader(after) as b:
        a.text_factory=b.text_factory=bytes
        for table in tables:
            sql=f'SELECT rowid,* FROM "{table}" ORDER BY rowid'
            require(a.execute(sql).fetchall()==b.execute(sql).fetchall(),"迁移前后原始记录不同。"+table)


def prepare_preview(app,root,plan,expected,inject=None):
    """Only the verified, isolated candidate gets the additive development schema."""
    src=root/"isolated"
    dest=root/"preview"
    base=app.backup.BASE
    require(not os.path.lexists(dest),"目标已存在，不允许覆盖。")
    require(fingerprint(src)==expected and set(expected)==set(plan["tables"]),"分库文件已变化。")
    # Exact names are derived from the three identities, never from input filenames.
    route={"isolated.sqlite3":base}
    for mapping in plan["mappings"]:
        name=app.auth.check_id(mapping["new_id"])+".sqlite3"
        route["isolated.sqlite3-private/"+name]=app.backup.PRIVATE+"/"+name
    require(set(route)==set(expected),"待升级的学员库与名单不一致。")
    with tempfile.TemporaryDirectory(prefix=".checking-",dir=root) as td:
        stage=Path(td)/"db"
        (stage/app.backup.PRIVATE).mkdir(parents=True)
        for old,new in route.items():
            path=stage/new
            shutil.copyfile(src/old,path)
            require(app.backup.file_digest(path)==expected[old],"写入前校验未通过。")
            master=new==base
            with app.db_open(path) as c:
                marker=c.execute("PRAGMA application_id").fetchone()[0]
                require(marker==(0x594D4731 if master else 0),"迁移候选标记错误。")
                schema=(app.COMMON_SCHEMA+app.auth.SCHEMA+app.studio.SCHEMA if master else
                        app.SCHEMA+app.learning.SCHEMA+app.offline.SCHEMA+app.paths.SCHEMA)
                c.executescript("BEGIN IMMEDIATE;\n"+schema+"\nCOMMIT;")
            if inject:inject(path,master)
            app.backup.inspect_db(path,not master)
            extra=("account","invitation","teaching","isolation_v1") if master else ()
            compare_rows(src/old,path,(*plan["tables"][old],*extra))
        app.init_db(stage/base)
        require(set(dict(app.backup.files(stage/base)))==set(route.values()),"临时库清单不完整。")
        require(fingerprint(src)==expected,"候选在写入期间被改动。")
        # The script only runs on Windows, where rename refuses existing targets.
        stage.rename(dest)
    return dest/base


@contextmanager
def local_session(app,master,demo,passwords):
    import 测试鉴权 as actors
    from 测试学习系统 import req
    server=app.make_server(master,0)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    base=f"http://127.0.0.1:{server.server_port}"
    try:
        require(not server.activation.take_display_code(),"不应重新激活。")
        for key,user in [(demo.SUPER,"demo_super")]+[(new,name) for _,name,_,new in demo.USERS]:
            data={"username":user,"password":passwords[key]}
            headers=actors.call(base,"/api/login",data,None)[1]
            actors.cookies[base,key]=headers["Set-Cookie"].split(";",1)[0]
        def call(key,route,body=None,status=200):
            return req(base,"/api/"+route,body,expected=status,role=key)
        yield call
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
        for key in passwords:actors.cookies.pop((base,key),None)


def drill(root):
    demo,original,plan,hashes,facts,codes=legacy_fixture(root)
    import 学习系统 as app
    require(app.ROOT==ROOT and demo.old.ROOT!=app.ROOT,"程序版本未正确隔离。")
    source=root/"input"
    def fault(path,is_master):
        if not is_master:
            with app.db_open(path) as db:
                db.execute("UPDATE attempt SET result='{}' WHERE result IS NOT NULL")
    try:prepare_preview(app,root,plan,hashes,fault)
    except ValueError as exc:require("原始记录不同" in str(exc),"未识别写入差异。")
    else:raise ValueError("写入差异未被拦截。")
    require(not (root/"preview").exists() and not list(root.glob(".checking-*")),"失败后存在半成品。")
    master=prepare_preview(app,root,plan,hashes)
    compare_rows(source/demo.DB,master,("question",))
    before={}
    for old,_,_,new in demo.USERS:
        legacy=demo.dbfile(source,old)
        compare_rows(legacy,app.private_path(master,new),demo.mig.HISTORY)
        with reader(legacy) as db:before[new]=audit.inventory(db,legacy=True)
    print("2/4  已分离首管理员的学习记录。原题、答卷、复习卡、评价和离线包逐行一致，写入差异已拦截。",flush=True)
    saved={}
    with local_session(app,master,demo,codes) as call:
        call(demo.SUPER,"checklist",status=403)
        staff=call(demo.SUPER,"account/list")
        require(len(staff["accounts"])==4 and not staff["invites"] and not staff["links"],"新身份或授权异常。")
        for i,(old,name,_,new) in enumerate(demo.USERS):
            me=call(new,"account/me")
            require(me["id"]==new and me["role"]=="learner" and me["username"]==name,"账号归属不符。")
            sheet=call(new,"checklist")
            require(sheet["items"]==before[new],"九项核对不符。")
            row=call(new,"results/"+facts[old]["attempt"])
            short=next(x for x in row["items"] if x["id"]=="beta")
            require(short["response"]==demo.ORIGINAL+name and short["score"]==9 and short["feedback"]=="合成批改","简答原文或批改不符。")
            peer=demo.USERS[(i+1)%3][0]
            call(new,"results/"+facts[peer]["attempt"],status=400)
            call(new,"import",facts[peer]["pack"],400)
            require(call(new,"import",facts[old]["pack"])["duplicate"],"重复回传。")
            call(new,"import",facts[old]["pending"],400)
            dash=call(new,"dashboard")
            require(dash["questions"]==3 and dash["attempt_count"]==2 and not dash["drafts"],"示例题或未交考试混入进度。")
            require(not dash["path"]["goals"] and not dash["path"].get("error"),"推荐了未导入的路径题。")
            q=call(new,"start",{"course":"合成课程","count":2})
            require(q["questions"][0]["version"]==2,"当前题版错误。")
            aid=q["attempt_id"]
            call(new,"draft/save",dict(attempt_id=aid,answers={"alpha":False,"beta":name},position=1,revision=0))
            saved[new]=(aid,call(new,"checklist")["items"])
            require(saved[new][1]["drafts"]["count"]==1,"练习草稿没有保存。")
        snap=call(demo.SUPER,"backup/create",{"confirm":True})
        require(snap["databases"]==4,"备份未覆盖所有学员。")
        copy=call(demo.SUPER,"backup/restore",{"id":snap["id"],"confirm":True})
        for new,(aid,_) in saved.items():
            call(new,"draft/discard",dict(attempt_id=aid,revision=1))
            require(not call(new,"dashboard")["drafts"],"演练库草稿仍存在。")
    print("3/4  每个学员的九项核对通过，跨账号读取被拒绝。离线重复回传未重记，过期题版未计分。",flush=True)
    restored=master.parent/"恢复副本"/copy["copy"]/app.backup.BASE
    with local_session(app,restored,demo,codes) as call:
        for _,name,_,new in demo.USERS:
            aid,items=saved[new]
            require(call(new,"account/me")["recovery"]==copy["copy"],"副本标记不符。")
            require(call(new,"checklist")["items"]==items,"恢复后核对单不一致。")
            draft=call(new,"draft/open",dict(attempt_id=aid))
            require(draft["position"]==1 and draft["answers"]=={"alpha":False,"beta":name},"恢复后草稿不符。")
    # Reopen the untouched original through the old reader. No production launch.
    for old,_,_,new in demo.USERS:
        path=demo.dbfile(source,old)
        with demo.old.db_open(path.as_uri()+"?mode=ro&immutable=1") as db:
            data=demo.old.export(db)
            require(len(data["results"])==2 and len(data["review_ratings"])==2,"旧版回读不符。")
            require(audit.inventory(db,legacy=True)==before[new],"回退时原记录不一致。")
    require(fingerprint(source)==original and fingerprint(root/"isolated")==hashes,"原库或分库候选已变化。")
    print("4/4  恢复副本重新登录，三份草稿的选项、文字和位置一致。旧程序只读回查通过，合成源文件逐字节未变。")


def main():
    require(os.name=="nt" and __debug__,"请在 Windows 以普通模式运行演练。")
    require(len(sys.argv)==1,"演练不接收数据路径或其他参数。")
    print("仅演练合成账号。临时使用本机回环，结束后清理测试数据。",flush=True)
    with tempfile.TemporaryDirectory(prefix="xiaoy-upgrade-") as tmp:
        drill(Path(tmp).resolve())
    print("PASS  合成迁移与回滚演练完成。未核实真实归属，未切换正式版。")


if __name__=="__main__":
    main()
