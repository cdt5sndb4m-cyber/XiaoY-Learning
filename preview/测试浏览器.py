"""Run only on a disposable loopback server and a new, isolated Chrome profile."""
import html
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile

import 测试鉴权 as actors
from 测试学习系统 import app,run,stop,req

ROOT=Path(__file__).resolve().parent
CHROME=Path(os.environ["ProgramFiles"])/"Google/Chrome/Application/chrome.exe"


def week_fixture(db,base):
    # Only in this disposable browser profile. Spread submissions over the elapsed weekdays.
    import datetime as dt
    today=dt.datetime.now(app.weekly.ZONE)
    first=today.replace(hour=0,minute=0,second=0,microsecond=0)-dt.timedelta(days=today.weekday())
    rows=[
        ("基础英语",{"eng-001":1,"eng-002":False}),
        ("基础数学",{"math-001":1,"math-002":True}),
        ("基础英语",{"eng-001":0}),
        ("逻辑与表达",{"logic-001":"临时自查示例","logic-002":2}),
        ("基础数学",{"math-001":1}),
        ("基础英语",{"eng-001":0,"eng-002":False}),
        ("基础数学",{"math-001":0}),
    ]
    for i,(course,answers) in enumerate(rows):
        q=req(base,"/api/start",{"course":course,"count":len(answers)})
        r=req(base,"/api/submit",dict(attempt_id=q["attempt_id"],answers=answers))
        moment=first+(today-first)*((i+1)/(len(rows)+1))
        with app.db_open(actors.paths[db]) as c:
            saved=json.loads(c.execute("SELECT result FROM attempt WHERE id=?",(q["attempt_id"],)).fetchone()[0])
            saved.update(submitted=int(moment.timestamp()),submitted_at_ns=int(moment.timestamp()*1e9))
            c.execute("UPDATE attempt SET started=?,result=? WHERE id=?",(saved["submitted"],app.j(saved),r["attempt_id"]))


def pack_fixture(base):
    old=req(base,"/api/offline/create",dict(course="基础数学",count=2))
    assert "math-001" in old["template"]["versions"]
    seed=json.loads((ROOT/"内容"/"示例题库.json").read_text(encoding="utf-8-sig"))
    q=next(q for q in seed["records"] if q["id"]=="math-001")
    req(base,"/api/import",dict(schema_version=1,type="questions",batch_id="pack-edit",
        records=[dict(q,version=2,prompt="改版数学题")]),role="content")
    graded=req(base,"/api/offline/create",dict(course="逻辑与表达",count=2))["template"]
    graded["answers"]={"logic-001":"浏览器临时答卷","logic-002":2}
    req(base,"/api/import",graded)


def offline_page(base,folder,args):
    # Open a temporary copy of the real standalone HTML over file://. The
    # self-test adds input events only; the shipped script does the restore.
    items=req(base,"/api/offline/list")
    row=next(x for x in items if x["course"]=="基础英语")
    data=req(base,"/api/offline/download",{"pack_id":row["pack_id"]})
    probe=r"""<script>
    (async()=>{
      const doc=document,button=doc.getElementById("text"),input=doc.getElementById("resumeFile");
      const packet=JSON.parse(doc.getElementById("pack").textContent).template;
      packet.answers={"eng-001":0,"eng-002":false};
      const read=async body=>{
        const bag=new DataTransfer();
        bag.items.add(new File([JSON.stringify(body)],"answers.json",{type:"application/json"}));
        input.files=bag.files;input.dispatchEvent(new Event("change"));
        for(let i=0;i<200&&input.disabled;i++)await new Promise(r=>setTimeout(r,20));
        if(input.disabled)throw Error("timeout");
      };
      await read(packet);
      if(!doc.getElementById("restoreStatus").textContent.includes("已答 2 / 2"))throw Error("restore");
      await read({...packet,pack_id:"unknown"});
      if(!doc.getElementById("restoreStatus").textContent.includes("不匹配"))throw Error("mismatch");
      button.click();
      const saved=JSON.parse(doc.getElementById("payload").value);
      if(saved.pack_id!==packet.pack_id||saved.answers["eng-001"]!==0||saved.answers["eng-002"]!==false)throw Error("values");
      window.scrollTo(0,0);
      doc.body.dataset.test="done";
    })().catch(e=>{document.body.dataset.test="error "+e.message});
    </script>"""
    path=folder/"离线续答.html"
    path.write_text(data["html"].replace("</body>",probe+"</body>"),encoding="utf8")
    result=subprocess.run(args+[path.as_uri()],cwd=folder,capture_output=True,timeout=90,
        encoding="utf8",errors="replace",creationflags=subprocess.CREATE_NO_WINDOW,
        env={**os.environ,"TEMP":str(folder),"TMP":str(folder)})
    marker=re.search('data-test="([^"]+)"',result.stdout)
    assert result.returncode==0 and marker and marker.group(1)=="done",marker.group(1) if marker else "no offline file result"
    print("PASS file:// standalone resume, reject mismatch, re-export 0 and false",flush=True)


def independent_fixture(db,base):
    """One prompted delayed recall and a different subject for the unassisted route."""
    import time
    from 测试分步提示 import start,save,finish,reveal
    from 测试复习效果 import move,rate
    with app.db_open(actors.paths[db]) as c:
        papers=sorted(app.learning.all_results(c),key=app.learning.stamp)
    now=int(time.time())
    assert len(papers)==3
    for i,p in enumerate(papers):move(db,p,now-(6-i)*86400)
    rate(db,base,papers[1],now-5*86400+60,now-2*86400)
    due=start(base,"方格实验","due")
    save(base,due,0,0,"")
    reveal(base,due,1)
    finish(base,due,2,0)
    req(base,"/api/guide/reflect",dict(attempt_id=due["attempt_id"],revision=0,focus="能独立讲清",
                                       support="独立完成",detail=""))
    packet=json.loads((ROOT/"内容"/"举一反三补充题.json").read_text(encoding="utf-8-sig"))
    req(base,"/api/import",packet,role="content")
    first=start(base,"基础英语","diagnose",qid="eng-001")
    finish(base,first,0,1)
    retry=start(base,"基础英语","correct",qid="eng-001")
    save(base,retry,0,1,"先找大小写字母。")
    reveal(base,retry,1)
    finish(base,retry,2,0)


def check(width,height,screen,courses=False,daily=False,packs=False,skills=False,apply=False,guide=False,compare=False,hints=False,inquiry=False,recall=False,trial=False,priority=False,transfer=False,confidence=False,method=False,today=False,picture=False,scene=False,coach=False,lab=False):
    with tempfile.TemporaryDirectory(prefix=".ui-",dir=ROOT) as tmp:
        folder=Path(tmp)
        assert folder.resolve().parent==ROOT
        shutil.copytree(ROOT/"界面",folder/"界面")
        shutil.copytree(ROOT/"内容",folder/"内容")
        db=folder/"test.sqlite3"
        app.ROOT=folder
        server,t,base=run(db)
        wall_clock=app.now
        try:
            creds=actors.creds[(str(db),"content" if courses else "learner" if screen or packs or skills or apply or guide or compare or hints or inquiry or recall or trial or priority or transfer or confidence or method or today or picture or scene or coach or lab else "super")]
            if picture or scene or coach or lab:
                if coach:
                    from 测试图解指导 import seed_scene
                    seed_scene(base)
                moment=app.now()
                app.now=lambda:moment
            if method:
                from 测试自主检查 import seed
                method_id=seed(db,base)
                moment=wall_clock()
                app.now=lambda:moment
            if transfer:
                from 测试迁移验证 import seed,retell
                retry_id=seed(db,base)
                moment=wall_clock()
                app.now=lambda:moment
            if priority:
                from 测试周报重点 import seed
                seed(db,base)
            if trial:
                from 测试再讲验证 import seed_trial
                seed_trial(base)
            if recall:
                from 测试隔天再讲 import fixture
                origin=wall_clock()-4*86400
                app.now=lambda:origin
                fixture(base)
                moment=origin+2*86400+3*3600+17*60
                app.now=lambda:moment
            if inquiry:
                from 测试追问 import seed,submitted
                submitted(base,seed(base))
            if hints:
                from 测试分步提示 import seed
                seed(base)
            if compare:
                from 测试指导对照 import seed
                seed(db,base)
            if guide:
                from 测试复习效果 import seed
                seed(db,base)
            if daily:week_fixture(db,base)
            if skills:
                from 测试知识点 import seed
                seed(db,base)
            if apply:
                from 测试换题 import correct
                from 测试知识点 import practice
                correct(base,"基础英语")
                practice(base,"方格实验",[1])
            if packs:pack_fixture(base)
            # Chrome may enforce a minimum top-level window width. Test the real CSS
            # viewport in a same-origin srcdoc frame in the disposable copy only.
            index=folder/"界面"/"index.html"
            src=html.escape(index.read_text(encoding="utf-8"),quote=True)
            index.write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
                '<link rel="stylesheet" href="style.css"><body class="probeRoot">'
                f'<iframe width="{width}" height="{height}" srcdoc="{src}"></iframe></body></html>',encoding="utf-8")
            with (folder/"界面"/"style.css").open("a",encoding="utf-8") as out:
                out.write("\n.probeRoot{margin:0;overflow:hidden}.probeRoot iframe{border:0;display:block}")
            # Only the temporary app copy contains the random credentials of a synthetic learner.
            script=folder/"界面"/"app.js"
            script.write_text(script.read_text(encoding="utf-8").replace("location.hostname","top.location.hostname"),encoding="utf-8")
            with script.open("a",encoding="utf-8") as out:
                out.write("\nconst fixtureCredentials="+json.dumps(creds)+";\n")
                if courses or daily:
                    out.write("const readerCredentials="+json.dumps(actors.creds[(str(db),"learner")])+";\n")
                elif not screen and not packs and not skills and not apply and not guide and not compare and not hints and not inquiry and not recall and not trial and not priority and not transfer and not confidence and not method and not today and not picture and not scene and not coach and not lab:
                    learner={"username":"new-learner","password":secrets.token_urlsafe(24)}
                    out.write("const newLearner="+json.dumps(learner)+";\n")
                out.write(f"const expectedWidth={width};\n")
                out.write((ROOT/("动手实验浏览器检查.js" if lab else "图解指导浏览器检查.js" if coach else "图解情境浏览器检查.js" if scene else "图解回忆浏览器检查.js" if picture else "今日学习浏览器检查.js" if today else "自主检查浏览器检查.js" if method else "把握核对浏览器检查.js" if confidence else "迁移验证浏览器检查.js" if transfer else "周报重点浏览器检查.js" if priority else "新题验证浏览器检查.js" if trial else "再讲浏览器检查.js" if recall else "追问浏览器检查.js" if inquiry else "提示浏览器检查.js" if hints else "对照浏览器检查.js" if compare else "指导浏览器检查.js" if guide else "换题浏览器检查.js" if apply else "知识点浏览器检查.js" if skills else "离线浏览器检查.js" if packs else "日常浏览器检查.js" if daily else "课程浏览器检查.js" if courses else "续学浏览器检查.js")).read_text(encoding="utf-8"))
            args=[str(CHROME),"--headless","--no-first-run","--no-default-browser-check",
                  "--disable-sync","--disable-extensions","--disable-default-apps",
                  "--disable-background-networking","--disable-component-update","--disable-gpu",
                  "--run-all-compositor-stages-before-draw","--disable-partial-raster",
                  "--disable-crash-reporter","--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                  "--user-data-dir="+str(folder/"profile"),"--force-device-scale-factor=1",
                  f"--window-size={width},{height}","--virtual-time-budget=35000","--dump-dom"]
            # Start a new browser process with the same temporary profile on each visit.
            stages=(["login","start","resume"] if screen else ["login","register","start","resume","verify"])+["path","advance"]
            if courses:stages=["login","studio","publish","shelf","book","lab","practice"]
            if daily:stages=["login","backup","switch","week","review","audit","retry","compare","next","edition"]
            if packs:stages=["login","create","shelf","return"]
            if skills:stages=["login","overview","proof","practice","verify","archive"]
            if apply:stages=["login","correct","offer","apply","proof"]
            if guide:stages=["login","home","retention","dialog","learn","outcome","proof"]
            if compare:stages=["login","compare","check","proof","practice","followup"]
            if lab:stages=["login","balance","finish","saved","repeat","pair","explain","card","shapes","roles","map","records"]
            if coach:stages=["login","share","plan","wait","ready","submit","check","done","week","custom"]
            if scene:stages=["login","plan","offer","write","resume","review","week","roles","extra","empty"]
            if picture:stages=["login","plan","waiting","first","resume","revise","explain","credit","week","history","pick","blind","round","same","support","again","variants","roles","speaker"]
            if today:stages=["login","home","visual","move","retry","speak","topics","task","choose","proof","close","paused","history"]
            if method:stages=["login","offer","schedule","ready","quiz","proof","adjust","history","prompt","evidence"]
            if confidence:stages=["login","quiz","result","plan","support","proof","feedback","week"]
            if transfer:stages=["login","offer","schedule","ready","quiz","review","feedback","history"]
            if priority:stages=["login","select","save","practice","result","check","history"]
            if trial:stages=["login","start","quiz","proof","feedback","history"]
            if recall:stages=["login","home","write","compare","check","replay","history"]
            if inquiry:stages=["login","ask","example","draft","verify","review","resume"]
            if hints:stages=["login","first","review","next","finish","unaided"]
            for i,stage in enumerate(stages):
                if coach and stage=="ready":moment+=86400
                if coach and stage=="custom":
                    moment+=86400
                    seed_scene(base,choice="practice")
                    moment=app.now()
                    app.now=lambda:moment
                if scene and stage in ("offer","roles","extra","empty"):moment+=86400
                if picture and stage in ("first","blind","support","variants","roles","speaker"):moment+=86400
                if method and stage=="ready":moment+=3*86400+60
                if method and stage=="prompt":moment+=7*86400+120
                if method and stage in ("adjust","evidence"):
                    from 测试自主检查 import view
                    from 测试复习效果 import move
                    move(db,view(base,method_id),moment,started=moment)
                if transfer and stage=="ready":
                    moment+=3*86400+60
                    retell(base,retry_id)
                if recall and stage=="replay":moment+=86400+5400
                if hints and stage=="unaided":independent_fixture(db,base)
                if skills and stage=="archive":
                    with app.db_open(db) as c:
                        original=next(q for q in app.latest(c) if q["course"]=="方格实验")
                    req(base,"/api/import",dict(schema_version=1,type="questions",batch_id="skill-edition",
                        records=[dict(original,version=2,prompt="新版整格题")]),role="content")
                if daily and stage=="edition":
                    seed=json.loads((ROOT/"内容"/"示例题库.json").read_text(encoding="utf-8-sig"))
                    q=next(q for q in seed["records"] if q["id"]=="eng-001")
                    revised=dict(q,version=2,prompt="哪一个是大写字母 A？",options=["B","A","C"],answer=1)
                    req(base,"/api/import",dict(schema_version=1,type="questions",batch_id="week-edit",
                        records=[revised]),role="content")
                if packs and stage=="return" and width==1280:
                    offline_page(base,folder,args)
                capture=[]
                if lab and stage in ("balance","finish","saved","repeat","pair","explain","card","shapes","roles","map","records"):
                    title={"balance":"积木平均分","finish":"积木再调整","saved":"积木变化","repeat":"换条件分积木","pair":"两轮积木","explain":"口述核对","card":"口述提问卡","shapes":"换标准","roles":"换人开口","map":"实验足迹","records":"实验周报"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if coach and stage in ("share","plan","ready","submit","done","week","custom"):
                    title={"share":"请教预览","plan":"指导动作","ready":"遮住建议","submit":"摘录依据",
                           "done":"我的变化","week":"图解指导周报","custom":"另题核对"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if scene and stage in ("offer","write","resume","review","roles","empty"):
                    title={"offer":"图解试题入口","write":"情境判断","resume":"情境图解","review":"情境自评",
                           "roles":"电台对话","empty":"情境用尽"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if picture and stage in ("waiting","first","resume","revise","credit","week","history","blind","round","support","speaker"):
                    title={"waiting":"约好还原","first":"空图回忆","resume":"原图订正","revise":"换例解释","credit":"还原收获","week":"还原周报","history":"还原对照",
                           "blind":"换例首答","round":"两轮首答","support":"原例回看","speaker":"说话人首答"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if today and stage in ("home","visual","move","retry","speak","topics","choose","proof","close","paused"):
                    title={"home":"今日学习","visual":"凑十图解","move":"亲手凑十","retry":"遮图还原","speak":"图解反馈","topics":"说话人图解",
                           "choose":"今日改选","proof":"订正反馈","close":"今日收尾","paused":"收尾首页"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if method and stage in ("offer","quiz","proof","history","evidence"):
                    title={"offer":"约定自查","quiz":"自主检查","proof":"自查核对","history":"自查依据","evidence":"自查提醒前后"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if confidence and stage in ("quiz","result","plan","proof","week"):
                    title={"quiz":"交卷前把握","result":"把握与得分","plan":"把握自查","proof":"两次判断","week":"把握周报"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if transfer and stage in ("offer","schedule","ready","quiz","review","history"):
                    title={"offer":"约定换题","schedule":"等待换题","ready":"到期换题","quiz":"湿地换题","review":"三次作答","history":"迁移核对"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if priority and stage in ("select","save","practice","history"):
                    title={"select":"下周重点","save":"周报任务","practice":"同题复练","history":"复练回看"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if trial and stage in ("start","quiz","proof","history"):
                    title={"start":"新题验证","quiz":"新题作答","proof":"再讲与首答","history":"验证反馈"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if recall and stage in ("home","write","compare","check","replay","history"):
                    title={"home":"再讲首页","write":"隔天再讲","compare":"再讲对照","check":"再讲核对","replay":"再讲回看","history":"再讲历史"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if inquiry and stage not in ("login","resume"):
                    title={"ask":"我的追问","example":"追问分享","draft":"新例验证","verify":"核对新例","review":"追问复盘"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if hints and stage not in ("login","unaided"):
                    title={"first":"一步提示","review":"提示前后","next":"轻提示","finish":"撤提示对照"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if compare and stage in ("compare","check","followup"):
                    title={"compare":"指导对照","check":"核对反馈","followup":"反馈后再练"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if guide and stage not in ("login","proof"):
                    title={"home":"指导首页","retention":"复习效果","dialog":"学习指导单","learn":"指导练习","outcome":"指导复盘"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if apply and stage in ("correct","offer","apply"):
                    title={"correct":"订正后换题","offer":"举一反三","apply":"换题检验"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if skills and stage in ("overview","proof","practice"):
                    title={"overview":"薄弱知识点","proof":"知识点明细","practice":"专项练习"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if packs and stage=="shelf":
                    capture=["--screenshot="+str(ROOT/f"离线包-{width}.png")]
                if daily and stage=="audit":
                    capture=["--screenshot="+str(ROOT/f"个人核对-{width}.png")]
                if daily and stage in ("retry","compare"):
                    title="指定复练" if stage=="retry" else "订正对照"
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if daily and stage in ("backup","week"):
                    title="本机备份" if stage=="backup" else "学习周报"
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if courses and stage in ("studio","shelf","book","lab"):
                    title={"studio":"课程制作","shelf":"课程书架","book":"知识树阅读","lab":"方格实验"}[stage]
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                if screen and stage in ("resume","advance"):
                    title="续学首页" if stage=="resume" else "目标学习"
                    capture=["--screenshot="+str(ROOT/f"{title}-{width}.png")]
                p=subprocess.run(args+capture+[base+"/?stage="+stage+("&screen" if screen else "")],cwd=folder,timeout=90,
                             capture_output=True,encoding="utf-8",errors="replace",
                             creationflags=subprocess.CREATE_NO_WINDOW,
                             env={**os.environ,"TEMP":tmp,"TMP":tmp})
                mark=re.search('data-audit="([^"]+)"',p.stdout)
                status=mark.group(1) if mark else "no probe result"
                print(width,height,stage,p.returncode,status,flush=True)
                expected="NEXT "+stages[i+1] if i+1<len(stages) else "PASS "+stage
                if p.returncode or status!=expected:
                    print("DOM length",len(p.stdout),"found page","学习训练营" in p.stdout,flush=True)
                    raise RuntimeError("Browser probe failed")
        finally:
            stop(server,t)
            app.now=wall_clock
            app.ROOT=ROOT


if __name__=="__main__":
    for size in [(1280,850),(390,844)]:
        check(*size,"--screens" in sys.argv,"--courses" in sys.argv,"--daily" in sys.argv,"--packs" in sys.argv,"--skills" in sys.argv,"--apply" in sys.argv,"--guide" in sys.argv,"--compare" in sys.argv,"--hints" in sys.argv,"--inquiry" in sys.argv,"--recall" in sys.argv,"--trial" in sys.argv,"--priority" in sys.argv,"--transfer" in sys.argv,"--confidence" in sys.argv,"--method" in sys.argv,"--today" in sys.argv,"--picture" in sys.argv,"--scene" in sys.argv,"--coach" in sys.argv,"--lab" in sys.argv)
