"use strict";
// Picture coaching is a learner's private notebook. Only the explicit copy button
// touches the clipboard, and only the previewed text is copied.
const PictureCoach=(()=>{
 const box=c=>node("div",undefined,c),p=s=>node("p",s),small=s=>node("small",s),strong=s=>node("strong",s);
 const btn=(s,run,cls="quiet")=>{const b=node("button",s,cls);b.type="button";b.onclick=run;return b};
 const time=t=>new Date(t*1000).toLocaleString("zh-CN",{month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false,timeZone:"Asia/Shanghai"});
 const labels={prepare:"把建议变成一个动作",wait:"约好了，先收起提示",try:"这次你会怎么判断？",check:"这次用上了哪一步？",done:"看见自己做过的那一步",clock:"请核对设备时间"};
 const help={unknown:"未记录帮助情况",memory:"只凭记忆",help:"借助提示",seen:"以前见过这道题"};
 const mentors={teacher:"指导老师",Dot:"Dot",self:"自己定的练法"};
 const verb=x=>({try:x.saved?"续写首答":"开始再练",prepare:x.saved?"续写反馈":x.choice==="practice"?"定个练法":"带这题请教",wait:"查看安排",check:"核对依据",done:"看我的变化"})[x.stage]||"查看";
 const call=(op,data)=>api("/api/picture/coach-"+op,data);
 function tasks(info,add){
   for(const x of info?.items||[]){
     if(x.paused||!["try","check"].includes(x.stage))continue;
     const ready=x.stage==="try";
     add("coach-"+x.id,"图解再练 · "+(ready?"轮到你试":"等你核对"),x.skill+" · "+labels[x.stage],
       ready?"上次的建议已收好。先不看提示，独立写下这次的判断。":"已经保留了再练的第一遍，回看约好的检查动作。",
       ready?"说出你用到了哪个条件，再看上次的建议。":"在刚才的理由里找一句原话，没找到也可以如实记录。",
       verb(x),()=>open(x.id));
   }
 }
 function line(x){
   const row=box("picLine pcLine"),copy=box("picCopy"),button=action(verb(x),()=>open(x.id));
   button.className="quiet pcView";row.dataset.stage=x.stage;
   const status={prepare:x.choice==="practice"?"想再练一次":"想请教",try:"可以开始了",check:"已提交 · 待核对",wait:"约在 "+time(x.due),done:x.marked?"已标出依据":"已核对 · 仍在找依据",clock:"请核对时间"};
   copy.append(strong(x.skill),small((x.paused?"已收起 · ":"")+status[x.stage]+(x.saved?" · 有草稿":"")));
   row.append(copy,button);return row;
 }
 function home(root,info){
   const items=info?.items||[];
   if(!items.length)return;
   const group=box("pcQueue"),count=items.filter(x=>!x.paused).length;
   group.append(strong("图解请教与再练"+(count?"　"+count+" 项":"")));
   const rest=node("details",undefined,"picArt");
   if(count)group.append(line(items[0]));
   const extra=items.slice(count?1:0);
   if(extra.length){
     rest.append(node("summary",(count?"还有 ":"已收起 ")+extra.length+" 项"),...extra.map(line));group.append(rest);
   }
   root.append(group);
 }
 function week(root,items=[]){
   if(!items.length)return;
   const card=node("section",undefined,"picWeek pcWeek");
   card.append(node("h3","图解指导 · 再练的第一遍"),
      small("按再练提交日归周，显示最新自评。标出依据只表示找到了自己的原话。"));
   const chart=box("pcStats");
   for(const [label,n] of [["提交再练",items.length],["完成核对",items.filter(x=>x.stage==="done").length],["标出依据",items.filter(x=>x.marked).length]]){
     const cell=box("pcStat"),bar=node("progress");bar.max=items.length;bar.value=n;
     bar.setAttribute("aria-label",label+" "+n+" 次，共 "+items.length+" 次");
     cell.append(small(label),strong(n+" 次"),bar);chart.append(cell);
   }
   card.append(chart);
   for(const x of items){
     const row=line(x);row.querySelector("small").prepend(time(x.submitted)+" · ");card.append(row);
   }
   root.append(card);
 }
 function win(root,x){
   if(!x)return;
   const b=action((x.marked?"你在「"+x.skill+"」的理由中标出了依据":"你完成了「"+x.skill+"」的核对")+"　›",()=>open(x.id));
   b.className="quiet tdWin pcWin";root.append(b);
 }
 function steps(d){
   const row=node("ol",undefined,"pcSteps");
   const active=({prepare:0,wait:1,try:1,check:2,done:3})[d.stage];
   for(const [i,text] of ["定动作","再试一次","核对依据"].entries()){
     const item=node("li");
     if(i===active)item.setAttribute("aria-current","step");
     if(i<active)item.className="pcPassed";
     item.append(node("b",i<active?"✓":i+1),node("span",text));row.append(item);
   }
   return row;
 }
 function share(d,follow=false){
   const area=box("pcShare"),options=box("pcOptions"),preview=node("p",undefined,"pcPreview"),tip=small("只复制这里的文字，不会自动发送。");
   const source=follow?d.attempt:d.original;
   const question=follow?(d.context?d.context+"\n追问　":"")+d.prompt:d.original.prompt;
   tip.setAttribute("role","status");
   area.append(strong("哪些内容愿意给指导者看？"),options);
   const selections=[["题面",question,true],["我的判断",source.judgment,false],["我的理由",source.reason,false]];
   if(follow)selections.push(["上次约好的动作",d.plan.goal,false]);
   const boxes=selections.map(([label,text,on])=>{
     const part=node("label"),el=node("input");
     el.type="checkbox";el.checked=on;el.onchange=paint;
     part.append(el,node("span",label));options.append(part);return el;
   });
   function paint(){
     const lines=["我正在练「"+d.skill+"」。"];
     selections.forEach(([label,text],i)=>{if(boxes[i].checked)lines.push(label+"　"+text)});
     lines.push(follow?"请帮我核对这一步有没有用上，先追问一个条件。":
       "请先听我讲，指出一个值得保留的动作，再追问一个关键条件。如果换题，请先只给题面。");
     preview.textContent=lines.join("\n");tip.textContent="只复制这里的文字，不会自动发送。";
   }
   paint();
   const copy=btn("复制预览内容",async()=>{
     const message=preview.textContent;
     try{await navigator.clipboard.writeText(message);if(message===preview.textContent)tip.textContent="已复制。是否分享，由你决定。"}
     catch{tip.textContent="请手动选择上面的文字并复制。"}
   },"quiet pcCopy");
   area.append(preview,copy,tip);return area;
 }
 function answerCard(label,a,quote){
   const card=box("scResponse pcAnswer"),reason=p(a.reason);
   if(quote&&a.reason.includes(quote)){
     const pos=a.reason.indexOf(quote);
     reason.replaceChildren(a.reason.slice(0,pos),node("mark",quote),a.reason.slice(pos+quote.length));
   }
   card.append(small(label+"　·　"+help[a.support]),strong(a.judgment),reason);
   return card;
 }
 function disclosure(title,...nodes){
   const details=node("details",undefined,"picArt pcMore");
   details.append(node("summary",title),...nodes);return details;
 }
 function prompt(d){
   const card=box("scPrompt");
   if(d.context)card.append(small("原题条件"),p(d.context));
   card.append(small(d.context?"换个条件再想想":"另给的题面"),strong(d.prompt));
   return card;
 }
 function advice(d){
   const info=box("pcAdvice");
   info.append(small("我记下的检查动作　/　"+mentors[d.plan.mentor]),strong(d.plan.goal));
   if(d.plan.keep)info.append(p("继续保留　"+d.plan.keep));
   return info;
 }
 function comparison(d){
   const pair=box("pcPair"),old=box("pcMoment"),recent=box("pcMoment");
   old.append(small(time(d.origin)+"　·　原情境"),p(d.original.prompt),answerCard("当时",d.original));
   recent.append(small(time(d.submitted)+"　·　再练"),p(d.prompt),answerCard("这次",d.attempt,d.draft.result==="found"?d.draft.quote:null));
   pair.append(old,recent);return pair;
 }
 function example(d){
   if(!d.example)return;
   const ref=box("scBridge");
   ref.append(strong("追问的一种思路"),Visual.diagram(d.example),p(d.example.reason));
   return ref;
 }
 function payoff(d){
   const card=box("pcPayoff"),found=d.draft.result==="found";
   if(found){
     card.append(small("我在第一遍里找到的依据"),node("blockquote",d.draft.quote),
       p("这是你在重新看到建议前写下的。试着指给指导者看，这句话用到了哪个条件。"));
   }else{
     card.append(strong("你保留了自己的想法，也标出了还需要帮助的地方。"),
       p("带着下面的两次作答，请指导者示范怎样把一个条件写进理由。"));
   }
   if(d.draft.note)card.append(node("p","我想记住　"+d.draft.note,"pcNote"));
   if(d.original.support==="help"&&d.attempt.support==="memory")
     card.append(small("你在原题记录了借助提示，在这次再练记录了只凭记忆。两次题目不同，可以再和指导者核对。"));
   else card.append(small("按你的自评保留，不自动评判答案或理由。"));
   return card;
 }
 async function open(id,local=null){
   const dialog=$("picDialog");
   if(dialog.open||(!local&&(busy||active)))return;
   const send=local?local.send:call;
   let d,controls={},locked=false,changed=false,dirty=false,pending=null,conflict=false,timer;
   const key=()=>({id,revision:d.revision,stage:d.stage});
   const msg=node("p","","picMessage");msg.setAttribute("role","status");
   const title=node("h2");title.id=local?"caseHeading":"picTitle";title.tabIndex=-1;
   const warn=e=>{if(locked||dirty||pending){e.preventDefault();e.returnValue=true}};
   const message=(s,bad=false)=>{
     msg.textContent=s;msg.classList.toggle("picBad",bad);
     if(bad)msg.scrollIntoView({block:"center"});
   };
   function lock(on){
     locked=on;
     for(const el of dialog.querySelectorAll("button,select,input,textarea"))el.disabled=on;
   }
   function failed(e){
     if(e.status===409){
       conflict=true;
       for(const b of dialog.querySelectorAll(".pcCommit,.pcPause"))b.hidden=true;
     }
     message(e.message,true);
   }
   function values(){
     return Object.fromEntries(Object.entries(controls).map(([name,el])=>[name,name==="delay"?Number(el.value):el.value]));
   }
   function input(){
     if(locked)return;
     dirty=true;clearTimeout(timer);
     if(conflict)return;
     message(local?"本页暂存中":"待保存");
     timer=setTimeout(save,400);
   }
   async function save(){
     clearTimeout(timer);
     if(conflict)return !dirty;
     if(pending)return pending;
     if(!dirty)return true;
     pending=(async()=>{
       try{
         while(dirty){
           const sent=values();
           d=await send("save",{...key(),values:sent});
           changed=true;dirty=JSON.stringify(sent)!==JSON.stringify(values());
         }
         message(local?"已暂存在本页":"草稿已保存");return true;
       }catch(e){failed(e);return false}
       finally{pending=null}
     })();
     return pending;
   }
   async function dismiss(back=false){
     clearTimeout(timer);window.removeEventListener("beforeunload",warn);
     dialog.close();dialog.replaceChildren();dialog.oncancel=null;
     if(local){local.back();return}
     if(changed){
       try{
         const user=currentAccount?.id,fresh=await api("/api/dashboard");
         if(!active&&user===currentAccount?.id){
           renderToday(fresh);
           if(currentPanel==="records"&&!$("home").hidden&&!Compare.showing())Daily.week();
         }
       }catch(e){note(e.message,true)}
     }
     if(back)await PictureRecall.open(id,true);
   }
   async function leave(back=false){
     if(locked)return;
     lock(true);
     try{
       if(!d||await save()||confirm("有文字尚未保存。确定放弃本页没有保存的修改并离开吗？"))await dismiss(back);
     }catch(e){if(dialog.open)failed(e);else note(e.message,true)}
     finally{if(dialog.open&&title.isConnected)lock(false)}
   }
   async function advance(op){
     if(locked||conflict)return;
     lock(true);clearTimeout(timer);
     try{
       if(pending&&!await pending)return;
       if(op==="pause"&&dirty&&!await save())return;
       const extra=op==="pause"?{paused:!d.paused}:{values:values()};
       const result=await send(op,{...key(),...extra});
       changed=true;dirty=false;
       if(op==="pause"&&result.paused)await dismiss();
       else draw(result);
     }catch(e){failed(e)}
     finally{if(dialog.open)lock(false)}
   }
   function field(key,label,hint,limit=600,rows=2,options=null){
     const wrap=box("picSlot pcField"),caption=node("label",label),el=node(options?"select":"textarea");
     caption.htmlFor=el.id="pc-"+key;
     if(options)for(const [v,text] of options)el.append(new Option(text,v));
     else{el.rows=rows;el.maxLength=limit;el.placeholder=hint}
     el.autocomplete="off";el.value=d.draft[key];el.oninput=input;
     controls[key]=el;
     wrap.append(caption,el);return wrap;
   }
   function prepare(body){
     const handoff=disclosure("选原话，预览给 Dot 或老师的内容",share(d));
     handoff.open=!d.saved&&d.choice==="ask";
     const mentor=field("mentor","建议来自哪里？",null,0,0,[["","请选择"],["Dot","Dot"],["teacher","指导老师"],["self","我自己定"]]);
     const heading=box("pcTitleLine");
     heading.append(strong("记下这次的反馈"),small("由你填写，只有本人可见"));
     const actions=box("pcPlan");
     const keep=field("keep","值得保留的一步（选填）","哪一个动作已经做到了？",400);
     const goal=field("goal","下次要检查的一件事","写下具体动作，让别人能看出你做了什么。",400);
     const more=field("prompt","指导者另给的题面（选填）","只粘贴题目，先不写答案、评价或提示。",1000,3);
     const hint=box("pcSuggestion");
     if(d.suggestion){
       const adopt=btn("用这个动作",()=>{
         if(controls.goal.value.trim()&&controls.goal.value!==d.suggestion&&!confirm("用建议的动作替换你刚才写的检查动作吗？"))return;
         controls.goal.value=d.suggestion;
         if(!controls.mentor.value)controls.mentor.value="self";
         input();controls.goal.focus();
       },"quiet pcAdopt");
       hint.append(small("可以这样练"),p(d.suggestion),adopt);
       goal.append(hint);
     }
     const alternative=disclosure("指导者另出了一道题",more);
     alternative.open=!!d.draft.prompt;
     const follow=box("pcFollow");
     function sync(){
       follow.hidden=!!controls.prompt.value.trim();
       alternative.querySelector("summary").textContent=follow.hidden?"已填写另一道题 · 只用这道题再练":"指导者另出了一道题";
     }
     follow.append(small("留空就用这句追问再练"),p(d.ask));sync();
     controls.prompt.addEventListener("input",sync);
     const read=disclosure("回看原题和我的第一遍",p(d.original.prompt),answerCard("原情境",d.original));
     const go=btn("我有反馈了，去记录",()=>{handoff.open=false;controls.mentor.focus();heading.scrollIntoView({block:"center"})},"quiet pcReady");
     handoff.append(go);
     actions.append(mentor,keep,goal);
     body.append(handoff,read,heading,actions,alternative,follow);
     if(!local)body.append(field("delay","什么时候再试？",null,0,0,[["0","现在开始"],["1","24 小时后 · 从今日学习进入"]]));
     body.append(small("确认后保留这次建议。先收起建议和上次作答，等你写完再展开核对。"));
   }
   function retry(body){
     body.append(prompt(d),small("先不看提示。写下判断和依据，提交后再看原来的建议。"),
       field("judgment","我的判断","写下你的答案或打算怎么做。"),
       field("reason","这次的理由","你用到了哪些条件？还不确定时，也可以写下卡在哪里。",600,3),
       field("support","我这次填写时（选填）",null,0,0,[["unknown","暂不记录"],["memory","只凭记忆"],["help","看过资料或得到提示"],["seen","以前见过这道题"]]));
   }
   function check(body){
     const choice=field("result","我在理由里找到这一步了吗？",null,0,0,[
       ["","选择自己的判断"],["found","找到了一句依据"],["unclear","还没找到，想再核对"]]);
     const proof=field("quote","从这次理由里摘一句原话","可以复制原话，或点下面的按钮，保留最有关的一句。");
     const add=btn("放入我的理由",()=>{controls.quote.value=d.attempt.reason;input();controls.quote.focus()},"quiet pcInsert");
     proof.append(add,small("只核对是否来自上面的理由。摘录可以缩短，保留连续的原文。"));
     let held="";
     function sync(){
       const visible=controls.result.value==="found";
       if(!visible){if(controls.quote.value)held=controls.quote.value;controls.quote.value=""}
       else if(held&&!controls.quote.value)controls.quote.value=held;
       proof.hidden=!visible;
     }
     sync();controls.result.addEventListener("input",sync);
     const review=example(d);
     body.append(advice(d),answerCard("我的再练首答",d.attempt),choice,proof);
     if(review)body.append(disclosure("看追问的参考图解",review));
     body.append(disclosure("核对两次的题目与作答",comparison(d)),
       field("note","我想记住或追问的一点（选填）","这次哪一步变清楚了？下一次还想试什么？",400),
       small("自评和作答单独保留。找不到依据也能完成核对，不计入成绩。"));
   }
   function draw(value){
     d=value;controls={};dirty=false;conflict=false;
     const head=box("picHead"),copy=box("picCopy"),body=box("picBody pcBody"),tools=box("picTools");
     title.textContent=labels[d.stage];
     copy.append(small((local?"离线体验":"图解指导")+"　/　"+d.skill),title);
     head.append(copy,btn("关闭",()=>leave(),"quiet picClose"));
     dialog.replaceChildren(head,body);
     if(d.stage!=="clock")body.append(steps(d));
     if(local)body.append(small("体验内容只保留在这个页面，刷新后清空。"));
     if(d.paused)body.append(small("这项已收起。确认练法或点「恢复提醒」可以重新放到今日学习。"));
     const editable=["prepare","try","check"].includes(d.stage);
     message("");
     if(d.stage==="prepare")prepare(body);
     if(d.stage==="try")retry(body);
     if(d.stage==="check")check(body);
     if(d.stage==="done"){
       const ref=example(d);
       body.append(payoff(d),advice(d),comparison(d));
       const lab=TinyLab.deck.find(x=>x.lesson.endsWith("/"+d.skill));
       if(lab)body.append(btn("动手试一试 · "+lab.title,()=>TinyLab.open(lab.lesson),"quiet pcLab"));
       if(ref)body.append(ref);
       body.append(disclosure("请指导者再核对一句",share(d,true)));
     }
     if(d.stage==="clock")body.append(p("设备时间早于上次保存。请核对日期和时间，再打开这项练习。"));
     if(d.stage==="wait")body.append(node("strong",time(d.due)+" 起 · 北京时间","picWin"),
       p("到时从「今日学习」进入。先写下判断和理由，再看这次约定的动作。"));
     if(editable){
       if(d.saved)message("已恢复草稿");
       const label={prepare:"确认练法，去再练",try:"保留首答，看建议",check:"保存核对，看变化"};
       const submit=btn(label[d.stage],()=>advance("commit"),"picSubmit pcCommit");
       if(controls.delay){
         const relabel=()=>{submit.textContent=controls.delay.value==="1"?"约 24 小时后再练":label.prepare};
         controls.delay.addEventListener("input",relabel);relabel();
       }
       tools.append(submit,btn(local?"回到原题":"保存并返回",()=>leave(),"quiet picLeave"));
     }else{
       tools.append(btn(local?"回到原题":"完成",()=>leave(),"picReturn"));
       if(!local&&d.stage==="done")tools.append(btn("回看原情境",()=>leave(true),"quiet pcBack"));
     }
     if(!local&&!["done","clock"].includes(d.stage)){
       body.append(btn(d.paused?"恢复提醒":"暂时收起，保留记录",()=>advance("pause"),"quiet pcPause"));
     }
     body.append(msg,tools);dialog.scrollTop=0;title.focus({preventScroll:true});
   }
   dialog.oncancel=e=>{e.preventDefault();leave()};
   window.addEventListener("beforeunload",warn);
   const loading=p("正在取回这次指导…");dialog.replaceChildren(loading);dialog.showModal();
   try{const data=await send("open",{id});if(loading.isConnected)draw(data)}
   catch(e){if(loading.isConnected){await dismiss();throw e}}
 }
 return {open,tasks,home,week,win};
})();
