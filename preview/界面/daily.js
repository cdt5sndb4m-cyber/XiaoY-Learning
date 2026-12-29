"use strict";
const Daily=(()=>{
 let offset=0,request=0,filter="all",limit=6,sheet=null;
 const names={all:"全部",wrong:"需订正",recovered:"已订正",correct:"答对",pending:"待批改",tied:"顺序待核"};
 const chip=(text,run,cls="quiet")=>{
   const b=action(text,run);b.className=cls;return b;
 };
 function connection(account){
   const area=$("sessionInfo");
   area.textContent=account?.recovery?"当前使用恢复副本 "+account.recovery+"，操作只写入该副本。":
      lanMode?"手机访问 · HTTP 未加密。请确认已连接可信的私人 Wi-Fi，仅用普通学员账号登录。":"";
   area.hidden=!area.textContent;
 }
 async function evidence(id,x){
   if(busy||active)return;
   busy=true;
   try{
     const r=await api("/api/results/"+encodeURIComponent(id));
     showResult(r);
     const i=r.items.findIndex(q=>q.id===x.question_id&&q.version===x.version);
     if(i>=0&&r.items.length>1){
       const line=$("report").querySelectorAll(".result-item")[i];
       line.classList.add("selectedEvidence");line.tabIndex=-1;
       line.focus({preventScroll:true});line.scrollIntoView({block:"center"});
     }
   }finally{busy=false}
 }
 async function retry(d,x){
   if(busy||active)return;
   busy=true;
   try{
     const data=await api("/api/weekly/retry",{
       offset:d.offset,start:d.start,attempt_id:x.attempt_id,question_id:x.question_id,version:x.version,
       target_version:x.target.version,latest:x.target.latest
     });
     showQuiz(data);
     const label=x.current?"只练所选原题。":"练习新版 v"+x.target.version+"，原版成绩保留。";
     note(data.reused?"已打开同一题的单题草稿，保留了上次的作答。"+label:label);
     return data.attempt_id;
   }catch(e){
     if(e.status===409){
       if(!$("results").hidden)view("home");else await week();
       window.scrollTo(0,0);
     }
     note(e.message,true);
   }finally{busy=false}
 }
 function controls(d,x,content,links){
   const t=x.target,focus=d.priority?.active;
   if(!t)return;
   if(focus&&["planned","draft"].includes(focus.state)&&focus.question_id===x.question_id&&focus.version===x.version){
     links.append(chip(focus.state==="draft"?"继续周报复练":"按周报复练",()=>Priority.launch(focus),"retryQuestion pfRetry"));
     return;
   }
   if(t.state==="wrong"||t.state==="fresh"){
     const label=x.current?(t.resume?"继续此题":"只练这题"):(t.resume?"继续新版":"练新版")+" v"+t.version;
     const start=chip(label,()=>retry(d,x),"retryQuestion");
     start.setAttribute("aria-label",label+" · "+x.prompt);
     links.append(start);
     if(!x.current)content.append(node("small","题目已更新，新版单独计分。","retryNote"));
     return;
   }
   const current=x.current?"":"新版 ";
   const text={retired:"当前题库已无此题，保留原答卷。",tied:current+"作答先后待核对。",
     correct:x.current?"后来已订正。":"新版已答对。",pending:current+"最新作答待批改。"};
   content.append(node("small",text[t.state],"retryNote"));
   if(t.latest)links.append(chip("最新答卷",()=>evidence(t.latest,{question_id:x.question_id,version:t.version})));
 }
 function comparison(panel,r){
   const old=r.origin;
   if(!old)return;
   const q=r.items[0],same=q.version===old.version;
   const block=node("section",undefined,"retryComparison"),header=node("div",undefined,"retryHeader");
   const answered=q.response!=null&&(typeof q.response!=="string"||q.response.trim())&&(!Array.isArray(q.response)||q.response.length);
   const title=!same?"新版练习 · v"+q.version:!answered?"本次未答，保留原错题":
     q.status==="pending"?"订正已提交，等待批改":q.score===q.points?"这次答对了":"这次还没拿到满分";
   header.append(node("strong",title),chip("查看原答卷",()=>evidence(old.attempt_id,old)));
   block.append(header);
   if(same){
     const pair=node("div",undefined,"retryPair");
     for(const [label,item] of [["原作答",old],["本次作答",q]]){
       const cell=node("div"),score=item.score==null?"待批改":item.score+" / "+item.points+" 分";
       cell.append(node("small",label+" · "+score),node("p",display(item.response,q)));pair.append(cell);
     }
     block.append(pair);
   }else block.append(node("p","原题 v"+old.version+" 与新版分开统计。本次作答不会改写原题结果。"));
   panel.append(block);
   if(currentPanel==="records"&&Insights.showing())return Insights.followUp(block,q,r.attempt_id);
   if(sheet&&currentPanel==="records"&&!Retention.showing()&&!Compare.showing()){
     const start=sheet.start;
     return api("/api/weekly",{offset}).then(d=>{
       if(!block.isConnected||d.start!==start)return d.dashboard;
       const next=d.evidence.find(x=>x.current&&x.status==="wrong"&&x.target?.state==="wrong"&&x.question_id!==q.id);
       if(!next)return d.dashboard;
       const area=node("div",undefined,"retryFooter");
       area.append(node("small","下一题 · "+next.course+" · "+next.skill),
         chip(next.target.resume?"继续下一题":"练下一道错题",()=>retry(d,next),"retryNext"));
       block.append(area);
       return d.dashboard;
     }).catch(err=>{
       block.append(node("small","未能加载下一题，请返回周报刷新。"+err.message,"retryError"));
     });
   }
 }
 async function week(index=offset){
   if(currentAccount?.role!=="learner")return;
   const panel=$("week"),id=++request;
   if(Insights.showing()||Retention.showing()||Compare.showing()){
     panel.hidden=true;panel.removeAttribute("aria-busy");
     return Compare.showing()?Compare.load():Retention.showing()?Retention.load():Insights.load();
   }
   panel.hidden=false;panel.setAttribute("aria-busy","true");
   if(!panel.children.length)panel.append(node("p","正在整理本周答卷…","muted"));
   try{
     const data=await api("/api/weekly",{offset:index});
     if(id!==request)return;
     if(index!==offset){filter="all";limit=6}
     offset=index;sheet=data;render(panel,data);
   }catch(e){
     if(id===request)panel.replaceChildren(node("p",e.message,"incorrect"),chip("重新加载",()=>week(index)));
   }finally{if(id===request)panel.removeAttribute("aria-busy")}
 }
 function render(panel,d){
   const header=node("div",undefined,"weekHead"),tools=node("div",undefined,"weekNav"),title=node("div");
   title.append(node("h2","学习周报"),node("small",d.start+" 至 "+d.end+" · 北京时间"));
   const prev=chip("上一周",()=>week(offset+1)),next=chip("下一周",()=>week(offset-1));
   prev.disabled=offset>=52;next.disabled=offset===0;
   tools.append(prev,chip(offset?"回本周":"刷新",()=>week(0)),next);
   header.append(title,tools);panel.replaceChildren(header);
   const graph=node("section",undefined,"weekGraph"),intro=node("div",undefined,"weekTotal");
   intro.append(node("small","试卷有效作答"),node("strong",d.answers+" 次"),
     node("span","作答 "+d.active_days+" 天 · 提交 "+d.submitted+" 份"));
   const labWeek=!d.answers&&!d.pictures?.length&&d.labs?.length;
   const coachWeek=!d.answers&&!d.pictures?.length&&!labWeek&&d.picture_coach?.length;
   const shelfWeek=!d.answers&&!d.pictures?.length&&!labWeek&&!coachWeek&&d.shelf?.length;
   const events=shelfWeek?d.shelf.map(x=>x.stamp):labWeek?d.labs.map(x=>x.finished):coachWeek?d.picture_coach.map(x=>x.submitted):[];
   const daily=events.length?d.days.map(day=>{
     const start=Date.parse(day.date+"T00:00:00+08:00")/1000;
     return events.filter(ts=>ts>=start&&ts<start+86400).length;
   }):d.days.map(x=>x.answers);
   const measure=shelfWeek?"资料库自查与订正":labWeek?"保存实验":coachWeek?"提交指导再练":"作答";
   if(events.length)intro.replaceChildren(node("small",shelfWeek?"本周资料库自查与订正":labWeek?"本周保存实验":"本周提交指导再练"),node("strong",events.length+" 次"),
     node("span","试卷有效作答 0 次 · 自练不计分"));
   const bars=node("div",undefined,"dayBars"),peak=Math.max(1,...daily);
   d.days.forEach((day,i)=>{
     const dayBox=node("div",undefined,"dayBar"),track=node("progress");
     track.max=peak;track.value=daily[i];track.setAttribute("aria-label",day.date+" "+measure+" "+daily[i]+" 次");
     dayBox.title=day.date;
     if(day.date===d.today)dayBox.classList.add("isToday");
     dayBox.append(node("strong",day.date>d.today?"–":daily[i]),track,node("small","一二三四五六日"[i]));
     bars.append(dayBox);
   });
   if(!d.answers&&d.pictures?.length&&d.pictures.every(p=>p.stage!=="clock")){
     intro.replaceChildren(node("small","本周开始还原"),node("strong",d.pictures.length+" 幅图"),
       node("span","试卷有效作答 0 次 · 提交 "+d.submitted+" 份"));
     graph.append(intro,PictureRecall.progress(d.pictures));
   }else graph.append(intro,bars);
   panel.append(graph);
   const summary=node("p",undefined,"weekSummary"),c=d.counts;
   if(!d.distinct&&d.pictures?.length){
     const complete=d.pictures.filter(x=>x.stage==="done").length;
     summary.append(node("strong","这周你为 "+d.pictures.length+" 幅图留下了第一遍回忆。"),
       node("span",complete?"其中 "+complete+" 幅已写下换例解释，可以回看两次填写。":"接下来可以看原图，找出自己记住的一步。"));
   }else if(!d.distinct&&d.picture_coach?.length){
     summary.append(node("strong","这周你带着反馈再练了 "+d.picture_coach.length+" 次。"),
       node("span","再练单独记录。可以回看当时的判断和依据。"));
   }else if(!d.distinct&&d.labs?.length){
     const distinctLabs=new Set(d.labs.map(x=>x.lesson)).size,changed=d.labs.filter(x=>x.variant).length;
     summary.append(node("strong","这周你为 "+distinctLabs+" 个知识点保存了 "+d.labs.length+" 份操作记录。"),
       node("span",changed?"其中 "+changed+" 次换了条件。说说原来的办法还能不能用。":"可以回看操作图，试着把调整的原因讲清楚。"));
   }else if(!d.distinct&&d.shelf?.length){
     summary.textContent="这周在资料库做了自查或订正。下方可回看你核对过的步骤，记录与试卷成绩分开。";
   }else if(!d.distinct){
     summary.textContent=offset?"这周没有提交有效作答。":"本周还没有有效作答。试着完成一道题，交卷后再来看。";
   }else{
     summary.append(node("strong","共练习 "+d.distinct+" 道题，答对 "+(c.correct+c.recovered)+" 道。"),
       node("span","其中 "+c.recovered+" 道从答错到答对。"+(offset?"当周有 ":"还有 ")+c.wrong+" 道需订正。"+
        (c.pending?"另有 "+c.pending+" 道待批改。":"")+(c.tied?"另有 "+c.tied+" 道需核对作答顺序。":"")));
   }
   panel.append(summary);
   Priority.render(panel,d);
   Transfer.week(panel,d.transfers);
   PictureRecall.week(panel,d.pictures);
   PictureCoach.week(panel,d.picture_coach);
   TinyLab.week(panel,d.labs);
   window.XYShelfHost?.weekly(panel,d.shelf);
   Today.week(panel,d.reflections);
   Method.week(panel,d.methods);
   Confidence.week(panel,d.confidence);
   const latest=d.dashboard;
   if(offset===0&&latest){
     if(currentPanel==="records"&&!$("home").hidden)renderDashboard(latest);
     const box=node("section",undefined,"weekNext"),p=latest.learning,n=latest.path?.next;
     let title="继续学习",hint="回到今日学习，按当前目标选择下一题。",go=()=>choosePanel("today");
     if(latest.drafts.length){
       title="继续练习";hint="还有 "+latest.drafts.length+" 份练习，先完成最近保存的一份。";
       go=()=>Drafts.resume(latest.drafts[0]);
     }else if(p.due||p.unrated_wrong||p.scheduler==="unavailable"&&p.current_wrong){
       title="开始复习";
       hint=p.due?"有 "+p.due+" 道已到期，先凭记忆试一题。":"从尚未安排复习的错题中，先订正一道。";
       go=()=>startMode("adaptive",{course:"全部",chapter:"",count:1});
     }else if(n){
       title=n.action;hint=n.reason;go=Paths.start;
     }else if(p.next_due){
       hint="下一次复习安排在 "+format(p.next_due)+"。";
     }
     const text=node("div");text.append(node("strong","接下来"),node("p",hint));
     box.append(text,chip(title,go,"weekGo"));
     if(!["planned","draft","retell"].includes(d.priority?.active?.state))panel.append(box);
   }
   if(!d.distinct)return;
   const tabs=node("div",undefined,"weekFilters"),list=node("div",undefined,"weekEvidence");
   function paint(){
     list.replaceChildren();tabs.replaceChildren();
     if(filter!=="all"&&!c[filter])filter="all";
     for(const key of Object.keys(names)){
       if(key!=="all"&&!c[key])continue;
       const b=chip(names[key]+" "+(key==="all"?d.distinct:c[key]),()=>{filter=key;limit=6;paint();tabs.querySelector('[aria-pressed="true"]').focus()});
       b.setAttribute("aria-pressed",String(key===filter));tabs.append(b);
     }
     const rows=d.evidence.filter(x=>filter==="all"||x.status===filter);
     for(const x of rows.slice(0,limit)){
       const line=node("div",undefined,"weekRow"),content=node("div"),links=node("div",undefined,"rowLinks");
       const state=node("strong",names[x.status],"weekTag");state.dataset.state=x.status;
       content.append(node("small",x.course+" · "+x.skill+" · v"+x.version+(x.current?"":" · 历史版")),
          node("p",x.prompt),node("small",format(x.submitted)+(d.offset?" · 当周作答 ":" · 本周作答 ")+x.attempts+" 次"));
       if(x.previous)links.append(chip("原错题",()=>evidence(x.previous,x)));
       if(x.attempt_id)links.append(chip("看答卷",()=>evidence(x.attempt_id,x)));
       controls(d,x,content,links);
       line.append(state,content,links);list.append(line);
     }
     if(rows.length>limit)list.append(chip("再显示 "+Math.min(rows.length-limit,10)+" 道",()=>{limit+=10;paint()}));
   }
   paint();panel.append(tabs,list,node("small","同一题目版本按本周最后一次非空作答归类。订正可追溯到之前的错题。待批结果会随评分更新。","muted"));
 }
 async function backups(){
   const panel=$("backupDesk");panel.hidden=false;
   const status=node("p",undefined,"muted"),list=node("div",undefined,"backupList");
   status.setAttribute("role","status");
   let running=false;
   async function execute(op,id){
     if(running)return;
     if(op==="create"&&!confirm("在本机备份全部开发版账号、课程、草稿和作答？备份未加密，请妥善保管。"))return;
     if(op==="restore"&&!confirm("核验备份并创建独立恢复副本？当前数据库和已有备份会保留。"))return;
     running=true;panel.setAttribute("aria-busy","true");
     status.textContent="正在处理，请保留此页面…";status.className="muted";
     try{
       if(op!=="list"){
         const p=op==="create"?{confirm:true}:op==="verify"?{id}:{id,confirm:true};
         const r=await api("/api/backup/"+op,p);
         status.textContent=op==="restore"?"副本 "+r.copy+" 已验证。停止本机开发版后，双击「启动恢复副本.cmd」并选择该编号。":
           (op==="verify"?"核验成功":"备份已完成")+" · "+r.id+" · "+r.databases+" 个数据库。";
         status.className="correct";
       }
       const data=await api("/api/backup/list");
       list.replaceChildren();
       if(!data.archives.length)list.append(node("p","还没有本机备份。","muted"));
       if(op==="list")status.textContent="共 "+data.archives.length+" 份备份 · "+data.copies.length+" 个恢复副本";
       for(const r of data.archives){
         const row=node("div",undefined,"backupRow"),desc=node("div");
         desc.append(node("strong",r.error||format(r.created)),node("small",r.id+(r.error?"":" · v"+r.version+" · "+r.databases+" 个库 · "+(r.size/1048576).toFixed(2)+" MiB")));
         row.append(desc);
         if(!r.error)row.append(chip("核验",()=>execute("verify",r.id),"quiet verifyBackup"),
                    chip("恢复到副本",()=>execute("restore",r.id),"quiet restoreBackup"));
         list.append(row);
       }
     }catch(e){status.textContent=e.message;status.className="incorrect"}
     finally{running=false;panel.removeAttribute("aria-busy")}
   }
   const header=node("div",undefined,"weekHead"),tools=node("div",undefined,"weekNav");
   const create=chip("创建完整备份",()=>execute("create"),"createBackup");create.id="makeBackup";
   tools.append(chip("刷新",()=>execute("list")),create);
   header.append(node("h2","本机备份与恢复"),tools);
   panel.replaceChildren(header,node("p","包含所有账号和个人学习库，保存在「数据 / 备份」。文件未加密，请保存在私人设备上。恢复只生成独立副本。","muted"),status,list);
   await execute("list");
 }
 const labels={submitted:"已交答卷",versions:"关联题目版本",drafts:"练习草稿",graded:"已批简答",
   pending:"待批简答",cards:"复习卡",events:"复习评价",packs:"离线包",returns:"已回传"};
 let checkId=0;
 function validateSheet(d,now){
   const keys=Object.keys(labels),hash=v=>typeof v==="string"&&/^[0-9a-f]{64}$/.test(v);
   if(d?.format!==now.format||!hash(d.owner)||!Number.isSafeInteger(d.generated)||d.generated<=0||
      d.generated>253402300799||!d.items||Object.keys(d.items).length!==keys.length||
      !keys.every(k=>Number.isSafeInteger(d.items[k]?.count)&&d.items[k].count>=0&&hash(d.items[k].sha256))){
     throw Error("请使用从本页保存的完整核对单。");
   }
   if(d.owner!==now.owner)throw Error("核对单属于其他账号，请切换到保存它的账号。");
 }
 async function checklist(file=null){
   if(currentAccount?.role!=="learner")return;
   const ticket=++checkId;
   let panel=$("checklist");
   if(!panel){
     panel=node("article",undefined,"card checkCard");panel.id="checklist";
     $("accountCard").before(panel);
   }
   const header=node("div",undefined,"weekHead"),buttons=node("div",undefined,"weekNav");
   const status=node("p","正在核对个人学习库…","muted"),grid=node("dl",undefined,"checkGrid");
   status.setAttribute("role","status");status.id="checkStatus";
   const pick=node("input");pick.type="file";pick.accept=".json,application/json";pick.hidden=true;
   pick.addEventListener("change",()=>{if(pick.files.length)checklist(pick.files[0])});
   const refreshButton=chip("刷新",()=>checklist());
   buttons.append(refreshButton);
   header.append(node("h2","个人数据核对"),buttons);
   panel.replaceChildren(header,node("p","恢复前保存核对单，恢复后用同一账号对比。核对单只含统计和摘要，不能用来恢复数据。","muted"),
     status,grid,pick,node("small","只在浏览器内读取核对单。题目版本按答卷、草稿和离线包去重，简答只统计非空作答。","muted"));
   try{
     const now=await api("/api/checklist");
     if(ticket!==checkId)return;
     const save=chip("保存核对单",()=>{
       const link=node("a");link.download="小小Y核对单-"+now.generated+".json";
       const url=URL.createObjectURL(new Blob([JSON.stringify(now,null,2)],{type:"application/json"}));
       link.href=url;link.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
     });
     const compare=chip("对比核对单",()=>pick.click(),"compareSheet");
     buttons.append(save,compare);
     let prev=null;
     if(file){
       if(file.size>32768)throw Error("文件过大，请选择从本页保存的核对单。");
       try{prev=JSON.parse((await file.text()).replace(/^\uFEFF/,""))}
       catch{throw Error("无法读取核对单，请检查文件格式。")}
       if(ticket!==checkId)return;
       validateSheet(prev,now);
     }
     let changes=0;
     for(const [key,title] of Object.entries(labels)){
       const a=prev?.items[key],b=now.items[key],card=node("div"),value=node("dd");
       const changed=a&&(a.count!==b.count||a.sha256!==b.sha256);
       value.append(node("strong",b.count));
       if(changed){
         changes++;card.classList.add("isChanged");
         value.append(node("small",a.count===b.count?"内容有变化":"原有 "+a.count));
       }else if(prev)value.append(node("small","一致"));
       card.append(node("dt",title),value);grid.append(card);
     }
     status.className=prev?(changes?"checkWarn":"correct"):"muted";
     status.textContent=prev?"与 "+format(prev.generated)+" 的核对单相比，"+
       (changes?changes+" 项有变化。新作答、保存或批改也会引起变化，请核实后再切换。":"9 项数量和内容均一致。"):
       "当前记录 · "+format(now.generated);
   }catch(e){
     status.className="incorrect";status.textContent=e.message;
   }
 }
 return {connection,week,backups,checklist,comparison,evidence,retry,pastWeek:()=>offset>0&&!Insights.showing()&&!Retention.showing()};
})();
