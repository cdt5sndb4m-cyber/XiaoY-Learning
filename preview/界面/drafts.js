"use strict";
// A single writer per page. Responses apply only to the associated open paper.
const Drafts=(()=>{
 let edit=null;
 const summary=d=>"已答 "+d.answered+" / "+d.total+" 题 · 停在第 "+(d.position+1)+" 题";
 const status=(text,kind="ok")=>{
   $("saveState").textContent=text;
   $("saveStrip").dataset.state=kind;
   $("retrySave").hidden=kind!=="error";
   $("reloadDraft").hidden=kind!=="conflict";
   $("leaveUnsaved").hidden=!["error","conflict"].includes(kind);
 };
 function attach(paper){
   edit=null;
   $("saveStrip").hidden=paper.mode==="exam";
   $("cancel").textContent=paper.mode==="exam"?"退出考试（不计分）":"保存并返回";
   if(paper.mode==="exam")return;
   edit={paper,dirty:false,pending:null,blocked:false,timer:null};
   status(paper.answers?"已恢复上次保存的练习":"练习已创建 · 答题时自动保存");
   if(!paper.answers)return;
   paper.questions.forEach((q,index)=>{
     const value=paper.answers[q.id],field=$("q"+index);
     if(value==null)return;
     if(q.type==="short")field.querySelector("textarea").value=value;
     else for(const input of field.querySelectorAll("input")){
       input.checked=q.type==="multiple"?value.includes(Number(input.value)):String(value)===input.value;
     }
   });
 }
 function detach(){
   if(edit)clearTimeout(edit.timer);
   edit=null;
 }
 function changed(delay=0){
   const e=edit;
   if(!e||e.paper!==active)return;
   e.dirty=true;
   if(e.blocked)return;
   status("正在保存…","busy");
   clearTimeout(e.timer);
   e.timer=setTimeout(flush,delay);
 }
 async function write(e){
   while(e===edit&&e.dirty){
     e.dirty=false;
     const data={attempt_id:e.paper.attempt_id,revision:e.paper.revision,position:activeIndex,answers:answers()};
     if(e.paper.predictions)data.predictions=e.paper.predictions;
     if(e.paper.guide)data.reasoning=$("reasoning").value;
     try{
       const ack=await api("/api/draft/save",data);
       if(e!==edit)return false;
       e.paper.revision=ack.revision;
       if(!e.dirty)status("已自动保存 · "+new Date(ack.updated*1000).toLocaleTimeString("zh-CN"));
     }catch(error){
       if(e!==edit)return false;
       e.dirty=true;
       clearTimeout(e.timer);
       e.blocked=[400,403,409].includes(error.status);
       status(e.blocked?error.message:"保存未成功，请检查本机服务后重试。",e.blocked?"conflict":"error");
       return false;
     }
   }
   return e===edit;
 }
 async function flush(){
   const e=edit;
   if(!e)return true;
   clearTimeout(e.timer);
   if(e.blocked)return false;
   if(!e.pending&&e.dirty){
     status("正在保存…","busy");
     e.pending=write(e).finally(()=>{e.pending=null});
   }
   return e.pending||true;
 }
 function lock(on){
   $("answerForm").inert=on;
   $("answerCard").inert=on;
   $("logout").disabled=on;
 }
 async function leave(drop=false){
   if(!active||busy)return;
   busy=true;lock(true);
   try{
     if(!drop&&!await flush())return;
     const fromWeek=(active.retry||active.application||active.dueReview)&&currentPanel==="records";
     detach();active=null;clearInterval(timer);
     $("questions").replaceChildren();$("answerCard").replaceChildren();
     if(!fromWeek)currentPanel="today";
     view("home");
     note(drop?"已离开本页，未提交练习。":fromWeek?"已保存。可在学习记录中继续此题。":"已保存。下次从「今日学习」继续。");
     if(!fromWeek)await refresh();
     else if(Daily.pastWeek())renderDashboard(await api("/api/dashboard"));
   }catch(err){note(err.message,true)}
   finally{busy=false;lock(false)}
 }
 async function resume(draft){
   if(busy)return;
   busy=true;
   try{
     const paper=await api("/api/draft/open",{attempt_id:draft.attempt_id});
     detach();showQuiz(paper);note("");
   }catch(err){
     note(err.message,true);
     if(!active)await refresh().catch(()=>{});
   }finally{busy=false}
 }
 async function discard(d){
   if(busy||!confirm("放弃「"+d.course+"」这份练习？已保存的草稿将被删除，不会生成成绩。"))return;
   busy=true;
   try{
     await api("/api/draft/discard",{attempt_id:d.attempt_id,revision:d.revision});
     note("已放弃这份未交卷的练习。");await refresh();
   }catch(err){note(err.message,true);await refresh().catch(()=>{})}
   finally{busy=false}
 }
 function dashboard(data){
   const drafts=data.drafts,latest=drafts[0];
   $("draftPanel").hidden=!latest;
   $("draftTotal").textContent=drafts.length+" 份";
   $("draftList").replaceChildren();
   for(const d of drafts){
     const item=node("article",undefined,"draftItem"),info=node("div"),actions=node("div",undefined,"actions");
     info.append(node("strong",d.course+" · "+names[d.mode]),node("p",summary(d),"muted"),
       node("small","保存于 "+format(d.updated)));
     actions.append(action("继续练习",()=>resume(d)),action("放弃草稿",()=>discard(d)));
     item.append(info,actions);$("draftList").append(item);
   }
   $("taskMore").textContent=latest?"管理练习 ("+drafts.length+")":"选择练习";
 }
 document.getElementById("retrySave").onclick=flush;
 document.getElementById("reloadDraft").onclick=()=>{
   if(edit&&confirm("重新载入会舍弃本页尚未保存的改动。确定继续？"))resume(edit.paper);
 };
 document.getElementById("leaveUnsaved").onclick=()=>{
   if(confirm("舍弃本页未保存的改动并回到首页？已成功保存的草稿会保留。"))leave(true);
 };
 document.addEventListener("visibilitychange",()=>{if(document.hidden&&edit?.dirty)flush()});
 window.addEventListener("beforeunload",event=>{
   if(edit?.dirty||edit?.pending){event.preventDefault();event.returnValue=true;}
 });
 function conflict(message){
   if(edit){edit.blocked=true;status(message,"conflict");}
 }
 return {attach,detach,changed,flush,leave,lock,dashboard,conflict,resume,summary};
})();
