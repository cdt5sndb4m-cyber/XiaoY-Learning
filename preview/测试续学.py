"""End-to-end draft lifecycle on loopback, using only synthetic temporary accounts."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import secrets
import tempfile
import urllib.error

import 学习系统 as app
import 测试鉴权 as actors
from 测试学习系统 import run, stop, req


def main():
    with tempfile.TemporaryDirectory(prefix="xiaoy-draft-") as tmp:
        db=Path(tmp)/"school.sqlite3"
        s,t,base=run(db)
        def call(path,body=None,status=200,role="learner"):
            return req(base,"/api/"+path,body,expected=status,role=role)
        def dashboard():
            return call("dashboard")
        try:
            assert dashboard()["drafts"]==[]
            assert len([c for c in call("courses") if c["ready"]])==5
            assert sum(c["ready"] for c in call("courses"))==18
            paper=call("start",{"course":"基础英语","count":3})
            rid={"attempt_id":paper["attempt_id"]}
            assert paper["revision"]==0
            data={**rid,"revision":0,"position":1,"answers":{"eng-001":0,"eng-002":False,"eng-003":[1,0]}}
            for patch in ({"answers":{"outside":1}},{"position":3},{"position":True},
                          {"answers":{"eng-001":True}},{"answers":{"eng-003":[0,0]}}):
                call("draft/save",data|patch,400)
            for role in ("teacher","super","content"):
                for path in ("open","save","discard"):
                    call("draft/"+path,data,403,role)
            assert call("draft/save",data)["revision"]==1
            assert call("draft/save",data)["revision"]==1
            call("draft/save",data|{"position":0},409)
            call("submit",data,409)
            call("submit",rid|{"answers":{}},409)
            call("draft/discard",data,409)
            before=dashboard()
            assert before["drafts"][0]["answered"]==3 and before["attempt_count"]==0
            assert "answers" not in before["drafts"][0] and not call("export")["results"]
            assert before["learning"]["answered"]==0 and before["wrong"]==0

            invite=call("account/invite",{"role":"learner"},role="super")
            other={"username":"classmate","password":secrets.token_urlsafe(24)}
            call("account/setup",other|{"activation":invite["activation"]},role=None)
            actors.cookies[base,"other"]=actors.call(base,"/api/login",other,None)[1]["Set-Cookie"].split(";",1)[0]
            assert not call("dashboard",role="other")["drafts"]
            for path in ("open","save","discard"):
                call("draft/"+path,data,400,"other")
            call("submit",data,400,"other")
            alien=call("account/me",role="other")["id"]
            req(base,"/api/draft/open",rid,headers={"X-Learning-Account":alien},expected=403)
            otherpaper=call("start",{"course":"学习方法","mode":"daily"})
            daily={"attempt_id":otherpaper["attempt_id"],"position":0,"revision":0,
                   "answers":{"study-002":"  复述后再看一遍。\n第二行","study-001":[]}}
            call("draft/save",daily)
            assert dashboard()["drafts"][0]["answered"]==1
            assert "复述后" not in str(dashboard()) and not call("export")["pending"]
            exam=call("start",{"mode":"exam","course":"基础英语","count":2})
            assert len(dashboard()["drafts"])==2 and "revision" not in exam
            for path in ("open","save","discard"):
                call("draft/"+path,data|{"attempt_id":exam["attempt_id"]},400)
            # A new edition must not alter a draft or smuggle in its answer key.
            q=json.loads((app.ROOT/"内容"/"示例题库.json").read_bytes())["records"][0]
            revised=q|{"version":2,"answer":1,"prompt":"第二版合成题"}
            call("import",dict(schema_version=1,type="questions",batch_id="test.draft.v2",records=[revised]),role="content")
        finally:
            stop(s,t)
        s,t,base=run(db)
        try:
            assert call("draft/open",daily)["answers"]==daily["answers"]
            call("draft/discard",daily|{"revision":1})
            call("draft/open",daily,400)
            saved=call("draft/open",rid)
            assert saved["questions"]==paper["questions"] and saved["position"]==1
            assert saved["answers"]==data["answers"]|{"eng-003":[0,1]}
            assert not any(set(q)&{"answer","expected","explanation","rubric","source"} for q in saved["questions"])

            def race(n):
                try:
                    call("draft/save",data|{"revision":1,"position":n})
                    return 200
                except urllib.error.HTTPError as e:
                    return e.code
            with ThreadPoolExecutor(2) as pool:
                assert sorted(pool.map(race,[0,2]))==[200,409]
            assert call("draft/open",rid)["revision"]==2
            submitted=data|{"revision":2}
            with ThreadPoolExecutor(2) as pool:
                results=list(pool.map(lambda _:call("submit",submitted),range(2)))
            assert sum(bool(r.get("duplicate")) for r in results)==1
            assert all(r["score"]==20 and r["items"][0]["version"]==1 for r in results)
            assert dashboard()["drafts"]==[] and dashboard()["attempt_count"]==1
            for path in ("open","save","discard"):
                call("draft/"+path,submitted,400)
            assert len(call("export")["results"])==1
            for mode in ("adaptive","review"):
                review=call("start",{"course":"基础英语","mode":mode})
                saved=call("draft/open",{"attempt_id":review["attempt_id"]})
                assert saved["mode"]==mode and saved["questions"][0]["id"]=="eng-002"
                call("draft/discard",{"attempt_id":review["attempt_id"],"revision":0})
            assert dashboard()["drafts"]==[]
            with app.db_open(db) as c:
                assert not c.execute("SELECT 1 FROM sqlite_master WHERE name='practice_draft'").fetchone()
            print("PASS: private drafts, four answer types, restart, snapshots, staff and peer isolation, conflict, discard, concurrent submit, exam exclusion.")
        finally:
            stop(s,t)


if __name__=="__main__":
    main()
