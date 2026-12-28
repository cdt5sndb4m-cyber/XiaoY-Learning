// Loaded only into the isolated synthetic browser fixture.
(async()=>{
 const url=new URL(top.location.href),stage=url.searchParams.get("stage"),audit=top.document.body.dataset;
 if(!stage)return;
 // A restored tab must not repeat a validation click against a now-complete draft.
 url.searchParams.delete("stage");
 top.history.replaceState(top.history.state,"",url);
 const one=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)],dialog=$("picDialog");
 const check=(ok,label)=>{if(!ok)throw Error(label)};
 const click=s=>{const el=one(s);check(el&&!el.disabled,s);el.click()};
 const set=(id,s)=>{const el=$("pc-"+id);el.value=s;el.dispatchEvent(new Event("input",{bubbles:true}))};
 const pause=t=>new Promise(r=>setTimeout(r,t));
 const wait=async(fn,label)=>{
   for(let i=0;i<500;i++){if(fn())return;await pause(25)}
   throw Error(label+" "+(one(".picMessage")?.innerText||$("message").textContent).slice(0,55));
 };
 const saved=()=>wait(()=>one(".picMessage")?.textContent==="草稿已保存","save");
 const next=async s=>{
   await pause(240);
   check(!new URLSearchParams(top.location.search).has("stage"),"replayable stage URL");
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   for(const el of all("dialog[open],.pcBody,.pcSteps,.pcMore,.pcPreview,.pcShare,.pcMoment,.pcStats,.pcPair,.pcWeek,.pcPayoff,.pcAdvice,.pcPlan,.pcLine,.pcField,.picTools,.scResponse,.scBridge,.scPrompt,.pcQueue")){
     if(el.clientWidth)check(el.scrollWidth<=el.clientWidth+1,(el.className||el.id)+" width "+el.scrollWidth+" "+el.clientWidth);
   }
   if(dialog.open){
     const target=one("#picDialog .picSubmit,#picDialog .picReturn");
     const rect=target.getBoundingClientRect();
     check(document.elementFromPoint(rect.left+15,rect.top+11)===target,"reachable button");
   }
   audit.audit=s?"NEXT "+s:"PASS "+stage;
 };
 const goal="先用空位数检查移入的数量，再把两个盒子的总数加起来。";
 const judgment="第一盒会多出一支。",reason="原有九支，再放两支就是十一支。第一盒最多只能放十支。";
 const open=async()=>{click(".pcQueue .pcView");await wait(()=>one(".pcBody"),"coach")};
 const task=async()=>{check($("todayHero").dataset.task.startsWith("coach-"),"priority");click("#taskAction");await wait(()=>one(".pcBody"),"open")};
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return await next("share");
   }
   await wait(()=>!$("learningApp").hidden&&one(".vzHome")&&!busy,"home");
   if(stage==="share"){
     check(one(".pcQueue")?.innerText.includes("想请教"),"queue");
     click('[data-go="records"]');await wait(()=>one(".scLink"),"weekly source");
     click(".scLink");await wait(()=>one(".pcEnter"),"source to coach");
     check(!one(".pcEnter").hidden,"visible handoff");click(".pcEnter");
     await wait(()=>one(".pcPreview"),"handoff");const preview=one(".pcPreview"),boxes=all(".pcOptions input");
     check(preview.innerText.includes("画室")&&!preview.innerText.includes("我先找")&&!preview.innerText.includes("移一支笔。"),"default confidential");
     boxes[2].click();
     check(preview.innerText.includes("我先找空位置。")&&!preview.innerText.includes("移一支笔。")&&!preview.innerText.includes(currentAccount.username),"select reason");
     boxes[0].click();check(!preview.innerText.includes("画室"),"unselect");boxes[0].click();
     return await next("plan");
   }
   if(stage==="plan"){
     await open();check(!one(".pcOptions input:last-of-type").disabled,"share available");
     click(".pcReady");click(".pcCommit");await wait(()=>one(".picBad"),"empty note rejected");
     set("mentor","teacher");set("keep","你先找到了第一盒的空位。");set("goal",goal);set("delay","1");
     await saved();check(one(".pcCommit").textContent.includes("24"),"schedule");
     one(".pcTitleLine").scrollIntoView({block:"center"});return await next("wait");
   }
   if(stage==="wait"){
     await open();check($("pc-goal").value===goal&&$("pc-delay").value==="1","saved plan");
     click(".pcCommit");await wait(()=>one(".pcBody .picWin"),"wait mode");
     check(!dialog.innerText.includes(goal)&&!one(".pcBody textarea,.pcPreview"),"hidden notes");
     click(".picReturn");await wait(()=>one('.pcLine[data-stage="wait"]'),"home waiting");return await next("ready");
   }
   if(stage==="ready"){
     check(!one("#mapTeaser .vzTray"),"no home solution");
     await task();check(!dialog.textContent.includes(goal)&&!one(".pcAdvice,.scBridge,.pcPreview,.pcAnswer"),"blind response");
     check(one(".scPrompt").textContent.includes("移两支"),"followup");
     set("judgment",judgment);click(".pcCommit");await wait(()=>one(".picBad"),"reason required");
     set("reason",reason);set("support","memory");await saved();
     dialog.scrollTop=0;return await next("submit");
   }
   if(stage==="submit"){
     await task();check($("pc-judgment").value===judgment&&$("pc-reason").value===reason&&$("pc-support").value==="memory","saved try");
     click(".pcCommit");await wait(()=>$("pc-result"),"unseal");check(one(".pcAdvice").innerText.includes(goal)&&one(".pcAnswer").innerText.includes(reason),"feedback");
     set("result","found");set("quote","这不是首答");click(".pcCommit");await wait(()=>one(".picBad"),"quote check");
     click(".pcInsert");check($("pc-quote").value===reason,"copy original");
     set("quote","第一盒最多只能放十支。");set("note","下一次先在格子里画出空位。");await saved();
     dialog.scrollTop=0;return await next("check");
   }
   if(stage==="check"){
     await task();check($("pc-quote").value==="第一盒最多只能放十支。"&&$("pc-result").value==="found","proof draft");
     click(".pcCommit");await wait(()=>one(".pcPayoff"),"payoff");
     check(all(".pcPassed").length===3&&one(".pcAnswer mark").textContent==="第一盒最多只能放十支。"&&one(".pcPayoff").textContent.includes("借助提示"),"personal evidence");
     check(!one(".pcBody textarea")&&one(".scBridge").textContent.includes("11 ＞ 10"),"solution");
     return await next("done");
   }
   if(stage==="done"){
     check(!one(".pcQueue")&&one(".pcWin").innerText.includes("标出"),"daily evidence");
     click(".pcWin");await wait(()=>one(".pcPayoff"),"return");
     check(!one(".pcPreview").textContent.includes(reason)&&!one(".pcPreview").textContent.includes(goal),"share again");
     click(".pcLab");check(one("#labDialog").open&&one(".lbAdd"),"matching lab");
     click(".lbClose");check(one(".pcPayoff")&&dialog.open,"lab returns to feedback");
     return await next("week");
   }
   if(stage==="week"){
     click('[data-go="records"]');await wait(()=>one(".pcWeek"),"weekly");
     check(all(".pcStat progress").every(el=>el.value===1&&el.max===1)&&!one(".pcWeek").innerText.includes(reason),"week summary");
     one(".pcWeek").scrollIntoView({block:"center"});
     return await next("custom");
   }
   if(stage==="custom"){
     await open();check($("pc-mentor").value==="self","self");
     click(".pcAdopt");check($("pc-goal").value.length>4,"suggestion");await saved();
     click(".pcPause");await wait(()=>!dialog.open&&one(".pcQueue details"),"paused");
     click(".pcQueue summary");await open();click(".pcPause");await wait(()=>one(".pcPause")?.innerText.includes("暂时"),"unpause");
     const custom="图书架上能放十本，已有八本。再放三本会怎样？";
     set("mentor","Dot");set("goal","看清最多放几本。");set("prompt",custom);click(".pcCommit");
     await wait(()=>$("pc-reason"),"new prompt");check(one(".scPrompt").innerText.includes(custom)&&!dialog.innerText.includes("水族馆"),"no old cue");
     set("judgment","多出一本。");set("reason","八加三是十一。");set("support","help");click(".pcCommit");
     await wait(()=>$("pc-result"),"custom check");
     set("result","unclear");set("note","我写出了总数，还想补一句它和书架容量的关系。");click(".pcCommit");await wait(()=>one(".pcPayoff"),"needs work");
     check(!one(".scBridge,.pcAnswer mark")&&one(".pcAdvice").innerText.includes("Dot")&&one(".pcPayoff").innerText.includes("书架"),"no unrelated solution");
     const data=await api("/api/dashboard");check(!data.attempt_count&&!data.picture_coach.items.length,"no grades");
     return await next();
   }
 }catch(e){audit.audit="FAIL "+stage+" "+e.message.slice(0,110)+" "+(e.stack?.split("\n")[1]?.slice(-45)||"")}
})();
