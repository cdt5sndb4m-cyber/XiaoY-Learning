// Runs only in the temporary learner's private profile.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),out=top.document.body.dataset;
 const one=s=>document.querySelector(s),check=(v,m)=>{if(!v)throw Error(m)};
 const click=s=>{const el=one(s);check(el&&!el.disabled,s);el.click()};
 const set=(id,v)=>{
   const el=$(id);el.value=v;
   el.dispatchEvent(new Event("input",{bubbles:true}));el.dispatchEvent(new Event("change",{bubbles:true}));
 };
 const wait=async(test,msg)=>{
   for(let i=0;i<600;i++){if(test())return;await new Promise(r=>setTimeout(r,25))}
   throw Error(msg+" "+($("message").textContent+" "+(one(".cfMessage")?.textContent||"")).slice(0,88));
 };
 const risk="我觉得要选下一个字母，怕自己记错了顺序。";
 const rule="先说出题目要找的是同一个字母还是下一个字母，再检查大小写。";
 const reason="题目问的是同一个字母的大写。小写 a 和大写 A 是一对。";
 const dialog=$("confidenceDialog");
 const next=name=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   if(dialog.open){
     dialog.scrollTop=0;
     check(dialog.scrollWidth<=dialog.clientWidth+1&&dialog.getBoundingClientRect().right<=innerWidth+1,"dialog width");
   }
   for(const x of document.querySelectorAll(".cfLine,.cfWeek,.cfField,.cfSample,#confidenceBox")){
     if(x.clientWidth)check(x.scrollWidth<=x.clientWidth+1,x.className+" width");
   }
   out.audit=name?"NEXT "+name:"PASS "+stage;
 };
 const week=async()=>{
   click('[data-go="records"]');
   await wait(()=>one(".cfWeek")&&!$("week").hasAttribute("aria-busy"),"week");
   one(".cfWeek").scrollIntoView({block:"start"});
 };
 const review=async()=>{
   await week();click(".cfWeek .cfReview");await wait(()=>dialog.open&&one(".cfSample"),"review");
 };
 const launch=async()=>{
   await review();set("cfMentor","指导老师");set("cfCriterion",rule);click(".cfStart");
   await wait(()=>active?.guide?.step==="calibrate"&&!busy,"guided start");
 };
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return next("quiz");
   }
   await wait(()=>!$("learningApp").hidden&&$("guideDesk").children.length,"home");
   if(stage==="quiz"){
     click("#taskAction");await wait(()=>active&&!busy,"start");
     check($("confidenceBox").hidden&&active.questions.length===2,"empty");
     const picks=document.querySelectorAll("#q0 input");
     picks[0].click();click('.cfLevel[data-level="2"]');
     set("cfRisk","暂存");picks[1].click();
     check(!one('.cfLevel[aria-pressed="true"]')&&!$("cfRisk").value,"reset on edit");
     click('.cfLevel[data-level="3"]');set("cfRisk",risk);
     click("#nextQuestion");check($("confidenceBox").hidden,"separate");
     click("#q1 input");click('.cfLevel[data-level="1"]');
     click("#prevQuestion");check($("cfRisk").value===risk,"switch back");
     await wait(()=>active.revision>0&&$("saveStrip").dataset.state==="ok","save");
     $("q0").scrollIntoView({block:"start"});window.scrollBy(0,-24);return next("result");
   }
   if(stage==="result"){
     click("#taskAction");await wait(()=>active&&!busy,"draft");
     check($("cfRisk").value===risk&&one('.cfLevel[aria-pressed="true"]').dataset.level==="3","restore");
     click("#nextQuestion");check(one('.cfLevel[aria-pressed="true"]').dataset.level==="1","restore two");
     click("#finishPaper");await wait(()=>!busy&&one(".cfResult")&&!$("results").hidden,"submit");
     check(one(".cfResult").textContent.includes(risk)&&one(".cfResult").querySelectorAll(".cfReview").length===2,"predictions");
     one(".cfResult").scrollIntoView({block:"start"});return next("plan");
   }
   if(stage==="plan"){
     await review();
     check(dialog.textContent.includes(risk)&&$("cfTitle").textContent.includes("失分"),"priority");
     const share=one(".cfShare"),preview=share.querySelector("textarea"),clean=preview.value;
     check(!clean.includes(risk)&&!clean.includes("对应的大写"),"privacy");
     share.open=true;
     for(const el of share.querySelectorAll("input"))el.click();
     check(preview.value.includes(risk)&&preview.value.includes("对应的大写"),"chosen");
     for(const el of share.querySelectorAll("input"))el.click();
     check(preview.value===clean,"reset");share.open=false;
     click(".cfStart");await wait(()=>one(".cfMessage").textContent&&!one(".cfStart").disabled,"required");
     set("cfMentor","指导老师");set("cfCriterion",rule);return next("support");
   }
   if(stage==="support"){
     await launch();check($("guideBrief").textContent.includes(rule)&&!$("guideBrief").textContent.includes(risk),"guide");
     document.querySelectorAll("#q0 input")[1].click();click('.cfLevel[data-level="2"]');set("cfRisk","容易把意思看反。");
     click(".cueToggle");await wait(()=>!busy&&active.guide.hint,"hint");
     check(!one(".cfLevel")&&$("confidenceBox").textContent.includes("有些把握"),"locked");
     click("#q0 input");set("reasoning",reason);click("#cancel");await wait(()=>!active&&!busy,"save");return next("proof");
   }
   if(stage==="proof"){
     click("#taskAction");await wait(()=>!busy&&active?.guide?.step==="calibrate","resume");
     check(!one(".cfLevel")&&$("confidenceBox").textContent.includes("容易把意思看反")&&$("reasoning").value===reason,"lock survives");
     click("#finishPaper");await wait(()=>!busy&&one(".cfPairBtn")&&!$("results").hidden,"resubmit");
     click(".cfPairBtn");await wait(()=>dialog.open&&one(".cfCompare"),"pair");
     check(dialog.querySelectorAll(".cfSample").length===2&&dialog.textContent.includes("提示前的选择与参考答案不同")&&dialog.textContent.includes("改了主意")&&dialog.textContent.includes(reason),"compare");
     const compare=one(".cfCompare");
     compare.scrollIntoView({block:"center"});
     const hit=compare.getBoundingClientRect();
     check(hit.width>0&&hit.height>0&&document.elementFromPoint(hit.left+12,hit.top+12)===compare,"touch feedback");
     dialog.scrollTop=0;await new Promise(r=>setTimeout(r,150));
     return next("feedback");
   }
   if(stage==="feedback"){
     await review();click(".cfCompare");await wait(()=>$("criterion_note"),"feedback");
     set("criterion_reviewer","指导老师");set("criterion_verdict","提示后做到");set("criterion_note","看了提示后能区分字母顺序和大小写。");
     click(".saveCheck");await wait(()=>one(".checkStatus").textContent.includes("已保存"),"save check");
     click(".backToConfidence");await wait(()=>dialog.open&&one(".cfCheckNote"),"return to source");
     return next("week");
   }
   await review();check(dialog.textContent.includes("看了提示后能区分")&&one(".cfCheckNote"),"check saved");
   click(".cfClose");
   const bands=[...document.querySelectorAll(".cfBand strong")].map(x=>x.textContent);
   check(bands.join("|")==="1 / 1|—|0 / 1","separate help "+bands);
   const tags=()=>document.querySelectorAll(".cfTags button");
   tags()[3].click();check(document.querySelectorAll(".cfList .cfLine").length===1,"help");
   tags()[0].click();check((await api("/api/dashboard")).attempt_count===2,"only two papers");
   one(".cfWeek").scrollIntoView({block:"start"});next();
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,110)+" "+(e.stack?.split("\n")[1]?.slice(-38)||"")}
})();
