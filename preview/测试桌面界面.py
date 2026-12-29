import sys,tempfile,shutil,threading,http.client,json,re,subprocess
from pathlib import Path
from html.parser import HTMLParser
root=Path(__file__).resolve().parent;stage=root/'界面';sys.path.insert(0,str(root))
import 学习系统 as app
import 测试鉴权 as test_auth
class IDs(HTMLParser):
 def __init__(self):super().__init__();self.ids=[]
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if "id" in a:self.ids.append(a["id"])
def ids(s):
 p=IDs();p.feed(s);assert len(p.ids)==len(set(p.ids)),"Duplicate IDs";return set(p.ids)
new=(stage/"index.html").read_text(encoding="utf-8-sig");js=(stage/"app.js").read_text(encoding="utf-8-sig")
assert set(re.findall(r'\$\("([^"]+)"\)',js))<=ids(new),"New JS missing element"
with tempfile.TemporaryDirectory(prefix="ylearn_ui04_") as td:
 d=Path(td);(d/"界面").mkdir();(d/"内容").mkdir()
 for f in ("index.html","shelf.html","shelf.css","shelf-models.js","shelf.js","shelf-host.js","app.js","drafts.js","path.js","style.css","studio.js","lecture.js","reader.js","course.css","daily.js","daily.css","skills.js","skills.css","retention.js","retention.css","guide.js","guide.css","inquiry.js","inquiry.css","recall.js","recall.css","trial.js","trial.css","priority.js","priority.css","transfer.js","transfer.css","confidence.js","confidence.css","method.js","method.css","today.js","today.css","visual.js","visual.css","picture.js","picture.css","compare.js","compare.css","packages.js","packages.css"):
  shutil.copyfile(stage/f,d/"界面"/f)
  if f.endswith(".js"):subprocess.run(["node","--check",str(stage/f)],check=True,capture_output=True)
 route=(stage/"path.js").read_text(encoding="utf-8-sig")
 assert set(re.findall(r'\$\("([^"]+)"\)',route))<=ids(new),"Path JS missing element"
 subprocess.run(["node","--check",str(d/"界面"/"path.js")],check=True,capture_output=True)
 shutil.copyfile(root/"内容"/"示例题库.json",d/"内容"/"示例题库.json")
 app.ROOT=d
 subprocess.run(["node","--check",str(d/"界面"/"app.js")],check=True,capture_output=True)
 # Run actual navigation/question flow code in a minimal, deterministic DOM simulator.
 nav=js[js.index("function choosePanel("):js.index("function view(")]
 flow=js[js.index("function showQuestion("):js.index('if($("prevQuestion"))$("prevQuestion").addEventListener')]
 harness=r'''
const vm=require("vm"),assert=require("assert"),fs=require("fs");
function el(){return {hidden:false,disabled:false,classList:{toggle(k,v){this[k]=v}},setAttribute(k,v){this[k]=v},removeAttribute(k){delete this[k]},focus(){},scrollIntoView(){},querySelector(){return null}}}
const panels=["today","shelf","courses","practice","records","data"].map(id=>Object.assign(el(),{dataset:{panel:id}}));
const buttons=panels.map(p=>Object.assign(el(),{dataset:{go:p.dataset.panel}}));
const elements={appNav:{querySelectorAll:()=>buttons},questionPosition:el(),prevQuestion:el(),nextQuestion:el(),q0:el(),q1:el(),q2:el(),jump0:el(),jump1:el(),jump2:el()};
const c=vm.createContext({$:k=>elements[k]||null,document:{querySelectorAll:()=>panels},window:{scrollTo(){}},active:{questions:[{}, {}, {}]},activeIndex:0,currentPanel:"today",updateProgress(){}});
vm.runInContext(fs.readFileSync(process.argv[2],"utf8"),c);vm.runInContext("choosePanel('courses',false);showQuestion(1,false)",c);
assert(!panels[2].hidden&&panels[0].hidden&&buttons[2]["aria-current"]==="page");
c.window.XYShelfHost={enter(){c.visits=(c.visits||0)+1}};
vm.runInContext("choosePanel('shelf',false)",c);
assert(c.visits===1&&!panels[1].hidden&&panels[2].hidden&&buttons[1]["aria-current"]==="page");
assert(elements.q0.hidden&&!elements.q1.hidden&&elements.q2.hidden&&elements.jump1["aria-current"]==="step");
assert(!elements.prevQuestion.disabled&&!elements.nextQuestion.disabled);
vm.runInContext("showQuestion(2,false)",c);assert(elements.nextQuestion.disabled&&elements.q2.hidden===false);
delete elements.questionPosition;vm.runInContext("showQuestion(0,false)",c);
console.log("Navigation/single-question DOM simulation PASS");
'''
 logic=d/"logic.js";logic.write_text(nav+"\n"+flow,encoding="utf-8")
 check=d/"check.js";check.write_text(harness,encoding="utf-8")
 subprocess.run(["node",str(check),str(logic)],check=True,capture_output=True)
 # Exercise the real role-specific rendering code with deterministic mock API data.
 roles=js[js.index("const roleName="):js.index('$("makeInvite").addEventListener')]
 role_check=r"""
const vm=require("vm"),assert=require("assert"),fs=require("fs");
function el(tag,txt){
 return {tag,txt,hidden:true,children:[],events:{},append(...items){this.children.push(...items)},
 replaceChildren(...items){this.children=items},addEventListener(event,f){this.events[event]=f},reportValidity(){return true}};
}
// Both learner summaries must distinguish an ungraded paper from a real zero.
{
 const elements={},get=id=>elements[id]??=el(id);
 const c=vm.createContext({location:{protocol:"file:"},Option:function(){},window:{scrollTo(){}},
   document:{getElementById:get,createElement:el,querySelectorAll:()=>[]},
   Visual:{feedback(){}},Daily:{comparison(){}},Guide:{report(){}},Confidence:{result(){}},
   Retention:{outcome(){}},Insights:{applicationReport(){}},Today:{finish(){}},Paths:{report(){}}});
 vm.runInContext(fs.readFileSync(process.argv[3],"utf8"),c);
 c.renderToday=()=>{};
 for(const id of ["course","chapter"])get(id).options=[];
 for(const [score,graded_points,pending,label] of [
   [0,0,2,"尚未评分"],[0,5,1,"已评分 0 / 5"],[3,5,1,"已评分 3 / 5"],[0,10,0,"已评分 0 / 10"],[8,10,0,"已评分 8 / 10"]]){
   const r={course:"项目验收",mode:"exam",submitted:1,items:[],score,graded_points,pending,max_points:10};
   c.renderDashboard({courses:[],history:[r]});
   c.showResult(r);
   assert.strictEqual(get("history").children[0].children[2].textContent,label+" · 总分 10"+(pending?" · 待批 "+pending:""));
   assert.strictEqual(get("report").children[0].textContent,label+(graded_points?" 分":"")+"（试卷总分 10）");
   assert.strictEqual(get("report").children[1].textContent.includes("最近已提交"),pending>0);
 }
}
async function run(role){
 const calls=[],elements={},get=id=>elements[id]??=el(id);
 const c=vm.createContext({$:get,node:el,currentAccount:null,lanMode:false,Studio:{mount(){}},Daily:{connection(){},async backups(){}},Option:function(){},confirm:()=>true,
 note:(msg,bad)=>{if(bad)throw Error(msg)},loadCatalogue:async()=>calls.push("catalogue"),
 refresh:async()=>calls.push("dashboard"),showLearning:()=>{get("learningApp").hidden=false},
 api:async(path,p)=>{
   calls.push(path);
   if(path==="/api/account/me")return {role,username:"fixture"};
   if(path==="/api/account/list")return {invites:[],accounts:[{id:"a",role:"super",enabled:true,username:"fixture"}],links:[]};
   if(path==="/api/teaching/links")return [{id:"g",username:"fixture",accepted:1}];
   if(path==="/api/teaching/pending")return [{id:"q",points:5,prompt:"x",rubric:"r",response:"s"}];
   throw Error(path);
 }});
 vm.runInContext(fs.readFileSync(process.argv[2],"utf8"),c);
 await vm.runInContext("enterAccount()",c);
 assert.strictEqual(get("adminDesk").hidden,role==="learner");
 assert.strictEqual(get("learningApp").hidden,role!=="learner");
 assert.strictEqual(get("inviteDesk").hidden,role!=="super");
 assert.strictEqual(calls.includes("dashboard"),role==="learner");
 assert.strictEqual(calls.includes("catalogue"),role==="content");
 assert.strictEqual(calls.includes("/api/account/list"),role==="super");
 if(role==="teacher"){
  await get("adminBody").children[2].events.click();
  assert.strictEqual(get("adminBody").children[3].children.length,2);
 }
}
Promise.all(["super","teacher","content","learner"].map(run)).catch(e=>{console.error(e);process.exitCode=1});
"""
 logic.write_text(roles,encoding="utf-8")
 check.write_text(role_check,encoding="utf-8")
 subprocess.run(["node",str(check),str(logic),str(stage/"app.js")],check=True)
 s=app.make_server(d/"tmp.sqlite3",0);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
 test_auth.bind(s,d/"tmp.sqlite3")
 def req(path,payload=None):
  c=http.client.HTTPConnection("127.0.0.1",s.server_port,timeout=5)
  try:
   headers=test_auth.headers(f"http://127.0.0.1:{s.server_port}",payload)
   c.request("GET" if payload is None else "POST",path,None if payload is None else json.dumps(payload).encode(),headers)
   r=c.getresponse();data=r.read();assert r.status==200,(path,r.status)
   return json.loads(data) if r.headers["Content-Type"].startswith("application/json") else data.decode("utf-8")
  finally:c.close()
 try:
  assert "今日学习" in req("/") and "专注答题" in req("/")
  assert "choosePanel" in req("/app.js") and "@media" in req("/style.css")
  assert "Drafts" in req("/drafts.js")
  assert "PictureRecall" in req("/picture.js") and "#picDialog" in req("/picture.css")
  assert "Visual" in req("/visual.js") and "#visualDialog" in req("/visual.css")
  assert "Today" in req("/today.js") and "#dayDialog" in req("/today.css")
  assert "Method" in req("/method.js") and "#methodDialog" in req("/method.css")
  assert "Confidence" in req("/confidence.js") and "#confidenceDialog" in req("/confidence.css")
  assert "Transfer" in req("/transfer.js") and "#transferDialog" in req("/transfer.css")
  assert "Priority" in req("/priority.js") and "#priorityDesk" in req("/priority.css")
  assert "Trial" in req("/trial.js") and "#trialDialog" in req("/trial.css")
  assert "Recall" in req("/recall.js") and "#recallDialog" in req("/recall.css")
  assert "Inquiry" in req("/inquiry.js") and "#inquiryDialog" in req("/inquiry.css")
  assert "Guide" in req("/guide.js") and ".guideDesk" in req("/guide.css")
  assert "Compare" in req("/compare.js") and ".compareBoard" in req("/compare.css")
  assert "Retention" in req("/retention.js") and ".retention" in req("/retention.css")
  assert "Insights" in req("/skills.js") and ".skillBoard" in req("/skills.css")
  assert "Paths" in req("/path.js")
  assert "Studio" in req("/studio.js") and "Reader" in req("/reader.js") and "Lecture" in req("/lecture.js")
  assert "#sourceDialog" in req("/course.css")
  assert "Daily" in req("/daily.js") and ".weekGraph" in req("/daily.css")
  assert req("/api/dashboard")["attempt_count"]==0
  assert req("/api/courses")
  a=req("/api/start",{"mode":"exam","course":"基础英语","count":2,"minutes":1})
  assert len(a["questions"])==2 and all("answer" not in q and "explanation" not in q for q in a["questions"])
  r=req("/api/submit",{"attempt_id":a["attempt_id"],"answers":{"eng-001":0,"eng-002":True}})
  assert r["score"]==20
  assert req("/api/results/"+a["attempt_id"])["score"]==20
  assert len(req("/api/export")["results"])==1
  assert req("/api/offline/create",{"course":"基础英语","count":1})["count"]==1
 finally:s.shutdown();s.server_close();t.join(timeout=2)
print("PASS: four role desks, DOM and JS consistency, syntax, simulated navigation/single-question focus, temporary HTTP UI/resources/API/course/exam no answer leakage/grade/export/offline pack.")
