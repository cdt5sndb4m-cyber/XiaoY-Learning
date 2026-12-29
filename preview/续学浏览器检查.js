// Only appended to the disposable server's app.js during 测试浏览器.py.
(async()=>{
 const verify=(ok,label)=>{if(!ok)throw Error(label)};
 const wait=async(test,label)=>{
   for(let n=0;n<400;n++){
     if(test())return;
     await new Promise(resolve=>setTimeout(resolve,20));
   }
   throw Error("timeout "+label);
 };
 const stage=new URLSearchParams(top.location.search).get("stage")||"login";
 const audit=top.document.body.dataset;
 audit.audit="RUN "+stage;
 function next(tag){
   audit.audit="NEXT "+tag;
 }
 function viewport(){
   verify(innerWidth===expectedWidth,"wrong viewport "+innerWidth);
   verify(document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"horizontal overflow");
 }
 function done(){
   viewport();
   audit.audit="PASS "+stage;
 }
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"pairing");
     await api("/api/login",fixtureCredentials);
     return next(fixtureCredentials.username==="test-super"?"register":"start");
   }
   if(stage==="register"){
     await wait(()=>!$("adminDesk").hidden,"admin");
     $("makeInvite").click();
     await wait(()=>$("inviteResult").querySelector("button"),"offer");
     window.confirm=()=>true;
     $("inviteResult").querySelector("button").click();
     await wait(()=>!$("registerForm").hidden&&$("registerCode").value,"registration");
     $("registerName").value=newLearner.username;
     $("registerPassword").value=newLearner.password;
     $("registerConfirm").value=newLearner.password;
     $("registerForm").requestSubmit();
     await wait(()=>$("loginName").value===newLearner.username,"setup");
     await api("/api/login",newLearner);
     return next("start");
   }
   await wait(()=>!$("learningApp").hidden,"login");
   if(stage==="start"){
     verify($("attemptCount").textContent==="0"&&$("draftPanel").hidden,"empty state");
     const original=await api("/api/dashboard");
     renderToday({...original,courses:[]});
     verify($("taskAction").textContent==="看讲义","empty bank");
     renderToday({...original,courses:[{name:"合成课程",count:1}]});
     verify($("taskTitle").textContent.includes("合成课程")&&$("taskLabel").textContent.includes("一道题"),"custom bank");
     renderToday(original);
     $("taskAction").click();
     await wait(()=>active&&!busy,"start");
     $("q0").querySelector("input").click();
     $("nextQuestion").click();
     await wait(()=>active.revision>0&&$("saveStrip").dataset.state==="ok","autosave");
     verify(activeIndex===1,"position");
     return next("resume");
   }
   if(stage==="resume"){
     verify($("taskHint").textContent.includes("已答 1 / 2")&&$("taskAction").textContent==="继续练习","resume summary");
     verify($("appNav").scrollWidth<=$("appNav").clientWidth+1,"navigation overflow");
     verify($("attemptCount").textContent==="0","no scores before submission");
     if(top.location.search.includes("screen")){viewport();return next("path")}
     $("taskAction").click();
     await wait(()=>active&&!busy,"open draft");
     verify(activeIndex===1&&$("q0").querySelector("input").checked,"restored option zero");
     verify(!$("q1").querySelector("input:checked")&&!$("report").textContent,"no leak");
     $("q1").querySelectorAll("input")[1].click();
     $("cancel").click();
     await wait(()=>!active&&!busy,"pause");
     verify($("taskHint").textContent.includes("已答 2 / 2"),"last click saved");
     $("taskAction").click();
     await wait(()=>active&&!busy,"reopen");
     verify($("q1").querySelector("input:checked").value==="false","false preserved");
     $("finishPaper").click();
     await wait(()=>!busy&&!$("results").hidden,"submit");
     verify($("report").textContent.includes("10 / 20"),"score");
     $("back").click();
     verify($("draftPanel").hidden&&$("attemptCount").textContent==="1","one result");
     verify($("taskAction").textContent==="开始复习","review next");
     $("taskAction").click();
     await wait(()=>active&&!busy,"review");
     verify(active.questions.length===1&&active.questions[0].id==="eng-002","retry wrong only");
     $("q0").querySelector("input").click();
     $("finishPaper").click();
     await wait(()=>!busy&&!$("results").hidden,"retry result");
     verify($("report").textContent.includes("重新答对")&&$("wrongCount").textContent==="0","recovery");
     $("back").click();
     await startMode("practice",{course:"学习方法",chapter:"",count:2});
     $("q0").querySelectorAll("input")[1].click();
     $("nextQuestion").click();
     const area=$("q1").querySelector("textarea");
     area.value="我会复述，再核对。";
     area.dispatchEvent(new Event("input",{bubbles:true}));
     $("cancel").click();
     await wait(()=>!active&&!busy,"flush short answer");
     return next("verify");
   }
   if(stage==="path"){
     const pick=$("pathGoal");
     verify(pick.options.length===9&&pick.value==="free","goal menu");
     pick.value="english";
     pick.dispatchEvent(new Event("change"));
     await wait(()=>!busy&&!$("pathPanel").hidden,"select path");
     verify($("taskAction").textContent==="继续练习"&&$("pathPanel").querySelector(".pathStart"),"draft priority");
     window.confirm=()=>true;
     $("taskMore").click();
     $("draftList").querySelector(".draftItem button:last-child").click();
     await wait(()=>!busy&&$("draftPanel").hidden,"remove test draft");
     choosePanel("today");
     verify($("taskTitle").textContent.includes("I 和 you")&&$("taskAction").textContent==="开始诊断","diagnose");
     $("taskRead").click();
     verify($("sourceDialog").open&&$("sourceLocation").textContent.includes("eng.md")&&$("lessonLines").querySelector(".definition").textContent.startsWith("L7定义："),"anchor");
     viewport();
     $("sourceDialog").querySelector("button[autofocus]").click();
     $("taskAction").click();
     await wait(()=>active&&!busy,"path start");
     verify(active.questions.length===1&&active.questions[0].id==="path.eng.speaker.check","diagnosis question");
     $("q0").querySelectorAll("input")[1].click();
     $("finishPaper").click();
     await wait(()=>!busy&&!$("results").hidden,"graded");
     verify($("reportNext").textContent.includes("换例应用"),"new suggestion");
     return next("advance");
   }
   if(stage==="advance"){
     verify($("pathGoal").value==="english"&&$("taskAction").textContent==="做应用题","saved choice");
     verify($("pathPanel").querySelectorAll("li").length===3,"prerequisites");
     viewport();
     if(top.location.search.includes("screen"))return done();
     $("pathPanel").querySelector("button.evidence").click();
     await wait(()=>!busy&&!$("results").hidden,"open evidence");
     $("reportNext").querySelector(".pathStart").click();
     await wait(()=>!busy&&active,"direct next");
     verify(active.questions[0].id==="path.eng.speaker.apply"&&!$("report").textContent&&!$("reportNext").textContent,"changed question");
     $("q0").querySelectorAll("input")[2].click();
     $("finishPaper").click();
     await wait(()=>!busy&&!$("results").hidden,"apply result");
     $("back").click();
     verify($("taskTitle").textContent.includes("I am")&&$("pathPanel").textContent.includes("已通过 1 / 3"),"advance skill");
     const pick=$("pathGoal");
     pick.value="tile";
     pick.dispatchEvent(new Event("change"));
     await wait(()=>!busy&&$("taskTitle").textContent==="整格数","new goal");
     for(const idx of [0,1]){
       $("taskAction").click();
       await wait(()=>active&&!busy,"tile paper");
       $("q0").querySelectorAll("input")[idx].click();
       $("finishPaper").click();
       await wait(()=>!busy&&!$("results").hidden,"tile result");
       if(!idx)$("back").click();
     }
     verify($("reportNext").textContent.includes("迁移自查"),"goal self check");
     $("reportNext").querySelector(".pathStart").click();
     await wait(()=>!$("home").hidden&&document.activeElement===pick,"new goal picker");
     verify(!$("pathPanel").querySelector(".mathReview"),"no math links for tiles");
     pick.value="math";
     pick.dispatchEvent(new Event("change"));
     await wait(()=>!busy&&$("taskTitle").textContent==="十个一和一个十","math goal");
     const answers=[2,0,0,1,2,1];
     for(const [i,idx] of answers.entries()){
       verify(!$("pathPanel").querySelector(".mathReview"),"no preview during practice");
       $("taskAction").click();
       await wait(()=>active&&!busy,"math paper");
       $("q0").querySelectorAll("input")[idx].click();
       $("finishPaper").click();
       await wait(()=>!busy&&!$("results").hidden,"math result");
       if(i<answers.length-1)$("back").click();
     }
     const review=$("reportNext").querySelector(".mathReview");
     verify(review&&!review.open&&!review.textContent.includes("乘法起步"),"optional, published goals only");
     review.querySelector("summary").click();
     review.querySelector("button").click();
     verify($("visualDialog").open&&$("visualDialog").querySelector("h3").textContent==="两堆合在一起","addition diagram");
     $("visualDialog").close();
     $("back").click();
     verify(pick.value==="math"&&$("pathPanel").querySelector(".mathReview"),"review without goal change");
     pick.value="free";
     pick.dispatchEvent(new Event("change"));
     await wait(()=>!busy&&$("pathPanel").hidden,"free choice");
     verify(!$("taskMore").hidden&&$("taskRead").hidden,"free dashboard");
     return done();
   }
   $("taskAction").click();
   await wait(()=>active&&!busy,"restore mixed");
   verify(activeIndex===1&&$("q1").querySelector("textarea").value==="我会复述，再核对。","short answer");
   verify($("q0").querySelectorAll("input")[1].checked,"multiple choice");
   // A separate page has advanced the revision.
   await api("/api/draft/save",{attempt_id:active.attempt_id,revision:active.revision,position:0,answers:{}});
   $("prevQuestion").click();
   await wait(()=>!$("reloadDraft").hidden,"stale revision");
   verify(!$("leaveUnsaved").hidden&&$("saveStrip").dataset.state==="conflict","conflict");
   await submit();
   verify(active&&$("results").hidden,"stale submit stopped");
   window.confirm=()=>true;
   $("reloadDraft").click();
   await wait(()=>!busy&&activeIndex===0&&$("reloadDraft").hidden,"reload newer version");
   verify(!$("q0").querySelector("input:checked")&&!$("q1").querySelector("textarea").value,"reload clears stale answers");
   await Drafts.leave();
   return next("path");
 }catch(error){
   audit.audit="FAIL "+stage+" "+error.message.slice(0,110);
 }
})();
