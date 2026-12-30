// Temporary test copy only. All identities are bound to the disposable server.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),audit=top.document.body.dataset;
 const test=(x,label)=>{if(!x)throw Error(label)};
 const wait=async(fn,label)=>{
   for(let i=0;i<600;i++){
     if(fn())return;
     await new Promise(resolve=>setTimeout(resolve,20));
   }
   throw Error(label+" "+($("studioStatus")?.textContent||$("message").textContent).slice(0,80));
 };
 const next=tag=>{audit.audit=tag?"NEXT "+tag:"PASS "+stage};
 const viewport=()=>{
   test(innerWidth===expectedWidth,"width");
   test(document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"overflow");
   if($("sourceDialog").open){
     const btn=document.querySelector("#bookFoot .readerGo"),r=btn.getBoundingClientRect();
     const hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
     test(hit===btn,"foot is covered "+[r.x,r.y,r.width,r.height,hit?.id,hit?.className].join(","));
   }
   for(const id of ["sourceDialog","lessonLines","studio"]){
     const e=$(id);
     if(e?.clientWidth)test(e.scrollWidth<=e.clientWidth+1,id+" overflow "+e.scrollWidth+" vs "+e.clientWidth);
   }
 };
 const click=sel=>{const x=document.querySelector(sel);test(x,"missing "+sel);x.click()};
 audit.audit="RUN "+stage;
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"start");
     await api("/api/login",fixtureCredentials);
     return next("studio");
   }
   if(stage==="studio"||stage==="publish"){
     await wait(()=>!$("adminDesk").hidden&&$("studio"),"author");
     if(stage==="studio"){
       window.confirm=()=>false;
       click("#addApplications");await wait(()=>!$("addApplications").disabled,"cancel extra questions");
       test(!$("addApplications").hidden,"cancel import");
       click("#addTrials");await wait(()=>!$("addTrials").disabled,"cancel trial pack");
       test(!$("addTrials").hidden,"no trial pack written");
       window.confirm=()=>true;
       click("#addApplications");await wait(()=>$("addApplications").hidden,"extra questions");
       test($("adminBody").textContent.includes("已新增 12 道补充题"),"import receipt");
       click("#addTrials");await wait(()=>$("addTrials").hidden,"trial pack");
       test($("adminBody").textContent.includes("已新增 21 道题"),"trial pack receipt");
       $("fillExample").click();
       $("inspectCourse").click();
       await wait(()=>$("reviewUnit0"),"inspect");
       test(document.querySelectorAll(".pairEditor").length===2,"two questions");
       $("reviewSource").click();$("reviewUnit0").click();$("previewCourse").click();
       await wait(()=>$("publishConfirm"),"preview");
       const input=document.querySelector(".pairEditor textarea");
       input.dispatchEvent(new Event("input",{bubbles:true}));
       test(!$("publishConfirm"),"preview invalidation");
       $("previewCourse").click();await wait(()=>$("publishConfirm"),"preview again");
       $("studioReview").scrollIntoView({block:"start"});viewport();return next("publish");
     }
     window.confirm=()=>true;
     click("#addApplications");await wait(()=>$("addApplications").hidden,"repeat import");
     test($("adminBody").textContent.includes("无需重复操作"),"repeat receipt");
     click("#addTrials");await wait(()=>$("addTrials").hidden,"repeat trial pack");
     test($("adminBody").textContent.includes("再讲验证题已经导入"),"repeat trial pack receipt");
     $("restoreCourse").click();
     await wait(()=>$("reviewUnit0"),"load preview");
     test(!!document.querySelector(".pairEditor textarea").value,"saved questions");
     $("reviewSource").click();$("reviewUnit0").click();$("previewCourse").click();
     await wait(()=>$("publishConfirm"),"review again");
     $("publishConfirm").click();$("publishCourse").click();
     await wait(()=>$("studioStatus").textContent.includes("已发布")&&!$("publishConfirm"),"publish");
     await wait(()=>$("catalogue").textContent.includes("纸桥试验"),"library published");
     await api("/api/logout",{});currentAccount=null;await api("/api/login",readerCredentials);
     return next("shelf");
   }
   await wait(()=>!$("learningApp").hidden,"learner");
   test(!$("studio")&&$("library").textContent.includes("纸桥试验"),"released only");
   const sum=[...document.querySelectorAll('#library [data-book]:not([data-book^="book."]) small')]
     .reduce((n,e)=>n+Number(/(\d+) 张回忆卡/.exec(e.textContent)?.[1]||0),0);
   test(sum===43,"card count "+sum);
   choosePanel("courses",false);
   if(stage==="shelf"){
     viewport();
     const title="项目变更：登记、评审、归档",file="登记-评审-归档.md";
     Reader.open({title,file,revision:1,lecture:"# 变更处理\n流程：登记 → 评审 → 归档"});
     click('[data-view="recall"]');
     test($("sourceLocation").textContent==="课程原文 v1"&&document.querySelector(".recallAnswer").hidden,"no answer in recall header");
     click(".revealCard");
     const locate=document.querySelector(".recallAnswer button");
     locate.focus();locate.click();
     test($("sourceLocation").textContent===title+" · "+file+" v1 · L2","restore full source");
     const line=$("lessonLines").querySelector(".definition");
     test(document.activeElement===line&&line.tabIndex===-1,"focus the source outside the tab order");
     click('[data-view="recall"]');click(".revealCard");
     document.querySelector(".recallAnswer button").dispatchEvent(new MouseEvent("click",{detail:1,bubbles:true}));
     test(!$("lessonLines").querySelector(".definition").hasAttribute("tabindex"),"pointer keeps original source behavior");
     $("sourceDialog").close();
     return next("book");
   }
   if(stage==="book"){
     click('[data-book="eng"]');
     test($("sourceDialog").open&&$("bookTree").querySelectorAll(".conceptLink").length===4,"tree");
     click('[data-view="map"]');
     test(document.querySelector(".compareCells")&&document.querySelector(".flowNodes"),"diagrams");
     click(".diagram .lineRef");
     test(document.querySelector("#lessonLines .definition"),"diagram source");
     if(expectedWidth<700){
       const select=document.querySelector(".jumpTree");
       select.value="17";select.dispatchEvent(new Event("change"));
     }else click('#bookTree [data-line="17"]');
     test($("sourceLocation").textContent.includes("L17")&&$("lessonLines").textContent.includes("先修"),"second skill");
     click(".readBefore button");
     test($("sourceLocation").textContent.includes("L7"),"prerequisite");
     click('[data-view="recall"]');
     test($("bookTree").hidden&&document.querySelector(".recallAnswer").hidden,"notes closed");
     viewport();
     document.querySelector(".recallSheet textarea").value="temporary";
     click(".revealCard");
     test(document.querySelector(".recallAnswer").textContent.includes("指说话的我"),"source revealed");
     click(".recallAnswer button");
     const pane=$("lessonLines");
     const source=pane.querySelector(".definition"),top=source.getBoundingClientRect().top;
     test(document.activeElement===source&&top>=pane.getBoundingClientRect().top-1&&top<pane.getBoundingClientRect().bottom,"focused original in view");
     test(pane.scrollWidth<=pane.clientWidth+1&&pane.querySelector(".nextSection"),"section layout");
     pane.scrollTop=pane.scrollHeight;
     test(pane.querySelector(".nextSection").getBoundingClientRect().bottom<=pane.getBoundingClientRect().bottom+1,"section link out of reach");
     pane.scrollTop=0;
     await new Promise(resolve=>setTimeout(resolve,220));
     viewport();return next("lab");
   }
   if(stage==="lab"){
     click('[data-book="tile"]');click('[data-view="lab"]');
     click(".checkTiles");test(document.querySelector(".tileResult").textContent.includes("漏圈 4"),"incorrect selection");
     click(".tileLab .actions button:last-child");
     for(const x of document.querySelectorAll(".paint1"))x.click();
     click(".checkTiles");test(document.querySelector(".tileResult").textContent.includes("找全了"),"correct selection");
     test((await api("/api/dashboard")).attempt_count===0,"self check is ungraded");
     viewport();return next("practice");
   }
   click('[data-book^="book."]');
   test($("sourceLocation").textContent.includes("v1")&&$("lessonLines").textContent.includes("纸桥上承载"),"new book");
   click(".readerGo");
   await wait(()=>!busy&&$("pathGoal").value.startsWith("book.")&&$("taskAction").textContent==="开始诊断","target");
   $("taskRead").click();click(".readerGo");
   await wait(()=>!busy&&active,"practice");
   test(!("answer" in active.questions[0])&&active.questions[0].skill==="桥面","new question");
   click("#q0 input");$("finishPaper").click();
   await wait(()=>!busy&&!$("results").hidden,"submit");
   click(".bookReference button");
   await wait(()=>$("sourceDialog").open,"original");
   test($("sourceLocation").textContent.includes("L3"),"original position");
   $("sourceDialog").close();click("#reportNext .pathStart");
   await wait(()=>!busy&&active,"application");
   document.querySelectorAll("#q0 input")[1].click();$("finishPaper").click();
   await wait(()=>!busy&&!$("results").hidden,"final submit");
   test($("reportNext").textContent.includes("迁移自查")&&$("attemptCount").textContent==="2","two graded answers");
   viewport();next();
 }catch(e){audit.audit="FAIL "+stage+" "+e.message.slice(0,150)}
})();
