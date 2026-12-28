"use strict";
const Retention=(()=>{
 let visible=false,revision=0,course="",filter="all",limit=8;
 const statuses={unrated:"未安排下次",waiting:"未到期",due:"到期可练",pending:"待批改",archived:"历史版",
    tied:"顺序待核",early:"提前开题",offline:"离线回传",uncertain:"时间待核",replaced:"已提前重排",
    correct:"首答正确",wrong:"首答失分"};
 const date=t=>new Date(t*1000).toLocaleString("zh-CN",{timeZone:"Asia/Shanghai",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false});
 const gap=t=>t>=86400?Math.floor(t/86400)+" 天":t>=3600?Math.floor(t/3600)+" 小时":t>=60?Math.floor(t/60)+" 分钟":"不足 1 分钟";
 const btn=(label,fn,style="quiet")=>{const b=action(label,fn);b.className=style;return b};
 const proof=(label,x)=>{
   const b=btn(label,()=>Daily.evidence(x.attempt_id,x),"quiet proofLink");
   b.title=date(x.submitted);return b;
 };
 function select(value){
   visible=value;revision++;
   $("retentionView").setAttribute("aria-pressed",String(value));
   $("retentionBoard").hidden=!value;
 }
 async function load(){
   const panel=$("retentionBoard"),id=++revision;
   panel.setAttribute("aria-busy","true");
   if(!panel.children.length)panel.append(node("p","正在核对复习计划与答卷…","muted"));
   try{
     const d=await api("/api/retention");
     if(!visible||id!==revision)return;
     if(currentPanel==="records"&&!$("home").hidden)renderDashboard(d.dashboard);
     paint(panel,d);
   }catch(e){
     if(id===revision)panel.replaceChildren(node("p",e.message,"incorrect"),btn("重新加载",load));
   }finally{if(id===revision)panel.removeAttribute("aria-busy")}
 }
 async function start(row){
   if(active||busy)return;
   busy=true;
   try{
     const data=await api("/api/retention/start",{question_id:row.question_id,version:row.version,
       attempt_id:row.latest.attempt_id,plan_id:row.plan_id,due_at:row.due_at});
     showQuiz(data);note(data.reused?"继续这份到期后打开的练习。":"先不看笔记，试着想出答案和理由。");
   }catch(e){
     if(e.status===409)await load();note(e.message,true);
   }finally{busy=false}
 }
 function period(p){
   const div=node("div",undefined,"reviewPeriod");
   div.dataset.state=p.status;
   const plan=node("div");
   plan.append(proof(date(p.rated_at)+" 评价",p.source),node("small","计划 "+date(p.due_at)));
   const evidence=node("div"),label=statuses[p.status];
   if(p.answer){
     const a=p.answer;
     evidence.append(proof(date(a.submitted)+" · "+label,a));
     if(p.hinted)evidence.append(node("small","已请求系统提示"));
     if(p.support&&p.support!=="未记录")evidence.append(node("small","自报 · "+p.support));
     if(p.gap!=null)evidence.append(node("small","间隔 "+gap(p.gap)+(a.score==null?"":" · "+a.score+"/"+a.points+" 分")));
   }else if(p.ties){
     evidence.append(node("small",label));
     p.ties.forEach((x,i)=>evidence.append(proof("答卷 "+(i+1),x)));
   }else evidence.append(node("small",label));
   div.append(plan,evidence);
   return div;
 }
 function trace(t){
   const strip=node("div",undefined,"proofStrip");
   strip.append(proof("原错题",t.mistake),node("span","→"),proof("原题订正",t.correction));
   if(t.application){
     const state={passed:"答对",failed:"失分",pending:"待批",blank:"未答"};
     strip.append(node("span","→"),proof("换题首答 · "+state[t.application.status]+(t.application.hinted?" · 已请求提示":""),t.application));
   }
   return strip;
 }
 function card(row){
   const section=node("article",undefined,"memoryRow"),header=node("div",undefined,"memoryHead");
   section.dataset.state=row.status;
   const copy=node("div"),tag=node("span",statuses[row.status],"memoryTag");
   copy.append(tag,node("small",row.course+" / "+row.skill+" · v"+row.version,"muted"),node("h3",row.prompt));
   const controls=node("div",undefined,"memoryActions");
   if(row.status==="due")controls.append(btn(row.resume?"继续此题":"复习这道题",()=>start(row),"dueStart"));
   if(row.status!=="archived"&&row.status!=="tied")controls.append(btn("请教与训练",()=>Guide.open(row),"quiet askGuide"));
   if(row.status!=="tied")controls.append(proof(row.status==="unrated"?"查看答卷并评价":"最近答卷",row.latest));
   header.append(copy,controls);section.append(header);
   if(row.timeline)section.append(trace(row.timeline));
   const archive=row.status==="archived";
   const periods=row.periods.map(p=>archive&&["waiting","due"].includes(p.status)?{...p,status:"archived"}:p);
   if(periods.length){
     section.append(period(periods[0]));
     if(periods.length>1){
       const rest=node("details");
       rest.append(node("summary","查看更早的 "+(periods.length-1)+" 轮复习"));
       periods.slice(1).forEach(p=>rest.append(period(p)));section.append(rest);
     }
   }else section.append(node("small",archive?"保留旧题版的答卷。":"没有复习计划。对已评分的最近作答评价回忆难度后，才会生成计划。","muted"));
   return section;
 }
 function paint(panel,d){
   const head=node("div",undefined,"weekHead"),title=node("div");
   title.append(node("h2","复习效果"),node("small","按题目版本追踪 · 北京时间 "+date(d.now)));
   head.append(title,btn("刷新",load));
   const controls=node("div",undefined,"skillFilters");
   const courses=[...new Set(d.rows.map(x=>x.course))];
   if(!courses.includes(course))course="";
   function selector(name,opts,v,change){
     const el=node("select");el.setAttribute("aria-label",name);
     for(const [k,label] of opts)el.append(new Option(label,k));
     el.value=v;el.onchange=()=>{change(el.value);limit=8;update()};controls.append(el);
   }
   const counted=p=>["correct","wrong"].includes(p.status);
   const types={all:()=>true,due:x=>x.status==="due",waiting:x=>x.status==="waiting",
     past:x=>x.periods.some(counted),wrong:x=>x.periods.some(p=>p.status==="wrong"),
     long:x=>x.periods.some(p=>counted(p)&&p.gap>=86400),unrated:x=>x.status==="unrated",
     pending:x=>["pending","tied","uncertain"].includes(x.status)||x.periods.some(p=>["pending","early","offline","tied","uncertain"].includes(p.status)),
     archived:x=>x.status==="archived"};
   selector("按课程查看复习",[["","全部课程"],...courses.map(s=>[s,s])],course,v=>course=v);
   selector("复习情况",[["all","当前题版"],["due","到期可练"],["waiting","未到期"],["past","已有首答"],["long","间隔满一天"],
     ["wrong","首答失分"],["pending","待批或待核"],["unrated","未安排下次"],["archived","历史版本"]],filter,v=>filter=v);
   const totals=node("div",undefined,"skillTotals"),assistance=node("p",undefined,"reviewSupport"),body=node("div",undefined,"memoryList");
   const summary=(label,value,detail)=>{
     const item=node("div");item.append(node("span",label),node("strong",value),node("small",detail));return item;
   };
   function update(){
     const rows=d.rows.filter(x=>!course||x.course===course),live=rows.filter(x=>x.status!=="archived");
     const scored=live.flatMap(x=>x.periods).filter(counted),long=scored.filter(p=>p.gap>=86400);
     const ratio=a=>a.length?a.filter(p=>p.status==="correct").length+" / "+a.length:"—";
     totals.replaceChildren(summary("到期可练",live.filter(types.due).length+" 道","按到期时间排列"),
       summary("到期首答",ratio(scored),"答对 / 已评分"),summary("间隔满一天",ratio(long),"答对 / 已评分"));
     const hinted=long.filter(p=>p.hinted),unprompted=long.filter(p=>!p.hinted);
     const alone=unprompted.filter(p=>p.support==="独立完成"),helped=unprompted.filter(p=>["看过提示","对照示范"].includes(p.support));
     assistance.hidden=!long.length;
     const evidence=[];
     if(alone.length)evidence.push("自报独立完成 "+ratio(alone));
     if(helped.length)evidence.push("参考过提示或示范 "+ratio(helped));
     if(hinted.length)evidence.push("已请求系统提示 "+ratio(hinted));
     const unknown=unprompted.length-alone.length-helped.length;
     if(unknown)evidence.push((evidence.length?"另有 ":"")+unknown+" 次未记录完成方式");
     assistance.textContent="间隔满一天的首答中，"+evidence.join("，")+"。"+(!alone.length&&!helped.length&&!hinted.length?"做指导练习后，可在自评里记录是否用过提示。":"");
     const subset=(filter==="archived"?rows:live).filter(types[filter]);
     body.replaceChildren(...subset.slice(0,limit).map(card));
     if(subset.length>limit)body.append(btn("再显示 8 道",()=>{limit+=8;update()}));
     if(!subset.length)body.append(node("p",d.rows.length?"当前筛选没有匹配的复习记录。":"完成一道题后，按真实回忆难度评价，就能在这里查看复习安排。","skillEmpty"));
   }
   const note=node("details",undefined,"reviewRules");
   note.append(node("summary","这些数字怎么算？"),node("p","顶部按所选课程的当前版本累计。每轮只取到期后第一份非空作答，失分后重练不改首答。间隔从上次交卷到本次开题，满 24 小时才计入右栏。各组显示答对次数 / 已评分次数。请求过系统提示的作答单独列出，其余按本人自评分组。未记录时无法推断是否独立。待批、提前开题、离线回传、时间不明和提前重排的记录不计入分母。"));
   panel.replaceChildren(head,controls,totals,assistance,note,body);
   if(!d.available)head.after(node("p","复习调度未启用，仅显示已有计划。","muted"));
   update();
 }
 function outcome(panel,r){
   for(const p of r.reviews||[]){
     const group=node("section",undefined,"reviewOutcome");
     const title=p.gap!=null?"距上次交卷 "+gap(p.gap)+" · "+statuses[p.status]:statuses[p.status]+" · 未计入到期首答";
     group.append(node("strong",title),node("small","计划复习 "+date(p.due_at)),proof("查看上次答卷",p.source));
     panel.append(group);
   }
 }
 return {select,load,outcome,showing:()=>visible,date,gap};
})();
