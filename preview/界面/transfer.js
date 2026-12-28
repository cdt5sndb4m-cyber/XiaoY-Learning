"use strict";
const Transfer=(()=>{
 const phases=["新题首答","同题复练","隔天换题"];
 const status={
   offer:"约一次隔天换题",waiting:"已约好，先放一放",ready:"到时间了，试一道新题",draft:"继续未完成的新题",
   retell:"先完成再讲",correct:"新题答对了",wrong:"新情境里还有一步要练",pending:"等待老师批改",blank:"这次没有作答",
   used:"需要补充未见过的题",missing:"还缺同知识点的题",changed:"首答顺序待核对",archived:"题目已换版",
   clock:"请检查设备时间",unsettled:"还有作答待核对",correct_first:"先订正这个知识点的错题",retry_first:"先完成同题复练",blank_source:"复练没有有效答案"
 };
 const box=cls=>node("div",undefined,cls);
 const btn=(label,fn,cls="quiet")=>{const b=action(label,fn);b.className=cls;return b};
 const when=t=>new Date(t*1000).toLocaleString("zh-CN",{timeZone:"Asia/Shanghai",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false});
 const text=(s,cls="txNote")=>node("p",s,cls);
 const help=x=>[x.hint?"请求过系统提示":"未请求系统提示",x.reflection?.support&&x.reflection.support!=="未记录"?"自报"+x.reflection.support:""].filter(Boolean).join(" · ");
 const apiCall=(op,p)=>api("/api/transfer/"+op,p);
 let timer;
 function row(d){
   const area=box("txEntry"),copy=box("txIntro");
   copy.append(node("small","隔天换题"+(d.skill?"　/　"+d.skill:"")),node("strong",status[d.state]));
   if(d.state==="waiting")copy.append(text(when(d.due)+" 开始 · 北京时间"));
   area.dataset.state=d.state;
   const label=d.submitted?"看三次作答":d.state==="ready"?"去换题":d.state==="draft"?"继续作答":"查看安排";
   area.append(copy,btn(label,()=>open(d.practice_id),"txOpen"));return area;
 }
 function home(list=[]){
   clearTimeout(timer);
   const root=$("transferDesk");root.replaceChildren();root.hidden=!list.length;
   if(!list.length)return;
   root.append(row(list[0]));
   if(list.length>1){
     const more=node("details");more.append(node("summary","其余 "+(list.length-1)+" 项安排与记录"));
     list.slice(1).forEach(x=>more.append(row(x)));root.append(more);
   }
   const delays=list.filter(x=>x.state==="waiting").map(x=>(x.due-x.now)*1000);
   if(delays.length){
     const user=currentAccount?.id;
     timer=setTimeout(async()=>{
       if(!user||user!==currentAccount?.id)return;
       try{const d=await api("/api/dashboard");if(currentAccount?.id===user)home(d.transfers)}catch{/* Recheck on next visit. */}
     },Math.max(1500,Math.min(...delays)+500));
   }
 }
 function week(panel,list=[]){list.forEach(x=>panel.append(row(x)))}
 function entry(parent,x){
   if(x.transfer)parent.append(row(x.transfer));
   else if(x.ordered&&x.after.status==="correct"){
     const area=box("txEntry");
     area.append(node("strong","过几天，还能把方法用到别处吗？"),btn("约一次隔天换题",()=>open(x.practice_id),"txOffer"));
     parent.append(area);
   }
 }
 function result(parent,r,ready){
   if(!r.transfer&&(!r.items[0].score||r.items[0].score!==r.items[0].points))return;
   const banner=box("txEntry");
   banner.append(node("strong",r.transfer?"把这次的判断和前两次放在一起看。":"给自己留一道不同情境的题。"),
     btn(r.transfer?"对照三次作答":"约一次隔天换题",async()=>{
       if(await ready())await open(r.transfer||r.attempt_id);
     },r.transfer?"txProof":"txOffer"));
   parent.append(banner);
 }
 function preview(root,title,make,options=[]){
   const block=node("details",undefined,"txShare"),area=node("textarea"),flags=box("txFlags");
   const note=node("small","只复制预览内容，请自行决定是否发送。");
   area.readOnly=true;area.rows=6;area.setAttribute("aria-label",title+"预览");
   const inputs=options.map(label=>{
     const l=node("label"),el=node("input");el.type="checkbox";l.append(el,document.createTextNode(label));flags.append(l);return el;
   });
   function refresh(){area.value=make(...inputs.map(x=>x.checked));note.textContent="请先检查预览，再自行复制给对方。"}
   flags.onchange=refresh;refresh();
   block.append(node("summary",title),flags,area,btn("复制预览",async()=>{
     try{await navigator.clipboard.writeText(area.value);note.textContent="已复制，尚未发送。"}
     catch{area.focus();area.select();note.textContent="请手动复制选中的内容。"}
   }),note);root.append(block);
 }
 function supply(root,d){
   const issue=d.supply||d.state;
   if(!["used","missing","correct_first","unsettled"].includes(issue))return;
   const area=box("txSupply");area.append(node("strong",status[issue]));
   if(["used","missing"].includes(issue)){
     area.append(text("现有题库还不能开出合适的新题。补题后可重新检查。"));
     preview(area,"给内容管理员的补题需求",()=>[
       "请为「"+d.course+" / "+d.chapter+" / "+d.skill+"」补充一道题。","请保留这个知识点，换一种场景和问法，避免简单替换数字。",
       "请提供题干、答案及判断依据，简答题请附评分标准。可先检查「隔天换题补充题」是否已导入。"
     ].join("\n"));
   }else area.append(text("回到学习记录处理后，再打开这里。"));
   root.append(area);
 }
 function guidance(d){
   const x=d.samples[2],verdict=d.check?.verdict;
   if(["changed","archived","clock"].includes(d.state))return "顺序或题版无法确认。三份记录仅供回看。";
   if(d.state==="blank")return "这次没有提交答案，保留空答记录。暂时没有依据判断能否迁移。";
   if(d.state==="pending")return "等待老师批改后，再对照约定的条件。";
   if(d.state==="wrong")return "指出新题里改变的一个条件。它影响了哪一步？可以请指导者只追问这一步。";
   if(x.hint||["看过提示","对照示范"].includes(x.reflection?.support)||verdict==="提示后做到")
     return "这次答对了。先说说获得帮助之前做到了哪一步，再试着独立解释剩下的判断。";
   if(!x.reasoning.trim()||["还没做到","证据不足"].includes(verdict))
     return "答对了。请用一句话解释新题里哪个条件决定了答案，再请指导者核对。";
   return "这次答对并写下了依据。对照三次思路，指出变了什么、哪条判断仍然适用。";
 }
 function figure(q,parent){
   if((q.id||q.question_id)!=="yxwide.tile"||q.version!==1||!q.prompt.startsWith("湿地图上，甲、乙、丙、丁全在湿地内，戊有四分之三在内，己有四分之一在内。"))return;
   const map=node("figure",undefined,"txMap"),grid=box("txMapGrid");
   grid.setAttribute("aria-hidden","true");
   for(const label of "甲乙戊丙丁己"){
     const cell=node("div",undefined,"txSquare");
     cell.append(node("span",label));grid.append(cell);
   }
   map.append(grid,node("figcaption","斜纹表示湿地，细线表示网格边界。"));
   parent.append(map);
 }
 function proof(root,d,close){
   const grid=box("txGrid"),goal=box("txGoal");
   goal.append(node("small",d.mentor+" · 约定的检查标准"),node("strong",d.criterion));
   d.samples.forEach((x,i)=>{
     const card=box("txCard"),label=box("txLabel"),score=node("strong",Guide.result(x),"txScore");
     label.append(node("b","0"+(i+1)),node("strong",phases[i]));
     card.dataset.state=x.status;
     card.append(label,node("small",when(x.submitted)),text(x.prompt,"txPrompt"),score,
       node("small","我的作答"),text(display(x.response,x),"txResponse"),node("small","判断依据"),
       text(x.reasoning||"未填写","txResponse"),text(help(x)));
     Confidence.label(card,x);
     if(x.question_id==="yxwide.tile"){
       const more=node("details");figure(x,more);
       if(more.children.length){more.prepend(node("summary","展开湿地图"));card.append(more)}
     }
     if(x.hint){
       const more=node("details");more.append(node("summary","看提示前的尝试"),
         text(display(x.hint.response,x)),text(x.hint.reasoning||"未填写依据"));card.append(more);
     }
     if(x.feedback)card.append(text("批改意见 · "+x.feedback));
     grid.append(card);
   });
   const recap=box("txRecap"),tools=box("txTools");
   recap.append(node("strong","一起核对"),text(guidance(d),"txQuestion"));
   if(d.check){
     const c=d.check;
     recap.append(node("strong",(c.reviewer==="本人"?"本人核对":"转记 "+c.reviewer+" 的反馈")+" · "+c.verdict),text(c.note));
     if(c.next_task)recap.append(text("下次练习 · "+c.next_task));
   }
   const current=d.samples[2];
   if(["correct","wrong"].includes(d.state))tools.append(btn(d.check?"回看指导核对":"记录指导反馈",()=>{
     if(close())Compare.open(d.attempt_id,true);
   },"txCheck"));
   tools.append(btn("看完整答卷",()=>{if(close())return Daily.evidence(d.attempt_id,current)}));
   recap.append(tools);root.append(goal,grid,recap);
   const jumps=box("txJumps");
   d.samples.forEach((x,i)=>{
     const card=grid.children[i];card.tabIndex=-1;
     const jump=btn(phases[i],()=>{
       card.focus({preventScroll:true});card.scrollIntoView({block:"start"});
     },"txJump");
     jump.append(node("small",x.status==="blank"?"空答":x.status==="pending"?"待批改":x.score+" / "+x.points+" 分"));
     jumps.append(jump);
   });
   root.insertBefore(jumps,grid);
   preview(root,"带给 Dot 或指导老师", (rule,work)=>{
     const lines=[d.skill+" · 从约定到开题间隔 "+Retention.gap(d.gap),"本次记录 · "+status[d.state]];
     if(rule)lines.push("约定条件",d.criterion);
     d.samples.forEach((x,i)=>{
       lines.push(phases[i]+" · "+Guide.result(x)+" · "+help(x));
       if(work)lines.push(x.prompt,"我的答案　"+display(x.response,x),"我的依据　"+(x.reasoning||"未填写"));
     });
     lines.push("请先问我新情境里改变了什么，再听我解释仍然适用的条件。请给一个具体的改进建议。");
     return lines.join("\n");
   },["附上约定条件","附上三次题目、作答和理由"]);
 }
 async function open(aid){
   const dialog=$("transferDialog"),key={practice_id:aid};
   if(active||busy||dialog.open)return;
   let dirty=false,saving=false,updated=false;
   const close=()=>{
     if(saving||dirty&&!confirm("还没保存这次约定，确定离开吗？"))return false;
     dialog.close();return true;
   };
   const before=e=>{if(dirty||saving){e.preventDefault();e.returnValue=true}};
   window.addEventListener("beforeunload",before);
   dialog.oncancel=e=>{e.preventDefault();close()};
   dialog.onclose=()=>{
     window.removeEventListener("beforeunload",before);dialog.replaceChildren();
     if(updated&&!active)api("/api/dashboard").then(d=>{
       renderToday(d);
       if(currentPanel==="records"&&!$("home").hidden&&!Compare.showing())Daily.week();
     }).catch(e=>note(e.message,true));
   };
   dialog.replaceChildren(text("正在核对作答和题库…"));dialog.showModal();
   const paint=d=>{
     if(!dialog.open)return;
     const header=box("txTop"),copy=box("txIntro"),body=box("txBody"),tools=box("txTools");
     const title=node("h2",d.samples?"三次作答，方法用上了吗？":status[d.state]);
     title.id="txTitle";title.tabIndex=-1;
     copy.append(node("small",["隔天换题",d.skill,d.samples?"间隔 "+Retention.gap(d.gap):""].filter(Boolean).join("　/　")),title);
     header.append(copy,btn("关闭",close,"quiet txClose"));
     const msg=text("","txStatus");msg.setAttribute("role","status");
     dialog.replaceChildren(header,body);
     async function run(op,data){
       if(saving||busy||active)return;
       saving=busy=true;
       body.querySelectorAll("input,textarea,button,select").forEach(x=>x.disabled=true);
       try{
         const result=await apiCall(op,{...key,...data});
         updated=true;dirty=false;
         if(op==="start"){dialog.close();showQuiz(result);return}
         paint(op==="cancel"?await apiCall("open",key):result);
       }catch(e){msg.textContent=e.message}
       finally{busy=saving=false;body.querySelectorAll("input,textarea,button,select").forEach(x=>x.disabled=false)}
     }
     if(d.samples)proof(body,d,close);
     else if(d.state==="offer"){
       const goal=box("txGoal"),form=box("txForm"),who=node("select"),days=node("select"),rule=node("textarea");
       goal.append(node("small","上次复练的验收标准"),node("strong",d.previous));
       const add=(name,id,el)=>{
         const label=node("label",name),wrap=box("txField");label.htmlFor=el.id=id;wrap.append(label,el);form.append(wrap);
       };
       for(const s of ["","自主练习","Dot","指导老师"])who.append(new Option(s||"请选择来源",s));
       for(const n of [1,3,7])days.append(new Option(n+" 天后",n));days.value="3";
       rule.rows=3;rule.maxLength=600;rule.placeholder="例如，换了图形，仍能说明哪些部分符合计数条件。";
       add("和谁约定","txMentor",who);add("从保存时开始计时","txDays",days);add("换了情境，还要检查什么？","txRule",rule);
       form.oninput=form.onchange=()=>{dirty=true;msg.textContent=""};
       tools.append(btn("保存换题约定",()=>{
         if(!who.value||!rule.value.trim()){msg.textContent="请选择来源，并写下要核对的条件。";(!who.value?who:rule).focus();return}
         return run("plan",{mentor:who.value,days:Number(days.value),criterion:rule.value.trim()});
       },"txPlan"));
       body.append(goal,form,text("先记下要检查的条件。作答时收起这句话，等交卷后再一起核对。"),tools);
       supply(body,d);
     }else if(d.state==="retell"){
       body.append(text("先凭记忆讲一遍。提交后再回来打开换题安排。","txQuestion"));
       tools.append(btn("先去再讲",()=>{if(close())return Recall.open(d.origin)},"txRetell"));body.append(tools);
     }else{
       if(d.due){
         const dates=box("txDates");
         for(const [label,t] of [["保存约定",d.created],["可以开题",d.due]]){
           const item=box("txDate");item.append(node("small",label),node("strong",when(t)));dates.append(item);
         }
         body.append(dates,text("北京时间 · "+d.mentor+" · "+Retention.gap(d.due-d.created)+" 后换题"));
       }
       const cmd={token:d.token};
       if(d.state==="waiting")body.append(text("到时间后从「今日学习」打开。开题时再选没见过的题，暂时收起检查标准。","txQuestion"));
       if(["ready","draft"].includes(d.state)){
         body.append(text("先自己尝试，再说明用了哪条条件。请求提示会留有记录。","txQuestion"));
         tools.append(btn(d.state==="draft"?"继续作答":"开始隔天换题",()=>run("start",cmd),"txStart"));
       }
       supply(body,d);
       if(d.token&&!d.attempt_id)tools.append(btn("取消约定",()=>{if(confirm("取消这次约定？原有答卷都会保留。"))return run("cancel",cmd)},"quiet txCancel"));
       tools.append(btn("重新检查",async()=>paint(await apiCall("open",key)),"quiet txRefresh"));
       body.append(tools);
     }
     body.append(msg);title.focus({preventScroll:true});dialog.scrollTop=0;
   };
   try{paint(await apiCall("open",key))}catch(e){dialog.close();throw e}
 }
 return {open,home,week,entry,result,figure};
})();
