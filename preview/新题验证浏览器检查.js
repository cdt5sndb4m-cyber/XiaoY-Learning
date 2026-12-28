// Runs inside a disposable Chrome profile against the temporary local service.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),out=top.document.body.dataset;
 const one=s=>document.querySelector(s),check=(v,m)=>{if(!v)throw Error(m)};
 const click=s=>{const el=one(s);check(el&&!el.disabled,s);el.click()};
 const set=(id,v)=>{
   const el=$(id);el.value=v;
   el.dispatchEvent(new Event("input",{bubbles:true}));el.dispatchEvent(new Event("change",{bubbles:true}));
 };
 const wait=async(test,msg)=>{
   for(let i=0;i<580;i++){if(test())return;await new Promise(r=>setTimeout(r,25))}
   throw Error(msg+" "+($("message").textContent+" "+(one(".trStatus")?.textContent||"")).slice(0,82));
 };
 const rule="先分清题目要数的对象，再解释为什么有些格子不能计入。";
 const draft="我先圈出题目里的整格数。";
 const reason="题目要数完整的格子，两个半格都没有完全盖住，所以只数被盖住的三格。";
 const noteText="说出了要数的对象，也能逐格解释两个半格为什么不算。";
 const omission="我只说了看是否盖住，漏了先分清要数什么。";
 const raw="加起来是一个格子的面积。我记得要看是不是全部盖住。";
 const dialog=$("trialDialog");
 const next=name=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   if(dialog.open){
     dialog.scrollTop=0;
     check(dialog.scrollWidth<=dialog.clientWidth+1&&dialog.getBoundingClientRect().right<=innerWidth+1,"dialog width");
   }
   out.audit=name?"NEXT "+name:"PASS "+stage;
 };
 const trail=async()=>{
   click("#rcStart");await wait(()=>one(".trOpen"),"recall");
   click(".trOpen");await wait(()=>dialog.open&&$("trPreview"),"trial");
 };
 const launch=async()=>{
   set("trMentor","指导老师");set("trCriterion",rule);click(".trStart");
   await wait(()=>!busy&&active?.guide?.step==="verify","launch");
 };
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return next("start");
   }
   await wait(()=>!$("learningApp").hidden&&$("rcStart"),"home");
   if(stage==="start"){
     await trail();
     check(!$("trMentor").value&&!$("trCriterion").value&&one(".trGap").textContent.includes(omission),"blank rule");
     check(!dialog.textContent.includes("纸片盖住三格")&&!$("trPreview").value.includes(omission),"no preview leak");
     click(".trStart");await wait(()=>one(".trStatus").textContent.includes("来源")&&!one(".trStart").disabled,"block");
     set("trMentor","指导老师");set("trCriterion",rule);check(!one(".trStatus").textContent,"clear stale warning");return next("quiz");
   }
   if(stage==="quiz"){
     await trail();await launch();
     check($("guideBrief").textContent.includes(rule)&&!$("guideBrief").textContent.includes(omission),"action only");
     check($("q0").textContent.includes("纸片盖住三格")&&!active.guide.hint&&active.application,"target");
     set("reasoning",draft);click("#cancel");await wait(()=>!busy&&!active&&$("taskAction").textContent==="继续练习","save return");
     await trail();check(!$("trCriterion")&&one(".trStart").textContent==="继续作答","same paper");
     click(".trStart");await wait(()=>!busy&&active?.guide?.step==="verify","resume");
     check($("reasoning").value===draft,"draft preserved");
     $("guideBrief").scrollIntoView({block:"start"});return next("proof");
   }
   if(stage==="proof"){
     click("#taskAction");await wait(()=>!busy&&active?.guide?.step==="verify","home draft");
     check($("reasoning").value===draft,"same reason");
     document.querySelectorAll("#q0 input")[1].click();set("reasoning",reason);click("#finishPaper");
     await wait(()=>!busy&&one(".trProof")&&!$("results").hidden,"submit");
     set("reflectionFocus","能独立讲清");set("reflectionSupport","独立完成");
     click(".trProof");await wait(()=>dialog.open&&one(".trCheck"),"proof");
     check(dialog.textContent.includes(raw)&&dialog.textContent.includes(reason)&&dialog.textContent.includes("自报独立完成"),"evidence");
     const clean=$("trPreview").value;
     check(clean.includes("首次答对")&&![reason,raw,rule,omission].some(x=>clean.includes(x)),"privacy");
     one(".trShare").open=true;
     for(const c of document.querySelectorAll(".trOptions input"))c.click();
     check([reason,raw,rule,omission].every(x=>$("trPreview").value.includes(x)),"include");
     for(const c of document.querySelectorAll(".trOptions input"))c.click();
     check($("trPreview").value===clean,"clear");one(".trShare").open=false;
     return next("feedback");
   }
   if(stage==="feedback"){
     await trail();click(".trCheck");
     await wait(()=>$("criterion_note")&&!$("home").hidden,"feedback");
     check(document.activeElement===$("criterion_reviewer"),"feedback focus");
     set("criterion_reviewer","指导老师");set("criterion_verdict","能独立做到");set("criterion_note",noteText);
     set("criterion_next_task","换一个边界不规则的图形，再逐格解释。");
     click(".saveCheck");await wait(()=>one(".checkStatus").textContent.includes("已保存"),"record");
     click(".backToTrial");await wait(()=>dialog.open&&dialog.textContent.includes(noteText),"return to retell");
     return next("history");
   }
   await trail();
   check(dialog.textContent.includes(noteText)&&dialog.textContent.includes("首次答对"),"history");
   check((await api("/api/dashboard")).attempt_count===3,"single scored trial");
   next();
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,115)+" "+(e.stack?.split("\n")[1]?.slice(-38)||"")}
})();
