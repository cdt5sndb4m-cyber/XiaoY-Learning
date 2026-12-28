// Only in the temporary browser harness.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),out=top.document.body.dataset;
 const one=s=>document.querySelector(s);
 const check=(b,msg)=>{if(!b)throw Error(msg)};
 const click=s=>{const n=one(s);check(n,s);n.click()};
 const wait=async(fn,label)=>{
   for(let i=0;i<600;i++){if(fn())return;await new Promise(resolve=>setTimeout(resolve,25))}
   throw Error(label+" "+($("message").textContent+" "+(one(".guideStatus")?.textContent||"")).slice(0,80));
 };
 const next=name=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   if($("guideDialog").open)check($("guideDialog").scrollWidth<=$("guideDialog").clientWidth+1,"dialog width");
   out.audit=name?"NEXT "+name:"PASS "+stage;
 };
 const ready=()=>!$("retentionBoard").hidden&&!$("retentionBoard").hasAttribute("aria-busy")&&one(".memoryRow");
 const thought="我先数完全盖住的三个格子。两个半格都不算整格。";
 const detail="我知道要数整格，还需要解释两块半格的区别。";
 const task="先口述判断整格的标准，再逐一核对纸片覆盖的方格。";
 const criterion="能说明为什么两个半格不能计作一个完整覆盖的方格。";
 async function enter(){
   click("#guideDesk .viewMemory");await wait(ready,"memory");
 }
 async function dialog(){
   await enter();click(".memoryRow[data-state=due] .askGuide");
   await wait(()=>$("guideDialog").open&&$("guideText")?.value.includes("到期复习"),"guide dialog");
   const raw=$("guideText").value;
   check(!raw.includes("纸片盖住")&&!raw.includes("test-learner")&&!raw.includes("attempt_id")&&raw.includes("首答正确"),"preview privacy");
   click("#guideInclude");check($("guideText").value.includes("纸片盖住"),"opt in");
   click("#guideInclude");check($("guideText").value===raw,"opt out");
   const create=URL.createObjectURL,follow=HTMLAnchorElement.prototype.click;
   let downloaded;
   try{
     URL.createObjectURL=b=>{downloaded=b;return create(b)};
     HTMLAnchorElement.prototype.click=function(){};
     click(".guideTools button:nth-child(2)");
   }finally{URL.createObjectURL=create;HTMLAnchorElement.prototype.click=follow}
   check(await downloaded.text()===raw,"only preview exported");
   $("guideText").value=raw.replace("____","没看懂计数条件");
   click("#guideInclude");click("#guideInclude");
   check($("guideText").value.includes("没看懂计数条件")&&!$("guideText").value.includes("纸片盖住"),"private toggle with edit");
   function upload(data){
     const dt=new DataTransfer();dt.items.add(new File([JSON.stringify(data)],"reply.json",{type:"application/json"}));
     $("guideFile").files=dt.files;$("guideFile").dispatchEvent(new Event("change"));
   }
   upload({task:"不完整"});
   await wait(()=>one(".guideStatus").classList.contains("incorrect"),"invalid advice");
   upload({task,criterion,score:999,target_id:"eng-001"});
   await wait(()=>$("guideTask").value===task&&$("guideCriterion").value===criterion,"structured reply");
   const status=one(".guideStatus"),box=status.getBoundingClientRect();
   check(status.textContent.includes("建议已填入")&&box.height>20&&box.bottom<=innerHeight+1&&box.top>0,"reply confirmation visible");
 }
 out.audit="RUN "+stage;
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");
     await api("/api/login",fixtureCredentials);return next("home");
   }
   await wait(()=>!$("learningApp").hidden&&one("#guideDesk .guideMain"),"home");
   if(stage==="home")return next("retention");
   if(stage==="retention"){
     await enter();
     check(one(".memoryRow").dataset.state==="due"&&one(".proofStrip").textContent.includes("原题订正"),"due and chain");
     check([...document.querySelectorAll(".retention .skillTotals strong")].map(n=>n.textContent).join("|")==="1 道|1 / 2|1 / 2","first results");
     $("recordViews").scrollIntoView({block:"start"});return next("dialog");
   }
   if(stage==="dialog"||stage==="learn"){
     await dialog();
     if(stage==="dialog")return next("learn");
     click(".beginGuide");
     await wait(()=>!busy&&active?.guide,"study");
     check(active.dueReview&&active.questions[0].prompt.includes("纸片盖住")&&$("guideBrief").textContent.includes(criterion),"bound");
     const id=active.attempt_id;
     $("q0").querySelectorAll("input")[1].click();
     $("reasoning").value=thought;$("reasoning").dispatchEvent(new Event("input"));
     await Drafts.leave();
     await wait(()=>!busy&&ready()&&$("guideDesk").textContent.includes("继续指导练习"),"return");
     choosePanel("today",false);click("#guideDesk .guideMain");
     await wait(()=>!busy&&active,"restore");
     check(active.attempt_id===id&&$("reasoning").value===thought&&one("#q0 input:checked")?.value==="1","thinking persisted");
     $("guideBrief").scrollIntoView({block:"start"});return next("outcome");
   }
   if(stage==="outcome"){
     click("#guideDesk .guideMain");await wait(()=>!busy&&active?.guide,"resume");
     click("#finishPaper");await wait(()=>!busy&&!$("results").hidden&&one(".reviewOutcome"),"grade");
     check(one(".guideReport").textContent.includes(thought)&&one(".reviewOutcome").textContent.includes("首答正确"),"reflection");
     $("reflectionFocus").value="解释不清";$("reflectionSupport").value="看过提示";$("reflectionDetail").value=detail;
     click(".saveReflection");
     await wait(()=>one(".reflectionStatus").textContent.includes("已保存")&&!$("reflectionFocus").disabled,"reflection save");
     check($("guideDesk").textContent.includes("解释不清")&&one(".reflectionStatus").textContent.includes("因为"),"next habit");
     one(".guideReport").scrollIntoView({block:"start"});return next("proof");
   }
   check($("guideDesk").textContent.includes("1/1 分"),"actual mark");
   click("#guideDesk .guideMain");await wait(()=>!busy&&!$("results").hidden&&one(".guideReport"),"evidence");
   check($("reflectionDetail").value===detail&&$("reflectionFocus").value==="解释不清","reflection restore");
   click(".guideReport .guideMain");
   await wait(()=>$("guideText")?.value.includes("上次的练习要求"),"new brief");
   check(!$("guideText").value.includes(thought)&&!$("guideText").value.includes(detail)&&$("guideText").value.includes("解释不清")&&$("guideText").value.includes("看过提示"),"private thought");
   click("#guideInclude");check($("guideText").value.includes(thought)&&$("guideText").value.includes(detail),"shared thought");
   $("guideText").value+="改动";click("#guideInclude");check(!$("guideText").value.includes(detail),"restore edited appendix");
   $("guideDialog").close();$("back").click();
   await enter();
   check(!one(".dueStart")&&one(".retention .skillTotals").textContent.includes("2 / 3"),"no double count");
   check(one(".reviewSupport").textContent.includes("参考过提示或示范 1 / 1")&&one(".reviewSupport").textContent.includes("另有 2 次未记录"),"self-reported help");
   click(".proofStrip button:nth-child(3)");await wait(()=>!busy&&!$("results").hidden,"source");
   check($("report").textContent.includes("哪种方格"),"source question");
   click("#report .askGuide");
   await wait(()=>$("guideText")?.value.includes("这次请教的是"),"historical consultation");
   click("#guideInclude");check($("guideText").value.includes("哪种方格"),"historical question");
   next();
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,140)}
})();
