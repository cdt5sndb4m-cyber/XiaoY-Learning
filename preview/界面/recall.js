"use strict";
const Recall=(()=>{
 const states={unplanned:"待计时",waiting:"等待再讲",due:"待再讲",check:"待核对",done:"已暂停"};
 const titles={unplanned:"从今天开始",waiting:"留点时间再试",due:"凭记忆再讲一次",check:"对照两次说法",done:"回看我的解释"};
 const box=c=>node("div",undefined,c);
 const hint=t=>node("small",t,"rcHint");
 const date=t=>Retention.date(t);
 const duration=t=>{
   const days=Math.floor(t/86400),hours=Math.floor(t/3600)%24,minutes=Math.floor(t/60)%60;
   return [(days?days+" 天":""),(hours?hours+" 小时":""),(minutes?minutes+" 分钟":"")].filter(Boolean).join(" ")||"不足 1 分钟";
 };
 const btn=(text,fn,cls,id)=>{
   const b=action(text,fn);if(id)b.id=id;if(cls)b.className=cls;return b;
 };
 const support=x=>x.peeked!=null?"打开过上次记录"+(x.support==="暂时想不起"?" · 想不起":""):"自报"+x.support;
 let reminder;
 function home(d,featured){
   const desk=$("recallDesk");
   clearTimeout(reminder);desk.replaceChildren();desk.hidden=!d?.total;
   if(desk.hidden)return;
   const copy=box("rcIntro"),title=box("rcLabel"),mark=node("span","","rcClock");
   mark.setAttribute("aria-hidden","true");
   title.append(mark,node("strong","隔天再讲"));
   let line="已保留每一次解释和核对记录。",button="回看记录";
   if(d.due){
     line="有 "+d.due+" 个问题到了再讲时间。先合上笔记，试着用自己的话说出依据。";
     button="开始再讲";
   }else if(d.checks){
     line="有 "+d.checks+" 次解释等待核对。看看这次漏了哪个条件。";button="去核对";
   }else if(d.unplanned){
     line="有 "+d.unplanned+" 条旧复盘没有时间记录，可从今天开始安排。";button="安排再讲";
   }else if(d.upcoming)line="下次再讲　"+date(d.upcoming)+"。届时会先隐藏上次的说法。";
   desk.classList.toggle("rcReady",!!(d.due||d.checks));
   copy.append(title,node("p",line));
   if(featured)desk.hidden=true;
   else desk.append(copy,btn(button,()=>open(),d.due||d.checks?"rcPrimary":"quiet","rcStart"));
   if(d.upcoming){
     const user=currentAccount?.id;
     const ms=Math.max(30000,Math.min(86400000,d.upcoming*1000-Date.now()+1500));
     reminder=setTimeout(async()=>{
       if(currentAccount?.id!==user||!user)return;
       try{const next=await api("/api/dashboard");if(currentAccount?.id===user&&!busy&&!active)renderToday(next)}catch{/* A refresh retries. */}
     },ms);
   }
 }
 function field(root,id,label,el){
   const l=node("label",label);l.htmlFor=id;el.id=id;root.append(l,el);return el;
 }
 function area(root,id,label,placeholder,rows=2,max=1600){
   const el=node("textarea");el.rows=rows;el.maxLength=max;el.placeholder=placeholder;
   return field(root,id,label,el);
 }
 function choose(root,id,label,choices){
   const el=node("select");el.append(new Option("请选择",""));
   for(const v of choices)el.append(new Option(v,v));
   return field(root,id,label,el);
 }
 function schedule(parent,paused=true){
   const el=node("select");
   if(paused)el.append(new Option("请安排下一次",""));
   for(const n of [1,3,7])el.append(new Option(n+" 天后",String(n)));
   if(paused)el.append(new Option("先暂停","0"));
   return field(parent,"rcDays","下次再讲",el);
 }
 function passage(parent,label,text,cls=""){
   const p=box("rcPassage "+cls);
   p.append(node("strong",label),node("p",text));parent.append(p);
 }
 function comparison(x){
   const section=box("rcCompare"),head=box("rcBand"),pair=box("rcPair");
   head.append(node("strong","第 "+x.round+" 次再讲"),node("span","实际间隔 "+duration(x.gap)));
   const earlier=box("rcPrevious"),current=box("rcCurrent");
   earlier.append(node("small",x.basis.origin+"　"+date(x.anchor)),node("h4","上次的说法"),node("p",x.basis.statement));
   current.append(node("small",support(x)+"　"+date(x.submitted)),node("h4","这次的解释"),node("p",x.answer||"这次未写下解释。"));
   pair.append(earlier,current);
   section.append(head,pair);
   const bottom=box("rcFoot");
   passage(bottom,"原核对标准",x.basis.criterion);
   passage(bottom,"上次反馈 · "+x.basis.reviewer,x.basis.feedback);
   section.append(bottom);
   return section;
 }
 function handoff(root,q,x){
   const panel=node("details",undefined,"rcShare"),summary=node("summary","整理给 Dot 或指导老师");
   const preview=node("textarea");preview.id="rcPreview";preview.rows=7;preview.readOnly=true;
   preview.setAttribute("aria-label","复制内容预览");
   const options=box("rcOptions"),status=hint("");status.setAttribute("role","status");
   function option(text){
     const label=node("label"),check=node("input");check.type="checkbox";check.onchange=render;
     label.append(check,document.createTextNode(text));options.append(label);return check;
   }
   const now=option("附上这次解释"),past=option("附上上次说法"),detail=x.checked?option("附上核对和补充"):null;
   function render(){
     const lines=["我的问题",q,"第 "+x.round+" 次再讲，从"+x.basis.origin+"起间隔 "+duration(x.gap)+"，"+support(x)+"。"];
     if(now.checked)lines.push("这次的解释",x.answer||"未写下解释");
     if(past.checked)lines.push("上次的说法",x.basis.statement);
     if(detail?.checked)lines.push(x.reviewer+" 核对（本人记录）",x.outcome,x.detail,"我补充后的说法",x.correction);
     lines.push("请先听我讲，再追问一个遗漏的条件。用反例检查我的理由，先不要公布答案。");
     preview.value=lines.join("\n");status.textContent="";
   }
   const copy=btn("复制预览内容",async()=>{
     try{await navigator.clipboard.writeText(preview.value);status.textContent="已复制，请自行粘贴。"}
     catch{preview.focus();preview.select();status.textContent="已选中文字，请手动复制。"}
   });
   panel.append(summary,options,preview,hint("仅复制预览内的文字，不会自动发送。"),copy,status);
   root.append(panel);render();
 }
 function record(root,q,x){
   root.append(comparison(x));
   const review=box("rcReview");
   review.append(node("strong",x.outcome),hint((x.reviewer==="自己"?"自己核对":"转记 "+x.reviewer+" 的反馈")+"　"+date(x.checked)));
   passage(review,"依据或遗漏",x.detail);passage(review,"补充后的说法",x.correction,"rcFixed");
   root.append(review);handoff(root,q,x);
 }
 async function open(aid=null){
   const dialog=$("recallDialog");
   if(active||busy||dialog.open)return;
   let data,dirty=false,saving=false;
   const leave=()=>!saving&&(!dirty||confirm("放弃这次还没保存的文字吗？"));
   const close=()=>{if(leave())dialog.close()};
   const before=e=>{if(dirty||saving){e.preventDefault();e.returnValue=true}};
   dialog.oncancel=e=>{e.preventDefault();close()};
   dialog.onclose=()=>{
     window.removeEventListener("beforeunload",before);dialog.replaceChildren();
     api("/api/dashboard").then(renderToday).catch(e=>note(e.message,true));
   };
   window.addEventListener("beforeunload",before);
   dialog.replaceChildren(node("p","正在核对再讲时间…","rcWait"));dialog.showModal();
   const read=id=>api("/api/guide/recall/open",{attempt_id:id});
   function paint(message=""){
     dirty=false;
     const d=data,s=d.state,top=box("rcTop"),identity=box("rcIdentity");
     const title=node("h2",titles[s]);title.id="recallTitle";title.tabIndex=-1;
     identity.append(node("small","隔天再讲　/　"+d.skill),title);
     const body=box("rcBody"),status=node("p",message,"rcStatus");status.setAttribute("role","status");
     const warn=t=>{status.classList.add("rcError");status.textContent=t;status.scrollIntoView({block:"nearest"})};
     const mark=()=>{dirty=true;status.classList.remove("rcError");status.textContent="还有修改未保存。"};
     function lock(on){
       saving=on;
       dialog.querySelectorAll("textarea,select,button,input").forEach(el=>el.disabled=on);
     }
     async function navigate(id){
       if(!leave())return;
       try{lock(true);data=await read(id);paint()}catch(e){warn(e.message)}finally{lock(false)}
     }
     async function save(action,values,message){
       if(saving)return;
       try{
         lock(true);
         data=await api("/api/guide/recall",{attempt_id:d.attempt_id,round:d.round,revision:d.revision,action,...values});
         paint(message);
       }catch(e){warn(e.message)}finally{lock(false)}
     }
     top.append(identity);
     if(d.menu.length>1){
       const list=node("select");list.id="rcPicker";list.setAttribute("aria-label","选择再讲问题");
       for(const item of d.menu)list.append(new Option(states[item.state]+" · "+item.skill+" · "+item.label,item.attempt_id));
       list.value=d.attempt_id;list.onchange=()=>{const id=list.value;list.value=d.attempt_id;navigate(id)};
       top.append(list);
     }
     top.append(btn("关闭",close,"quiet","rcClose"));
     function trialEntry(x){
       return Trial.entry(x,async()=>{
         if(!leave())return;
         dialog.close();
         await Trial.open(d.attempt_id,x.round);
       });
     }
     const question=box("rcQuestion");
     question.append(node("span","我的问题"),node("h3",d.question));body.append(question);
     if(s==="due"){
       const grid=box("rcWrite"),left=box("rcLead"),form=box("rcForm");
       left.append(node("small","第 "+d.round+" 次再讲"),node("h3","已经过了 "+duration(d.now-d.anchor)),
         node("p","先合上资料，试着讲给别人听。"));
       const cues=node("ol");
       for(const t of ["你会怎样判断？","哪个条件支持这个判断？","什么情况下结论会改变？"])cues.append(node("li",t));
       left.append(cues);
       const answer=area(form,"rcAnswer","这次，我会这样讲","写出你还记得的部分。说不准的地方也可以标出来。",5);
       answer.value=d.draft;form.oninput=mark;
       const support=choose(form,"rcSupport","这次用了什么帮助",d.peeked?["看过上次记录","暂时想不起"]:["独立解释","得到帮助","看过上次记录","暂时想不起"]);
       support.value=d.draft_support||"";
       if(d.peeked){
         passage(left,"已回看 · 上次的说法",d.basis.statement);
         passage(left,"上次反馈",d.basis.feedback);
         left.append(hint("已记下本次回看。完整复盘也可从「我的追问」进入。"));
       }else{
         const reveal=node("details",undefined,"rcReveal");
         reveal.append(node("summary","先看上次记录"),hint("打开后会记为看过记录。若想不起，也可以选择「暂时想不起」直接提交。"));
         reveal.append(btn("标记回看并展开",async()=>{
           if(answer.value!==d.draft){
             if(!answer.value.trim()){warn("请先保留已存的草稿，或写下现在能想起的部分。");return}
             try{
               lock(true);
               const saved=await api("/api/guide/recall",{attempt_id:d.attempt_id,round:d.round,revision:d.revision,action:"draft",answer:answer.value});
               d.revision=saved.revision;d.draft=saved.draft;
             }catch(e){warn(e.message);return}finally{lock(false)}
           }
           await save("peek",{},"已标记回看，本轮不能再登记为独立解释。");
         },"quiet","rcPeek"));left.append(reveal);
       }
       const tools=box("rcTools");
       tools.append(btn("提交后对照",()=>{
         if(!support.value){warn("请选择这一次是否得到帮助。");return}
         return save("submit",{answer:answer.value,support:support.value},"已保留本次原话。对照两次说法，找出一处具体差别。");
       },"rcPrimary","rcSubmit"),btn("存草稿",()=>save("draft",{answer:answer.value,support:support.value||null},"草稿已保存。下次打开可继续。"),"quiet","rcDraft"));
       form.append(hint("提交后保留原话。完全想不起时可选「暂时想不起」，解释可留空。"),tools);
       grid.append(left,form);body.append(grid);
     }else if(s==="check"){
       const x=d.history[0];
       body.append(comparison(x));
       handoff(body,d.question,x);
       const form=box("rcReviewForm"),choices=box("rcChoices"),a=box(""),b=box(""),c=box("");
       form.append(node("h3","找出一句有依据的话，或补上漏掉的条件"));
       const who=choose(a,"rcWho","谁来核对",["自己","Dot","指导老师"]);
       const outcomes=["漏了关键条件","理由还不清楚","还需要示范"];
       if(x.support!=="暂时想不起")outcomes.unshift("条件和理由都讲清了");
       const outcome=choose(b,"rcOutcome","这次的情况",outcomes);
       const days=schedule(c);choices.append(a,b,c);form.append(choices);
       const tip=hint("先核对，再自己选择下一次间隔。");
       outcome.onchange=()=>{
         const independent=x.support==="独立解释"&&!x.peeked;
         tip.textContent=outcome.value==="条件和理由都讲清了"&&independent?
           "可以隔 3 天或 7 天再试，看看换个例子还能不能讲清。":"下次可以隔 1 天，不看资料先说出关键条件。";
       };
       form.append(tip);
       const fields=box("rcFields"),one=box(""),two=box("");
       const detail=area(one,"rcDetail","具体依据或遗漏","指出原话中的一句，或记下指导者追问的条件。",3,800);
       const correction=area(two,"rcFix","再用一句话讲清楚","把条件和理由连起来，下次再讲时可以对照。",3);
       fields.append(one,two);form.append(fields);
       const tools=box("rcTools");
       tools.append(btn("保存核对和安排",()=>{
         if(!who.value||!outcome.value||!days.value||!detail.value.trim()||!correction.value.trim()){
           warn("请选好来源、结论和间隔，再写下具体依据与补充后的说法。");return
         }
         return save("check",{reviewer:who.value,outcome:outcome.value,days:Number(days.value),detail:detail.value,correction:correction.value},"本轮已保存。");
       },"rcPrimary","rcCheck"));
       form.oninput=mark;
       form.append(tools,hint("由你自查或转记，保存后保留本轮记录。不会改变题库评分和到期复习。"));body.append(form);
     }else{
       const plan=box("rcPlan"),intro=box("rcPlanIntro");
       plan.append(intro);
       if(s==="unplanned"){
         intro.append(node("h3","这份旧复盘没有时间记录"),node("p","从现在开始计时，满 24 小时后再讲。"));
         plan.append(btn("开始计时",()=>save("plan",{},"已从现在开始计时。"),"rcPrimary","rcPlan"));
       }else if(s==="waiting"){
         intro.append(node("small","第 "+d.round+" 次再讲"),node("h3",date(d.due_at)+" 后再试"),
           node("p","距离安排时间还有 "+duration(d.due_at-d.now)+"。到时先凭记忆回答，再对照上次的说法。"));
         plan.append(btn("刷新时间",()=>navigate(d.attempt_id),"quiet","rcRefresh"));
       }else{
         intro.append(node("h3","已暂停，原话和核对记录都会保留"),node("p","想再试一次时，可以重新安排。"));
         const tools=box("rcTools"),wrap=box(""),days=schedule(wrap,false);
         tools.append(wrap,btn("重新安排",()=>save("resume",{days:Number(days.value)},"已重新计时。"),"quiet","rcResume"));
         plan.append(tools);
       }
       body.append(plan);
       const next=d.menu.find(item=>item.attempt_id!==d.attempt_id&&["due","check"].includes(item.state));
       if(next)body.append(btn("继续下一条 · "+next.skill,()=>navigate(next.attempt_id),"rcPrimary","rcNext"));
       if(d.history?.length){
         body.append(trialEntry(d.history[0]));
         record(body,d.question,d.history[0]);
       }
       else body.append(hint("这项安排独立于题库复习。回看原复盘，请从首页进入「我的追问」。"));
     }
     for(const x of d.history?.slice(1)||[]){
       const older=node("details",undefined,"rcOlder");
       older.append(node("summary","第 "+x.round+" 次 · "+date(x.submitted)+" · "+x.outcome),comparison(x));
       passage(older,"具体依据或遗漏 · "+x.reviewer,x.detail);
       passage(older,"补充后的说法",x.correction,"rcFixed");older.append(trialEntry(x));body.append(older);
     }
     body.append(status);dialog.replaceChildren(top,body);dialog.scrollTop=0;title.focus({preventScroll:true});
   }
   try{data=await read(aid);if(dialog.open)paint()}catch(e){dialog.close();throw e}
 }
 return {home,open};
})();
