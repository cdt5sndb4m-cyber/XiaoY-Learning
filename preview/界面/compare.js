"use strict";
const Compare=(()=>{
 let visible=false,sequence=0,chosen=null,scrollToBoard=false;
 const edits=new Map();
 const btn=(name,fn,cls="quiet")=>{const el=action(name,fn);el.className=cls;return el};
 const bit=(tag,cls)=>node(tag,undefined,cls);
 const date=t=>new Date(t*1000).toLocaleString("zh-CN",{timeZone:"Asia/Shanghai",year:"numeric",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false});
 const support=x=>x?.reflection?.support||"未记录";
 const cue=x=>x?.hint?" · 请求过"+Guide.hintLabel(x.hint):x?.hinted?" · 已请求系统提示":"";
 const verdict=x=>x?Guide.result(x):"没有前次作答";
 const link=(x,label)=>btn(label,()=>Daily.evidence(x.attempt_id,x),"quiet proofButton");
 const transferStates={none:"没有直接关联的换题",ready:"可换题检验",draft:"换题还没交卷",missing:"缺少同知识点的配套题",used:"暂时没有未做过的题",blocked:"先处理同一知识点的错题或待批题",changed:"首答顺序或关联已变化",archived:"历史题版，仅供回看",blank:"未作答",passed:"首答正确",failed:"首答失分",pending:"首答待批改"};
 const periods={waiting:"尚未到期",due:"已到期，等待作答",pending:"首答待批改",early:"到期前已开题",offline:"离线回传，时间待核",replaced:"已提前重排",tied:"先后顺序待核",uncertain:"时间待核",correct:"首答正确",wrong:"首答失分",archived:"历史题版"};
 function periodText(p){
   const gap=p.gap==null?"":" · 间隔 "+Retention.gap(p.gap);
   return (p.kind==="transfer"?"换题":"本题")+" · "+periods[p.status]+gap;
 }
 function select(on){
   visible=on;++sequence;
   $("compareView").setAttribute("aria-pressed",String(on));
   $("compareBoard").hidden=!on;
 }
 function open(aid,feedback=false){
   if(active||busy)return;
   chosen=aid;scrollToBoard=feedback?"feedback":"top";Insights.selectCompare();currentPanel="records";view("home");
 }
 async function load(){
   const id=++sequence,board=$("compareBoard");
   board.setAttribute("aria-busy","true");
   board.replaceChildren(node("p","正在核对原卷与后续作答…","muted"));
   try{
     const data=await api("/api/guide/compare",{attempt_id:chosen});
     if(!visible||id!==sequence)return;
     chosen=data.attempt_id||null;
     paint(board,data);
     if(scrollToBoard&&currentPanel==="records"&&!$("home").hidden){
       const form=scrollToBoard==="feedback"&&board.querySelector(".criterionBox");
       if(form)$("criterion_reviewer").focus({preventScroll:true});
       (form||$("recordViews")).scrollIntoView({block:"start"});
     }
     scrollToBoard=false;
   }catch(e){
     if(id===sequence)board.replaceChildren(node("p",e.message,"incorrect"),btn("重载指导记录",()=>{chosen=null;return load()}));
   }finally{if(id===sequence)board.removeAttribute("aria-busy")}
 }
 function attempt(x,label){
   const col=bit("section","contrastPaper"),row=bit("div","contrastLine");
   row.append(node("strong",label));
   if(x)row.append(link(x,"查看原卷"));
   col.append(row);
   if(!x){
     col.append(node("p","这次练习没有关联的前次作答，可用作今后的起点。","muted"));return col;
   }
   col.dataset.state=x.status;
   const mark=bit("div","contrastMark");
   mark.append(node("strong",verdict(x)),node("span",support(x)==="未记录"?(x.hint?"未填写自评":"帮助情况未记录"):"自报 · "+support(x)));
   col.append(node("small",date(x.submitted)+" · v"+x.version),mark,node("p",x.prompt,"contrastQuestion"),
      node("p","作答　"+display(x.response,x),"contrastAnswer"),
      node("p",x.reasoning?"“"+x.reasoning+"”":"未记录交卷前的判断依据。","contrastReason"));
   if(x.hint){
     const more=bit("details","cueCompare");
     more.append(node("summary","请求过"+Guide.hintLabel(x.hint)+" · 查看之前的尝试"),
       node("p","原作答　"+display(x.hint.response,x)),node("p","原依据　"+(x.hint.reasoning||"未记录")),
       node("small",x.hint.cue));
     col.append(more);
   }
   Confidence.label(col,x);
   if(x.reflection)col.append(node("small","自评 · "+x.reflection.focus));
   if(x.feedback)col.append(node("p","简答评语　"+x.feedback));
   return col;
 }
 function followup(d){
   const strip=bit("div","compareChecks"),transfer=d.transfer;
   const part=(title,kind)=>{
     const s=bit("section","followCard "+kind);s.append(node("strong",title));strip.append(s);return s;
   };
   const trial=part("换个情境还会吗","transferProof");
   trial.dataset.state=transfer.state;
   const marker=transferStates[transfer.state];
   trial.append(node("p",marker+(transfer.same?" · 即本次练习":"")+cue(transfer.answer),"followLabel"));
   if(transfer.answer){
     const x=transfer.answer;
     trial.append(node("small",x.prompt),link(x,"查看换题答卷"));
   }else trial.append(node("small","只看从本次订正发起的配套题，重复作答不改首答。"));
   const later=part("过一段时间还记得吗","delayProof");
   if(!d.reviews.length)later.append(node("p","尚无关联的复习计划","followLabel"),node("small","对最近的已评分作答评价回忆难度后，可安排下次复习。"));
   for(const p of d.reviews){
     later.append(node("p",periodText(p),"followLabel"));
     const info=p.support&&p.support!=="未记录"?" · 自报"+p.support:"";
     later.append(node("small","计划 "+date(p.due_at)+info+cue(p)));
     if(p.answer)later.append(link(p.answer,"查看到期答卷"));
     if(p.ties)p.ties.forEach((x,i)=>later.append(link(x,"答卷 "+(i+1))));
   }
   return strip;
 }
 function question(d){
   const x=d.practice;
   if(d.archived)return "题目已换版。这份记录保留原题和当时的标准，请用当前版本重新核验。";
   if(d.order_uncertain)return "两次交卷的先后顺序无法确认，先核对两份答卷。";
   if(x.status==="pending")return "先等老师批改。自评不会改变简答成绩。";
   if(x.status==="blank")return "这次没有作答，先独立试一道题，再核对思路。";
   const follow=d.followups.find(row=>row.revision===d.check?.revision&&row.answer);
   if(follow?.answer.status==="correct"){
     if(follow.hinted)return "再练时请求了提示。换个例子，不看提示能否说出第一步？";
     if(follow.support==="独立完成")return "这次再练已答对，也记录了独立完成。换一个没练过的例子，哪条规则仍然适用？";
     if(follow.support==="未记录")return "再练已答对，但还不知道用了多少帮助。先回看这次作答，核对当时有没有看提示。";
     return "借助提示后已答对。下一次先不看提示，自己写出关键的一步。";
   }
   if(follow?.answer.status==="wrong")return "按反馈再练仍有失分。请找到最先偏离要求的一步，只针对这一步练习。";
   if(follow?.answer.status==="pending")return "按反馈再练的简答还在等待批改，先保留当时的判断依据。";
   if(d.transfer.state==="failed")return "换题首答失分。原来的规则用在新题的哪一步？请举一个不满足条件的例子。";
   if(d.reviews.some(p=>p.status==="wrong"))return "到期首答失分。试着不看答案复述关键一步，再核对漏掉的条件。";
   if(x.status==="wrong")return "从第一个没有依据的步骤开始，说说还缺哪条信息。";
   if(x.hint)return "先收起提示，试着自己重建刚才的判断依据。在哪一步仍然需要帮助？";
   if(["看过提示","对照示范"].includes(support(x)))return "这次借助了提示或示范。收起提示后，还能独立讲清依据吗？";
   if(x.reflection?.focus==="解释不清")return "试着给一个不满足条件的反例，解释为什么要排除它。";
   if(d.transfer.state==="ready")return "试着把同一条规则用在另一道题上，再比较哪一步发生了变化。";
   return "请用新例子讲清关键依据，再和指导者一起核对是否达到标准。";
 }
 function digest(d){
   const rows=["本轮指导对照 · "+date(d.practice.submitted)];
   for(const [label,x] of [["指导前",d.before],["本次",d.practice]]){
     if(x)rows.push(label+"："+verdict(x)+"。完成方式（自报）："+support(x)+cue(x)+"。");
   }
   rows.push("换题："+transferStates[d.transfer.state]+cue(d.transfer.answer)+(d.transfer.same?"（即本次）":""));
   for(const p of d.reviews)rows.push("到期复习："+periodText(p)+cue(p)+(p.support?"。完成方式（自报）："+p.support:""));
   if(!d.reviews.length)rows.push("尚无关联的复习计划。");
   const retests=d.followups.filter(f=>f.answer&&f.revision===d.check?.revision);
   if(retests.length){
     const latest=retests[0];
     rows.push("按当前反馈再练 "+retests.length+" 次，最近一次："+verdict(latest.answer)+"。完成方式（自报）："+latest.support+cue(latest)+"。");
   }
   if(d.order_uncertain)rows.push("交卷顺序待核对。");
   rows.push("请对照这次的标准，先问我一个能验证理解的问题。");
   return rows.join("\n");
 }
 function handoff(d,check=null){
   const x=check&&d.transfer.state==="failed"?d.transfer.answer:d.practice;
   const mentor=check?.reviewer==="本人"?"自主练习":check?.reviewer;
   const context={summary:digest(d)+(x===d.practice?"":"\n原验收标准："+d.criterion),mentor,task:check?.next_task,criterion:d.criterion};
   if(check)context.followup={attempt_id:d.attempt_id,revision:check.revision};
   return Guide.open({question_id:x.question_id,version:x.version,report_id:x.attempt_id},context);
 }
 function linked(d){
   const box=bit("div","followList");
   box.append(node("h3","按反馈再练"),node("small","只列从这条反馈带入的练习。原题订正后，换题首答仍保留。"));
   for(const row of d.followups){
     const item=bit("div","followItem"),x=row.answer,copy=bit("div","followCopy");
     const name=row.revision===d.check.revision?"当前反馈":"较早的反馈";
     copy.append(node("small",name+" · 第 "+row.revision+" 版"),node("p",row.task));
     if(x){
       const how=row.support==="未记录"?"帮助情况未记录":"自报 · "+row.support;
       copy.append(node("strong",verdict(x)+"　"+how+cue(row)),node("small",date(x.submitted)));
       item.append(copy,btn("看这次对照",()=>open(x.attempt_id),"quiet openChild"));
     }else{
       copy.append(node("strong","练习尚未交卷，可从今日学习继续。"));item.append(copy);
     }
     box.append(item);
   }
   return box;
 }
 function record(d,mentor){
   const aid=d.attempt_id,box=bit("section","criterionBox");
   box.append(node("h3","对照标准，记下反馈"),node("small","由你填写或转记。核对结论不参与评分，也不会改变复习时间。"));
   const grid=bit("div","criterionFields"),tools=bit("div","contrastTools");
   const saved=d.check,changes=edits.get(aid);
   let rev=changes?.revision??saved?.revision??0;
   const fields={};
   function field(key,title,options,placeholder){
     const wrap=bit("div","criterionField"),el=node(options?"select":"textarea");
     el.id="criterion_"+key;fields[key]=el;
     const label=node("label",title);label.htmlFor=el.id;
     if(options)for(const [val,txt] of options)el.append(new Option(txt,val));
     else{el.maxLength=1000;el.rows=3;el.placeholder=placeholder}
     el.value=changes?.[key]??saved?.[key]??(key==="reviewer"?(mentor==="自主练习"?"本人":mentor):"");
     wrap.append(label,el);grid.append(wrap);
     el.addEventListener(options?"change":"input",modified);
   }
   const status=node("p","","checkStatus");status.setAttribute("role","status");
   const current=()=>({attempt_id:aid,revision:rev,...Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.value]))});
   function modified(){
     edits.set(aid,current());status.textContent="尚未保存，离开此页面前请保存核对。";
   }
   field("reviewer","反馈来源",[["Dot","Dot（本人转记）"],["指导老师","指导老师（本人转记）"],["本人","本人复盘"]]);
   field("verdict","对照标准的结论",[["","请选择"],...["还没做到","提示后做到","能独立做到","证据不足"].map(v=>[v,v])]);
   field("note","具体表现",null,"例：能复述定义，换个情境时还会漏掉关键条件。");
   field("next_task","下次怎么练（可选）",null,"例：先画两种摆法，再解释它们的不同。");
   const announce=c=>{status.textContent="已保存 · "+date(c.updated)+" · "+c.verdict};
   if(changes)status.textContent="本页有未保存的改动。";
   else if(saved)announce(saved);
   async function save(){
     if(fields.note.disabled)return false;
     if(!fields.verdict.value||!fields.note.value.trim()){
       status.textContent="请选择结论并写下具体表现。";
       (fields.verdict.value?fields.note:fields.verdict).focus();return false;
     }
     const payload=current();
     Object.values(fields).forEach(el=>el.disabled=true);
     try{
       const result=await api("/api/guide/check",payload);
       rev=result.revision;edits.delete(aid);d.check=result;
       for(const [key,input] of Object.entries(fields))input.value=result[key];
       announce(result);
       if(d.followups.length&&box.isConnected)$("compareBoard").querySelector(".followList")?.replaceWith(linked(d));
       const sel=$("contrastPick");
       if(sel?.value===aid){
         const option=sel.selectedOptions[0];
         if(!option.text.endsWith(" · 已核对"))option.text+=" · 已核对";
       }
       return true;
     }catch(e){
       status.textContent=e.message;
       if(e.status===409&&!tools.querySelector(".reloadCheck")){
         tools.append(btn("放弃本页修改并重载",()=>{
           if(confirm("重新载入会放弃本页未保存的核对记录，确定继续？")){edits.delete(aid);return load()}
         },"quiet reloadCheck"));
       }
       return false;
     }finally{Object.values(fields).forEach(el=>el.disabled=false)}
   }
   tools.append(btn("保存核对",save,"saveCheck"));
   if(!d.archived)tools.append(btn("保存并带入下次练习",async()=>{
     if(!fields.next_task.value.trim()){status.textContent="请先写下次要练的具体动作。";fields.next_task.focus();return}
     if(await save()&&visible&&aid===chosen&&currentPanel==="records"&&box.isConnected&&!$("home").hidden)await handoff(d,d.check);
   },"quiet useCheck"));
   if(d.before&&d.menu.some(x=>x.attempt_id===aid&&x.step==="calibrate"))tools.append(btn("回看两次判断",async()=>{
     if(edits.has(aid)&&!await save())return;
     await Confidence.open({attempt_id:d.before.attempt_id,question_id:d.before.question_id,version:d.before.version});
   },"quiet backToConfidence"));
   if(d.transfer_source)tools.append(btn("回看三次作答",async()=>{
     if(edits.has(aid)&&!await save())return;
     await Transfer.open(d.transfer_source);
   },"quiet backToTransfer"));
   if(d.trial)tools.append(btn("回看再讲与首答",async()=>{
     if(edits.has(aid)&&!await save())return;
     await Trial.open(d.trial.attempt_id,d.trial.round);
   },"quiet backToTrial"));
   box.append(grid,tools,status);
   return box;
 }
 function paint(board,d){
   const head=bit("div","contrastTitle"),title=node("h2","指导前后");
   head.append(title,btn("刷新",load));board.replaceChildren(head);
   if(!d.menu.length){
     board.append(node("p","提交一次指导练习后，就能在这里对照判断依据、换题首答与到期复习。","muted"),
       btn("请教与训练",()=>Guide.open(),"guideMain"));return;
   }
   const picker=node("select");picker.id="contrastPick";picker.setAttribute("aria-label","选择已提交的指导练习");
   for(const [i,item] of d.menu.entries()){
     const label="第 "+(d.menu.length-i)+" 次 · "+date(item.submitted)+" · "+item.course+" / "+item.chapter+" / "+item.skill+
       " · "+Guide.steps[item.step]+" · "+item.mentor+(item.checked?" · 已核对":"");
     picker.append(new Option(label,item.attempt_id));
   }
   picker.value=d.attempt_id;
   picker.onchange=()=>{chosen=picker.value;load()};
   const selected=d.menu.find(x=>x.attempt_id===d.attempt_id);
   const goal=bit("div","contrastGoal");
   goal.append(node("small","验收标准　·　"+selected.mentor+"  /  "+Guide.steps[selected.step]+"  /  "+selected.skill),
     node("h3",d.criterion),node("p","练习要求　"+d.task));
   const pair=bit("div","contrastPair");
   pair.append(attempt(d.before,"指导前"),attempt(d.practice,"本次练习"));
   const ask=bit("div","contrastAsk"),text=bit("div","contrastHint");
   text.append(node("strong",d.archived?"历史题版":"下一次追问"),node("p",question(d)));ask.append(text);
   ask.append(btn("我的追问",()=>Inquiry.open(d.attempt_id),"quiet openInquiry"));
   if(!d.archived&&d.practice.status!=="blank")ask.append(btn("带着对照请教",()=>handoff(d),"askCompare"));
   board.append(picker);
   if(d.parent)board.append(btn("回看上次指导 · 依据第 "+d.parent.check_revision+" 版反馈",()=>open(d.parent.anchor_id),"quiet openParent"));
   board.append(goal,pair,followup(d),ask);
   if(d.followups.length)board.append(linked(d));
   if(!["pending","blank"].includes(d.practice.status))board.append(record(d,selected.mentor));
   const details=bit("details","contrastRules");
   details.append(node("summary","这里比较的是哪些作答？"),
     node("p","指导前取开题时关联的答卷。本次练习可能是另一道题，分数不直接相减。只列出从本次订正发起的换题或作为换题的本次练习，以及直接由这些答卷评价后安排的复习。间隔从上次交卷算到本次开题。"),
     node("p","完成方式来自本人自报，系统提示按实际请求另记。没有请求记录也无法证明独立完成。提前开题、待批、离线或时间不清的首答单独显示。一次变化不能确定是指导带来的。"));
   board.append(details);
 }
 return {select,open,load,showing:()=>visible};
})();
