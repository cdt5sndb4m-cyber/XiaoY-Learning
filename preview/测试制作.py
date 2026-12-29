"""Exercise the publication boundary with synthetic local files and identities."""
import base64
import json
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import patch

from 测试学习系统 import run,stop,req,app

EXAMPLES=Path(__file__).resolve().parent/"测试样例"
TEXT="""# 纸桥试验
学习目标：掌握 桥面
定义：桥面：纸桥上承载物品的部分。
流程：折纸 → 架桥 → 加载
把一个纸团放在桥面中间。"""
PAIR=[dict(type="single",prompt="纸桥上哪一部分承载物品？",options=["桥面","桥脚"],answer=0,
           explanation="桥面用于承载物品。",points=1),
      dict(type="boolean",prompt="把纸团放在桥面中间，可以观察桥面受力。",answer=True,
           explanation="纸团使桥面受力。",points=2)]


def file(title="纸桥试验",content=TEXT,name="纸桥.md"):
    raw=content.encode() if isinstance(content,str) else content
    return dict(title=title,file=name,data=base64.b64encode(raw).decode())


def review(d,pair=PAIR):
    return dict(ref=d["ref"],sha256=d["report"]["sha256"],checked=True,
                units=[dict(u,checked=True,questions=pair) for u in d["units"]])


def check_goals(studio):
    text="""第一章 软件交付
验收基线是指双方约定用于核对交付物的一组标准。
验收记录指的是本次核对留下的书面结果。
先核对版本，再执行用例，最后签署记录。
初验关注功能范围，终验关注交付清单。"""
    uncertain="\n部分项目可能安排复测。\n是否需要再次签字？"
    def inspect(value):
        return studio("inspect",file("交付演练",value,"交付.txt"))
    d=inspect(text+uncertain)
    assert not d["units"] and d["report"]["pendingLines"]==[6,7] and d["report"]["ignored"]==2
    for line,name in [(2,"验收基线"),(3,"验收记录")]:
        assert f"L{line} · 请给「{name}」补齐同节同名学习目标。" in d["errors"]
    updated=text.replace("验收基线是指","学习目标：理解 验收基线\n验收基线是指").replace(
        "验收记录指的是","学习目标：了解 验收记录\n验收记录指的是")
    d=inspect(updated+uncertain)
    assert d["report"]["pendingLines"]==[8,9] and d["errors"]
    assert "仍有未解决的讲义错误" in studio("preview",dict(ref=d["ref"]),400)["error"]
    d=inspect(updated)
    assert not d["errors"] and [(u["goal_line"],u["line"],u["level"]) for u in d["units"]]==[
        (2,3,"understand"),(4,5,"know")]


def main():
    with tempfile.TemporaryDirectory(prefix="studio-") as td:
        db=Path(td)/"db"
        server,t,b=run(db)
        def studio(op,data=None,status=200,role="content"):
            try:return req(b,"/api/studio/"+op,data,expected=status,role=role)
            except HTTPError as exc:raise AssertionError((op,exc.code,exc.read().decode())) from None
        def publish(d,v,status=200):
            return studio("publish",dict(ref=d["ref"],ticket=v["ticket"],confirm=True),status)
        def dash():return req(b,"/api/dashboard")
        def start():
            n=dash()["path"]["next"]
            return req(b,"/api/path/start",dict(goal=cid,**{k:n[k] for k in ("action","version","question_id")}))
        try:
            check_goals(studio)
            for role in ("super","learner","teacher"):
                studio("inspect",file(),403,role)
                studio("draft",None,403,role)
                studio("publish",{},403,role)
            studio("inspect",file(name="../source.md"),400)
            studio("inspect",file("方格实验"),400)
            studio("inspect",file(content=b"\xff\xff"),400)
            for bad in (TEXT.replace("掌握 桥面","理解 桥脚"),TEXT+"\n定义：桥面：另一种解释。",
                        TEXT+"\n先修：桥面 → 桥面",TEXT+"\n先修：某事 → 桥面",TEXT+"\n待核：？？"):
                d=studio("inspect",file(content=bad))
                assert d["errors"],bad
                studio("preview",review(d),400)
            aiken="何处承载？\nA. 桥面\nB. 桥脚\nANSWER: A\n\n放在哪里？\nA. 桥脚\nB. 桥面\nANSWER: B"
            pair=studio("questions",dict(format="aiken",text=aiken))
            assert [x["answer"] for x in pair]==[0,1]
            studio("questions",dict(format="aiken",text=aiken.replace("ANSWER: A","ANSWER: F")),400)
            gift="塔高是斜边吗？{FALSE####塔高是垂直距离。}\n\n塔高取哪段？{=垂直~斜边####取垂直距离。}"
            gp=studio("questions",dict(format="gift",text=gift))
            assert gp[0]["answer"] is False and gp[1]["answer"]==0
            assert studio("questions",dict(format="json",text=json.dumps(PAIR)))[0]==PAIR[0]
            def sample(name,status=200):
                return studio("inspect",file("纸塔观测",(EXAMPLES/name).read_bytes(),name),status)
            assert sample("check.docx")["errors"]
            word=sample("tower.docx")
            assert not word["errors"] and "tbl[1]" in word["origins"][6]["at"],word["errors"]
            w=studio("preview",review(word,gp))
            assert w["revision"]==1
            image_error=sample("image.pdf",400)["error"]
            pdf=app.studio.convert("mixed.pdf",(EXAMPLES/"mixed.pdf").read_bytes())
            if "lecture" in pdf:
                assert "没有提取到可读文字" in image_error,image_error
                assert sample("mixed.pdf")["errors"]
                print("PASS DOCX 表格定位、公式待核、混合及纯图片 PDF 拦截")
            else:
                assert pdf["report"]["failure"]["code"]=="pdf_unavailable"
                assert "PDF 待支持" in image_error,image_error
                print("SKIP PDF 缺少锁定依赖")
            d=studio("inspect",file())
            assert not d["errors"],d
            body=review(d)
            studio("preview",dict(body,sha256="bad"),400)
            studio("preview",dict(body,checked=False),400)
            studio("preview",dict(body,units=[dict(body["units"][0],quote="改写原文")]),400)
            studio("preview",review(d,[PAIR[0],PAIR[0]]),400)
            studio("preview",review(d,[PAIR[0]]),400)
            studio("preview",review(d,pair),400)
            v=studio("preview",body)
            assert studio("draft")["review"]==body
            assert dash()["questions"]==30 and not any(x["title"]==d["title"] for x in req(b,"/api/courses"))
            newer=studio("preview",body)
            publish(d,v,409)
            insert=app.import_batch
            def rollback(c,batch):
                insert(c,batch)
                raise ValueError("测试发布事务中断")
            with patch.object(app,"import_batch",rollback):
                publish(d,newer,400)
            assert dash()["questions"]==30 and not any(x["title"]==d["title"] for x in req(b,"/api/courses"))
            pub=publish(d,newer)
            publish(d,newer,409)
            cid=pub["id"]
            assert pub["count"]==2 and dash()["questions"]==32
            book=next(x for x in req(b,"/api/courses") if x["id"]==cid)
            pack=req(b,"/api/offline/create",{"course":book["title"],"count":2})
            assert TEXT in pack["worksheet"] and PAIR[0]["explanation"] not in pack["html"]
            assert req(b,"/api/offline/download",{"pack_id":pack["pack_id"]})==pack
            assert not set(['answer','explanation','rubric','prompt']) & set(book)
            assert PAIR[0]["prompt"] not in json.dumps(book,ensure_ascii=False)
            req(b,"/api/path/select",{"goal":cid})
            assert dash()["path"]["next"]["action"]=="起点诊断"
            q=start()
            assert not {"answer","rubric","explanation","expected"}&q["questions"][0].keys()
            qid=q["questions"][0]["id"]
            def submit(q,value):
                return req(b,"/api/submit",{"attempt_id":q["attempt_id"],"answers":{q["questions"][0]["id"]:value}})
            result=submit(q,0)
            assert result["score"]==1 and "L3" in result["items"][0]["source"]
            assert dash()["path"]["next"]["action"]=="换例应用"
            second=start()
            assert submit(second,True)["score"]==2
            assert dash()["path"]["next"]["action"]=="迁移自查"
            old=req(b,"/api/start",{"course":d["title"],"count":1})
            req(b,"/api/import",dict(schema_version=1,batch_id="edit",type="questions",
                records=[dict(v["questions"][0],version=2)]),expected=400,role="content")
            d2=studio("inspect",file(content=TEXT+"\n再增加一个纸团。"))
            assert d2["units"][0]["suggested"][0]["prompt"]==PAIR[0]["prompt"]
            v2=studio("preview",review(d2))
            assert v2["base"]==1 and v2["sourceChanged"]
            publish(d2,v2)
            archive=req(b,"/api/offline/download",{"pack_id":pack["pack_id"]})
            assert archive["archive"] and TEXT in archive["worksheet"] and "再增加一个纸团" not in archive["worksheet"]
            assert PAIR[0]["explanation"] not in archive["worksheet"] and "template" not in archive
            public=req(b,"/api/edition",dict(id=cid,revision=2))
            assert "suggested" not in str(public) and PAIR[0]["prompt"] not in str(public)
            assert submit(old,0)["score"]==1
            assert dash()["path"]["steps"][0]["correct"]==0 and dash()["questions"]==32
            assert req(b,"/api/edition",dict(id=cid,revision=1))["lecture"]==TEXT
            assert start()["questions"][0]["version"]==2
            more=TEXT+"\n## 承重\n学习目标：理解 承重\n定义：承重：承受的重量。\n先修：桥面 → 承重"
            d3=studio("inspect",file(content=more))
            x=review(d3)
            x["units"][1]["questions"]=[dict(q,prompt="承重观察 "+q["prompt"]) for q in PAIR]
            publish(d3,studio("preview",x))
            assert dash()["questions"]==34 and dash()["path"]["steps"][1]["blocked"]
            d4=studio("inspect",file())
            v4=studio("preview",review(d4))
            assert v4["removed"]==["承重"]
            publish(d4,v4)
            assert dash()["questions"]==32
        finally:stop(server,t)
        server,t,b=run(db)
        try:
            assert dash()["path"]["goal"]==cid and dash()["path"]["next"]["version"]==4
            assert not studio("draft")
            assert req(b,"/api/edition",dict(id=cid,revision=1))["lecture"]==TEXT
        finally:stop(server,t)
    print("PASS 课程制作、来源核对、格式转换、权限、原子发布、双题进阶、版本隔离、旧稿和重启")


if __name__=="__main__":main()
