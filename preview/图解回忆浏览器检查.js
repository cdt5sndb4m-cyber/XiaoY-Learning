// Only loaded in the isolated browser fixture. Each stage starts a fresh browser.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),audit=top.document.body.dataset;
 const one=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)],dialog=$("picDialog");
 const check=(ok,label)=>{if(!ok)throw Error(label)};
 const click=s=>{const el=one(s);check(el&&!el.disabled,s);el.click()};
 const fill=(...values)=>values.forEach((v,i)=>{const el=$("picInput"+i);el.value=v;el.dispatchEvent(new Event("input",{bubbles:true}))});
 const pause=t=>new Promise(r=>setTimeout(r,t));
 const wait=async(fn,label)=>{
   for(let i=0;i<500;i++){if(fn())return;await pause(25)}
   throw Error(label+" "+(one(".picMessage")?.innerText||$("message").textContent).slice(0,55));
 };
 const next=async s=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   for(const el of all("dialog[open],.picBody,.picTools,.picDiff,.picLine,.picSlot,.picArt,.picTracePair,.picRound,.picRoles,.picEntry,.picFrame,.picPieces,.vzDiagram,.picWeek,#mapTeaser")){
     if(el.clientWidth)check(el.scrollWidth<=el.clientWidth+1,(el.className||el.id)+" width "+el.scrollWidth+"/"+el.clientWidth);
   }
   if(dialog.open){
     const b=one(".picSubmit,.picReturn");b.scrollIntoView({block:"center"});
     const r=b.getBoundingClientRect();
     check(document.elementFromPoint(r.left+12,r.top+10)===b&&b.innerText,"visible action");
     dialog.scrollTop=0;
   }
   await pause(230);audit.audit=s?"NEXT "+s:"PASS "+stage;
 };
 const explanation="六要补四，七里移走四枚还剩三枚，所以十加三是十三。";
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return await next("plan");
   }
   await wait(()=>!$("learningApp").hidden&&one(".vzHome")&&!busy,"home");
   if(stage==="plan"){
     click(".vzHome");click(".picPlan");await wait(()=>one(".picReturn"),"confirmation");
     check(!$("visualDialog").open&&one(".picView")&&one(".picCancel"),"plan saved");return await next("waiting");
   }
   if(stage==="waiting"){
     check($("todayHero").dataset.task==="practice","wait without blocking");click(".picView");
     await wait(()=>one(".picReturn"),"scheduled");
     check(!one("#picDialog input,#picDialog .vzDiagram"),"early preview");return await next("first");
   }
   if(stage==="credit"){
     check($("todayHero").dataset.task==="pictureWin"&&$("taskTitle").innerText.includes("凑十加法"),"celebrate");
     return await next("week");
   }
   if(stage==="week"||stage==="history"){
     check(!one(".picView")&&$("dayStrip").innerText.includes("已存入学习周报"),"completed");
     click("#taskSwitch");click('#taskList [data-task="practice"]');
     check(one(".picToday")&&!$("todayHero").innerText.includes("第一次来"),"switch without losing credit");
     click(".picToday");await wait(()=>one(".picPrompt"),"reopen");
     click(".picReturn");await wait(()=>!dialog.open,"close proof");click('[data-go="records"]');await wait(()=>one(".picWeek .picView"),"week");
     check(one(".weekSummary").innerText.includes("1 幅已写下换例解释"),"credit in week");
     check(all(".picCount progress").length===3&&all(".picCount progress").every(el=>el.value===1&&el.max===1),"picture progress");
     if(stage==="week"){one(".weekGraph").scrollIntoView({block:"start"});return await next("history")}
     click(".picWeek .picView");await wait(()=>one(".picPrompt"),"feedback");
     check(one(".picOther p").textContent===explanation&&one(".picPrompt p").textContent.includes("移几枚"),"follow up");
     check(all(".picValue.same").length===4&&one(".picWin").textContent.includes("补上了")&&!one(".picSubmit"),"aligned");
     check(all(".picFrame").length===2&&all(".picFrame .empty").length===1&&all(".picFull .gold").length===2,"replay counts");
     check(one(".picFrame").innerText.includes("还空 1 格")&&one(".picFull").innerText.includes("正好凑成十"),"replay words");
     check(!(await api("/api/dashboard")).attempt_count,"no grade");return await next("pick");
   }
   if(stage==="pick"||stage==="same"){
     click("#taskAction");await wait(()=>one(".picSwitch"),"plan again");
     if(stage==="same")check(one(".picTraceTitle span").innerText==="换了例子","stored change");
     click(stage==="pick"?".picSwitch":".picRepeat");
     await wait(()=>one(".picCancel"),"planned next");
     check(!one(".picTrace,#picDialog .vzDiagram,#picDialog input"),"no preview");
     return await next(stage==="pick"?"blind":"support");
   }
   if(["blind","round","support"].includes(stage)){
     click("#taskAction");await wait(()=>$("picSupport"),"first without previous");
     check(one(".picCue").innerText.includes("6 + 7")&&!one(".picTrace,#picDialog .vzDiagram,.picDiff"),"new blind");
     const helped=stage==="support";
     if(stage!=="round"){
       check($("picSupport").value==="unknown","new self report");
       fill(...(helped?["5","2","13"]:["4","3","13"]));
       $("picSupport").value=helped?"help":"memory";$("picSupport").dispatchEvent(new Event("input",{bubbles:true}));
       await wait(()=>one(".picMessage").innerText==="草稿已保存","source saved");
       if(!helped)return await next("round");
     }else{
       check($("picSupport").value==="memory"&&$("picInput0").value==="4","restored source and answer");
     }
     click(".picSubmit");await wait(()=>one(".picArt[open]"),"round correction");
     check(!one(".picTrace,#picSupport"),"source locked");
     fill("4","3","13");click(".picSubmit");await wait(()=>one(".picSlot textarea"),"transfer again");
     check(!one(".picTrace"),"independent transfer");
     fill("八要补二，五里移走二枚，还剩三枚。");click(".picSubmit");
     await wait(()=>one(".picTrace"),"two rounds");
     check(all(".picRound").length===2&&all(".picEntry").length===6,"shared steps");
     check(one(".picTraceTitle span").innerText===(helped?"同一个例子":"换了例子"),"comparison type");
     if(helped){
       check(one(".picTraceNote").innerText.includes("用过提示")&&one(".picPrompt p").innerText.includes("拿掉提示"),"helped");
       check(one(".picRound:last-child .picFrame").textContent.includes("多出 1 枚"),"first not corrected");
     }else{
       check(one(".picTraceNote").innerText.includes("上轮订正后")&&one(".picTraceNote").innerText.includes("只凭记忆"),"new first");
       check(one(".picRound:first-child .picEntry strong").textContent==="1"&&one(".picRound:last-child .picEntry strong").textContent==="4","first vs first");
       check(one(".picRound:first-child .empty")&&all(".picRound:last-child .gold").length===4,"two pictures");
       check(one(".picPrompt p").innerText.includes("移几枚"),"target");
     }
     check(!one(".picCurrent").open&&!(await api("/api/dashboard")).attempt_count,"score separate");
     return await next(helped?"again":"same");
   }
   if(stage==="again"){
     for(const lesson of ["math/凑十加法","math/补到十","alpha/大小写"]){
       await api("/api/picture/plan",{lesson,example:0,edition:1});
     }
     return await next("variants");
   }
   if(stage==="roles"||stage==="speaker"){
     const second=stage==="speaker";
     const items=(await api("/api/dashboard")).pictures;
     check(items.length===(second?3:2),"role fixtures");
     const submit=(d,values)=>api("/api/picture/submit",{id:d.id,revision:d.revision,stage:d.stage,values,unsure:false});
     for(const item of items){
       const ex=Visual.deck.find(x=>x.book+"/"+x.skill===item.lesson).make(item.example);
       const values=ex.questions.map(q=>q.right);
       const first=await submit(item,values),fix=await submit(first,values);
       const done=await submit(fix,[item.lesson.startsWith("eng/")?"先看是谁在说话，再看对面的人。":"先辨认条件。"]);
       if(!second){await api("/api/picture/plan",{previous:done.id,example:1});continue}
       if(item.lesson.startsWith("eng/"))continue;
       await PictureRecall.open(item.id);
       if(item.lesson.startsWith("work/")){
         check(all(".picEntry").length===2&&one(".picEntry small").textContent==="拿什么验收","only shared");
       }else check(!one(".picTrace")&&dialog.innerText.includes("两轮的问题不同"),"no alignment");
       click(".picReturn");await wait(()=>!dialog.open,"close variant");
     }
     if(!second){
       await api("/api/picture/plan",{lesson:"alpha/大小写",example:1,edition:1});
       return await next("speaker");
     }
     await PictureRecall.open(items.find(x=>x.lesson.startsWith("eng/")).id);
     check(all(".picTalking strong").map(x=>x.textContent).join(",")==="Mei,Kai","role labels");
     check(all(".picArrow").map(x=>x.textContent).join("")==="←→","direction");
     check(one(".picTraceNote").innerText.includes("换人开口后")&&one(".picPrompt p").innerText.includes("分别指谁"),"role question");
     check((await api("/api/dashboard")).attempt_count===0,"picture rounds not graded");
     return await next();
   }
   if(stage==="variants"){
     const fixtures={"凑十加法":[["5","0","13"],["2","3","13"]],"补到十":[["",""],["3","10"]],"大小写":[["小写的 k","K"],["k","K"]]};
     const items=(await api("/api/dashboard")).pictures;
     check(items.length===3,"new cards");
     for(const item of items){
       const [first,revised]=fixtures[item.skill];
       const submit=(d,values,unsure=false)=>api("/api/picture/submit",{id:d.id,revision:d.revision,stage:d.stage,values,unsure});
       const d=await submit(item,first,!first[0]),r=await submit(d,revised);
       await submit(r,["换个例子再检查。"]);await PictureRecall.open(item.id);
       if(item.skill==="凑十加法"){
         check(one(".picReplay .picFrame").textContent.includes("多出 3 枚")&&all(".picReplay .picFrame:first-child .gold").length===5,"overflow dots");
       }else{
         check(!one(".picReplay")&&one(".picValue b").textContent===(first[0]||"未填写"),"only literal");
       }
       check(dialog.scrollWidth<=dialog.clientWidth+1,"variant width");
       click(".picReturn");await wait(()=>!dialog.open,"closed");
     }
     for(const lesson of ["eng/I 和 you 的指代","work/交接动作与验收条件"]){
       await api("/api/picture/plan",{lesson,example:0,edition:1});
     }
     return await next("roles");
   }
   check($("todayHero").dataset.task.startsWith("picture-"),"today recall");
   click("#taskAction");await wait(()=>$("picInput0"),"fields");
   if(stage==="first"||stage==="resume"){
     check(!one("#picDialog .vzDiagram,#picDialog .vzChoice,#picDialog .picDiff,#mapTeaser .vzTray")&&all(".picSlot").length===3,"blind");
     if(stage==="first"){
       fill("1","4","13");
       await wait(()=>one(".picMessage").innerText==="草稿已保存","draft");return await next("resume");
     }
     check(all(".picSlot input").map(el=>el.value).join(",")==="1,4,13","saved values");click(".picSubmit");
     await wait(()=>one(".picArt[open]"),"revise");
     check(all(".picValue.same").length===1&&one(".picArt .vzTray"),"first proof");return await next("revise");
   }
   if(stage==="revise"){
     check(all(".picDiff").length===3&&one(".picDiff b").innerText==="1","preserved");
     fill("2","3","13");click(".picSubmit");
     await wait(()=>one(".picSlot textarea"),"other");
     check(!one(".picArt").open&&one(".picCue").innerText.includes("6 + 7"),"transfer");
     fill(explanation);await wait(()=>one(".picMessage").innerText==="草稿已保存","other saved");
     return await next("explain");
   }
   check($("picInput0").value===explanation,"saved explanation");click(".picSubmit");
   await wait(()=>one(".picPrompt"),"outcome");click(".picReturn");await wait(()=>!one(".picView"),"home updated");
   return await next("credit");
 }catch(e){audit.audit="FAIL "+stage+" "+e.message.slice(0,110)+" "+(e.stack?.split("\n")[1]?.slice(-38)||"")}
})();
