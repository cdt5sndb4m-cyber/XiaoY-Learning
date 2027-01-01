"use strict";
const $=id=>document.getElementById(id);
const names={daily:"今日作业",practice:"自由练习",exam:"模拟考试",review:"错题复习",adaptive:"智能复习",offline:"离线练习"};
const typeNames={single:"单选",multiple:"多选",boolean:"判断",short:"简答"};
let courseMap=new Map();
let active=null, timer=null, focus=1500, focusTimer=null, focusEnd=0, focusMode="focus", busy=false;
let currentPanel="today", activeIndex=0, currentAccount=null;
function node(tag,txt,cls){const e=document.createElement(tag);if(txt!==undefined)e.textContent=txt;if(cls)e.className=cls;return e;}
function note(txt,bad=false){$("message").textContent=txt;$("message").className=bad?"error":"notice";}
const fileMode=location.protocol==="file:";
const lanMode=!fileMode&&location.hostname!=="127.0.0.1"&&location.hostname!=="localhost";
function showPairing(){$("adminDesk").hidden=true;$("logout").hidden=true;$("bootHelp").hidden=true;$("learningApp").hidden=true;$("pairing").hidden=false;$("pairCode").focus()}
function showLearning(){$("bootHelp").hidden=true;$("pairing").hidden=true;$("learningApp").hidden=false;$("logout").hidden=false;choosePanel(currentPanel,false);}
async function api(path,payload){
 const opts=payload===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json","X-Learning-Request":"1"},body:JSON.stringify(payload)};
 if(currentAccount)opts.headers={...opts.headers,"X-Learning-Account":currentAccount.id};
 const r=await fetch(path,Object.assign({credentials:"same-origin"},opts)),data=await r.json();if(!r.ok){if(r.status===401&&path!=="/api/login"&&path!=="/api/account/setup"){if(currentAccount){Drafts.detach();location.reload()}else showPairing()}const err=new Error(data.error||"请求失败");err.data=data;err.status=r.status;throw err;}return data;
}
function choosePanel(id,focusHeading=true){
 if(id==="shelf")window.XYShelfHost?.enter();
 if(id==="today"){window.XYShelfHost?.sync();updateDailyScope()}
 if(id==="records")Daily.week();
 if(id==="data"){Packs.load();Daily.checklist()}
 if(!$("appNav"))return;
 const panels=[...document.querySelectorAll("#home [data-panel]")],target=panels.find(x=>x.dataset.panel===id);
 if(!target)return;currentPanel=id;
 panels.forEach(x=>x.hidden=x!==target);
 $("appNav").querySelectorAll("[data-go]").forEach(b=>{const selected=b.dataset.go===id;b.classList.toggle("active",selected);if(selected)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")});
 if(focusHeading){const h=target.querySelector("h2[tabindex]");if(h)h.focus({preventScroll:true});window.scrollTo(0,0)}
}
function view(id){if(id==="quiz"){$("report").replaceChildren();Paths.report(null)}for(const x of ["home","quiz","results"])$(x).hidden=x!==id;if(id==="home")choosePanel(currentPanel,false);window.scrollTo(0,0)}
document.querySelectorAll("[data-go]").forEach(b=>b.addEventListener("click",()=>choosePanel(b.dataset.go)));
function format(seconds){return new Date(seconds*1000).toLocaleString("zh-CN")}
function duration(s){return String(Math.floor(s/60)).padStart(2,"0")+":"+String(s%60).padStart(2,"0")}
async function refresh(snapshot=null){
 if(currentAccount.role==="content"){await loadCatalogue();return}
 const d=snapshot??await api("/api/dashboard");
 renderDashboard(d);
 if(currentPanel==="records"&&!$("home").hidden)Daily.week();
 await loadCatalogue();
}
function renderToday(d){
 Drafts.dashboard(d);
 Paths.render(d);
 Guide.home(d,Today.render(d));
 window.XYShelfHost?.today(d.shelf);
}
function renderDashboard(d){
 renderToday(d);$("questionCount").textContent=d.questions;$("attemptCount").textContent=d.attempt_count;$("pendingCount").textContent=d.pending;$("wrongCount").textContent=d.wrong;
 const chosen=$("course").value, chosenChapter=$("chapter").value; $("course").replaceChildren(new Option("全部","全部"));$("courses").replaceChildren();courseMap=new Map(d.courses.map(c=>[c.name,c.chapters]));
 d.courses.forEach(c=>{const a=node("button",undefined,"course");a.type="button";a.append(node("strong",c.name),node("span",c.chapters.join(" · ")),node("small",c.count+" 道题"));a.addEventListener("click",()=>{$("course").value=c.name;updateChapter();choosePanel("practice");$("course").focus()});$("courses").append(a);$("course").append(new Option(c.name,c.name))});
 if([...$("course").options].some(x=>x.value===chosen))$("course").value=chosen;
 updateChapter(chosenChapter);
 $("history").replaceChildren();
 if(!d.history.length)$("history").append(node("p","还没有已交卷记录。首次摸底不代表全部能力。","muted"));
 showLearningProgress(d.learning);
 d.history.forEach(h=>{const b=node("button",undefined,"history-item");b.type="button";b.append(node("strong",h.course+" · "+names[h.mode]),node("span",format(h.submitted)),node("span","已评分 "+h.score+" / "+h.graded_points+" · 总分 "+h.max_points+(h.pending?" · 待批 "+h.pending:"")));b.addEventListener("click",async()=>{try{showResult(await api("/api/results/"+encodeURIComponent(h.attempt_id)))}catch(e){note(e.message,true)}});$("history").append(b)});
}
function updateChapter(selected=""){
 const s=$("chapter");s.replaceChildren(new Option("全部章节",""));
 for(const ch of courseMap.get($("course").value)||[])s.append(new Option(ch,ch));
 if([...s.options].some(x=>x.value===selected))s.value=selected;
 updateDailyScope();
}
function updateDailyScope(){
 const course=$("course").value,chapter=$("chapter"),count=$("count");
 const limit=count.value&&count.validity.valid?"最多 "+count.valueAsNumber+" 题":"请核对题数";
 $("dailyScope").textContent=[course==="全部"?"全部课程":course||"请选择课程",
   chapter.selectedIndex<0?"请选择章节":chapter.value||"全部章节",limit].join(" · ");
}
async function loadCatalogue(){
 const panel=$("catalogue");panel.replaceChildren();Paths.setCourses([]);Reader.library([]);
 try{
  const courses=await api("/api/courses");Paths.setCourses(courses);Reader.library(courses);
  if(!courses.length){panel.append(node("p","暂无预备课程讲义。","muted"));return}
  for(const c of courses){
   const box=node("details",undefined,"lesson-card");box.append(node("summary",c.title+" · 配套已导入 "+c.ready+"/"+c.prepared+" 题"));
   const text=node("pre",c.lecture,"lecture");box.append(text);
   const actions=node("div",undefined,"actions");const importButton=node("button",c.ready>=c.prepared?"配套题库已就绪":"导入配套题库");
   importButton.type="button";importButton.disabled=c.ready>=c.prepared;
   importButton.addEventListener("click",async()=>{importButton.disabled=true;try{await api("/api/course/import",{course_id:c.id});await refresh();note("配套题库已导入，没有生成作答成绩。")}catch(e){note(e.message,true);importButton.disabled=false}});
   if(currentAccount&&currentAccount.role==="content")actions.append(importButton);
   const dl=node("button","下载讲义 TXT","quiet");dl.type="button";dl.addEventListener("click",()=>{const url=URL.createObjectURL(new Blob([c.lecture],{type:"text/plain;charset=utf-8"}));const a=node("a");a.href=url;a.download=c.title+"-讲义.txt";a.click();setTimeout(()=>URL.revokeObjectURL(url),30000)});actions.append(dl);box.append(actions);
   if(currentAccount.role==="learner")for(const chapter of c.chapters){const b=node("button","练习 "+chapter,"quiet");b.type="button";b.addEventListener("click",()=>{if(!courseMap.has(c.title)||!courseMap.get(c.title).includes(chapter)){note("请管理员先导入该课程配套题库。",true);return}$("course").value=c.title;updateChapter(chapter);choosePanel("practice");$("startForm").scrollIntoView({block:"start"});$("course").focus()});box.append(b);}
   panel.append(box);
  }
 }catch(e){panel.append(node("p","课程目录暂不可用："+e.message,"muted"))}
}
$("course").addEventListener("change",()=>updateChapter());
$("chapter").addEventListener("change",updateDailyScope);
$("count").addEventListener("input",updateDailyScope);
$("offlinePack").addEventListener("click",async()=>{
 const b=$("offlinePack");b.disabled=true;
 try{const p=await api("/api/offline/create",{course:$("course").value,chapter:$("chapter").value,count:Number($("count").value)});
  Packs.files($("offlineLinks"),p,true);
  note("离线包已生成，回传后才会评分。");
 }catch(e){note(e.message,true)}finally{b.disabled=false}
});
function showLearningProgress(p){
 if(!p)return;
 $("schedulerStatus").textContent=p.scheduler==="fsrs-6.3.4"?"FSRS 已启用":"FSRS 未启用";
 $("coachMessage").textContent=p.message;
 $("progressSummary").textContent="当前题目版本：已真实作答 "+p.answered+"/"+p.total+"，已有评分 "+p.graded+"，最近一次明确答对 "+p.correct+"，曾错后答对 "+p.recovered+"。";
 $("queueSummary").textContent="已到期复习 "+p.due+" · 未评价错题 "+p.unrated_wrong+(p.next_due?" · 下次计划 "+format(p.next_due):"")+(p.scheduler==="unavailable"?"。依赖不可用时只使用已记录的历史计划及错题建议。":"。交卷后如实选择回忆难度，才会生成复习时间。");
 const ms=$("milestones");ms.replaceChildren();p.milestones.forEach(m=>ms.append(node("span",m,"milestone")));
 if(!p.milestones.length)ms.append(node("span","完成真实作答后，这里会记录里程碑。","muted"));
 const panel=$("courseProgress");panel.replaceChildren();
 p.courses.forEach(c=>{const d=node("details",undefined,"skill-progress");d.append(node("summary",c.name+" · 已作答 "+c.answered+"/"+c.total+" · 最近答对 "+c.correct));c.skills.forEach(s=>{const row=node("div",undefined,"skill-row");const bar=node("progress");bar.max=Math.max(1,s.total);bar.value=s.answered;bar.setAttribute("aria-label",s.name+" 已作答数量");row.append(node("span",s.chapter+" / "+s.name),bar,node("small","作答 "+s.answered+"/"+s.total+" · 已评分 "+s.graded+" · 答对 "+s.correct));d.append(row)});panel.append(d)});
}
function ratingControls(result,q){
 const panel=node("div",undefined,"rating-panel");
 if(q.rating!==null&&q.due_at){panel.append(node("p","已安排下次复习："+format(q.due_at),"correct"));return panel}
 if(!q.rating_choices||!q.rating_choices.length){if(q.status==="graded"&&result.scheduler==="unavailable")panel.append(node("small","FSRS 未启用，暂不安排新的复习时间。"));return panel}
 panel.append(node("p","你刚才是如何回忆的？（可跳过，独立于得分）","muted"));
 const labels={1:"忘记 / 猜测",2:"很费力才想起",3:"想了一会儿就会",4:"轻松想起"};
 const actions=node("div",undefined,"actions");
 q.rating_choices.forEach(v=>{const b=node("button",labels[v],"quiet");b.type="button";b.addEventListener("click",async()=>{if(busy)return;busy=true;for(const x of actions.querySelectorAll("button"))x.disabled=true;
  try{const r=await api("/api/rate",{attempt_id:result.attempt_id,question_id:q.id,version:q.version,rating:v});panel.replaceChildren(node("p","已安排下次复习："+format(r.due_at),"correct"));Paths.report(result,true);await refresh();note("已记录真实回忆难度。")}catch(e){note(e.message,true);for(const x of actions.querySelectorAll("button"))x.disabled=false}finally{busy=false}
 });actions.append(b)});
 panel.append(actions);return panel;
}
function answers(){
 const out=Object.create(null);active.questions.forEach((q,i)=>{const f=$("q"+i);
 if(q.type==="short"){const v=f.querySelector("textarea").value;out[q.id]=v.trim()?v:null;return}
 const checked=[...f.querySelectorAll("input:checked")];
 out[q.id]=q.type==="multiple"?checked.map(x=>Number(x.value)):checked.length?q.type==="boolean"?checked[0].value==="true":Number(checked[0].value):null;
 });return out;
}
function updateProgress(){
 if(!active)return 0;
 const ans=answers();let completed=0;active.questions.forEach((q,i)=>{const value=ans[q.id];const done=value!==null&&(!Array.isArray(value)||value.length>0);if(done)completed++;$("jump"+i).classList.toggle("done",done);$("jump"+i).setAttribute("aria-label","第 "+(i+1)+" 题"+(done?" 已答":" 未答"))});
 $("progress").textContent="已答 "+completed+" / "+active.questions.length;
 const bar=$("quizProgressBar");if(bar){bar.max=active.questions.length;bar.value=completed}
 return completed;
}
function showQuestion(index,focusQuestion=false){
 if(!active||index<0||index>=active.questions.length)return;
 if(focusQuestion&&index!==activeIndex)Drafts.changed();
 activeIndex=index;
 if($("confidenceBox"))Confidence.paint(active,index);
 if(!$("questionPosition")){if(focusQuestion)$("q"+index).scrollIntoView({block:"center",behavior:"auto"});return}
 active.questions.forEach((q,i)=>{const f=$("q"+i),jump=$("jump"+i);f.hidden=i!==index;jump.classList.toggle("current",i===index);if(i===index)jump.setAttribute("aria-current","step");else jump.removeAttribute("aria-current")});
 const position=$("questionPosition");position.textContent="第 "+(index+1)+" / "+active.questions.length+" 题";
 if($("prevQuestion"))$("prevQuestion").disabled=index===0;
 if($("nextQuestion"))$("nextQuestion").disabled=index===active.questions.length-1;
 if(focusQuestion){const current=$("q"+index);current.tabIndex=-1;current.focus({preventScroll:true});current.scrollIntoView({block:"nearest",behavior:"auto"})}
 updateProgress();
}
if($("prevQuestion"))$("prevQuestion").addEventListener("click",()=>showQuestion(activeIndex-1,true));
if($("nextQuestion"))$("nextQuestion").addEventListener("click",()=>showQuestion(activeIndex+1,true));
function showQuiz(data){
 active=data;activeIndex=0; $("quizTitle").textContent=data.dueReview?"到期复习 · v"+data.questions[0].version:data.application?"换题检验 · v"+data.questions[0].version:data.retry?"单题复练 · v"+data.questions[0].version:names[data.mode]; $("questions").replaceChildren(); $("answerCard").replaceChildren();
 data.questions.forEach((q,i)=>{
  const jump=node("button",String(i+1));jump.type="button";jump.id="jump"+i;jump.addEventListener("click",()=>showQuestion(i,true));$("answerCard").append(jump);
  const f=node("fieldset");f.id="q"+i; f.append(node("legend",(i+1)+". "+q.prompt),node("p",q.course+" / "+q.skill+" · "+typeNames[q.type]+" · "+q.points+"分","muted"));
  Transfer.figure(q,f);
  if(q.type==="short"){const t=node("textarea");t.rows=4;t.maxLength=10000;t.placeholder="用自己的话作答…";t.setAttribute("aria-label","第"+(i+1)+"题答案");f.append(t)}
  else{const opts=q.type==="boolean"?["正确","错误"]:q.options;opts.forEach((label,k)=>{const l=node("label",undefined,"option"),input=node("input");input.type=q.type==="multiple"?"checkbox":"radio";input.name="question"+i;input.value=q.type==="boolean"?String(k===0):String(k);l.append(input,node("span",label));f.append(l)})}
  f.addEventListener("input",()=>{updateProgress();Confidence.answer(data,i);Drafts.changed(q.type==="short"?350:0)});$("questions").append(f);
 });
 Guide.quiz(data);Drafts.attach(data);Confidence.init(data);
 clearInterval(timer);$("deadline").textContent="";if(data.deadline){
 const tick=()=>{const left=Math.max(0,data.deadline-Math.floor(Date.now()/1000));$("deadline").textContent="剩余 "+duration(left);if(left===0){clearInterval(timer);submit(true)}};
 timer=setInterval(tick,250);tick();
 }
 view("quiz");showQuestion(data.position??0);updateProgress();
}
async function submit(automatic=false){
 if(!active||busy)return;
 busy=true;Drafts.lock(true);
 try{
   if(!await Drafts.flush())return;
   const r=await api("/api/submit",{attempt_id:active.attempt_id,revision:active.revision,answers:answers()});
   clearInterval(timer);Drafts.detach();active=null;$("questions").replaceChildren();const current=showResult(r,true);
   note(automatic?"考试时间结束，已自动提交。":"已交卷并保存。");
   await refresh(await current);
 }catch(e){note(e.message,true);if(e.status===409)Drafts.conflict(e.message)}
 finally{busy=false;Drafts.lock(false)}
}
function display(v,q){if(v===null||v===undefined)return "未答";if(q.type==="boolean")return v?"正确":"错误";if(q.type==="single")return q.options[v]??"无效";if(q.type==="multiple")return v.map(i=>q.options[i]).join("、")||"未答";return String(v)}
function showResult(r,waiting=false){
 $("back").textContent=currentPanel==="records"?"返回学习记录":currentPanel==="data"?"返回资料":"返回首页";
 const panel=$("report");panel.replaceChildren(node("h3","已评分 "+r.score+" / "+r.graded_points+" 分（试卷总分 "+r.max_points+"）"),node("p",r.pending?"有 "+r.pending+" 道简答题待批改，暂不计算最终总分。":"本次评分已完成。","muted"));
 Visual.feedback(panel,r);
 const current=Daily.comparison(panel,r);
 const beforeTransfer=Guide.report(panel,r);
 Confidence.result(panel,r,beforeTransfer);
 Retention.outcome(panel,r);
 Insights.applicationReport(panel,r,beforeTransfer);
 r.items.forEach((q,i)=>{const a=node("article",undefined,"result-item");a.append(node("h3",(i+1)+". "+q.prompt),node("p","你的答案："+display(q.response,q)),node("p",q.status==="pending"?"待批改":"得分："+q.score+" / "+q.points,q.status==="pending"?"muted":q.score===q.points?"correct":"incorrect"));if(q.status!=="pending"){if(q.type!=="short")a.append(node("p","参考答案："+display(q.expected,q)));a.append(node("p",q.feedback),Reader.reference(q));if(q.recovered)a.append(node("p","你把曾经答错的题重新答对了。","correct"));a.append(ratingControls(r,q))}Guide.consult(a,r,q);Visual.reference(a,q);panel.append(a)});Today.finish(r,waiting);Paths.report(r,waiting);view("results");return current
}
async function startMode(mode,settings=null){
 if(!mode||busy)return;
 if(!settings&&!$("startForm").reportValidity())return;
 busy=true;
 try{showQuiz(await api("/api/start",{mode,course:$("course").value,chapter:$("chapter").value,count:Number($("count").value),minutes:Number($("minutes").value),...settings}));note("")}catch(err){note(err.message,true)}finally{busy=false}
}
$("startForm").addEventListener("submit",e=>{e.preventDefault();if(e.submitter)startMode(e.submitter.dataset.mode)});
if($("quickDaily"))$("quickDaily").addEventListener("click",()=>{choosePanel("practice");startMode("daily")});
if($("quickReview"))$("quickReview").addEventListener("click",()=>{choosePanel("practice");startMode("adaptive")});
if($("quickExport"))$("quickExport").addEventListener("click",()=>$("export").click());
$("answerForm").addEventListener("submit",e=>{e.preventDefault();if(!active)return;const done=updateProgress();if(done<active.questions.length&&!confirm("还有 "+(active.questions.length-done)+" 道题未答，确定交卷？"))return;submit()});
$("cancel").addEventListener("click",()=>{
 if(!active||busy)return;
 if(active.mode!=="exam")return Drafts.leave();
 if(confirm("退出考试后不能继续，未交卷不记成绩。确定退出？"))Drafts.leave(true);
});
$("back").addEventListener("click",()=>{if(!["records","data"].includes(currentPanel))currentPanel="today";view("home")});
async function importText(txt,expected=null){if(new Blob([txt]).size>2000000){note("JSON 超过 2MB。",true);return}
 try{
 const packet=JSON.parse(txt.replace(/^\uFEFF/,""));
 if(expected&&(packet?.pack_id!==expected||packet.type!=="offline_answers")){
   note("文件与所选离线包不匹配，未回传。请核对包号。",true);return false;
 }
 if(packet?.type==="offline_answers"&&packet.versions&&packet.answers){
   const ids=Object.keys(packet.versions);
   const missing=ids.filter(id=>{
     const v=packet.answers[id];
     return v==null||(typeof v==="string"&&!v.trim())||(Array.isArray(v)&&!v.length);
   }).length;
   if(missing&&missing<ids.length&&!confirm("还有 "+missing+" 道题未答。回传后无法补交本包，确定现在交卷吗？")){
     note("已取消回传。请打开同编号的 HTML，载入答案 JSON 后继续作答。");return false;
   }
 }
 const data=await api("/api/import",packet);$("receipt").hidden=false;$("receipt").textContent=JSON.stringify(data,null,2);
 try{
   await refresh();
   if(data.attempt_id){
     const result=await api("/api/results/"+encodeURIComponent(data.attempt_id));
     showResult(result);
     note(data.duplicate?"已收到同一离线答案，没有重复记录。":result.pending?"已回传，还有简答题等待批改。":"离线答案已回传并评分。");
   }else note("导入完成。");
 }catch(e){
   note("服务器已确认导入，页面更新失败。请刷新查看记录。",true);
   if(data.attempt_id)Packs.load();
 }
 return true;
 }catch(e){$("receipt").hidden=false;$("receipt").textContent=JSON.stringify(e.data||{status:"error",error:e.message},null,2);note("导入失败："+e.message,true);}
}
$("import").addEventListener("click",async()=>{const f=$("file").files[0];if(!f){note("请先选择 JSON 文件。",true);return}if(f.size>2000000){note("文件超过 2MB。",true);return}await importText(await f.text())});
$("pasteReturn").addEventListener("click",()=>{const t=$("returnText").value.trim();if(!t){note("请先粘贴完整 JSON。",true);return}importText(t)});

$("export").addEventListener("click",async()=>{try{const data=await api("/api/export");const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));const a=node("a");a.href=url;a.download="学习记录-"+new Date().toISOString().slice(0,10)+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),3000);note("学习记录已交给浏览器下载。")}catch(e){note(e.message,true)}});
function showFocus(){$("clock").textContent=duration(focus)}
$("focusStart").addEventListener("click",()=>{if(focusTimer){clearInterval(focusTimer);focusTimer=null;return}if(focus===0)focus=focusMode==="focus"?1500:300;focusEnd=Date.now()+focus*1000;focusTimer=setInterval(()=>{focus=Math.max(0,Math.ceil((focusEnd-Date.now())/1000));showFocus();if(!focus){clearInterval(focusTimer);focusTimer=null;note(focusMode==="focus"?"专注结束，休息一下吧。":"休息结束，可以继续，也可以再休息。")}},250)});
$("focusReset").addEventListener("click",()=>{clearInterval(focusTimer);focusTimer=null;focusMode="focus";focus=1500;$("focusLabel").textContent="专注计时（25 分钟）";showFocus()});
$("focusBreak").addEventListener("click",()=>{clearInterval(focusTimer);focusTimer=null;focusMode="break";focus=300;$("focusLabel").textContent="休息计时（5 分钟）";showFocus()});
$("accessBadge").textContent=lanMode?"同一可信 Wi-Fi · HTTP 未加密":"仅此电脑 · 数据本地";
$("pairForm").addEventListener("submit",async e=>{e.preventDefault();const username=$("loginName").value,password=$("pairCode").value;$("pairCode").value="";try{await api("/api/login",{username,password});location.reload()}catch(e){note(e.message,true)}});
async function accountStatus(){if(fileMode)return;try{const r=await api("/api/account/status");$("loginTitle").textContent=r.configured?"登录小小Y":"首次使用 · 创建管理账号";$("loginHint").textContent=r.configured?"登录，或使用管理员提供的一次性邀请码注册。":"请在本机使用启动窗口的一次性激活码注册唯一超级管理员，再分别邀请学员及其他管理账号。";$("pairForm").hidden=!r.configured;$("registerToggle").hidden=!r.configured;$("registerForm").hidden=r.configured;}catch(e){note(e.message,true)}}
$("registerToggle").addEventListener("click",()=>{$("registerForm").hidden=!$("registerForm").hidden});
const roleName={super:"超级管理员",content:"内容管理员",teacher:"教学管理员",learner:"普通学员"};
function action(label,run){
 const b=node("button",label,"quiet");b.type="button";
 b.addEventListener("click",async()=>{b.disabled=true;try{await run()}catch(e){note(e.message,true)}finally{b.disabled=false}});
 return b;
}
async function consentList(){
 const panel=$("consentList"),links=await api("/api/teaching/links");
 panel.replaceChildren();
 if(!links.length)panel.append(node("p","暂无指定教师。"));
 for(const link of links){
  const line=node("div",undefined,"actions");
  line.append(node("strong",link.username+" · "+(link.accepted?"已授权":"待确认")));
  const decide=async accept=>{
   if(!confirm((accept?"授权批阅全部待批简答题给 ":"取消与此教师的授权关系 ")+link.username+"？"))return;
   await api("/api/teaching/consent",{id:link.id,accept});await consentList();
  };
  if(!link.accepted)line.append(action("同意",()=>decide(true)));
  line.append(action(link.accepted?"撤销":"拒绝",()=>decide(false)));panel.append(line);
 }
}
async function manageAccounts(){
 const panel=$("adminBody"),data=await api("/api/account/list"),users=data.accounts;
 const post=async(name,p)=>{await api("/api/account/"+name,p);await manageAccounts()};
 panel.replaceChildren(node("h3","有效邀请"));
 if(!data.invites.length)panel.append(node("p","暂无有效邀请。"));
 for(const i of data.invites){
  const line=node("div",undefined,"actions");
  line.append(node("span",roleName[i.role]+" · "+i.id.slice(0,8)+" · 到期 "+format(i.expires)),
   action("撤销邀请",async()=>{await post("revoke",{id:i.id});$("inviteResult").textContent=""}));
  panel.append(line);
 }
 panel.append(node("h3","账号与职责"));
 for(const u of users){
  const line=node("div",undefined,"actions");
  line.append(node("strong",u.username+" · "+roleName[u.role]+(u.enabled?"":" · 已停用")));
  const change=(label,p)=>action(label,async()=>{
   if(confirm(label+" "+u.username+"？现有会话和关联教学授权将失效。"))await post("change",{id:u.id,...p});
  });
  if(u.role!=="super")line.append(change(u.enabled?"停用":"启用",{enabled:!u.enabled}));
  if(["teacher","content"].includes(u.role)){
   const role=u.role==="teacher"?"content":"teacher";line.append(change("改为"+roleName[role],{role}));
  }
  panel.append(line);
 }
 panel.append(node("h3","指定教师与学员"));
 function selectUser(role){
  const el=node("select");el.append(new Option("选择"+roleName[role],""));
  for(const u of users)if(u.enabled&&u.role===role)el.append(new Option(u.username,u.id));
  return el;
 }
 const teacher=selectUser("teacher"),learner=selectUser("learner"),controls=node("div",undefined,"actions");
 controls.append(teacher,learner,action("发送授权请求",async()=>{
  if(!teacher.value||!learner.value)throw Error("请选择双方账号");
  await post("assign",{teacher:teacher.value,learner:learner.value});
 }));
 panel.append(controls);
 const name=id=>users.find(x=>x.id===id).username;
 for(const link of data.links){
  const line=node("div",undefined,"actions");
  line.append(node("span",name(link.teacher)+" → "+name(link.learner)+(link.accepted?" · 已确认":" · 待学员确认")),
   action("取消指定",()=>post("unassign",{id:link.id})));panel.append(line);
 }
}
async function teacherDesk(){
 const panel=$("adminBody"),links=await api("/api/teaching/links");
 panel.replaceChildren(node("h3","已授权的学员"),action("刷新授权",teacherDesk));
 if(!links.length)panel.append(node("p","暂无已确认的授权。"));
 for(const link of links){
  const area=node("div");
  async function load(){
   area.replaceChildren();
   const items=await api("/api/teaching/pending",{id:link.id});
   area.append(node("p",link.username+" · 待批 "+items.length+" 题"));
   for(const q of items){
    const card=node("article",undefined,"result-item"),score=node("input"),feedback=node("textarea");
    score.type="number";score.min=0;score.max=q.points;score.required=true;
    const sl=node("label","评分（满分 "+q.points+"）"),fl=node("label","批改依据");
    sl.append(score);fl.append(feedback);feedback.maxLength=5000;
    card.append(node("h3",q.prompt),node("p","评分要点："+q.rubric),node("p","作答："+(q.response||"未作答")),sl,fl,
     action("确认评分",async()=>{
      if(!score.reportValidity()||!feedback.value.trim())throw Error("请填写有效分数和批改依据");
      const record={attempt_id:q.attempt_id,question_id:q.id,question_version:q.version,score:Number(score.value),feedback:feedback.value};
      const batch={schema_version:1,type:"reviews",batch_id:Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-"),records:[record]};
      await api("/api/teaching/grade",{id:link.id,batch});await load();note("评分已保存。");
     }));area.append(card);
   }
  }
  panel.append(action(link.username+" · 查看待批简答",load),area);
 }
}
async function enterAccount(){
 currentAccount=await api("/api/account/me");Daily.connection(currentAccount);
 const role=currentAccount.role,label=currentAccount.username+" · "+roleName[role];
 $("accessBadge").textContent=label+(lanMode?" · Wi-Fi 未加密":" · 本机");
 if(role==="learner"){
  $("accountCard").hidden=false;$("accountState").textContent=label+" · 仅本人记录";
  await refresh();await consentList();showLearning();return;
 }
 $("adminTitle").textContent=label;
 if(role==="super"){
  $("inviteDesk").hidden=false;
  $("adminNote").textContent="请为学习和课程制作分别邀请「普通学员」和「内容管理员」。生成邀请码后可以直接在本机注册。";
  await manageAccounts();await Daily.backups();
 }else if(role==="teacher"){
  $("adminNote").textContent="仅显示学员确认授权后的待批简答题。请勿复制或转发作答。";
  await teacherDesk();
 }else if(role==="content"){
  $("adminNote").textContent="制作课程并核对知识点。发布后，本机所有学员都能使用。";
  const detail=node("p","为基础英语、基础数学、逻辑与表达、学习方法和数据分析入门的 12 个知识点各补一道题。","muted");
  const extra=action("导入 12 道举一反三补充题",async()=>{
    if(!confirm("将补充题加入公共题库，供本机所有学员练习。保留原题、已有成绩和草稿。确认导入？"))return;
    const r=await api("/api/course/import",{course_id:"apply_basics"});
    detail.textContent=r.duplicate?"这批补充题已导入，无需重复操作。":"已新增 "+r.count+" 道补充题。学员可刷新学习记录查看换题入口。";
    extra.hidden=true;
  });
  extra.id="addApplications";
  const trialNote=node("p","为默认课程的 21 个知识点各补一道不同情境的题，含 19 道客观题和 2 道简答题。普通练习也会使用这些题。","muted");
  const trialPack=action("导入 21 道再讲验证题",async()=>{
    if(!confirm("将 21 道新题加入本机公共题库。所有学员都可使用，简答题需要老师批改。确认导入？"))return;
    const receipt=await api("/api/course/import",{course_id:"retell_trials"});
    trialNote.textContent=receipt.duplicate?"这批再讲验证题已经导入。":"已新增 "+receipt.count+" 道题。学员重新打开「用新题验证」即可检查是否有合适的新题。";
    trialPack.hidden=true;
  });
  trialPack.id="addTrials";
  const delayedNote=node("p","每个默认知识点再补一种情境，供同题复练后隔天换题。含 19 道客观题和 2 道简答题，普通练习也会使用。","muted");
  const delayedPack=action("导入 21 道隔天换题",async()=>{
    if(!confirm("加入本机公共题库，所有学员都能练习。确认导入隔天换题补充题？"))return;
    const r=await api("/api/course/import",{course_id:"delayed_transfer"});
    delayedNote.textContent=r.duplicate?"已导入过这批题。":"已新增 "+r.count+" 道题，可让学员重新打开隔天换题。";
    delayedPack.hidden=true;
  });
  delayedPack.id="addDelayed";
  $("adminBody").replaceChildren(node("h3","隔天换题补充题"),delayedNote,delayedPack,node("h3","再讲验证补充题"),trialNote,trialPack,node("h3","举一反三补充题"),detail,extra,node("h3","导入公共题库 JSON"),$("file"),$("import"),$("receipt"),node("h3","配套课程"),$("catalogue"));
  Studio.mount($("adminBody"));
  await loadCatalogue();
 }else throw Error("未识别的身份");
 $("bootHelp").hidden=true;$("pairing").hidden=true;$("adminDesk").hidden=false;$("logout").hidden=false;
}
$("makeInvite").addEventListener("click",async()=>{
 const role=$("inviteRole").value;
 if(role!=="learner"&&!confirm("确认邀请"+roleName[role]+"？请仅向核实过身份的人私下交付。"))return;
 try{
  const r=await api("/api/account/invite",{role}),el=$("inviteResult");
  const shown=roleName[r.role]+" · "+r.id.slice(0,8)+" · "+r.activation+"（10分钟内有效，仅显示一次）";
  el.textContent=shown;
  if(role==="learner"||role==="content")el.append(action(role==="learner"?"在本机注册学员":"在本机注册内容管理员",async()=>{
    if(!confirm("将退出当前管理账号，转到"+roleName[role]+"注册页并填入本次邀请码。继续吗？"))return;
    await api("/api/logout",{});
    currentAccount=null;el.replaceChildren();$("adminBody").replaceChildren();
    $("accessBadge").textContent="本机注册";showPairing();
    $("pairForm").hidden=true;$("registerToggle").hidden=true;
    $("loginTitle").textContent=role==="learner"?"创建个人学习账号":"创建内容管理员账号";
    $("loginHint").textContent=role==="learner"?"邀请码已填好。请设置与管理账号不同的学员账号，注册后用它登录学习。":"邀请码已填好。请设置独立账号，注册后用它登录制作课程。";
    $("registerForm").hidden=false;$("registerCode").value=r.activation;$("registerName").focus();
    note("");
  }));
  setTimeout(()=>{if(el.textContent.startsWith(shown))el.replaceChildren()},600000);
  await manageAccounts();
 }catch(e){note(e.message,true)}
});
if($("registerForm"))$("registerForm").addEventListener("submit",async e=>{e.preventDefault();const activation=$("registerCode").value,username=$("registerName").value,password=$("registerPassword").value,confirm=$("registerConfirm").value;if(password!==confirm){note("两次密码不一致",true);return}$("registerPassword").value=$("registerConfirm").value="";try{await api("/api/account/setup",{activation,username,password});$("registerCode").value="";await accountStatus();$("loginName").value=username;note("注册成功，请使用刚设置的密码登录。")}catch(e){note(e.message,true)}});

$("logout").addEventListener("click",async()=>{
 if(busy||active?.mode==="exam"&&!confirm("退出登录将放弃本次考试，确定？"))return;
 busy=true;Drafts.lock(true);
 try{if(!await Drafts.flush())return;await api("/api/logout",{});Drafts.detach();location.reload()}
 catch(e){note(e.message,true)}finally{busy=false;Drafts.lock(false)}
});
if(fileMode){
 $("accessBadge").textContent="本地文件预览 · 请启动学习系统";
 note("你打开的是 HTML 源文件，不是正在运行的学习系统。请使用上方启动说明。",true);
}else {Daily.connection();accountStatus();enterAccount().catch(e=>{showPairing();if(e.status!==401)note(e.message,true)});}
