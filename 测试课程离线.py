"""v0.3 course and portable offline pack: temporary database and local HTTP only."""
import importlib.util, json, tempfile, threading, urllib.request, urllib.error, re, subprocess
from pathlib import Path
import 测试鉴权 as test_auth
p=Path(__file__).resolve().parent/"学习系统.py"
spec=importlib.util.spec_from_file_location("learning_v03",p)
app=importlib.util.module_from_spec(spec);spec.loader.exec_module(app)
def req(base,path,data=None,status=200):
    r=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers=test_auth.headers(base,data))
    try:
        with urllib.request.urlopen(r,timeout=6) as res:
            assert res.status==status,(res.status,status)
            return json.load(res) if res.headers["Content-Type"].startswith("application/json") else res.read().decode("utf-8-sig")
    except urllib.error.HTTPError as e:
        if e.code!=status:raise
        return json.load(e)
def run(db):
    s=app.make_server(db,0);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
    test_auth.bind(s,db)
    return s,t,f"http://127.0.0.1:{s.server_port}"
def stop(s,t):s.shutdown();s.server_close();t.join(timeout=2)
def main():
    with tempfile.TemporaryDirectory(prefix="ylearn_v03_") as temp:
        db=Path(temp)/"test.sqlite3";s,t,base=run(db)
        course="AI素养与高效交互";chapter="01 明确目标"
        try:
            assert "下载离线练习包" in req(base,"/") and "课程讲义" in req(base,"/")
            assert "offlinePack" in req(base,"/app.js")
            catalog=req(base,"/api/courses")
            ai=next(c for c in catalog if c["title"]==course)
            assert ai["ready"]==0 and ai["prepared"]==12 and "学习目标" in ai["lecture"]
            assert req(base,"/api/dashboard")["attempt_count"]==0
            req(base,"/api/offline/create",{"course":course,"count":12},400)
            receipt=req(base,"/api/course/import",{"course_id":ai["id"]})
            assert receipt["count"]==12 and req(base,"/api/course/import",{"course_id":ai["id"]})["duplicate"]
            assert req(base,"/api/dashboard")["attempt_count"]==0
            assert next(c for c in req(base,"/api/courses") if c["title"]==course)["ready"]==12
            live=req(base,"/api/start",{"course":course,"chapter":chapter,"count":30})
            assert live["questions"] and all(q["chapter"]==chapter and q["course"]==course for q in live["questions"])
            req(base,"/api/start",{"course":"全部","chapter":chapter,"count":10},400)
            pack=req(base,"/api/offline/create",{"course":course,"count":30})
            assert pack["count"]==12
            assert req(base,"/api/dashboard")["attempt_count"]==0
            assert "Web" not in pack["template"]["type"] and pack["template"]["type"]=="offline_answers"
            assert set(pack["template"]["answers"].values())=={None}
            assert "connect-src 'none'" in pack["html"] and "noscript" in pack["html"] and "回传 JSON 模板" in pack["worksheet"]
            assert "学习目标" in pack["html"] and "学习目标" in pack["worksheet"]
            # Pack has no answer keys. JS and template only contain versioned IDs/types, never grading rubric.
            embedded=re.search(r'<script type="application/json" id="pack">(.*?)</script>',pack["html"],re.S)
            data=json.loads(embedded.group(1));assert data["template"]==pack["template"]
            assert set(data)=={"template","types","ids"}
            assert json.loads(pack["worksheet"].split("=== 回传 JSON 模板：复制下方完整内容到备忘录，填写 answers ===\n",1)[1])==pack["template"]
            script=re.findall(r'<script>(.*?)</script>',pack["html"],re.S)[0]
            assert "fetch(" not in script and "XMLHttpRequest" not in script
            inline=Path(temp)/"offline-check.js";inline.write_text(script,encoding="utf-8")
            subprocess.run(["node","--check",str(inline)],check=True,capture_output=True)
            harness=Path(temp)/"offline-vm-check.js"
            fixture=Path(temp)/"offline-fixture.json";fixture.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
            harness.write_text(r'''const vm=require("vm"), fs=require("fs"), assert=require("assert");
const [scriptPath,dataPath]=process.argv.slice(2);
const d=JSON.parse(fs.readFileSync(dataPath,"utf8")),handlers={},mem={};
const fields=d.types.map(t=>t==="short"?[{value:"离线测试"}]:t==="multiple"?[{value:"0",checked:true},{value:"1",checked:true}]:t==="boolean"?[{value:"true",checked:false},{value:"false",checked:true}]:[{value:"0",checked:true}]);
const form={querySelectorAll:s=>fields[Number(s.match(/q(\d+)/)[1])],addEventListener:(e,f)=>handlers[e]=f};
let click=false,download="",blobText="";
const payload={value:"",focus(){},select(){}},status={textContent:""};
const els={pack:{textContent:JSON.stringify(d)},answers:form,payload,status,make:{addEventListener:(e,f)=>handlers.make=f},text:{addEventListener:(e,f)=>handlers.text=f}};
const context=vm.createContext({document:{getElementById:k=>els[k],createElement:()=>({set download(v){download=v},click(){click=true}})},localStorage:{getItem:k=>mem[k]||null,setItem:(k,v)=>mem[k]=v},Blob:class{constructor(parts){blobText=parts.join("")}},URL:{createObjectURL:()=>"blob:test",revokeObjectURL(){}},setTimeout:f=>f()});
vm.runInContext(fs.readFileSync(scriptPath,"utf8"),context);
handlers.input();assert(Object.keys(mem).length===1);
handlers.text();const out=JSON.parse(payload.value);
assert(out.pack_id===d.template.pack_id && out.type==="offline_answers");
for(let i=0;i<d.ids.length;i++){const v=out.answers[d.ids[i]],t=d.types[i]; if(t==="short")assert.equal(v,"离线测试");else if(t==="multiple")assert.deepEqual(v,[0,1]);else if(t==="boolean")assert.strictEqual(v,false);else assert.strictEqual(v,0)}
handlers.make();assert(click&&download.endsWith(".json")&&JSON.parse(blobText).pack_id===out.pack_id);
console.log("offline JS simulated DOM: collect/save/copy/export PASS");
''',encoding="utf-8")
            subprocess.run(["node",str(harness),str(inline),str(fixture)],check=True,capture_output=True)
            # Tampering, unknown package, blank response cannot add records.
            req(base,"/api/import",pack["template"],400)
            bad=json.loads(json.dumps(pack["template"]));bad["versions"][next(iter(bad["versions"]))]=999
            req(base,"/api/import",bad,400)
            req(base,"/api/import",dict(pack["template"],score=100),400)
            req(base,"/api/import",dict(pack["template"],pack_id="unknown",batch_id="unknown"),400)
            assert req(base,"/api/dashboard")["attempt_count"]==0
            source=json.loads((p.parent/"内容"/"AI素养与高效交互_入门题库.json").read_text(encoding="utf-8-sig"))
            qmap={q["id"]:q for q in source["records"]}
            returned=json.loads(json.dumps(pack["template"]))
            expected=0;pending=0
            for qid in returned["answers"]:
                q=qmap[qid]
                if q["type"]=="short":
                    returned["answers"][qid]="测试回答，待人工按 rubric 评分。";pending+=1
                else:
                    returned["answers"][qid]=q["answer"];expected+=q["points"]
            rec=req(base,"/api/import",returned);assert not rec["duplicate"] and rec["pending"]==pending
            assert req(base,"/api/import",returned)["duplicate"]
            report=req(base,"/api/results/"+rec["attempt_id"])
            assert report["mode"]=="offline" and report["score"]==expected and report["pending"]==pending
            assert req(base,"/api/dashboard")["attempt_count"]==1
            changed=json.loads(json.dumps(returned));changed["answers"][next(iter(changed["answers"]))]=None
            req(base,"/api/import",changed,400)
            # Chapter package issued before question version update must not overwrite or be graded.
            old=req(base,"/api/offline/create",{"course":course,"chapter":chapter,"count":1})
            qid=next(iter(old["template"]["versions"]))
            current=qmap[qid];new=dict(current,version=current["version"]+1,prompt="版本更新测试问题")
            req(base,"/api/import",{"schema_version":1,"batch_id":"offline-v2-test","type":"questions","records":[new]})
            oldans=old["template"];oldans["answers"][qid]=current["answer"] if current["type"]!="short" else "测试"
            req(base,"/api/import",oldans,400)
            assert req(base,"/api/dashboard")["attempt_count"]==1
            assert req(base,"/api/import",returned)["duplicate"]
            assert req(base,"/api/results/"+rec["attempt_id"])["score"]==expected
        finally:stop(s,t)
        s,t,base=run(db)
        try:
            assert req(base,"/api/dashboard")["attempt_count"]==1
            assert req(base,"/api/import",returned)["duplicate"]
        finally:stop(s,t)
    print("PASS: 课程显式导入、零虚构成绩、章级练习、便携 HTML/TXT/JSON、无答题键泄露、离线 JS 语法、回传幂等/冲突/版本拒绝/真实评分/重启。")
if __name__=="__main__":main()
