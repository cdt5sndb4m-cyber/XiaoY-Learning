// The runner appends this only to a temporary browser copy with a synthetic account.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),audit=top.document.body.dataset;
 const one=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)],dialog=$("picDialog");
 const check=(ok,label)=>{if(!ok)throw Error(label)};
 const click=s=>{const el=one(s);check(el&&!el.disabled,s);el.click()};
 const set=(id,s)=>{const el=$(id);el.value=s;el.dispatchEvent(new Event("input",{bubbles:true}))};
 const pause=t=>new Promise(r=>setTimeout(r,t));
 const wait=async(fn,label)=>{
   for(let i=0;i<500;i++){if(fn())return;await pause(25)}
   throw Error(label+" "+(one(".picMessage")?.innerText||$("message").textContent).slice(0,60));
 };
 const next=async s=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   for(const el of all("dialog[open],.picBody,.picTools,.scBridge,.scReview,.picLine,.scResponse,.picWeek,.vzArt,.vzNode,.scPrompt,.picSlot")){
     if(el.clientWidth)check(el.scrollWidth<=el.clientWidth+1,(el.className||el.id)+" width");
   }
   if(dialog.open){
     const target=one(".scStart,.picSubmit,.picReturn");
     const r=target.getBoundingClientRect();
     check(document.elementFromPoint(r.left+12,r.top+10)===target,"visible action");
     dialog.scrollTop=stage==="review"?dialog.scrollHeight:0;
   }
   await pause(250);audit.audit=s?"NEXT "+s:"PASS "+stage;
 };
 const math="math/凑十加法",english="eng/I 和 you 的指代";
 const call=(op,p)=>api("/api/picture/"+op,p);
 const plan=lesson=>call("plan",{lesson,example:0,edition:1});
 const finish=async lesson=>{
   const item=(await api("/api/dashboard")).pictures.find(x=>x.lesson===lesson);
   const ex=Visual.deck.find(x=>x.book+"/"+x.skill===lesson).make(0),v=ex.questions.map(x=>x.right);
   let row=item;
   for(const values of [lesson===math?["1","4","13"]:v,v,["先看条件，再用另一个例子核对。"]]){
     row=await call("submit",{id:item.id,revision:row.revision,stage:row.stage,values,unsure:false});
   }
   return row;
 };
 const answer="移 1 支，还剩 5 支。",why="第一盒只有 1 个空位，从第二盒的 6 支里拿走 1 支，剩 5 支。";
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return await next("plan");
   }
   await wait(()=>!$("learningApp").hidden&&one(".vzHome")&&!busy,"home");
   if(stage==="plan"){await plan(math);return await next("offer")}
   if(stage==="offer"){
     const done=await finish(math);await PictureRecall.open(done.id);
     check(one(".scStart").innerText==="试个新情境"&&!dialog.innerText.includes("画室"),"offer");
     return await next("write");
   }
   if(stage==="write"){
     click("#taskAction");await wait(()=>one(".scStart"),"launch");click(".scStart");
     await wait(()=>one(".scPrompt"),"prompt");
     check(!one("#picDialog .vzDiagram,.scBridge,.picPrompt,.picDiff")&&one(".scPrompt").innerText.includes("画室"),"no example");
     set("picInput0",answer);click(".picSubmit");await wait(()=>one(".picBad"),"reject no reason");
     check(!one(".scBridge"),"still hidden");set("picInput1",why);set("picSupport","memory");
     await wait(()=>one(".picMessage").textContent==="草稿已保存","draft");
     return await next("resume");
   }
   if(stage==="resume"){
     check($("todayHero").dataset.task.startsWith("scene-")&&!one("#mapTeaser .vzTray"),"resume first");
     click("#taskAction");await wait(()=>$("picInput1"),"reopen");
     check($("picInput1").value===why&&$("picInput0").value===answer&&$("picSupport").value==="memory","restored");
     click(".picSubmit");await wait(()=>one(".scBridge"),"solution");
     check(one(".scResponse").textContent.includes(why)&&!one("#picDialog textarea")&&one(".scBridge .vzTray"),"locked evidence");
     click(".scRetell");check(!one(".scResponse").offsetHeight&&!one(".scBridge").offsetHeight&&one(".scPrompt").offsetHeight,"retell blind");
     click(".scRetell");check(one(".scBridge").offsetHeight,"restore");
     check(one(".scOld").textContent.includes("移几枚")&&one(".scOld").textContent.includes("第一遍　1"),"anchor");
     return await next("review");
   }
   if(stage==="review"||stage==="week"){
     click('[data-go="records"]');await wait(()=>one(".scLink"),"week link");
     click(".scLink");await wait(()=>one(".scReview"),"weekly solution");
     if(stage==="review"){
       click('.scChoice[data-value="ask"]');await wait(()=>one('.scChoice[aria-pressed="true"]'),"save reflection");
       click(".scOld summary");return await next("week");
     }
     check(one('.scChoice[aria-pressed="true"]').dataset.value==="ask","review persistence");
     click(".scBack");await wait(()=>one(".scStart"),"source");check(one(".scStart").innerText==="回看新情境","one per source");
     click(".picReturn");await plan(english);return await next("roles");
   }
   if(stage==="roles"){
     const done=await finish(english);await PictureRecall.open(done.id);click(".scStart");await wait(()=>one(".scPrompt"),"radio");
     set("picInput0","I 是 Jo，you 是 Bo。");set("picInput1","这句话是主持人说给来宾听的。");set("picSupport","seen");
     click(".picSubmit");await wait(()=>one(".scBridge"),"reveal");
     check(all(".scBridge .vzPerson").length===2&&one(".scResponse").innerText.includes("以前见过"),"speaker and seen");
     await plan(math);return await next("extra");
   }
   const done=await finish(math);await PictureRecall.open(done.id);click(".scStart");
   if(stage==="extra"){
     await wait(()=>one(".scPrompt"),"fallback");check(dialog.innerText.includes("水族馆"),"different item");
     set("picInput0","5 条和 15 条");set("picInput1","从右边移入三条，总数不变。");click(".picSubmit");
     await wait(()=>one(".scBridge"),"alternate");click(".picReturn");await plan(math);return await next("empty");
   }
   await wait(()=>one(".scBack"),"none left");
   check(!one("#picDialog textarea,.scBridge")&&dialog.innerText.includes("没有剩余"),"no repeats");
   const d=await api("/api/dashboard");check(!d.picture_cases.length&&!d.attempt_count,"no score");
   return await next();
 }catch(e){audit.audit="FAIL "+stage+" "+e.message.slice(0,110)+" "+(e.stack?.split("\n")[1]?.slice(-38)||"")}
})();
