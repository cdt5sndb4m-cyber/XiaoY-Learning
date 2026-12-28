// Attached only to the disposable app and synthetic learner.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),out=top.document.body.dataset;
 const one=s=>document.querySelector(s),check=(v,m)=>{if(!v)throw Error(m)};
 const click=s=>{const el=one(s);check(el&&!el.disabled,s);el.click()};
 const set=(id,v)=>{const el=$(id);el.value=v;el.dispatchEvent(new Event("input",{bubbles:true}))};
 const wait=async(test,msg)=>{
   for(let i=0;i<550;i++){if(test())return;await new Promise(r=>setTimeout(r,25))}
   throw Error(msg+" "+($("message").textContent+" "+(one(".iqStatus")?.textContent||"")).slice(0,78));
 };
 const first="我先把纸片碰到的格子都算上。",final="我改成逐格判断，露出一角的格子还没有被完全覆盖。";
 const ask="两个半格的面积加起来是一格，为什么数整格时不能把它们合起来？",guess="是不是要先看题目问的是面积还是个数？";
 const example="一张贴纸盖住两格的各一半，还完整盖住第三格。覆盖面积有多大？完整盖住几格？";
 const rule="分别说明两次判断用了哪个条件。",draft="我先分清面积和格数。";
 const explanation="两个半格的面积可以相加，再加一整格是两格的面积。只有第三格完全被盖住，所以完整格数是 1。";
 const feedback="你解释了何时可以相加。能再说说两块不足半格的情况吗？";
 const takeaway="求面积时能把覆盖的部分相加。数完整的格子时要逐格看，只要有一点露在外面，那一格就不能计入。";
 const dialog=$("inquiryDialog");
 const next=name=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   if(dialog.open)check(dialog.scrollWidth<=dialog.clientWidth+1&&dialog.getBoundingClientRect().right<=innerWidth+1,"dialog width");
   out.audit=name?"NEXT "+name:"PASS "+stage;
 };
 out.audit="RUN "+stage;
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return next("ask");
   }
   await wait(()=>!$("learningApp").hidden&&one("#guideDesk .openInquiry"),"home");
   const d=await api("/api/dashboard"),aid=d.guide.attempt_id;
   const result=async()=>await api("/api/results/"+aid);
   if(stage==="ask"){
     click("#guideDesk .guideMain");await wait(()=>!busy&&one(".guideReport .openInquiry"),"result");
     set("reflectionFocus","概念没分清");set("reflectionDetail",ask);
     click(".guideReport .openInquiry");await wait(()=>$("iqAsk"),"ask");
     check(dialog.textContent.includes(first)&&dialog.textContent.includes(final)&&!$("iqAsk").value&&!$("iqGuess").value,"actual trace only");
     click("#iqSave");await wait(()=>one(".iqError")&&!$("iqSave").disabled,"block empty");
     click("#iqReuse");check($("iqAsk").value===ask&&$("iqReuse").hidden,"reuse reflection");
     set("iqGuess",guess);dialog.scrollTop=0;return next("example");
   }
   if(stage==="example"){
     click("#guideDesk .viewCompare");await wait(()=>one(".contrastAsk .openInquiry"),"comparison");
     click(".contrastAsk .openInquiry");await wait(()=>$("iqAsk"),"ask");
     check(!$("iqAsk").value,"no auto-fill");click("#iqReuse");set("iqGuess",guess);click("#iqSave");await wait(()=>$("iqScenario"),"saved");
     const clean=$("iqPreview").value,q=(await result()).items[0];
     check(clean.includes(ask)&&![first,final,guess,aid,q.prompt].some(piece=>clean.includes(piece)),"question preview privacy");
     click(".iqOpts input");check($("iqPreview").value.includes(guess),"opt in");click(".iqOpts input");
     click(".iqOpts label:last-child input");check($("iqPreview").value.includes(q.prompt),"opt in source");click(".iqOpts label:last-child input");
     check($("iqPreview").value===clean,"opt out");
     set("iqAuthor","指导老师");set("iqScenario",q.prompt);set("iqCriterion",rule);click("#iqSet");
     await wait(()=>one(".iqError")?.textContent.includes("已出现")&&!$("iqSet").disabled,"duplicate");
     set("iqScenario",example);dialog.scrollTop=0;return next("draft");
   }
   if(stage!=="resume")check(one("#guideDesk .openInquiry").textContent.includes("1 条待继续"),"pending");
   click("#guideDesk .openInquiry");await wait(()=>one(".iqBody"),"resume");
   if(stage==="draft"){
     set("iqAuthor","指导老师");set("iqScenario",example);set("iqCriterion",rule);click("#iqSet");
     await wait(()=>$("iqExplain"),"example");
     check(!one("#iqFeedback")&&!$("iqExplain").value&&dialog.textContent.includes(example),"no early feedback");
     set("iqSupport","独立解释");set("iqExplain",draft);click("#iqDraft");
     await wait(()=>one(".iqStatus").textContent.includes("草稿已保存"),"draft saved");
     check(!$("iqFix"),"lock example");return next("verify");
   }
   if(stage==="verify"){
     check($("iqExplain").value===draft&&$("iqSupport").value==="独立解释","restore");
     set("iqExplain",explanation);click("#iqSubmit");await wait(()=>$("iqReviewer"),"review");
     check(!$("iqExplain")&&!$("iqPreview").value.includes(explanation)&&$("iqPreview").value.includes(example),"explanation private");
     click(".iqOpts input");check($("iqPreview").value.includes(explanation),"approved");
     click(".iqOpts input");check(!$("iqPreview").value.includes(explanation),"exclude");
     return next("review");
   }
   if(stage==="review"){
     check(dialog.textContent.includes(explanation)&&!$("iqReviewer").value&&!$("iqVerdict").value,"manual feedback");
     set("iqReviewer","指导老师");set("iqVerdict","能解释");set("iqFeedback",feedback);set("iqTakeaway",takeaway);
     click("#iqRecord");await wait(()=>$("iqFinish"),"done");
     check(dialog.textContent.includes(ask)&&dialog.textContent.includes(takeaway)&&!$("iqExplain"),"verbatim");
     return next("resume");
   }
   const r=await result();
   check(!d.inquiries.pending&&r.score===1&&r.guide.inquiry.takeaway===takeaway&&d.attempt_count===2,"no grade effect");
   click("#iqRevise");check($("iqTakeaway").value===takeaway&&$("iqFeedback").value===feedback,"review saved");
   click("#iqCancel");click("#iqFinish");await wait(()=>!dialog.open,"close");
   const old=r.guide.source_id;
   await api("/api/guide/inquiry",{attempt_id:old,revision:0,action:"ask",question:"为什么不能直接相加？",guess:""});
   click("#guideDesk .openInquiry");await wait(()=>$("iqPicker"),"history");
   check($("iqPicker").value===old&&$("iqScenario"),"pending first");
   $("iqPicker").value=aid;$("iqPicker").dispatchEvent(new Event("change"));
   await wait(()=>$("iqFinish")&&dialog.textContent.includes(takeaway),"history select");
   click("#iqPractice");
   await wait(()=>$("guideDialog").open&&$("guideCriterion")?.value===rule,"reuse criterion");
   check($("mentor").value==="自主练习"&&$("guideTask").value.includes("先不看提示"),"independent task");
   check(![takeaway,guess,ask,feedback,explanation].some(x=>$("guideText").value.includes(x)),"no private handoff");
   click(".beginGuide");
   await wait(()=>!busy&&active?.guide?.step==="apply","practice");
   check(active.guide.criterion===rule&&!active.guide.hint&&active.questions[0].id!==r.items[0].id,"new practice");
   next();
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,110)+" "+(e.stack?.split("\n")[1]?.slice(-40)||"")}
})();
