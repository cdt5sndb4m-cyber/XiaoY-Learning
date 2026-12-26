"use strict";
const $=id=>document.getElementById(id);
const names={daily:"今日作业",practice:"自由练习",exam:"模拟考试",review:"错题复习",adaptive:"智能复习",offline:"离线练习"};
const typeNames={single:"单选",multiple:"多选",boolean:"判断",short:"简答"};
let courseMap=new Map(), offlineUrls=[];
let active=null, timer=null, focus=1500, focusTimer=null, focusEnd=0, focusMode="focus", busy=false;
let currentPanel="today", activeIndex=0, currentAccount=null;
function node(tag,txt,cls){const e=document.createElement(tag);if(txt!==undefined)e.textContent=txt;if(cls)e.className=cls;return e;}
function note(txt,bad=false){$("message").textContent=txt;$("message").className=bad?"error":"notice";}
const fileMode=location.protocol==="file:";
const lanMode=!fileMode&&location.hostname!=="127.0.0.1"&&location.hostname!=="localhost";
function showPairing(){$("bootHelp").hidden=true;$("learningApp").hidden=true;$("pairing").hidden=false;$("pairCode").focus()}
function showLearning(){$("bootHelp").hidden=true;$("pairing").hidden=true;$("learningApp").hidden=false;$("logout").hidden=false;choosePanel(currentPanel,false);}
async function api(path,payload){
 const opts=payload===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json","X-Learning-Request":"1"},body:JSON.stringify(payload)};
 const r=await fetch(path,Object.assign({credentials:"same-origin"},opts)),data=await r.json();if(!r.ok){if(r.status===401&&path!=="/api/login"&&path!=="/api/account/setup")showPairing();const err=new Error(data.error||"请求失败");err.data=data;throw err;}return data;
}
function choosePanel(id,focusHeading=true){
 if(!$("appNav"))return;
 const panels=[...document.querySelectorAll("#home [data-panel]")],target=panels.find(x=>x.dataset.panel===id);
 if(!target)return;currentPanel=id;
 panels.forEach(x=>x.hidden=x!==target);
 $("appNav").querySelectorAll("[data-go]").forEach(b=>{const selected=b.dataset.go===id;b.classList.toggle("active",selected);if(selected)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")});
 if(focusHeading){const h=target.querySelector("h2[tabindex]");if(h)h.focus({preventScroll:true});window.scrollTo(0,0)}
}
function view(id){for(const x of ["home","quiz","results"])$(x).hidden=x!==id;if(id==="home")choosePanel(currentPanel,false);window.scrollTo(0,0)}
document.querySelectorAll("[data-go]").forEach(b=>b.addEventListener("click",()=>choosePanel(b.dataset.go)));
function format(seconds){return new Date(seconds*1000).toLocaleString("zh-CN")}
function duration(s){return String(Math.floor(s/60)).padStart(2,"0")+":"+String(s%60).padStart(2,"0")}
async function refresh(){
 const d=await api("/api/dashboard");$("questionCount").textContent=d.questions;$("attemptCount").textContent=d.attempt_count;$("pendingCount").textContent=d.pending;$("wrongCount").textContent=d.wrong;
 const chosen=$("course").value, chosenChapter=$("chapter").value; $("course").replaceChildren(new Option("全部","全部"));$("courses").replaceChildren();courseMap=new Map(d.courses.map(c=>[c.name,c.chapters]));
 d.courses.forEach(c=>{const a=node("button",undefined,"course");a.type="button";a.append(node("strong",c.name),node("span",c.chapters.join(" · ")),node("small",c.count+" 道题"));a.addEventListener("click",()=>{$("course").value=c.name;updateChapter();choosePanel("practice");$("course").focus()});$("courses").append(a);$("course").append(new Option(c.name,c.name))});
 if([...$("course").options].some(x=>x.value===chosen))$("course").value=chosen;
 updateChapter(chosenChapter);await loadCatalogue();
 $("history").replaceChildren();
 if(!d.history.length)$("history").append(node("p","还没有已交卷记录。首次摸底不代表全部能力。","muted"));
 showLearningProgress(d.learning);
 d.history.forEach(h=>{const b=node("button",undefined,"history-item");b.type="button";b.append(node("strong",h.course+" · "+names[h.mode]),node("span",format(h.submitted)),node("span","已评分 "+h.score+" / "+h.graded_points+" · 总分 "+h.max_points+(h.pending?" · 待批 "+h.pending:"")));b.addEventListener("click",async()=>{try{showResult(await api("/api/results/"+encodeURIComponent(h.attempt_id)))}catch(e){note(e.message,true)}});$("history").append(b)});
}
function updateChapter(selected=""){
 const s=$("chapter");s.replaceChildren(new Option("全部章节",""));
 for(const ch of courseMap.get($("course").value)||[])s.append(new Option(ch,ch));
 if([...s.options].some(x=>x.value===selected))s.value=selected;
}
function downloadLink(parent,name,filename,content,mime,track=false){
 const url=URL.createObjectURL(new Blob([content],{type:mime}));const a=node("a",name,"download-link");a.href=url;a.download=filename;
 if(track)offlineUrls.push(url);else a.addEventListener("click",()=>setTimeout(()=>URL.revokeObjectURL(url),30000),{once:true});
 parent.append(a);
}
async function loadCatalogue(){
 const panel=$("catalogue");panel.replaceChildren();
 try{
  const courses=await api("/api/courses");
  if(!courses.length){panel.append(node("p","暂无预备课程讲义。","muted"));return}
  for(const c of courses){
   const box=node("details",undefined,"lesson-card");box.append(node("summary",c.title+" · 配套已导入 "+c.ready+"/"+c.prepared+" 题"));
   const text=node("pre",c.lecture,"lecture");box.append(text);
   const actions=node("div",undefined,"actions");const importButton=node("button",c.ready>=c.prepared?"配套题库已就绪":"导入配套题库");
   importButton.type="button";importButton.disabled=c.ready>=c.prepared;
   importButton.addEventListener("click",async()=>{importButton.disabled=true;try{await api("/api/course/import",{course_id:c.id});await refresh();note("配套题库已导入，没有生成作答成绩。")}catch(e){note(e.message,true);importButton.disabled=false}});
   if(currentAccount&&currentAccount.role==="admin")actions.append(importButton);
   const dl=node("button","下载讲义 TXT","quiet");dl.type="button";dl.addEventListener("click",()=>{const url=URL.createObjectURL(new Blob([c.lecture],{type:"text/plain;charset=utf-8"}));const a=node("a");a.href=url;a.download=c.title+"-讲义.txt";a.click();setTimeout(()=>URL.revokeObjectURL(url),30000)});actions.append(dl);box.append(actions);
   for(const chapter of c.chapters){const b=node("button","练习 "+chapter,"quiet");b.type="button";b.addEventListener("click",()=>{if(!courseMap.has(c.title)||!courseMap.get(c.title).includes(chapter)){note("请管理员先导入该课程配套题库。",true);return}$("course").value=c.title;updateChapter(chapter);choosePanel("practice");$("startForm").scrollIntoView({block:"start"});$("course").focus()});box.append(b);}
   panel.append(box);
  }
 }catch(e){panel.append(node("p","课程目录暂不可用："+e.message,"muted"))}
}
$("course").addEventListener("change",()=>updateChapter());
$("offlinePack").addEventListener("click",async()=>{
 const b=$("offlinePack");b.disabled=true;
 try{const p=await api("/api/offline/create",{course:$("course").value,chapter:$("chapter").value,count:Number($("count").value)});
  for(const url of offlineUrls)URL.revokeObjectURL(url);offlineUrls=[];const panel=$("offlineLinks");panel.replaceChildren(node("p","已生成 "+p.count+" 道题；未记录成绩。请联网时先保存文件。"));
  downloadLink(panel,"HTML 离线交互版","离线练习-"+p.pack_id+".html",p.html,"text/html;charset=utf-8",true);
  downloadLink(panel,"TXT 讲义与手工答题模板","离线练习-"+p.pack_id+".txt",p.worksheet,"text/plain;charset=utf-8",true);
  downloadLink(panel,"空白答案 JSON 模板","答案-"+p.pack_id+".json",JSON.stringify(p.template,null,2),"application/json",true);
  panel.append(node("p","iPhone 若只能预览 HTML，请优先保存 TXT 并在备忘录填写其中的完整 JSON；联网后粘贴回传或导入文件。","muted"));
  note("离线包已生成；在回传前不会产生学习成绩。");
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
 q.rating_choices.forEach(v=>{const b=node("button",labels[v],"quiet");b.type="button";b.addEventListener("click",async()=>{for(const x of actions.querySelectorAll("button"))x.disabled=true;
  try{const r=await api("/api/rate",{attempt_id:result.attempt_id,question_id:q.id,version:q.version,rating:v});panel.replaceChildren(node("p","已安排下次复习："+format(r.due_at),"correct"));await refresh();note("已记录真实回忆难度。")}catch(e){note(e.message,true);for(const x of actions.querySelectorAll("button"))x.disabled=false}
 });actions.append(b)});
 panel.append(actions);return panel;
}
function answers(){
 const out={};active.questions.forEach((q,i)=>{const f=$("q"+i);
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
 activeIndex=index;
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
 active=data;activeIndex=0; $("quizTitle").textContent=names[data.mode]; $("questions").replaceChildren(); $("answerCard").replaceChildren();
 data.questions.forEach((q,i)=>{
  const jump=node("button",String(i+1));jump.type="button";jump.id="jump"+i;jump.addEventListener("click",()=>showQuestion(i,true));$("answerCard").append(jump);
  const f=node("fieldset");f.id="q"+i; f.append(node("legend",(i+1)+". "+q.prompt),node("p",q.course+" / "+q.skill+" · "+typeNames[q.type]+" · "+q.points+"分","muted"));
  if(q.type==="short"){const t=node("textarea");t.rows=4;t.placeholder="用自己的话作答…";t.setAttribute("aria-label","第"+(i+1)+"题答案");f.append(t)}
  else{const opts=q.type==="boolean"?["正确","错误"]:q.options;opts.forEach((label,k)=>{const l=node("label",undefined,"option"),input=node("input");input.type=q.type==="multiple"?"checkbox":"radio";input.name="question"+i;input.value=q.type==="boolean"?String(k===0):String(k);l.append(input,node("span",label));f.append(l)})}
  f.addEventListener("input",updateProgress);$("questions").append(f);
 });
 clearInterval(timer);$("deadline").textContent="";if(data.deadline){
 const tick=()=>{const left=Math.max(0,data.deadline-Math.floor(Date.now()/1000));$("deadline").textContent="剩余 "+duration(left);if(left===0){clearInterval(timer);submit(true)}};
 timer=setInterval(tick,250);tick();
 }
 view("quiz");showQuestion(0);updateProgress();
}
async function submit(automatic=false){
 if(!active||busy)return;busy=true;
 try{const r=await api("/api/submit",{attempt_id:active.attempt_id,answers:answers()});clearInterval(timer);active=null;showResult(r);await refresh();note(automatic?"考试时间结束，已自动提交。":"已交卷并保存。")}
 catch(e){note(e.message,true)}finally{busy=false}
}
function display(v,q){if(v===null||v===undefined)return "未答";if(q.type==="boolean")return v?"正确":"错误";if(q.type==="single")return q.options[v]??"无效";if(q.type==="multiple")return v.map(i=>q.options[i]).join("、")||"未答";return String(v)}
function showResult(r){
 const panel=$("report");panel.replaceChildren(node("h3","已评分 "+r.score+" / "+r.graded_points+" 分（试卷总分 "+r.max_points+"）"),node("p",r.pending?"有 "+r.pending+" 道简答题待批改，暂不计算最终总分。":"本次评分已完成。","muted"));
 r.items.forEach((q,i)=>{const a=node("article",undefined,"result-item");a.append(node("h3",(i+1)+". "+q.prompt),node("p","你的答案："+display(q.response,q)),node("p",q.status==="pending"?"待批改":"得分："+q.score+" / "+q.points,q.status==="pending"?"muted":q.score===q.points?"correct":"incorrect"));if(q.status!=="pending"){if(q.type!=="short")a.append(node("p","参考答案："+display(q.expected,q)));a.append(node("p",q.feedback),node("small","来源："+q.source));if(q.recovered)a.append(node("p","你把曾经答错的题重新答对了。","correct"));a.append(ratingControls(r,q))}panel.append(a)});view("results")
}
async function startMode(mode){
 if(!mode||busy)return;
 if(!$("startForm").reportValidity())return;
 busy=true;
 try{showQuiz(await api("/api/start",{mode,course:$("course").value,chapter:$("chapter").value,count:Number($("count").value),minutes:Number($("minutes").value)}));note("")}catch(err){note(err.message,true)}finally{busy=false}
}
$("startForm").addEventListener("submit",e=>{e.preventDefault();if(e.submitter)startMode(e.submitter.dataset.mode)});
if($("quickDaily"))$("quickDaily").addEventListener("click",()=>{choosePanel("practice");startMode("daily")});
if($("quickReview"))$("quickReview").addEventListener("click",()=>{choosePanel("practice");startMode("adaptive")});
if($("quickExport"))$("quickExport").addEventListener("click",()=>$("export").click());
$("answerForm").addEventListener("submit",e=>{e.preventDefault();if(!active)return;const done=updateProgress();if(done<active.questions.length&&!confirm("还有 "+(active.questions.length-done)+" 道题未答，确定交卷？"))return;submit()});$("cancel").addEventListener("click",()=>{if(confirm("退出此试卷？未提交不会记录成绩。")){active=null;clearInterval(timer);view("home")}});$("back").addEventListener("click",()=>{view("home");choosePanel("today",false)});
async function importText(txt){if(new Blob([txt]).size>2000000){note("JSON 超过 2MB。",true);return}
 try{const data=await api("/api/import",JSON.parse(txt.replace(/^\uFEFF/,"")));$("receipt").hidden=false;$("receipt").textContent=JSON.stringify(data,null,2);await refresh();
 if(data.attempt_id){showResult(await api("/api/results/"+encodeURIComponent(data.attempt_id)));note(data.duplicate?"已收到同一离线答案，没有重复记录。":"离线答案已回传并评分。");}
 else note("导入完成。");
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
async function accountStatus(){if(fileMode)return;try{const r=await api("/api/account/status");$("loginHint").textContent=r.configured?"登录，或使用管理员提供的一次性邀请码注册。":"输入电脑启动窗口的一次性激活码注册首位管理员。首位管理员将认领此前的个人学习记录。";$("pairForm").hidden=!r.configured;$("registerToggle").hidden=!r.configured;$("registerForm").hidden=r.configured;}catch(e){note(e.message,true)}}
$("registerToggle").addEventListener("click",()=>{$("registerForm").hidden=!$("registerForm").hidden});
async function enterAccount(){currentAccount=await api("/api/account/me");$("accountCard").hidden=false;$("accountState").textContent=currentAccount.username+" · "+(currentAccount.role==="admin"?"管理员":"学员")+" · 个人学习记录独立";$("inviteDesk").hidden=currentAccount.role!=="admin";$("accessBadge").textContent=currentAccount.username+" · "+(lanMode?"可信 Wi-Fi":"本机");await refresh();showLearning()}
$("makeInvite").addEventListener("click",async()=>{try{const r=await api("/api/account/invite",{});const el=$("inviteResult"),shown=r.activation+"（10分钟有效，仅显示在本页面）";el.textContent=shown;setTimeout(()=>{if(el.textContent===shown)el.textContent="邀请码显示已清除。"},600000);}catch(e){note(e.message,true)}});
if($("registerForm"))$("registerForm").addEventListener("submit",async e=>{e.preventDefault();const activation=$("registerCode").value,username=$("registerName").value,password=$("registerPassword").value,confirm=$("registerConfirm").value;if(password!==confirm){note("两次密码不一致",true);return}$("registerPassword").value=$("registerConfirm").value="";try{await api("/api/account/setup",{activation,username,password});$("registerCode").value="";await accountStatus();$("loginName").value=username;note("注册成功，请使用刚设置的密码登录。")}catch(e){note(e.message,true)}});

$("logout").addEventListener("click",async()=>{if(active&&!confirm("注销会放弃当前未提交答题，确定？"))return;try{await api("/api/logout",{});location.reload()}catch(e){note(e.message,true)}});
if(fileMode){
 $("accessBadge").textContent="本地文件预览 · 请启动学习系统";
 note("你打开的是 HTML 源文件，不是正在运行的学习系统。请使用上方启动说明。",true);
}else {accountStatus();enterAccount().catch(e=>{showPairing();if(e.data===undefined)note(e.message,true)});}
