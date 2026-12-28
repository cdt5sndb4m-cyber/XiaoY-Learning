// Runs only in the temporary synthetic app and browser profile.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),out=top.document.body.dataset;
 const one=s=>document.querySelector(s),check=(v,m)=>{if(!v)throw Error(m)};
 const click=s=>{const el=one(s);check(el&&!el.disabled,s);el.click()};
 const set=(id,v)=>{
   const el=$(id);el.value=v;
   el.dispatchEvent(new Event("input",{bubbles:true}));el.dispatchEvent(new Event("change",{bubbles:true}));
 };
 const wait=async(test,msg)=>{
   for(let i=0;i<600;i++){if(test())return;await new Promise(r=>setTimeout(r,25))}
   throw Error(msg+" "+($("message").textContent+" "+(one(".mdMessage")?.textContent||"")).slice(0,75));
 };
 const rule="先确认要转换的方向，再用相反方向核对一遍。";
 const text="题目要找小写。M 对应 m，反过来 m 的大写是 M。",proof="反过来 m 的大写是 M";
 const adjust="先看清字母的顺序，再把每一对大小写读一遍。";
 const dialog=$("methodDialog");
 const next=name=>{
   check(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"page width");
   if(dialog.open){
     dialog.scrollTop=0;
     check(dialog.scrollWidth<=dialog.clientWidth+1&&dialog.getBoundingClientRect().right<=innerWidth+1,"dialog width");
   }
   for(const x of document.querySelectorAll(".mdRow,.mdCopy,.mdWeek,.mdField,.mdSample,.mdColumn")){
     if(x.clientWidth)check(x.scrollWidth<=x.clientWidth+1,x.className+" width");
   }
   out.audit=name?"NEXT "+name:"PASS "+stage;
 };
 const review=async()=>{
   click("#methodDesk .mdView");await wait(()=>dialog.open&&one(".mdCite"),"review");
 };
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");await api("/api/login",fixtureCredentials);return next("offer");
   }
   await wait(()=>!$("learningApp").hidden&&$("guideDesk").children.length,"home");
   if(["offer","schedule"].includes(stage)){
     click("#guideDesk .mdOffer");await wait(()=>$("mdMethod"),"offer");
     check($("mdMethod").value===rule&&$("mdDays").value==="3 天"&&$("mdMentor").value==="Dot","prefill");
     if(stage==="offer")return next("schedule");
     click(".mdPlan");await wait(()=>one(".mdStop"),"scheduled");
     check(!dialog.textContent.includes(rule)&&!one(".mdStart"),"hidden schedule");
     click(".mdClose");await wait(()=>one("#methodDesk .mdView"),"home scheduled");return next("ready");
   }
   if(stage==="ready"){
     check(!$("home").innerText.includes(rule),"hidden home");
     click("#taskAction");await wait(()=>one(".mdStart"),"ready");
     click(".mdStart");await wait(()=>active?.guide?.step==="method"&&!busy,"begin");
     check(!JSON.stringify(active).includes(rule)&&one(".cueToggle").textContent.includes("我需要提醒"),"hidden start");
     document.querySelectorAll("#q0 input")[2].click();set("reasoning",text);
     click("#cancel");await wait(()=>!active&&!busy,"save");return next("quiz");
   }
   if(stage==="quiz"){
     click("#taskAction");await wait(()=>active?.guide?.step==="method"&&!busy,"resume");
     check($("reasoning").value===text&&!$("quiz").innerText.includes(rule)&&!active.guide.hint,"restore");
     $("q0").scrollIntoView({block:"start"});window.scrollBy(0,-22);return next("proof");
   }
   if(stage==="proof"){
     click("#taskAction");await wait(()=>active?.guide?.step==="method"&&!busy,"resume");
     click("#finishPaper");await wait(()=>!busy&&one(".mdReview")&&!$("results").hidden,"submit");
     click(".mdReview");await wait(()=>one(".mdCite"),"proof");
     check(dialog.innerText.includes(rule)&&dialog.innerText.includes(text)&&!dialog.innerText.includes("请求提醒前"),"exact evidence");
     const pre=one(".mdShare textarea");
     check(!pre.value.includes(rule)&&!pre.value.includes(text),"private");
     click(".mdShare input");check(pre.value.includes(rule)&&pre.value.includes(text),"opt-in");
     click(".mdShare input");check(!pre.value.includes(rule)&&!pre.value.includes(text),"opt-out");
     const submit=one(".mdSave");submit.scrollIntoView({block:"center"});
     const rect=submit.getBoundingClientRect();
     check(document.elementFromPoint(rect.left+18,rect.top+16)===submit,"touch save");
     dialog.scrollTop=0;await new Promise(r=>setTimeout(r,160));
     return next("adjust");
   }
   if(stage==="adjust"){
     await review();click(".mdCite");check($("mdQuote").value===text,"citation");
     set("mdReviewer","Dot");set("mdSupport","没有其他帮助");set("mdQuote","原文没有这一句");
     set("mdNote","写出了反向核对的步骤。下一次多加一个字母，试着保持顺序。");
     set("mdDecision","调整动作");set("mdAdjust",adjust);set("mdDays","7 天");
     click(".mdSave");await wait(()=>one(".mdMessage").textContent.includes("原文")&&!one(".mdSave").disabled,"invalid");
     set("mdQuote",proof);click(".mdSave");await wait(()=>one(".mdNext"),"save");
     check(one(".mdSample mark").textContent===proof&&dialog.innerText.includes("未请求提醒，有依据"),"highlight");
     click(".mdNext");await wait(()=>one(".mdStop"),"next round");
     check(!dialog.innerText.includes(adjust)&&!dialog.innerText.includes(rule),"hidden next");return next("history");
   }
   const early="我把 b 和 d 看成一组，应该有 B 和 D。",late="先看顺序，b 对 B，d 对 D。";
   if(stage==="prompt"){
     click("#methodDesk .mdView");await wait(()=>one(".mdStart"),"second ready");
     click(".mdStart");await wait(()=>active?.guide?.step==="method"&&!busy,"second start");
     check(active.questions[0].id==="yxverify.case"&&!JSON.stringify(active).includes(adjust),"fresh second");
     const picks=document.querySelectorAll("#q0 input");picks[0].click();set("reasoning",early);
     click(".cueToggle");await wait(()=>active.guide.hint&&!busy,"cue");
     check(active.guide.hint.cue===adjust&&one(".cueOpen").textContent.includes(adjust),"new reminder");
     click(".cueToggle");picks[expectedWidth===390?1:0].click();set("reasoning",late);
     click("#finishPaper");await wait(()=>!busy&&one(".mdReview")&&!$("results").hidden,"second submit");
     return next("evidence");
   }
   if(stage==="evidence"){
     await review();const cards=dialog.querySelectorAll(".mdSample");
     check(cards.length===2&&cards[0].innerText.includes(early)&&cards[1].innerText.includes(late),"locked pair");
     cards[1].querySelector("button").click();check($("mdQuote").value===late,"after");
     set("mdReviewer","指导老师");set("mdSupport","未核实");set("mdDecision","结束");
     set("mdNote",expectedWidth===390?"提醒后能逐对核实顺序。":"提醒后写出了顺序，最后选择和理由仍然不一致。");
     click(".mdSave");await wait(()=>one(".mdSaved"),"save pair");
     check(one(".mdSaved").innerText.includes("提醒后有依据")&&one(".mdProbe").innerText.includes(expectedWidth===390?"合上提醒":"最后的答案"),"specific follow-up");
     check(!one(".mdNext")&&!(await api("/api/dashboard")).methods.length,"closed");
     click(".mdHistory summary");click(".mdHistory button");await wait(()=>one(".mdNext"),"past round");
     check(one(".mdSample mark").textContent===proof,"independent records");
     click(".mdNext");await wait(()=>dialog.querySelectorAll(".mdSample").length===2,"back");
     return next();
   }
   check(!$("home").innerText.includes(adjust)&&!$("home").innerText.includes(rule),"new home");
   click('[data-go="records"]');await wait(()=>one(".mdWeek .mdView")&&!$("week").hasAttribute("aria-busy"),"week");
   click(".mdWeek .mdView");await wait(()=>one(".mdSaved"),"read");
   check(one(".mdSaved").innerText.includes(adjust)&&one(".mdSample mark").textContent===proof,"persistent");
   check((await api("/api/dashboard")).attempt_count===3,"no extra papers");next("prompt");
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,110)+" "+(e.stack?.split("\n")[1]?.slice(-38)||"")}
})();
