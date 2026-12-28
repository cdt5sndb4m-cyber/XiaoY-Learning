// Temporary, synthetic learner only. Interactions use the real menu and controls.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),audit=top.document.body.dataset;
 const one=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
 const check=(ok,label)=>{if(!ok)throw Error(label)};
 const click=(s,i=0)=>{const el=all(s)[i];check(el&&!el.disabled&&!el.hidden,s+" "+i);el.click()};
 const pause=t=>new Promise(r=>setTimeout(r,t));
 const wait=async(fn,label)=>{
   for(let i=0;i<500;i++){if(fn())return;await pause(25)}
   throw Error(label+" "+(one(".lbStatus")?.textContent||$("message").textContent).slice(0,60));
 };
 const next=async s=>{
   await pause(550);
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   for(const el of all("dialog[open],.lbBody,.lbGrid,.lbBoard,.lbTrace,.lbTowers,.lbTower,.lbCompare,.lbChoiceRow,.lbChoices,.lbIntro,.lbWeek,.lbFooter,.lbAsk,.lbOralTools,.lbOralGuide,.lbOralShare,.lbOralCopy")){
     if(el.clientWidth)check(el.scrollWidth<=el.clientWidth+1,(el.className||el.id)+" width");
   }
   if(one("#labDialog[open]")){
     const footer=all("#labDialog .lbFooter button:not([hidden])");
     for(const button of footer.length?footer:[one("#labDialog .lbTile:not([hidden])")]){
       const rect=button.getBoundingClientRect();
       check(button.innerText.trim()&&rect.height>=40&&button.contains(document.elementFromPoint(rect.left+rect.width/2,rect.top+rect.height/2)),"button reachable "+button.className);
     }
   }
   audit.audit=s?"NEXT "+s:"PASS "+stage;
 };
 const map=()=>click(".lbLaunch"),tile=i=>click(".lbTile",i);
 const move=(a,b)=>{click(".lbTower",a);click(".lbTower",b)};
 const save=async()=>{click(".lbSave");await wait(()=>one(".lbRead"),"save")};
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return await next("balance");
   }
   await wait(()=>!$("learningApp").hidden&&one(".lbLaunch")&&!busy,"home");
   if(stage==="balance"){
     click(".vzHome");await wait(()=>one(".vzLab"),"in picture");
     click(".vzLab");check(one("#labDialog").open&&one(".lbAdd"),"related lab");
     click(".lbClose");click(".vzClose");await pause(80);
     map();check(all(".lbTile").length===21,"21");
     tile(13);click(".lbTower",2);return await next("finish");
   }
   if(stage==="finish"){
     map();tile(13);move(2,0);click(".lbCheck");
     check(one(".lbLive").textContent.includes("还差")&&!one(".lbSave"),"first feedback");click(".lbHelp");
     move(2,0);move(2,0);move(2,1);click(".lbCheck");
     check(one(".lbPraise").textContent.includes("5 块")&&one(".lbBefore").innerText.includes("3、4、8"),"change");await save();
     await pause(150);click(".lbRead");await wait(()=>one(".lbAgain"),"stored compare");
     return await next("saved");
   }
   if(stage==="saved"){
     check(one(".lbLaunch").innerText.includes("1 / 21"),"persisted");
     map();tile(13);await wait(()=>one(".lbAgain"),"resume");
     check(one(".lbTrace").textContent.includes("调整时看过提示"),"hint status");click(".lbOld summary");
     check(all(".lbTower").length===6&&all(".lbMiniTower").length===6,"two states");
     click(".lbOld summary");click(".lbSpeak");check(!one(".lbProof").offsetHeight,"hidden picture");click(".lbSpeak");
     return await next("repeat");
   }
   if(stage==="repeat"){
     map();tile(13);await wait(()=>one(".lbNext"),"next button");
     click(".lbNext");await wait(()=>one(".lbQuestion"),"variant");
     check(one(".lbQuestion").innerText.includes("12")&&!one(".lbTrace,.lbTransfer,.lbPraise"),"new condition");
     move(0,1);move(0,1);move(0,2);click(".lbCheck");check(one(".lbTransfer")&&all(".lbTransfer .lbCompare strong").length===2,"two rounds");
     await save();return await next("pair");
   }
   if(stage==="pair"){
     map();tile(13);await wait(()=>one(".lbOriginal"),"pair milestone");
     check(one(".lbTransfer").textContent.includes("3、4、8")&&one(".lbTransfer").textContent.includes("4、4、4"),"paired evidence");
     click(".lbOriginal");await wait(()=>one(".lbNext"),"original retained");check(one(".lbTrace").innerText.includes("调整时看过提示"),"original hint");
     click(".lbNext");await wait(()=>one(".lbOriginal"),"pair return");
     return await next("explain");
   }
   if(stage==="explain"||stage==="card"){
     map();tile(13);await wait(()=>one(".lbOriginal"),"reopen for oral question");
     click(".lbSpeak");
     const root=one(".lbAsk"),q=LabData.oral[one(".lbOralTitle").textContent];
     check(root.innerText.includes("每座平均少一块")&&!root.innerText.includes(q.example)&&!one(".lbProof").offsetHeight,"question first");
     click(".lbOralHint");check(root.innerText.includes(q.lead)&&!root.innerText.includes(q.example),"clue alone");
     click(".lbOralReveal");check(root.innerText.includes(q.example)&&root.innerText.includes(q.listen)&&!root.innerText.includes(q.lead),"criterion");
     if(stage==="explain")return await next("card");
     click(".lbOralCard");
     const preview=one(".lbOralCopy").textContent;
     check(preview.includes(q.given)&&!preview.includes(q.example)&&!preview.includes("3、4、8")&&!preview.includes("未点提示")&&!preview.includes(fixtureCredentials.username),"public card");
     click(".lbOralSelect");check(getSelection().toString()===preview,"selection");getSelection().removeAllRanges();
     click(".lbSpeak");click(".lbSpeak");check(!one(".lbOralShare").offsetHeight&&!one(".lbOralGuide").offsetHeight,"reset");
     click(".lbOralCard");
     return await next("shapes");
   }
   if(stage==="shapes"){
     map();tile(16);click(".lbPick",2);click(".lbPick",4);click(".lbCheck");
     check(one(".lbTrace").textContent.includes("第一次核对"),"immediate");await save();return await next("roles");
   }
   if(stage==="roles"){
     map();tile(10);click(".lbPick",0);click(".lbPick",3);click(".lbCheck");await save();return await next("map");
   }
   if(stage==="map"){
     check(one(".labToday")&&one(".tdEnd"),"day win");
     click(".tdEnd");await wait(()=>$("tdLearned"),"day close");
     check($("dayDialog").innerText.includes("实验足迹 4 次"),"day count");$("tdLearned").value="我会把多出的积木移到少的一堆。";
     click(".tdSave");await wait(()=>$("todayHero").dataset.task==="paused"&&!busy,"saved day");
     map();check(all('.lbTile[data-stored="true"]').length===3,"records");
     click(".lbOnly");check(all(".lbTile:not([hidden])").length===3,"only stored");return await next("records");
   }
   click('[data-go="records"]');await wait(()=>one(".lbWeek"),"weekly");
   check(all(".lbReview").length===4&&one(".weekTotal").innerText.includes("本周保存实验"),"week count");
   check(all(".dayBars progress").reduce((n,bar)=>n+bar.value,0)===4,"by date");
   check(one(".weekSummary").textContent.includes("3 个知识点")&&one(".weekSummary").textContent.includes("4 份操作记录"),"count unique lessons");
   const row=all(".lbWeek .picLine").find(x=>x.innerText.includes("换条件"));
   row.querySelector(".lbReview").click();await wait(()=>one(".lbOriginal"),"open from week");
   check(one(".lbTransfer").textContent.includes("3、4、8"),"old");
   click(".lbClose");one(".lbWeek").scrollIntoView({block:"center"});
   const d=await api("/api/dashboard");check(!d.attempt_count&&d.labs.length===4,"not graded");
   return await next();
 }catch(e){audit.audit="FAIL "+stage+" "+e.message.slice(0,110)+" "+(e.stack?.split("\n")[1]?.slice(-38)||"")}
})();
