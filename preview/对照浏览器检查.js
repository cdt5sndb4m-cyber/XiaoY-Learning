// Loaded only by the isolated Chrome fixture.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),out=top.document.body.dataset;
 const one=s=>document.querySelector(s),check=(v,m)=>{if(!v)throw Error(m)};
 const click=s=>{const el=one(s);check(el,s);el.click()};
 const wait=async(fn,name)=>{
   for(let i=0;i<600;i++){if(fn())return;await new Promise(resolve=>setTimeout(resolve,25))}
   throw Error(name+" "+($("message").textContent+" "+($("compareBoard")?.textContent||"")).slice(0,95));
 };
 const next=name=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   check($("recordViews").scrollWidth<=$("recordViews").clientWidth+1,"views width");
   out.audit=name?"NEXT "+name:"PASS "+stage;
 };
 const ready=()=>!$("home").hidden&&!$("compareBoard").hidden&&!$("compareBoard").hasAttribute("aria-busy")&&$("contrastPick");
 const feedback="说得出定义，但换题时仍把两块半格合在一起。";
 const nextTask="画两种盖法，说明哪些方格被完全覆盖。";
 async function choose(){
   click("#guideDesk .viewCompare");await wait(ready,"open");
   const pick=$("contrastPick");
   const target=[...pick.options].find(o=>o.text.includes("订正原题"));
   check(target,"correction");
   pick.value=target.value;pick.dispatchEvent(new Event("change"));
   await wait(()=>ready()&&one(".contrastGoal").textContent.includes("订正原题"),"select");
 }
 out.audit="RUN "+stage;
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return next("compare");
   }
   await wait(()=>!$("learningApp").hidden&&one("#guideDesk .viewCompare"),"home");
   if(stage==="followup"){
     click("#guideDesk .viewCompare");await wait(ready,"open next practice");
     check(one(".openParent")?.textContent.includes("第 1 版")&&one(".contrastGoal").textContent.includes(nextTask),"parent link");
     click(".openParent");await wait(()=>ready()&&one(".openChild"),"followup status");
     check(one(".followItem").textContent.includes("独立完成")&&one(".followItem").textContent.includes("1/1 分"),"retest support");
     check(one(".transferProof").textContent.includes("首答失分"),"preserve first application");
     check(one(".contrastHint").textContent.includes("没练过"),"adapt after retry");
     click(".askCompare");await wait(()=>$("guideText")?.value.includes("按当前反馈再练 1 次"),"mentor sees response");
     check(!$("guideText").value.includes(feedback)&&!$("guideText").value.includes(nextTask),"mentor private notes");
     $("guideDialog").close();
     click(".openChild");await wait(()=>ready()&&one(".openParent"),"child link");
     click(".openParent");await wait(()=>ready()&&one(".openChild"),"back to feedback");
     one(".compareChecks").scrollIntoView({block:"start"});
     return next();
   }
   await choose();
   const pair=document.querySelectorAll(".contrastPaper");
   check(pair.length===2&&pair[0].textContent.includes("碰到")&&pair[1].textContent.includes("外面"),"thoughts");
   check(one(".transferProof").textContent.includes("首答失分")&&one(".delayProof").textContent.includes("间隔 7 天"),"independent checks");
   check(one(".delayProof").textContent.includes("自报独立完成"),"support");
   if(stage==="compare"){
     $("recordViews").scrollIntoView({block:"start"});return next("check");
   }
   if(stage==="check"){
     click(".saveCheck");await wait(()=>one(".checkStatus").textContent.includes("请选择"),"missing required");
     $("criterion_verdict").value="提示后做到";$("criterion_note").value=feedback;
     $("criterion_next_task").value=nextTask;$("criterion_next_task").dispatchEvent(new Event("input"));
     click("#retentionView");await wait(()=>!$("retentionBoard").hidden,"retention");
     click("#compareView");await wait(ready,"return");
     check($("criterion_note").value===feedback,"unsaved local change");
     click(".saveCheck");await wait(()=>one(".checkStatus").textContent.includes("已保存"),"save");
     one(".compareChecks").scrollIntoView({block:"start"});return next("proof");
   }
   check($("criterion_note").value===feedback&&$("criterion_verdict").value==="提示后做到","restored");
   if(stage==="proof"){
     click(".askCompare");
     await wait(()=>$("guideText")?.value.includes("本轮指导对照"),"summary");
     const summary=$("guideText").value;
     check(!summary.includes(feedback)&&!summary.includes("碰到")&&!summary.includes("外面")&&!summary.includes(nextTask)
       &&summary.includes("首答失分")&&summary.includes("独立完成")&&!summary.includes("test-learner"),"summary privacy");
     click("#guideInclude");check($("guideText").value.includes("外面"),"opt in");
     $("guideDialog").close();
     click(".contrastPaper .proofButton");await wait(()=>!busy&&!$("results").hidden,"original");
     check($("report").textContent.includes("碰到"),"original reasoning");
     click("#back");await wait(ready,"return from original");
     check($("criterion_note").value===feedback,"anchor preserved");
     click(".transferProof .proofButton");await wait(()=>!busy&&!$("results").hidden,"applied");
     check($("report").textContent.includes("纸片盖住"),"transfer link");
     click("#back");await wait(ready,"return from transfer");
     click(".delayProof .proofButton");await wait(()=>!busy&&!$("results").hidden,"later");
     check($("report").textContent.includes("没有完全盖住"),"delayed link");
     click(".guideReport .viewCompare");await wait(ready,"go to guided attempt");
     check(one(".contrastGoal").textContent.includes("到期复习"),"direct selection");
     return next("practice");
   }
   click(".useCheck");await wait(()=>$("guideTask")?.value===nextTask,"next task");
   check($("mentor").value==="指导老师"&&$("guideCriterion").value.includes("排除反例"),"prefill");
   check($("guidePick").selectedOptions[0].text.includes("纸片盖住"),"failed target");
   click(".beginGuide");await wait(()=>active?.guide&&!busy,"new practice");
   check($("guideBrief").textContent.includes(nextTask)&&$("q0").textContent.includes("纸片盖住"),"new practice task");
   $("q0").querySelectorAll("input")[1].click();
   $("reasoning").value="两个半格都露出了一部分，数的是完全覆盖的格子。";$("reasoning").dispatchEvent(new Event("input"));
   click("#finishPaper");await wait(()=>!busy&&!$("results").hidden&&$("reflectionFocus"),"submit");
   $("reflectionFocus").value="能独立讲清";$("reflectionSupport").value="独立完成";
   click(".saveReflection");
   await wait(()=>!$("reflectionFocus").disabled&&one(".reflectionStatus").textContent.includes("已保存"),"reflect");
   next("followup");
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,100)+" "+(e.stack?.split("\n")[1]?.slice(-45)||"")}
})();
