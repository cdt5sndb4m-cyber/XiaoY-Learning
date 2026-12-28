// Loaded only by the disposable Chrome harness.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),out=top.document.body.dataset;
 const check=(v,why)=>{if(!v)throw Error(why)};
 const wait=async(fn,label)=>{
   for(let n=0;n<550;n++){
     if(fn())return;
     if(document.querySelector(".retryError"))throw Error(document.querySelector(".retryError").textContent);
     await new Promise(resolve=>setTimeout(resolve,25));
   }
   throw Error(label+" "+$("message").textContent.slice(0,40));
 };
 const click=sel=>{const e=document.querySelector(sel);check(e,sel);e.click()};
 const next=name=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"viewport overflow");
   out.audit=name?"NEXT "+name:"PASS "+stage;
 };
 out.audit="RUN "+stage;
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"pair");
     await api("/api/login",fixtureCredentials);return next("backup");
   }
   if(stage==="backup"||stage==="switch"){
     await wait(()=>!$("adminDesk").hidden&&$("makeBackup"),"admin");
     if(stage==="switch"){
       await api("/api/logout",{});currentAccount=null;
       await api("/api/login",readerCredentials);return next("week");
     }
     window.confirm=()=>true;
     $("makeBackup").click();await wait(()=>document.querySelector(".verifyBackup"),"snapshot");
     click(".verifyBackup");await wait(()=>$("backupDesk").textContent.includes("核验成功")&&!$("backupDesk").hasAttribute("aria-busy"),"verify");
     click(".restoreBackup");await wait(()=>$("backupDesk").textContent.includes("已验证")&&!$("backupDesk").hasAttribute("aria-busy"),"restore");
     $("backupDesk").scrollIntoView({block:"center"});return next("switch");
   }
   await wait(()=>!$("learningApp").hidden,"learner");
   check($("backupDesk").hidden,"staff data");
   if(stage==="audit"){
     choosePanel("data",false);
     await wait(()=>document.querySelectorAll(".checkGrid dt").length===9,"checklist");
     const createURL=URL.createObjectURL,follow=HTMLAnchorElement.prototype.click;
     let download,name;
     try{
       URL.createObjectURL=blob=>{download=blob;return createURL(blob)};
       HTMLAnchorElement.prototype.click=function(){name=this.download};
       click("#checklist .weekNav button:nth-child(2)");
     }finally{
       URL.createObjectURL=createURL;HTMLAnchorElement.prototype.click=follow;
     }
     check(name?.startsWith("小小Y核对单-")&&download?.size<32768,"export");
     const before=JSON.parse(await download.text());
     check(before.items.submitted.count===7&&before.items.drafts.count===1,"exported summary");
     const asFile=sheet=>new File([JSON.stringify(sheet)],"check.json",{type:"application/json"});
     await Daily.checklist(asFile({...before,owner:"0".repeat(64)}));
     check($("checkStatus").textContent.includes("其他账号"),"owner");
     await Daily.checklist(asFile({format:before.format}));
     check($("checkStatus").textContent.includes("完整核对单"),"bad file");
     const data=new DataTransfer();
     data.items.add(asFile(before));
     const input=$("checklist").querySelector("input");
     input.files=data.files;input.dispatchEvent(new Event("change"));
     await wait(()=>$("checkStatus").textContent.includes("均一致"),"same file");
     const draft=(await api("/api/dashboard")).drafts[0];
     const paper=await api("/api/draft/open",{attempt_id:draft.attempt_id});
     const q=paper.questions[0],answer={single:0,multiple:[0],boolean:false,short:"合成草稿"}[q.type];
     await api("/api/draft/save",{attempt_id:draft.attempt_id,revision:draft.revision,position:0,answers:{[q.id]:answer}});
     await Daily.checklist(asFile(before));
     check($("checkStatus").textContent.includes("1 项有变化")&&document.querySelector(".checkGrid .isChanged")?.textContent.includes("内容有变化"),"same count");
     $("checklist").scrollIntoView({block:"center"});return next("retry");
   }
   choosePanel("records",false);
   await wait(()=>document.querySelector(".weekRow")&&!$("week").hasAttribute("aria-busy"),"report");
   check($("quickExport").offsetHeight<=52,"export wrapping");
   const rows=()=>[...document.querySelectorAll(".weekRow")];
   if(stage==="retry"||stage==="compare"){
     [...document.querySelectorAll(".weekFilters button")].find(x=>x.textContent.startsWith("需订正")).click();
     const entries=[...document.querySelectorAll(".retryQuestion")];
     check(entries.length===2&&entries.some(x=>x.textContent==="继续此题")&&entries.some(x=>x.textContent==="只练这题"),"retry actions");
     if(stage==="retry"){
       document.querySelector(".weekFilters").scrollIntoView({block:"center"});return next("compare");
     }
     const english=rows().find(x=>x.textContent.includes("基础英语")).querySelector(".retryQuestion");
     const saved=english.textContent==="继续此题";
     english.click();
     await wait(()=>active&&!busy,"target");
     check(active.retry&&active.questions.length===1&&active.questions[0].id==="eng-002","selected English");
     check(($("q0").querySelector("input:checked")?.value==="false")===saved,"restored false");
     const id=active.attempt_id;
     await Drafts.leave();
     await wait(()=>currentPanel==="records"&&!$("week").hasAttribute("aria-busy"),"return from saved question");
     const again=rows().find(x=>x.textContent.includes("基础英语")).querySelector(".retryQuestion");
     check(rows().length===2&&again.textContent==="继续此题","keep filter");
     again.click();
     await wait(()=>active&&!busy,"reopening selected draft");
     check(id===active.attempt_id,"same draft");
     $("q0").querySelector("input").click();$("finishPaper").click();
     await wait(()=>!busy&&!$("results").hidden&&document.querySelector(".retryNext"),"comparison");
     check(document.querySelector(".retryHeader").textContent.includes("这次答对了"),"corrected title");
     check([...document.querySelectorAll(".retryPair p")].map(p=>p.textContent).join("/") === "错误/正确","answer pair");
     if(innerWidth<740)document.querySelector(".retryComparison").scrollIntoView({block:"center"});
     return next("next");
   }
   if(stage==="next"){
     const sheet=await api("/api/weekly",{offset:0});
     const target=sheet.evidence.find(x=>x.question_id==="eng-002");
     check(target.status==="recovered","recovered");
     async function reopen(){
       rows().find(x=>x.querySelector("p").textContent===target.prompt).querySelector(".rowLinks button:last-child").click();
       await wait(()=>!busy&&!$("results").hidden&&document.querySelector(".retryNext"),"reopen");
     }
     await reopen();click(".retryHeader button");
     await wait(()=>!busy&&document.querySelector(".selectedEvidence"),"jump");
     check(document.querySelector(".selectedEvidence h3").textContent.includes(target.prompt),"selected original");
     $("back").click();
     await wait(()=>!$("home").hidden&&!$("week").hasAttribute("aria-busy")&&currentPanel==="records","back to week");
     await reopen();click(".retryNext");
     await wait(()=>active&&!busy,"another question");
     check(active.questions.length===1&&active.questions[0].id==="math-001","next math");
     $("q0").querySelectorAll("input")[1].click();$("finishPaper").click();
     await wait(()=>!busy&&!$("results").hidden&&document.querySelector(".retryPair"),"math answer");
     $("back").click();
     await wait(()=>!$("home").hidden&&!$("week").hasAttribute("aria-busy")&&$("week").textContent.includes("已订正 3"),"all corrected");
     check(!document.querySelector(".retryQuestion"),"no extra retry");
     async function remoteWrong(){
       const p=await api("/api/start",{course:"基础英语",count:1});
       await api("/api/submit",{attempt_id:p.attempt_id,answers:{"eng-001":1}});
     }
     await remoteWrong();await Daily.week();
     const old=document.querySelector(".retryQuestion");
     check(old?.textContent==="只练这题","new action");
     await remoteWrong();old.click();
     await wait(()=>!busy&&$("message").textContent.includes("已变化"),"stale evidence");
     check(!active&&!old.isConnected&&!$("home").hidden,"stale retry blocked");
     return next("edition");
   }
   if(stage==="edition"){
     const btn=document.querySelector(".retryQuestion");
     check(btn?.textContent==="练新版 v2","new edition offered");
     btn.click();await wait(()=>active&&!busy,"new version");
     check(active.questions[0].version===2&&active.questions[0].id==="eng-001"&&!$("q0").querySelector(":checked"),"fresh version");
     $("q0").querySelectorAll("input")[1].click();$("finishPaper").click();
     await wait(()=>!busy&&!$("results").hidden&&document.querySelector(".retryComparison"),"new result");
     check(!document.querySelector(".retryPair")&&document.querySelector(".retryComparison").textContent.includes("分开统计"),"versions separate");
     click(".retryHeader button");
     await wait(()=>!busy&&!document.querySelector(".retryComparison"),"previous edition");
     check($("report").textContent.includes("小写字母 a")&&$("report").textContent.includes("得分：0"),"old result intact");
     return next();
   }
   check(document.querySelectorAll(".dayBar").length===7&&$("week").textContent.includes("已订正 1"),"correction");
   if(stage==="week")return next("review");
   click(".weekNav button:first-child");
   await wait(()=>$("week").textContent.includes("回本周")&&!$("week").hasAttribute("aria-busy"),"last week");
   check(!document.querySelector(".weekRow"),"old week");
   click(".weekNav button:nth-child(2)");
   await wait(()=>document.querySelector(".weekRow"),"current week");
   [...document.querySelectorAll(".weekFilters button")].find(x=>x.textContent.startsWith("已订正")).click();
   check(document.querySelectorAll(".weekRow").length===1,"filter");
   click(".rowLinks button:first-child");
   await wait(()=>!$("results").hidden,"evidence");
   check($("report").textContent.includes("得分：0"),"wrong answer");
   $("back").click();
   await wait(()=>!$("week").hasAttribute("aria-busy")&&currentPanel==="records","back");
   // Simulate a new draft from another device, without reloading this page.
   const other=await api("/api/start",{course:"基础数学",count:1});
   click(".weekNav button:nth-child(2)");
   await wait(()=>document.querySelector(".weekGo")?.textContent==="继续练习","refresh after remote draft");
   click(".weekGo");
   await wait(()=>active&&!busy,"resume");
   check(active.attempt_id===other.attempt_id,"matching draft");
   await Drafts.leave();
   await api("/api/draft/discard",{attempt_id:other.attempt_id,revision:other.revision});
   choosePanel("records",false);
   await wait(()=>document.querySelector(".weekGo")?.textContent==="开始复习"&&!$("week").hasAttribute("aria-busy"),"updated review");
   click(".weekGo");
   await wait(()=>active&&!busy,"practice");
   check(active.questions.length===1&&active.mode==="adaptive","adaptive");
   await Drafts.leave();next("audit");
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,120)}
})();
