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
 for f in ("index.html","app.js","style.css"):shutil.copyfile(stage/f,d/"界面"/f)
 shutil.copyfile(root/"内容"/"示例题库.json",d/"内容"/"示例题库.json")
 app.ROOT=d
 subprocess.run(["node","--check",str(d/"界面"/"app.js")],check=True,capture_output=True)
 # Run actual navigation/question flow code in a minimal, deterministic DOM simulator.
 nav=js[js.index("function choosePanel("):js.index("function view(")]
 flow=js[js.index("function showQuestion("):js.index('if($("prevQuestion"))$("prevQuestion").addEventListener')]
 harness=r'''
const vm=require("vm"),assert=require("assert"),fs=require("fs");
function el(){return {hidden:false,disabled:false,classList:{toggle(k,v){this[k]=v}},setAttribute(k,v){this[k]=v},removeAttribute(k){delete this[k]},focus(){},scrollIntoView(){},querySelector(){return null}}}
const panels=["today","courses","practice","records","data"].map(id=>Object.assign(el(),{dataset:{panel:id}}));
const buttons=panels.map(p=>Object.assign(el(),{dataset:{go:p.dataset.panel}}));
const elements={appNav:{querySelectorAll:()=>buttons},questionPosition:el(),prevQuestion:el(),nextQuestion:el(),q0:el(),q1:el(),q2:el(),jump0:el(),jump1:el(),jump2:el()};
const c=vm.createContext({$:k=>elements[k]||null,document:{querySelectorAll:()=>panels},window:{scrollTo(){}},active:{questions:[{}, {}, {}]},activeIndex:0,currentPanel:"today",updateProgress(){}});
vm.runInContext(fs.readFileSync(process.argv[2],"utf8"),c);vm.runInContext("choosePanel('courses',false);showQuestion(1,false)",c);
assert(!panels[1].hidden&&panels[0].hidden&&buttons[1]["aria-current"]==="page");
assert(elements.q0.hidden&&!elements.q1.hidden&&elements.q2.hidden&&elements.jump1["aria-current"]==="step");
assert(!elements.prevQuestion.disabled&&!elements.nextQuestion.disabled);
vm.runInContext("showQuestion(2,false)",c);assert(elements.nextQuestion.disabled&&elements.q2.hidden===false);
delete elements.questionPosition;vm.runInContext("showQuestion(0,false)",c);
console.log("Navigation/single-question DOM simulation PASS");
'''
 logic=d/"logic.js";logic.write_text(nav+"\n"+flow,encoding="utf-8")
 check=d/"check.js";check.write_text(harness,encoding="utf-8")
 subprocess.run(["node",str(check),str(logic)],check=True,capture_output=True)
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
print("PASS: DOM and JS consistency, syntax, simulated navigation/single-question focus, temporary HTTP UI/resources/API/course/exam no answer leakage/grade/export/offline pack.")
