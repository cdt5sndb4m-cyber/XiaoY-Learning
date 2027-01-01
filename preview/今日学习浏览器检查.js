// Appended only to the test copy. Exercise DOM, live scoring and day-end persistence.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),audit=top.document.body.dataset;
 const one=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
 const check=(yes,label)=>{if(!yes)throw Error(label)};
 const click=s=>{const el=one(s);check(el&&!el.disabled,s);el.click()};
 const set=(id,s)=>{const el=$(id);el.value=s;for(const t of ["input","change"])el.dispatchEvent(new Event(t,{bubbles:true}))};
 const wait=async(fn,label)=>{
   for(let i=0;i<500;i++){if(fn())return;await new Promise(resolve=>setTimeout(resolve,25))}
   throw Error(label+" "+$("message").textContent.slice(0,56));
 };
 const dialog=$("visualDialog"),learned="我现在会把大小写放在同一列，换回来检查。",ask="能不能把两个字母连起来再试一次？";
 function width(){
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   for(const el of all("dialog[open],.vzBody,.vzArt,.vzNode,.vzStage,.vzChoices,.vzChoice,.todayPair,#todayHero,#taskList,.vzFeedback,#dayStrip")){
     if(el.clientWidth)check(el.scrollWidth<=el.clientWidth+1,(el.className||el.id)+" width "+el.scrollWidth+"/"+el.clientWidth);
   }
 }
 const next=async s=>{
   width();
   if(dialog.open){
     const b=one(".vzTools button");b.scrollIntoView({block:"center"});
     const rect=b.getBoundingClientRect();
     check(document.elementFromPoint(rect.left+12,rect.top+10)===b&&b.innerText,"visible action");
     dialog.scrollTop=0;
   }
   await new Promise(r=>setTimeout(r,220));audit.audit=s?"NEXT "+s:"PASS "+stage;
 };
 function solve(ex,miss=false){
   const groups=all(".vzQuery");
   check(!one(".vzDiagram")&&groups.length===ex.questions.length,"picture hidden");
   for(const [i,q] of ex.questions.entries()){
     check(new Set(q.options).size===q.options.length&&q.options.includes(q.right),"unique "+q.label);
     const value=miss&&i===0?q.options[1]:q.right;
     const b=[...groups[i].querySelectorAll("button")].find(b=>b.textContent===value);
     check(b,"available option");if(!b.disabled)b.click();
   }
   click(".vzCheck");
 }
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return next("home");
   }
   await wait(()=>!$("learningApp").hidden&&one(".vzHome")&&!busy,"home");
   if(stage==="home"){
     check($("todayHero").dataset.task==="practice"&&!one(".tdEnd"),"initial state");
     const scope=()=>$("dailyScope").textContent;
     check(scope()==="全部课程 · 全部章节 · 最多 10 题","daily default");
     set("course","基础英语");
     const chapter=$("chapter").options[1].value;
     set("chapter",chapter);set("count","2");
     check(scope()==="基础英语 · "+chapter+" · 最多 2 题","daily selection");
     set("count","");check(scope().includes("请核对题数"),"daily empty count");
     set("count","10");set("course","全部");
     check(scope()==="全部课程 · 全部章节 · 最多 10 题","daily reset");
     check(one("#mapTeaser .lbLaunch")?.innerText.includes("动手实验")&&!one(".pcQueue"),"new learner tools");
     return await next("visual");
   }
   if(["visual","move","retry","speak"].includes(stage)){
     click(".vzHome");check(dialog.open&&one(".vzDiagram")&&one(".vzTray")&&Visual.deck.length===21,"visual");
     if(stage==="visual")return await next("move");
     if(stage==="move"){
       click(".vzTry");click(".vzMoveOne");
       check(one(".vzMove").innerText.includes("还空 1 格")&&one(".vzNodes").hidden,"move one");
       click(".vzUndo");check(one(".vzUndo").disabled,"zero");
       click(".vzMoveOne");click(".vzMoveOne");check(one(".vzMoveOne").disabled&&!one(".vzNodes").hidden,"full");
       click(".vzReset");click(".vzMoveOne");return await next("retry");
     }
     click(".vzTest");const ex=Visual.deck[0].make(0);
     click(".vzCheck");check(one(".vzStatus").innerText.includes("没选"),"incomplete");
     solve(ex,true);
     check(all(".vzQuery[data-state=ok]").length===2&&one(".vzQuery[data-state=miss]")&&one(".vzStatus").innerText.includes("保留"),"retry");
     if(stage==="retry")return await next("speak");
     solve(ex);check(one(".vzGood").innerText.includes("修正"),"correction");
     click(".vzSpeak");check(one(".vzDiagram").hidden,"retell blind");click(".vzSpeak");return await next("topics");
   }
   if(stage==="topics"){
     click(".vzHome");
     for(const [idx,course] of Visual.deck.entries()){
       set("vzPick",String(idx));
       click(".vzLab");
       const matching=TinyLab.find(course.book+"/"+course.skill);
       check($("labDialog").open&&one(".lbQuestion").textContent===matching.prompt,"matching activity "+idx);
       width();click(".lbClose");
       check(dialog.open&&$("vzPick").value===String(idx),"same lesson "+idx);
       for(let i=0;i<2;i++){
         if(i)click(".vzSwap");
         width();check(one(".vzCue").textContent===course.make(i).cue,"example "+idx);
         if(!i)click(".vzTest");else check(!one(".vzDiagram"),"blind next");width();
         if(!i){click(".vzPeek");click(".vzTest")}
         solve(course.make(i));check(one(".vzGood").innerText.includes(i?"第一次":"回看后"),"feedback "+idx);
         width();
       }
     }
     click(".vzClose");
     const summary=await api("/api/dashboard");
     check(!summary.today.answers&&!summary.labs.length&&!summary.today.practice.lab,"viewing isn't practice");
     click('[data-go="courses"]');await wait(()=>one('[data-book="eng"]'),"english book");
     click('[data-book="eng"]');click("#readerTools .openVisual");
     check(dialog.open&&one(".vzPerson"),"reader link");return await next("task");
   }
   if(stage==="task"){
     click("#taskAction");await wait(()=>active&&!busy,"start");
     Visual.open();check(!dialog.open,"no diagram during quiz");
     TinyLab.open();check(!one("#labDialog[open]"),"no lab during quiz");
     document.querySelectorAll("#q0 input")[1].click();click("#nextQuestion");
     document.querySelectorAll("#q1 input")[0].click();click("#finishPaper");
     await wait(()=>!busy&&!$("results").hidden&&one(".vzFeedback"),"report");
     check(one(".vzFeedback").textContent.includes("字母顺序")&&one(".vzFromResult").textContent.includes("大小写"),"positive and practice");
     click(".vzFromResult");check(dialog.open&&one(".vzNode").textContent.includes("J"),"targeted diagram");return await next("choose");
   }
   if(stage==="choose"){
     check($("todayHero").dataset.task==="review"&&$("dayStrip").innerText.includes("作答 2 次"),"review");
     click("#taskSwitch");click('#taskList [data-task="practice"]');
     check($("todayHero").dataset.task==="practice"&&$("taskList").hidden&&$("focusSkill").textContent.includes("挑一道"),"switch with stop");
     click("#taskSwitch");check(one('#taskList [data-task="practice"]').getAttribute("aria-pressed")==="true","selected");
     $("taskList").scrollIntoView({block:"center"});return next("proof");
   }
   if(stage==="proof"){
     click("#taskAction");await wait(()=>active&&!busy,"review open");
     check(active.questions.length===1&&active.questions[0].id==="eng-001","one wrong");
     click("#q0 input");click("#finishPaper");
     await wait(()=>!busy&&!$("results").hidden&&one(".vzFeedback"),"graded");
     check(one(".vzFeedback").innerText.includes("改对")&&!$("dayFinish").hidden,"recovery");
     click("#dayFinish .tdEnd");await wait(()=>$("tdQuestion"),"close entry");
     click(".tdClose");return next("close");
   }
   if(stage==="close"){
     check(one(".tdWin").innerText.includes("0 → 10"),"measured gain");
     click(".tdWin");await wait(()=>!busy&&!$("results").hidden,"evidence");click("#back");
     click("#dayStrip .tdEnd");await wait(()=>$("tdLearned"),"note");
     set("tdLearned",learned);set("tdQuestion",ask);return await next("paused");
   }
   if(stage==="paused"){
     click("#dayStrip .tdEnd");await wait(()=>$("tdLearned"),"note");
     set("tdLearned",learned);set("tdQuestion",ask);click(".tdSave");
     await wait(()=>$("todayHero").dataset.task==="paused","saved");
     check(!$("home").textContent.includes(ask)&&!$("dayDialog").open,"hidden");return next("history");
   }
   check($("todayHero").dataset.task==="paused","saved across restart");
   click('[data-go="records"]');await wait(()=>one(".tdNotes"),"week notes");
   click(".tdNotes summary");click(".tdNotes button");
   await wait(()=>$("tdQuestion"),"recover note");check($("tdQuestion").value===ask,"restored");
   click(".tdClose");click('[data-go="today"]');click("#taskAction");
   await wait(()=>$("todayHero").dataset.task!=="paused","resume");
   const d=await api("/api/dashboard");check(d.attempt_count===2&&d.today.answers===3,"scores separate");next();
 }catch(e){audit.audit="FAIL "+stage+" "+e.message.slice(0,110)+" "+(e.stack?.split("\n")[1]?.slice(-38)||"")}
})();
