// Temporary synthetic account. Each phase starts in a new isolated Chrome process.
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
   throw Error(msg+" "+($("message").textContent+" "+(one(".txStatus")?.textContent||"")).slice(0,82));
 };
 const rule="能分清覆盖面积和整格数，并说明为什么边缘的格子不能合在一起算。";
 const reason="要逐格判断。戊和己各有一部分在界外，虽然面积能相加，但它们都不符合登记条件。";
 const noteText="说出了登记条件，也解释了戊和己为什么不能合成一格登记。";
 const dialog=$("transferDialog");
 const next=name=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   if(dialog.open){
     dialog.scrollTop=0;
     check(dialog.scrollWidth<=dialog.clientWidth+1&&dialog.getBoundingClientRect().right<=innerWidth+1,"dialog width");
     for(const x of dialog.querySelectorAll(".txForm,.txField,.txGrid,.txCard,.txDate,.txRecap")){
       check(x.scrollWidth<=x.clientWidth+1,x.className+" width");
     }
   }
   out.audit=name?"NEXT "+name:"PASS "+stage;
 };
 const week=async()=>{
   click('[data-go="records"]');await wait(()=>one("#week .txOffer")&&!$("week").hasAttribute("aria-busy"),"week");
   click("#week .txOffer");await wait(()=>$("txMentor")&&dialog.open,"offer");
 };
 const start=async()=>{
   click("#transferDesk .txOpen");await wait(()=>dialog.open&&one(".txStart"),"ready");
   check(!dialog.textContent.includes(rule)&&!dialog.textContent.includes("湿地图上"),"no cue");
 };
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return next("offer");
   }
   await wait(()=>!$("learningApp").hidden&&$("guideDesk").children.length,"home");
   if(stage==="offer"||stage==="schedule"){
     await week();check($("txDays").value==="3"&&!$("txMentor").value,"initial fields");
     click(".txPlan");await wait(()=>one(".txStatus").textContent&&!one(".txPlan").disabled,"required");
     set("txMentor","指导老师");set("txRule",rule);
     if(stage==="offer")return next("schedule");
     click(".txPlan");await wait(()=>one(".txDates")&&!busy,"saved");
     check(!one(".txStart")&&!dialog.textContent.includes(rule)&&one(".txCancel"),"waiting");
     return next("ready");
   }
   if(stage==="ready"){await start();return next("quiz")}
   if(stage==="quiz"){
     await start();click(".txStart");await wait(()=>!busy&&active?.guide?.step==="transfer","launch");
     check(!$("guideBrief").textContent.includes(rule)&&$("q0").textContent.includes("湿地图上")&&document.querySelectorAll("#q0 .txSquare").length===6,"real question");
     set("reasoning",reason);click("#cancel");
     await wait(()=>!busy&&!active&&one("#transferDesk [data-state=draft]"),"save");
     await start();check(one(".txStart").textContent==="继续作答","resume");
     click(".txStart");await wait(()=>!busy&&active?.guide?.step==="transfer","continue");
     check($("reasoning").value===reason,"reason saved");$("q0").scrollIntoView({block:"center"});return next("review");
   }
   if(stage==="review"){
     await start();click(".txStart");await wait(()=>!busy&&active?.guide?.step==="transfer","resume");
     check($("reasoning").value===reason,"saved across reload");
     document.querySelectorAll("#q0 input")[1].click();click("#finishPaper");
     await wait(()=>!busy&&one(".txProof")&&!$("results").hidden,"submit");
     check($("report").textContent.includes(rule),"unlocked");
     set("reflectionFocus","能独立讲清");set("reflectionSupport","独立完成");
     click(".txProof");await wait(()=>dialog.open&&one(".txCheck"),"proof");
     const cards=[...dialog.querySelectorAll(".txCard")];
     check(cards.length===3&&cards[0].textContent.includes("半格加成")&&cards[1].textContent.includes("有没有露出来")&&cards[2].textContent.includes(reason),"three responses");
     check(cards[2].textContent.includes("自报独立完成"),"reflection");
     if(expectedWidth===390){
       document.querySelectorAll(".txJump")[2].click();
       check(document.activeElement===cards[2]&&cards[2].querySelectorAll(".txSquare").length===6,"jump");
     }
     const share=one(".txShare"),preview=share.querySelector("textarea"),clean=preview.value;
     check(!clean.includes(rule)&&!clean.includes(reason)&&!clean.includes("半格加成"),"private");
     share.open=true;
     for(const input of share.querySelectorAll("input"))input.click();
     check(preview.value.includes(rule)&&preview.value.includes(reason),"consent");
     for(const input of share.querySelectorAll("input"))input.click();
     check(preview.value===clean,"reset");share.open=false;return next("feedback");
   }
   click("#transferDesk .txOpen");await wait(()=>dialog.open&&one(".txCheck"),"history");
   if(stage==="feedback"){
     click(".txCheck");await wait(()=>$("criterion_note")&&!$("home").hidden,"feedback");
     check(document.activeElement===$("criterion_reviewer"),"feedback focus");
     set("criterion_reviewer","指导老师");set("criterion_verdict","能独立做到");set("criterion_note",noteText);
     set("criterion_next_task","请同伴挪动湿地边界，再解释什么情况下登记数量会变。");click(".saveCheck");
     await wait(()=>one(".checkStatus").textContent.includes("已保存"),"save check");
     click(".backToTransfer");await wait(()=>dialog.open&&dialog.textContent.includes(noteText),"review saved");return next("history");
   }
   check(dialog.textContent.includes(noteText)&&dialog.textContent.includes(rule),"history details");
   check((await api("/api/dashboard")).attempt_count===5,"single new submission");next();
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,115)+" "+(e.stack?.split("\n")[1]?.slice(-38)||"")}
})();
