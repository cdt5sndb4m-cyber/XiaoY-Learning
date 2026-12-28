"use strict";
const Insights=(()=>{
 const byId=id=>document.getElementById(id);
 let visible=false,weeks=4,course="",category="all",expanded=null,request=0,round=null;
 const groupKey=g=>JSON.stringify([g.course,g.chapter,g.skill]);
 const names={wrong:"需订正",correct:"已答对",pending:"待批改",tied:"顺序待核"};
 const dates=new Intl.DateTimeFormat("zh-CN",{timeZone:"Asia/Shanghai",month:"numeric",day:"numeric"});
 const isOpen=()=>visible&&currentPanel==="records"&&!$("home").hidden;
 const button=(label,run,cls="quiet")=>{
   const b=action(label,run);b.className=cls;return b;
 };
 function switchView(on,refresh=true,review=false,compare=false){
   Compare.select(compare);
   Retention.select(review);
   visible=on;++request;
   $("weekView").setAttribute("aria-pressed",String(!on&&!review&&!compare));
   $("skillView").setAttribute("aria-pressed",String(on));
   $("skillBoard").hidden=!on;
   if(refresh)Daily.week();
 }
 byId("weekView").onclick=()=>switchView(false);
 byId("skillView").onclick=()=>switchView(true);
 byId("retentionView").onclick=()=>switchView(false,true,true);
 byId("compareView").onclick=()=>switchView(false,true,false,true);
 async function load(n=weeks){
   const id=++request,panel=$("skillBoard");
   panel.setAttribute("aria-busy","true");
   if(!panel.children.length)panel.append(node("p","正在整理作答记录…","muted"));
   try{
     const d=await api("/api/skills",{weeks:n});
     if(id!==request||!visible)return;
     if(n!==weeks)expanded=null;
     weeks=n;
     if(isOpen())renderDashboard(d.dashboard);
     render(panel,d);
   }catch(e){
     if(id===request)panel.replaceChildren(node("p",e.message,"incorrect"),button("重新加载",()=>load(n)));
   }finally{if(id===request)panel.removeAttribute("aria-busy")}
 }
 async function launch(row,previous=[]){
   expanded=groupKey(row);
   const id=await Daily.retry(row,row);
   if(id)round={attempt:id,seen:new Set([...previous,row.question_id])};
 }
 // Look up the current edition again. Do not fill a gap with a different skill.
 async function followUp(block,q,attempt){
   try{
     const d=await api("/api/skills",{weeks});
     if(!block.isConnected||!visible)return d.dashboard;
     const group=d.groups.find(g=>g.rows.some(x=>x.question_id===q.id&&x.version===q.version));
     if(group){
       const seen=round?.attempt===attempt?round.seen:new Set([q.id]);
       const remaining=group.rows.filter(x=>x.target&&!seen.has(x.question_id));
       const next=remaining[0];
       const area=node("div",undefined,"retryFooter");
       if(next){
         area.append(node("small",group.skill+" · 本轮还可练 "+remaining.length+" 道"),
           button(next.target.resume?"继续同知识点下一题":"练同知识点下一题",()=>launch(next,seen),"retryNext"));
       }else{
         const message=group.wrong?"还有 "+group.wrong+" 道需订正，可以回到知识点再练一轮。":group.pending||group.tied?
           "本知识点还有待批或顺序待核的作答。":"本时段内，这个知识点的错题都已答对。";
         area.append(node("small",message),button("回看知识点",()=>view("home")));
       }
       block.append(area);
     }
     return d.dashboard;
   }catch{
     block.append(node("small","未能加载同一知识点的练习，请返回学习记录刷新。","retryError"));
   }
 }
 function select(label,choices,value,change){
   const el=node("select");
   el.setAttribute("aria-label",label);
   for(const [k,title] of choices)el.append(new Option(title,k));
   el.value=value;el.onchange=()=>change(el.value);
   return el;
 }
 const applicationText={
   ready:["原题已订正","换一道同知识点的题，看看自己能否独立答对。"],
   draft:["换题检验进行中","已保留这一题的练习进度。"],
   passed:["换题首答正确","你在另一道题上也答对了。能否独立完成，还要结合当时的思路和提示情况。"],
   failed:["换题首答未通过","先看看这次错在哪里。稍后可以从错题列表再练。"],
   pending:["换题待批改","已提交简答，老师批改后再更新结果。"],
   blank:["换题未作答","这次没有有效作答，不计入独立应用。"],
   changed:["仅保留练习成绩","订正记录或首次作答顺序发生变化，暂不计入独立应用。"],
   archived:["历史题版","题目已更换版本或移出题库，本次记录仅供回看。"],
   blocked:["先处理其他作答","本知识点还有错题、待批或顺序待核的记录。"],
   missing:["需要补充配套题","暂时没有同知识点、不同题干的另一道题。"],
   used:["暂无可用新题","配套题已出现在答卷、未完练习或离线包里，需要补充不同题目。"]
 };
 async function applyAnother(card,light=false){
   if(busy||active)return;
   busy=true;
   try{
     const a=card.source,b=card.target;
     const target={question_id:a.question_id,version:a.version,target_id:b.question_id,target_version:b.version};
     const paper=light?await api("/api/guide/start",{mentor:"自主练习",task:"先自己试一遍，卡住时可以要一句方向提示。",
       criterion:"用自己的话说明原来的规则怎样用在这道新题上。",
       action:{...target,step:"apply",source_id:a.attempt_id}}):await api("/api/skills/apply",{...target,attempt_id:a.attempt_id});
     showQuiz(paper);
     note(paper.reused?"已恢复换题练习。":"试着先独立作答。交卷后可以回看原题的订正记录。");
   }catch(e){
     if(e.status===409){
       if(!$("results").hidden){currentPanel="records";switchView(true,false);view("home")}
       else await load();
     }
     note(e.message,true);window.scrollTo(0,0);
   }finally{busy=false}
 }
 function applicationCard(card,skill,here=null,prepare=null,offered=false){
   const section=node("section",undefined,"applicationCard"),copy=node("div");
   section.dataset.state=card.state;
   const [heading,detail]=applicationText[card.state];
   copy.append(node("small","举一反三 · "+skill),node("strong",heading),node("p",card.hinted?detail+" 这次请求了系统提示。":detail));
   const controls=node("div",undefined,"applicationActions");
   const source=card.source,target=card.target;
   if(card.state==="ready"||card.state==="draft"){
     const canFade=offered&&card.state==="ready"&&source.attempt_id===here;
     const start=async light=>{if(!prepare||await prepare())await applyAnother(card,light)};
     if(canFade)controls.append(button("换题 · 只留轻提示",()=>start(true),"fadeStart"));
     const go=button(card.state==="draft"?"继续换题练习":canFade?"无提示换题":"换一道题",()=>start(false),canFade?"quiet applicationStart":"applicationStart");
     go.setAttribute("aria-label",go.textContent+" · "+skill);controls.append(go);
   }else if(target&&target.attempt_id!==here&&Object.hasOwn(target,"points")){
     const score=target.score==null?"待批":target.score+"/"+target.points+" 分";
     controls.append(button("换题答卷 · "+score,()=>Daily.evidence(target.attempt_id,target),"quiet applicationResult"));
   }
   if(source.attempt_id!==here){
     controls.append(button("查看订正答卷",()=>Daily.evidence(source.attempt_id,source),"quiet applicationSource"));
   }
   section.append(copy);
   if(controls.children.length)section.append(controls);
   return section;
 }
 function applicationReport(panel,r,prepare=null){
   if(r.application)panel.append(applicationCard(r.application,r.items[0].skill,r.attempt_id));
   for(const q of r.items)if(q.application)panel.append(applicationCard(q.application,q.skill,r.attempt_id,prepare,Boolean(r.guide?.hint)));
 }
 function metric(label,value,unit,detail){
   const box=node("div");
   box.append(node("span",label),node("strong",String(value)),node("span",unit),node("small",detail));
   return box;
 }
 function question(row){
   const line=node("div",undefined,"mistakeRow");
   const heading=node("div",undefined,"mistakeHead"),copy=node("div");
   const tag=node("span",row.current?names[row.status]:"历史版","weekTag");
   tag.dataset.state=row.status;
   const meta=node("div",undefined,"mistakeMeta");
   meta.append(tag,node("small","v"+row.version+" · 错 "+row.errors+" 次 · 作答 "+row.history.length+" 次"));
   copy.append(meta,node("strong",row.prompt));heading.append(copy);
   if(row.target){
     const go=button(row.target.resume?"继续此题":"只练这题",()=>launch(row),"quiet skillSingle");
     go.setAttribute("aria-label",go.textContent+" · "+row.prompt);heading.append(go);
   }
   if(!row.current)line.append(node("small",row.course+" / "+row.chapter+" / "+row.skill,"muted"));
   line.append(heading);
   const history=node("div",undefined,"attemptTrail");
   history.append(node("small","查看答卷","muted"));
   let count=0;
   const more=button("更早记录",paint);
   function paint(){
     more.remove();
     for(const attempt of row.history.slice(count,count+4)){
       const label=attempt.status==="pending"?"待批":attempt.score+"/"+attempt.points+" 分";
       const stamp=new Date(attempt.submitted*1000);
       const b=button(dates.format(stamp)+" · "+label,()=>Daily.evidence(attempt.attempt_id,row),"quiet attemptLink");
       b.dataset.state=attempt.status;
       b.title=stamp.toLocaleString("zh-CN",{timeZone:"Asia/Shanghai"})+" · "+label;
       b.setAttribute("aria-label",b.title+" · "+row.prompt);
       history.append(b);count++;
     }
     if(count<row.history.length)history.append(more);
   }
   paint();line.append(history);
   line.append(Reader.reference({...row,id:row.question_id}));
   return line;
 }
 function groupCard(g,open){
   const section=node("section",undefined,"mistakeGroup"),top=node("div",undefined,"mistakeTop");
   const title=node("div"),badges=node("div",undefined,"skillFlags");
   badges.append(node("h3",g.skill));
   if(g.missed>1)badges.append(node("span","多题出错"));
   if(g.repeated)badges.append(node("span","同题反复错"));
   const text=[g.missed+" 道出错 / "+g.graded+" 道已评分","共错 "+g.errors+" 次"];
   for(const status of ["wrong","correct","pending","tied"])if(g[status])text.push(names[status]+" "+g[status]+" 道");
   title.append(node("small",g.course+" / "+g.chapter,"muted"),badges,node("p",text.join(" · ")));
   const tools=node("div",undefined,"skillActions"),body=node("div",undefined,"mistakeList");
   const first=g.rows.find(row=>row.target);
   if(first){
     const go=button(first.target.resume?"继续专项练习":"专项练习",()=>launch(first),"skillStart");
     go.setAttribute("aria-label",go.textContent+" · "+g.skill);
     tools.append(go);
   }
   const toggle=button("",()=>{
     const opening=body.hidden;
     section.parentElement.querySelectorAll(".mistakeToggle[aria-expanded=true]").forEach(b=>{
       if(b!==toggle)b.click();
     });
     display(opening);expanded=opening?groupKey(g):"";
     if(opening)top.scrollIntoView({block:"nearest"});
   },"quiet mistakeToggle");
   function display(show){
     body.hidden=!show;
     toggle.setAttribute("aria-expanded",String(show));
     toggle.textContent=show?"收起明细":"查看明细";
     toggle.setAttribute("aria-label",toggle.textContent+" · "+g.skill);
     if(show&&!body.children.length){
       if(first)body.append(node("small","专项练习先练出错次数多的题。点下方分数可回看每次作答。","muted"));
       for(const row of g.rows)body.append(question(row));
     }
   }
   display(open);
   tools.append(toggle);top.append(title,tools);section.append(top);
   if(g.application)section.append(applicationCard(g.application,g.skill));
   section.append(body);
   return section;
 }
 function render(panel,d){
   const header=node("div",undefined,"weekHead"),heading=node("div"),nav=node("div",undefined,"weekNav");
   heading.append(node("h2","错题分布"),node("small",d.start+" 至 "+d.end+" · 北京时间"));
   for(const w of [1,4,12]){
     const b=button(w===1?"本周":"近 "+w+" 周",()=>load(w));
     b.setAttribute("aria-pressed",String(w===weeks));nav.append(b);
   }
   nav.append(button("刷新",()=>load()));
   header.append(heading,nav);
   const choices=[...new Set([...d.groups,...d.archived].map(g=>g.course))].sort((a,b)=>a.localeCompare(b,"zh-CN"));
   if(!choices.includes(course))course="";
   const filters=node("div",undefined,"skillFilters");
   const totals=node("div",undefined,"skillTotals"),list=node("div",undefined,"skillGroups");
   const archive=node("details",undefined,"skillArchive");
   const types={all:()=>true,wrong:g=>g.wrong,many:g=>g.missed>=2,repeat:g=>g.repeated,done:g=>g.correct===g.missed,
     ready:g=>["ready","draft"].includes(g.application?.state),passed:g=>g.application?.state==="passed",
     need:g=>["missing","used"].includes(g.application?.state)};
   function paint(){
     const matching=g=>!course||course===g.course;
     const groups=d.groups.filter(matching);
     const sum=k=>groups.reduce((n,g)=>n+g[k],0);
     totals.replaceChildren(metric("需订正",sum("wrong"),"道","最近一次仍错"),
       metric("同题反复错",sum("repeated"),"道","同一题错 ≥ 2 次"),
       metric("多题出错",groups.filter(types.many).length,"个知识点","不同错题 ≥ 2 道"));
     const shown=groups.filter(types[category]);
     const focus=expanded===""?"":shown.some(g=>groupKey(g)===expanded)?expanded:shown.length?groupKey(shown[0]):"";
     list.replaceChildren();
     if(!shown.length){
       const message=groups.length?"当前筛选没有匹配的知识点。":d.archived.some(matching)?
         "本时段只有历史版本的错题，可以在下方查看。":"本时段暂无已评分的错题。空答和待批作答不算错误。";
       list.append(node("p",message,"skillEmpty"));
     }
     for(const g of shown)list.append(groupCard(g,groupKey(g)===focus));
     const old=d.archived.filter(matching);
     archive.open=false;archive.hidden=!old.length;
     archive.replaceChildren(node("summary","历史版本 · "+old.length+" 道，仅供回看"));
     archive.ontoggle=()=>{
       if(archive.open&&archive.children.length===1)for(const x of old)archive.append(question(x));
     };
   }
   filters.append(select("按课程筛选",[["","全部课程"],...choices.map(x=>[x,x])],course,v=>{course=v;expanded=null;paint()}),
     select("按错题情况筛选",[["all","全部知识点"],["wrong","仍需订正"],["repeat","同题反复错"],["many","多题出错"],["done","都已答对"],
       ["ready","可以换题"],["passed","换题首答正确"],["need","需要补题"]],category,v=>{category=v;expanded=null;paint()}));
   panel.replaceChildren(header,filters,totals,node("small","按所选课程的当前题版统计。已订正的错误仍保留，同一道题也可能出现在两类统计中。","skillGuide"),list,archive);
   paint();
 }
 return {showing:()=>visible,load,followUp,applicationReport,selectCompare:()=>switchView(false,false,false,true)};
})();
