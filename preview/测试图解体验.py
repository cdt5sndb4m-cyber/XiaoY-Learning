"""Isolated file:// check of the portable file with no server or learner profile."""
from pathlib import Path
import html,json,os,subprocess,sys,tempfile

root=Path(__file__).resolve().parent
chrome=Path(os.environ["ProgramFiles"])/"Google/Chrome/Application/chrome.exe"
probe="""
let checkCount=0;
top.document.body.dataset.audit='START';
window.addEventListener('error',ev=>{
 if(!top.document.body.dataset.audit.startsWith('FAIL'))top.document.body.dataset.audit='ERROR '+checkCount+' '+innerWidth+' '+ev.message;
});
const one=s=>document.querySelector(s),check=b=>{checkCount++;if(!b)throw Error("offline")};
check(document.querySelectorAll(".card").length===21);
document.querySelectorAll("nav button")[1].click();
check(document.querySelectorAll(".card").length===7);
one(".card").click();one(".vzTry").click();
one(".vzMoveOne").click();one(".vzMoveOne").click();check(one(".vzMoveOne").disabled);
one(".vzTest").click();check(!one(".vzDiagram"));
for(const [i,v] of ["2","3","13"].entries()){
 const row=document.querySelectorAll(".vzQuery")[i];
 [...row.querySelectorAll("button")].find(x=>x.textContent===v).click();
}
one(".vzCheck").click();check(one(".vzGood").innerText.includes("第一次"));
one(".vzSwap").click();check(!one(".vzDiagram")&&one(".vzCue").innerText.includes("6 + 7"));
one(".vzClose").click();document.querySelector("nav button").click();
one("#tryScene").click();
check(one("#picDialog").open&&!one(".scBridge"));
one(".picSubmit").click();check(one(".picBad").textContent&&!one(".scBridge"));
for(const [i,reply] of ["移 3 株，剩 2 株","第一排还有三个空位"].entries()){
 const el=one("#demoField"+i);el.value=reply;el.dispatchEvent(new Event("input"));
}
one(".picSubmit").click();check(one(".scBridge .vzTray")&&one(".scResponse").innerText.includes("三个空位"));
one(".scRetell").click();check(!one(".scBridge").offsetHeight&&!one(".scResponse").offsetHeight);
one(".demoSwap").click();check(!one(".scBridge")&&one(".scPrompt").innerText.includes("Leo"));
one("#demoField0").value="Leo 和 Nia";one("#demoField1").value="Leo 正在说话。";one(".picSubmit").click();
check(document.querySelectorAll(".vzPerson").length===2);
one(".demoSwap").click();check(one(".scResponse").innerText.includes("三个空位"));
(async()=>{
const settle=async()=>{for(let i=0;i<6;i++)await Promise.resolve()};
const set=(key,s)=>{const e=one("#pc-"+key);e.value=s;e.dispatchEvent(new Event("input"))};
for(const topic of ["三株","传球"]){
 one(".demoCoach").click();await settle();
 check(!!one(".pcAdopt")&&!one("#pc-delay")&&!one(".pcPreview").textContent.includes("三个空位"));
 one(".pcAdopt").click();check(one("#pc-goal").value.length>4);one(".pcCommit").click();await settle();
 check(!!one("#pc-reason")&&!one(".pcAdvice")&&!one(".scBridge"));
 const reason=topic==="三株"?"第一排有三个空位，但是第二排只有两株。":"这次换 Nia 开口，you 指 Leo。";
 set("judgment",topic==="三株"?"不够。":"Leo");set("reason",reason);
 one(".pcCommit").click();await settle();
 check(!!one(".pcAdvice")&&!!one(".scBridge"));
 set("result","found");one(".pcInsert").click();one(".pcCommit").click();await settle();
 check(one(".pcPayoff blockquote").textContent===reason&&one(".pcMoment mark").textContent===reason);
 one(".picReturn").click();await settle();check(one(".demoCoach").textContent==="看我的变化");
 one(".demoCoach").click();await settle();check(one(".pcPayoff blockquote").textContent===reason);
 one(".picReturn").click();await settle();one(".demoSwap").click();
}
one("#picDialog").close();
/*WALK_LABS*/
// Only the test copy receives the server-side examples for a component layout check.
const panel=one("#picDialog"),caseBody=node("div",undefined,"picBody"),proof=node("div",undefined,"scBridge");
caseBody.append(proof);panel.replaceChildren(caseBody);panel.showModal();
check(testCases.length===46);
for(const item of testCases){
 proof.replaceChildren(Visual.diagram(item),node("p",item.reason));
 for(const el of [panel,caseBody,proof,...proof.querySelectorAll(".vzArt,.vzStage,.vzNode,.vzDiagram,.vzGrid")]){
   if(el.scrollWidth>el.clientWidth+1){
     top.document.body.dataset.audit="FAIL "+item.id+" "+el.className+" "+el.scrollWidth+"/"+el.clientWidth;
     throw Error("case overflow");
   }
 }
}
panel.close();panel.replaceChildren();window.scrollTo(0,0);
check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1);
top.document.body.dataset.audit="PASS";
})().catch(e=>{if(!top.document.body.dataset.audit.startsWith("FAIL"))top.document.body.dataset.audit="ERROR "+checkCount+" "+e.message});
"""

preview="""
  document.getElementById("labPlan").click();
  document.querySelector(".lbPrepSecond").click();
  document.querySelector(".lbOralReveal").click();
  const panel=document.querySelector("#labDialog"),condition=document.querySelector(".lbPrepTopic");
  const reachable=[...panel.querySelectorAll(".lbFooter button")].every(button=>{
    const r=button.getBoundingClientRect();
    return button.textContent.trim()&&r.width>30&&r.height>=40&&button.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2));
  });
  if(reachable&&innerWidth===expectedWidth&&panel.scrollWidth<=panel.clientWidth+1&&
     condition.innerText.includes("积木")&&panel.innerText.includes("塔数没变")&&!document.querySelector(".lbSave"))
       top.document.body.dataset.audit="PASS";
"""

if __name__=="__main__":
    subprocess.run(["node","构建图解体验.js","--check"],cwd=root,check=True)
    with tempfile.TemporaryDirectory(prefix=".ui-offline-",dir=root) as folder:
        folder=Path(folder)
        file=folder/"demo.html"
        probe=probe.replace("/*WALK_LABS*/",(root/"实验交互检查.js").read_text(encoding="utf-8"))
        source=(root/"小小Y图解体验.html").read_text(encoding="utf8")
        assert source.count("</script>")==1 and "<script src=" not in source
        items=json.loads((root/"图解情境.json").read_text(encoding="utf8"))
        assert all(item["prompt"] not in source for item in items)
        proofs=json.loads((root/"图解追问.json").read_text(encoding="utf8"))
        assert all(p["reason"] not in source for p in proofs.values())
        items.extend({"id":name,**case} for name,case in proofs.items())
        fixture="const testCases="+json.dumps(items).replace("<",r"\u003c")+";"
        checks=[(1280,850,True),(390,844,True)]
        if "--prep" not in sys.argv:checks.extend([(1280,850,False),(390,844,False),(320,700,False)])
        for width,height,prep in checks:
            # Pin the actual CSS viewport on Chrome builds with a minimum outer width.
            scene=preview if prep else fixture+probe
            name="教师备课" if prep else "图解目录"
            test=source.replace("</script>",f"const expectedWidth={width};"+scene+"</script>")
            test=('<!doctype html><html><meta charset="utf-8"><style>body{margin:0;overflow:hidden}'
                      'iframe{display:block;border:0}</style><body>'
                      f'<iframe width="{width}" height="{height}" srcdoc="{html.escape(test,quote=True)}"></iframe></body></html>')
            file.write_text(test,encoding="utf8")
            out=subprocess.run([str(chrome),"--headless","--disable-extensions","--no-first-run",
                "--run-all-compositor-stages-before-draw","--disable-partial-raster","--disable-gpu",
                "--no-default-browser-check","--disable-background-networking","--disable-sync",
                "--host-resolver-rules=MAP * ~NOTFOUND","--user-data-dir="+str(folder/"profile"),
                f"--window-size={width},{height}","--force-device-scale-factor=1","--virtual-time-budget=3500","--dump-dom",
                "--screenshot="+str(root/f"{name}-{width}.png"),file.as_uri()],
                capture_output=True,timeout=130,creationflags=subprocess.CREATE_NO_WINDOW,cwd=folder,
                env={**os.environ,"TEMP":str(folder),"TMP":str(folder)})
            assert out.returncode==0 and b'data-audit="PASS"' in out.stdout, (width,out.returncode,out.stdout.partition(b'data-audit="')[2][:130],out.stderr[-180:])
    if "--prep" in sys.argv:print("PASS 备课卡两种宽度，展开参考后两个按钮均可点击。")
    else:print("PASS 单文件离线体验、21 个知识点、分类、凑十操作、遮图还原、换例、独立情境两题、两题的指导再练和原话回看、46 份图解、21 个实验与换条件任务、42 份口述追问、线索、参考、选中文字、备课切题、返回配套图解和原实验、三种屏宽。")
