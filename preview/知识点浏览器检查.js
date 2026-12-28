// Injected only into the isolated Chrome profile by 测试浏览器.py --skills.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),out=top.document.body.dataset;
 const check=(v,why)=>{if(!v)throw Error(why)};
 const one=sel=>document.querySelector(sel);
 const all=sel=>[...document.querySelectorAll(sel)];
 const wait=async(fn,why)=>{
   for(let n=0;n<550;n++){
     if(fn())return;
     await new Promise(resolve=>setTimeout(resolve,25));
   }
   throw Error(why+" · "+$("message").textContent.slice(0,55));
 };
 const done=name=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"overflow");
   out.audit=name?"NEXT "+name:"PASS "+stage;
 };
 const ready=()=>!$("skillBoard").hidden&&!$("skillBoard").hasAttribute("aria-busy")&&one(".skillTotals");
 const counts=()=>all(".skillTotals strong").map(x=>x.textContent).join();
 const filter=(n,v)=>{
   const el=all(".skillFilters select")[n];el.value=v;el.dispatchEvent(new Event("change"));
 };
 const group=()=>all(".mistakeGroup").find(x=>x.textContent.includes("整格数"));
 const click=sel=>{const e=one(sel);check(e,sel);e.click()};
 out.audit="RUN "+stage;
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"sign in");
     await api("/api/login",fixtureCredentials);return done("overview");
   }
   await wait(()=>!$("learningApp").hidden,"learner");
   choosePanel("records",false);$("skillView").click();
   await wait(ready,"insights");
   check($("week").hidden&&$("skillView").getAttribute("aria-pressed")==="true","mode");
   if(stage==="archive"){
     filter(0,"方格实验");
     check(counts()==="1,1,0","exclude archived version");
     click(".skillArchive summary");
     await wait(()=>one(".skillArchive .mistakeRow"),"archived rows");
     check(!one(".skillArchive .skillSingle")&&one(".skillArchive").textContent.includes("v1"),"archive is read only");
     click(".skillArchive .attemptLink");await wait(()=>!busy&&!$("results").hidden,"old result");
     check($("report").textContent.includes("哪种方格计入")&&!one(".retryNext"),"old edition retained");
     return done();
   }
   if(stage==="overview"){
     check(counts()==="4,2,1","overview "+counts());
     check(all(".mistakeGroup").length===4&&one(".mistakeGroup")===group(),"ranking");
     filter(1,"many");check(all(".mistakeGroup").length===1&&group(),"multi");
     filter(1,"repeat");check(all(".mistakeGroup").length===2,"repeat");
     filter(1,"all");filter(0,"方格实验");check(counts()==="2,1,1","course totals");
     click(".skillBoard .weekNav button:first-child");
     await wait(()=>ready()&&counts()==="1,0,0","this week");
     click(".skillBoard .weekNav button:nth-child(3)");
     await wait(()=>ready()&&counts()==="2,1,1","12 weeks");
     click(".skillBoard .weekNav button:nth-child(2)");await wait(ready,"4 weeks");
     filter(0,"");
     $("weekView").click();
     await wait(()=>!$("week").hidden&&one(".weekRow")&&!$("week").hasAttribute("aria-busy"),"week");
     $("skillView").click();await wait(ready,"back");
     $("recordViews").scrollIntoView({block:"start"});
     return done("proof");
   }
   if(stage==="proof"){
     filter(0,"方格实验");
     const trail=all(".attemptLink");check(trail.length===3,"attempts");
     trail[2].click();
     await wait(()=>!busy&&one(".selectedEvidence"),"evidence");
     check(one(".selectedEvidence h3").textContent.includes("纸片盖住三格"),"specific multi-question answer");
     $("back").click();await wait(()=>ready()&&!$("home").hidden,"back from report");
     check(counts()==="2,1,1","preserve course");
     click(".mistakeRow .bookReference button");
     await wait(()=>$("sourceDialog").open,"source dialog");
     check($("sourceDialog").textContent.includes("整格数"),"lecture");
     $("sourceDialog").close();
     one(".mistakeGroup").scrollIntoView({block:"start"});
     return done("practice");
   }
   if(stage==="practice"){
     filter(0,"方格实验");
     click(".skillStart");
     await wait(()=>active&&!busy,"start");
     const paper=active;
     check(active.questions.length===1&&active.questions[0].prompt.includes("哪种方格"),"repeat first");
     $("q0").querySelectorAll("input")[1].click();await Drafts.leave();
     await wait(()=>ready()&&!$("home").hidden&&one(".skillStart").textContent.includes("继续"),"draft");
     click(".skillStart");await wait(()=>active&&!busy,"resume");
     check(active.attempt_id===paper.attempt_id&&$("q0").querySelector("input:checked").value==="1","saved response");
     $("q0").querySelector("input").click();$("finishPaper").click();
     await wait(()=>!busy&&!$("results").hidden&&one(".retryNext"),"same skill");
     check(one(".retryFooter").textContent.includes("整格数"),"next scope");
     if(innerWidth<740)one(".retryComparison").scrollIntoView({block:"center"});
     return done("verify");
   }
   check(stage==="verify"&&counts()==="3,2,1","updated totals "+counts());
   filter(0,"方格实验");
   const record=all(".attemptLink").find(x=>x.dataset.state==="correct");record.click();
   await wait(()=>!busy&&one(".retryNext"),"recent answer");
   click(".retryNext");await wait(()=>!busy&&active,"other item");
   check(active.questions.length===1&&active.questions[0].prompt.includes("纸片盖住三格"),"target other skill item");
   $("q0").querySelectorAll("input")[1].click();$("finishPaper").click();
   await wait(()=>!busy&&one(".retryFooter")?.textContent.includes("都已答对"),"completion");
   check(!one(".retryNext"),"no substitution");
   click(".retryFooter button");
   await wait(()=>ready()&&!$("home").hidden&&counts()==="0,1,1","historical counts");
   check(!one(".skillStart")&&!one(".skillSingle"),"no repeated actions");
   filter(1,"wrong");check(one(".skillEmpty"),"empty filter");
   filter(1,"done");check(group()&&all(".attemptLink").length===5,"corrected history");
   const p=await api("/api/start",{course:"方格实验",count:2});
   await api("/api/submit",{attempt_id:p.attempt_id,answers:{[p.questions[0].id]:1,[p.questions[1].id]:0}});
   filter(1,"all");await Insights.load();
   click(".skillStart");
   for(const i of [0,1]){
     await wait(()=>active&&!busy,"redo");
     check(active.questions[0].id===p.questions[i].id,"one visit per round");
     $("q0").querySelectorAll("input")[1-i].click();$("finishPaper").click();
     await wait(()=>!busy&&!$("results").hidden&&one(".retryFooter"),"repeat result");
     if(i===0)click(".retryNext");
   }
   check(!one(".retryNext")&&one(".retryFooter").textContent.includes("2 道需订正"),"avoid looping");
   done("archive");
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,120)}
})();
