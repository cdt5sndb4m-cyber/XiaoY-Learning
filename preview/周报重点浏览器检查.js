// Disposable learner in a temporary browser profile. All stages reload the page.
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
   throw Error(msg+" "+($("message").textContent+" "+(one(".pfStatus")?.textContent||"")).slice(0,82));
 };
 const rule="能指出两个半格为什么不能算作一个完整的格子。";
 const task="先圈出要数的对象，再逐格说明哪一格算、哪一格不算。";
 const reason="只数完整盖住的格子。两个半格都没有盖满，不能相加。";
 const next=name=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   for(const x of document.querySelectorAll(".pfBoard,.pfPair,.pfTools,#priorityDesk")){
     if(x.clientWidth)check(x.scrollWidth<=x.clientWidth+1,x.className+" width");
   }
   out.audit=name?"NEXT "+name:"PASS "+stage;
 };
 const week=async()=>{
   click('[data-go="records"]');await wait(()=>$("priority")&&!$("week").hasAttribute("aria-busy"),"week");
   $("priority").scrollIntoView({block:"start"});
 };
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return next("select");
   }
   await wait(()=>!$("learningApp").hidden&&$("rcStart"),"home");
   if(stage==="select"){
     await week();check($("priority").textContent.includes("新题仍失分"),"first response");
     click(".pfProof");await wait(()=>one(".trCheck"),"evidence");
     check($("trialDialog").textContent.includes("半格加成"),"learner evidence");click(".trClose");
     check(!one(".pfAsk textarea").value.includes("半格加成"),"private reason");
     click(".pfSave");await wait(()=>one(".pfStatus").textContent.length&&!one(".pfSave").disabled,"required");
     set("pfMentor","指导老师");set("pfTask",task);set("pfRule",rule);
     $("pfTask").dispatchEvent(new Event("input",{bubbles:true}));
     $("priority").scrollIntoView({block:"start"});return next("save");
   }
   if(stage==="save"){
     await week();set("pfMentor","指导老师");set("pfTask",task);set("pfRule",rule);
     click(".pfSave");await wait(()=>one("#priority .pfLaunch")&&!$("priorityDesk").hidden,"save");
     check($("priorityDesk").textContent.includes(rule)&&!$("pfTask"),"planned");
     check(one(".pfRetry")&&!one(".weekNext")&&$("taskAction").textContent.includes("复练"),"one action");
     $("priority").scrollIntoView({block:"start"});return next("practice");
   }
   if(stage==="practice"){
     click("#taskAction");await wait(()=>!busy&&active?.guide?.step==="focus","launch");
     check($("guideBrief").textContent.includes(task)&&!$("guideBrief").textContent.includes("半格加成"),"prompt");
     set("reasoning",reason);click("#cancel");await wait(()=>!busy&&!active&&one("#priorityDesk .pfLaunch")?.textContent.includes("继续"),"saved");
     click("#priorityDesk .pfLaunch");await wait(()=>!busy&&active?.guide?.step==="focus","resume");
     check($("reasoning").value===reason,"draft");
     $("guideBrief").scrollIntoView({block:"start"});return next("result");
   }
   if(stage==="result"){
     click("#priorityDesk .pfLaunch");await wait(()=>!busy&&active?.guide?.step==="focus","reload");
     check($("reasoning").value===reason,"persistent draft");
     document.querySelectorAll("#q0 input")[1].click();click("#finishPaper");
     await wait(()=>!busy&&one(".pfCheck")&&!$("results").hidden,"submit");
     set("reflectionFocus","能独立讲清");set("reflectionSupport","独立完成");
     click(".pfCheck");await wait(()=>$("criterion_note")&&!$("home").hidden,"review");
     check(document.activeElement===$("criterion_reviewer"),"feedback focus");
     return next("check");
   }
   if(stage==="check"){
     await week();check(!one(".pfSave")&&$("priorityDesk").hidden,"completed");
     click(".pfCompare");await wait(()=>$("criterion_note"),"compare");
     check($("compareBoard").textContent.includes(reason)&&$("compareBoard").textContent.includes("半格加成"),"source pair");
     set("criterion_reviewer","指导老师");set("criterion_verdict","能独立做到");set("criterion_note","逐格说明了两个半格都没盖满。");
     set("criterion_next_task","换个新图形再说一遍。");click(".saveCheck");
     await wait(()=>one(".checkStatus").textContent.includes("已保存"),"save check");return next("history");
   }
   await week();
   const text=one(".pfOutcome").textContent;
   check([rule,"指导老师核对","自报独立完成","0/1","1/1"].every(x=>text.includes(x)),"summary");
   check((await api("/api/dashboard")).attempt_count===4,"one new paper");next();
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,115)+" "+(e.stack?.split("\n")[1]?.slice(-38)||"")}
})();
