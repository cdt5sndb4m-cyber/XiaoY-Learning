// Runs only against disposable data in the isolated Chrome harness.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),out=top.document.body.dataset;
 const one=s=>document.querySelector(s);
 const check=(v,msg)=>{if(!v)throw Error(msg)};
 const wait=async(fn,msg)=>{
   for(let n=0;n<550;n++){
     if(fn())return;
     await new Promise(resolve=>setTimeout(resolve,25));
   }
   throw Error(msg+" "+$("message").textContent.slice(0,55));
 };
 const done=name=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"overflow");
   out.audit=name?"NEXT "+name:"PASS "+stage;
 };
 const click=s=>{const e=one(s);check(e,s);e.click()};
 const ready=()=>!$("home").hidden&&!$("skillBoard").hidden&&!$("skillBoard").hasAttribute("aria-busy")&&one(".skillGroups");
 const filter=v=>{
   const el=one(".skillFilters select:last-child");
   el.value=v;el.dispatchEvent(new Event("change"));
 };
 const report=state=>!busy&&!$("results").hidden&&one('#report .applicationCard[data-state="'+state+'"]');
 out.audit="RUN "+stage;
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");
     await api("/api/login",fixtureCredentials);return done("correct");
   }
   await wait(()=>!$("learningApp").hidden,"learner");
   choosePanel("records",false);click("#skillView");await wait(ready,"insights");
   filter("need");
   check(one(".applicationCard")?.dataset.state==="missing"&&one(".mistakeGroup")?.textContent.includes("基础英语"),"no substitute");
   check(!one(".skillBoard .applicationStart"),"no invalid action");
   if(stage==="correct"){
     filter("wrong");click(".skillStart");
     await wait(()=>active&&!busy,"retry");
     check(active.retry&&active.questions[0].prompt.includes("哪种方格"),"selected source");
     $("q0").querySelector("input").click();$("finishPaper").click();
     await wait(()=>report("ready"),"offer on correction");
     check(one("#report .retryPair")&&!$("report").textContent.includes("纸片盖住三格"),"only first evidence");
     one("#report .applicationCard").scrollIntoView({block:"center"});return done("offer");
   }
   if(stage==="offer"){
     filter("ready");check(one(".skillBoard .applicationStart")?.textContent==="换一道题","action");
     check(!one(".skillBoard").textContent.includes("纸片盖住三格"),"no advance prompt");
     $("recordViews").scrollIntoView({block:"start"});return done("apply");
   }
   if(stage==="apply"){
     filter("ready");
     click(".skillBoard .applicationStart");await wait(()=>active&&!busy,"new task");
     const id=active.attempt_id;
     check(active.application&&active.questions.length===1&&active.questions[0].prompt.includes("纸片盖住三格"),"different question");
     check(!one("#q0 input:checked")&&$("quizTitle").textContent.includes("换题检验"),"fresh");
     $("q0").querySelector("input").click();await Drafts.leave();await wait(ready,"saved");
     check(one(".skillBoard .applicationStart")?.textContent==="继续换题练习","continue");
     click(".skillBoard .applicationStart");await wait(()=>active&&!busy,"reopen");
     check(active.attempt_id===id&&one("#q0 input:checked")?.value==="0","same draft");
     $("q0").querySelectorAll("input")[1].click();$("finishPaper").click();
     await wait(()=>report("passed"),"passed");
     check(!one("#report .retryPair")&&one("#report .applicationSource"),"independent report");
     if(innerWidth<740)one("#report .applicationCard").scrollIntoView({block:"center"});
     return done("proof");
   }
   filter("passed");
   check(one(".skillBoard .applicationCard")?.dataset.state==="passed","historical pass");
   click(".skillBoard .applicationResult");await wait(()=>report("passed"),"new evidence");
   check($("report").textContent.includes("纸片盖住三格"),"application question");
   click("#report .applicationSource");
   await wait(()=>!busy&&one("#report .retryPair")&&one("#report .applicationResult"),"source link");
   check($("report").textContent.includes("哪种方格")&&!one("#report .applicationStart"),"no repeated check");
   click("#report .retryHeader button");
   await wait(()=>!busy&&!one("#report .retryPair"),"initial evidence");
   check($("report").textContent.includes("得分：0"),"initial mistake");
   $("back").click();await wait(ready,"return");
   check(one(".skillFilters select:last-child").value==="passed","filter retained");
   const dashboard=await api("/api/dashboard");
   check(dashboard.attempt_count===5&&dashboard.drafts.length===0,"one new attempt");
   done();
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,140)}
})();
