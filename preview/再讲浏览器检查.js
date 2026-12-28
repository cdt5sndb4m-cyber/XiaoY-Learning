// Injected into the temporary Chrome fixture only. The server simulates elapsed time.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),out=top.document.body.dataset;
 const one=s=>document.querySelector(s),check=(v,m)=>{if(!v)throw Error(m)};
 const click=s=>{const el=one(s);check(el&&!el.disabled,s);el.click()};
 const set=(id,v)=>{
   const el=$(id);el.value=v;
   el.dispatchEvent(new Event("input",{bubbles:true}));el.dispatchEvent(new Event("change",{bubbles:true}));
 };
 const wait=async(test,msg)=>{
   for(let i=0;i<550;i++){if(test())return;await new Promise(r=>setTimeout(r,25))}
   throw Error(msg+" "+($("message").textContent+" "+(one(".rcStatus")?.textContent||"")).slice(0,82));
 };
 const q="两个半格能合起来算一格吗？判断时应该先看什么？";
 const original="先看问的是面积还是完整格数。求面积可以把两半相加，数整格要逐个检查是否完全盖住。";
 const feedback="说清了可以相加的前提。再想想有一角露出来时怎么判断。";
 const draft="我记得两个半格加起来有一个格子的面积。";
 const answer=draft+"数格子的时候，好像还要看它有没有全盖住。";
 const detail="我说了看有没有全盖住，但没有明确说出两种问题的区别。";
 const fix="求面积可以把两个半格相加。数完整格子要逐个检查，只要还露出一角就不能算。";
 const dialog=$("recallDialog");
 function next(name){
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   if(dialog.open){
     check(dialog.scrollWidth<=dialog.clientWidth+1&&dialog.getBoundingClientRect().right<=innerWidth+1,"dialog width");
     dialog.scrollTop=0;
   }
   out.audit=name?"NEXT "+name:"PASS "+stage;
 }
 async function start(){
   click("#taskAction");await wait(()=>dialog.open&&one(".rcBody"),"open retell");
   check(one(".rcQuestion").textContent.includes(q),"question");
 }
 function assess(n){
   set("rcWho",n===1?"Dot":"自己");
   set("rcOutcome",n===1?"漏了关键条件":"条件和理由都讲清了");
   set("rcDetail",n===1?detail:"我用露出一角的例子说明了整格的判断依据。");
   set("rcFix",n===1?fix:"先看求面积还是数整格。两个半格能合成一格的面积，可两格都没盖全。");
   set("rcDays",n===1?"1":"0");click("#rcCheck");
 }
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return next("home");
   }
   await wait(()=>!$("learningApp").hidden&&$("taskLabel").textContent.includes("隔天再讲"),"home");
   if(stage==="home"){
     check($("taskAction").textContent==="开始再讲"&&$("recallDesk").hidden&&!one(".rcNotes").open,"home state");
     const d=await api("/api/dashboard");
     renderToday({...d,learning:{...d.learning,due:1}});
     check($("taskAction").textContent==="开始复习"&&$("rcStart").textContent==="开始再讲","review priority");
     renderToday(d);
     click("#guideDesk .openInquiry");await wait(()=>$("iqRetell"),"guard");
     check(!$("inquiryDialog").textContent.includes(original)&&!$("iqRevise"),"no early answer");
     click("#iqRetell");await wait(()=>$("rcAnswer"),"open from inquiry");
     click("#rcClose");await wait(()=>!dialog.open,"close");return next("write");
   }
   await start();
   if(stage==="write"){
     check(!$("rcAnswer").value&&!$("rcSupport").value&&!dialog.textContent.includes(original)&&!dialog.textContent.includes(feedback),"blind");
     click("#rcSubmit");await wait(()=>one(".rcError")&&!$("rcSubmit").disabled,"no support");
     set("rcAnswer",draft);set("rcSupport","独立解释");click("#rcDraft");
     await wait(()=>one(".rcStatus").textContent.includes("草稿已保存"),"draft");
     return next("compare");
   }
   if(stage==="compare"){
     check($("rcAnswer").value===draft&&$("rcSupport").value==="独立解释"&&!one(".rcCompare")&&!dialog.textContent.includes(original),"draft only");
     set("rcAnswer",answer);set("rcSupport","独立解释");click("#rcSubmit");
     await wait(()=>$("rcWho"),"compare");
     check(!$("rcAnswer")&&one(".rcCompare").textContent.includes("2 天 3 小时 17 分钟"),"actual gap");
     check(one(".rcPrevious").textContent.includes(original)&&one(".rcCurrent").textContent.includes(answer)&&dialog.textContent.includes(feedback),"two sources");
     const clean=$("rcPreview").value;
     check(clean.includes(q)&&![answer,original,feedback].some(s=>clean.includes(s)),"private by default");
     one(".rcShare").open=true;
     click(".rcOptions input");check($("rcPreview").value.includes(answer),"share now");
     click(".rcOptions label:nth-child(2) input");check($("rcPreview").value.includes(original),"share past");
     click(".rcOptions input");click(".rcOptions label:nth-child(2) input");
     check($("rcPreview").value===clean,"undo");one(".rcShare").open=false;return next("check");
   }
   if(stage==="check"){
     check($("taskAction").textContent==="去核对"&&!$("rcOutcome").value,"pending check");
     assess(1);await wait(()=>one(".rcPlan")&&one(".rcFixed"),"save details");
     check(one(".rcFixed").textContent.includes(fix)&&one(".rcPlan").textContent.includes("第 2 次"),"next plan");
     one(".rcShare").open=true;
     check(!$("rcPreview").value.includes(fix),"no raw note");
     click(".rcOptions label:last-child input");check($("rcPreview").value.includes(detail)&&$("rcPreview").value.includes(fix),"consent to share");
     one(".rcShare").open=false;return next("replay");
   }
   if(stage==="replay"){
     check(!$("rcAnswer").value&&![answer,original,fix,feedback,detail].some(v=>dialog.textContent.includes(v)),"second blind");
     set("rcAnswer","我会先看题目问的是面积还是格数。");
     one(".rcReveal").open=true;click("#rcPeek");
     await wait(()=>one(".rcLead")?.textContent.includes(fix)&&!$("rcPeek"),"peek");
     check($("rcAnswer").value.includes("格数")&&$("rcSupport").value==="看过上次记录"&&!$("rcSupport").textContent.includes("独立解释"),"peek marker");
     return next("history");
   }
   check($("rcSupport").value==="看过上次记录"&&dialog.textContent.includes(fix),"restored marker");
   set("rcAnswer","先看所求的量。求面积可以相加，数整格时，只露出一角的那格也不能算。");
   click("#rcSubmit");await wait(()=>$("rcWho"),"second check");
   check(one(".rcCurrent").textContent.includes("打开过上次记录"),"assistance label");assess(2);
   await wait(()=>$("rcResume")&&one(".rcOlder"),"history");
   check(one(".rcOlder").textContent.includes(original)&&one(".rcOlder").textContent.includes(detail),"preserved");
   const d=await api("/api/dashboard");
   check(!d.recall.due&&!d.recall.checks&&!d.recall.upcoming&&d.attempt_count===2,"separate from scores");next();
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,115)+" "+(e.stack?.split("\n")[1]?.slice(-38)||"")}
})();
