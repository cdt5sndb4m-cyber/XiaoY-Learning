// Only attached to the disposable browser fixture.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),out=top.document.body.dataset;
 const one=s=>document.querySelector(s),check=(v,m)=>{if(!v)throw Error(m)};
 const click=s=>{const n=one(s);check(n&&!n.disabled,s);n.click()};
 const first="我先把纸片碰到的格子都算上。",final="我改成逐格判断，露出一角的格子还没有被完全覆盖。";
 const wait=async(test,msg)=>{
   for(let i=0;i<600;i++){if(test())return;await new Promise(r=>setTimeout(r,25))}
   throw Error(msg+" "+($("message").textContent+" "+(one(".cueStatus")?.textContent||"")).slice(0,75));
 };
 const next=name=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"width");
   out.audit=name?"NEXT "+name:"PASS "+stage;
 };
 const reason=value=>{$("reasoning").value=value;$("reasoning").dispatchEvent(new Event("input"))};
 const pick=index=>$("q0").querySelectorAll("input")[index].click();
 async function resume(){
   click("#guideDesk .guideMain");await wait(()=>!busy&&active?.guide,"resume");
 }
 async function result(){
   click("#guideDesk .guideMain");await wait(()=>!busy&&!$("results").hidden&&one(".cueReview"),"report");
 }
 out.audit="RUN "+stage;
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return next("first");
   }
   await wait(()=>!$("learningApp").hidden&&one("#guideDesk .guideMain"),"home");
   if(stage==="unaided"){
     click("#guideDesk .viewMemory");
     await wait(()=>!$("retentionBoard").hidden&&one(".reviewSupport"),"retention");
     const grouped=one(".reviewSupport").textContent;
     check(grouped.includes("已请求系统提示 1 / 1")&&!grouped.includes("自报独立完成"),"exclude prompted recall");
     choosePanel("today",false);await result();
     check(one(".applicationStart").textContent==="无提示换题","unaided button");
     click(".applicationStart");
     await wait(()=>!busy&&active?.application,"unaided application");
     check(!active.guide&&$("hintDesk").hidden&&!one(".cueToggle")&&$("reasonBox").hidden,"no hints in free transfer");
     return next();
   }
   if(stage==="first"){
     await resume();
     check($("hintPanel").hidden&&!active.guide.hint&&!$("hintDesk").textContent.includes("纸片的边缘"),"no advance cue");
     click(".cueToggle");await wait(()=>!busy&&one(".cueStatus").textContent.includes("先试"),"empty blocked");
     pick(1);reason(first);click(".cueToggle");
     await wait(()=>!busy&&active.guide.hint&&!$("hintPanel").hidden,"hint");
     const h=active.guide.hint;
     check(h.response===1&&h.reasoning===first&&h.level==="step"&&$("hintPanel").textContent.includes("纸片的边缘"),"snapshot");
     click(".cueToggle");check($("hintPanel").hidden&&!$("hintPanel").textContent,"close");
     await wait(()=>!one(".cueToggle").disabled,"toggle ready");click(".cueToggle");check(!$("hintPanel").hidden&&active.guide.hint===h,"same hint");
     $("q0").scrollIntoView({block:"start"});return next("review");
   }
   if(stage==="review"){
     await resume();
     check($("hintPanel").hidden&&active.guide.hint?.reasoning===first&&$("reasoning").value===first&&one("#q0 input:checked").value==="1","restore");
     pick(0);reason(final);click("#finishPaper");
     await wait(()=>!busy&&one(".cueReview")&&!$("results").hidden,"submit");
     const pair=document.querySelectorAll(".cuePair>div");
     check(pair.length===2&&pair[0].textContent.includes(first)&&pair[1].textContent.includes(final),"contrast");
     $("reflectionFocus").value="能独立讲清";$("reflectionSupport").value="看过提示";click(".saveReflection");
     await wait(()=>!$("reflectionFocus").disabled&&one(".reflectionStatus").textContent.includes("已保存"),"reflect");
     one(".guideReport").scrollIntoView({block:"start"});return next("next");
   }
   if(stage==="next"){
     await result();
     click(".guideReport .viewCompare");
     await wait(()=>!$("home").hidden&&one(".cueCompare"),"compare");
     const reveal=one(".cueCompare");reveal.open=true;
     check(reveal.textContent.includes(first)&&one(".contrastPair").textContent.includes(final),"review trace");
     click(".askCompare");
     await wait(()=>$("guideText")?.value.includes("换题检验"),"transfer");
     const raw=$("guideText").value;
     check(raw.includes("请求过一步提示")&&!raw.includes(first)&&!raw.includes(final)&&!raw.includes("纸片的边缘"),"private by default");
     click("#guideInclude");check($("guideText").value.includes(first)&&$("guideText").value.includes(final),"opt in");
     click("#guideInclude");check($("guideText").value===raw,"opt out");
     $("guideDialog").close();click(".contrastPaper:nth-child(2) .proofButton");
     await wait(()=>!busy&&!$("results").hidden&&one(".fadeStart"),"guided alternative");
     check(one(".applicationStart").textContent==="无提示换题","independent alternative");
     click(".fadeStart");await wait(()=>!busy&&active?.guide?.step==="apply","apply");
     check(!active.guide.hint&&$("q0").textContent.includes("纸片盖住"),"fresh question");
     pick(0);reason("我想把两块半格拼在一起，但不确定这是不是题目要数的。");click(".cueToggle");
     await wait(()=>!busy&&active.guide.hint,"second hint");
     check(active.guide.hint.level==="light"&&one(".cueOpen").textContent.includes("只提醒方向")&&!$("hintDesk").textContent.includes("纸片的边缘"),"faded prompt");
     $("q0").scrollIntoView({block:"start"});return next("finish");
   }
   await resume();
   check(active.guide.hint.level==="light"&&active.guide.hint.response===0,"light restore zero");
   pick(1);reason("逐格看，两个半格都露在外面，所以不合并。");click("#finishPaper");
   await wait(()=>!busy&&one(".cueReview"),"new result");
   check(!$("report").textContent.includes("独立应用的记录")&&$("report").textContent.includes("这次请求了系统提示"),"no independence claim");
   click(".guideReport .viewCompare");
   await wait(()=>!$("home").hidden&&one(".transferProof"),"comparison");
   check(one(".transferProof").textContent.includes("首答正确")&&one(".transferProof").textContent.includes("请求过轻提示"),"assisted transfer");
   check(one(".contrastHint").textContent.includes("收起提示"),"next habit");
   $("recordViews").scrollIntoView({block:"start"});next("unaided");
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,105)+" "+(e.stack?.split("\n")[1]?.slice(-38)||"")}
})();
