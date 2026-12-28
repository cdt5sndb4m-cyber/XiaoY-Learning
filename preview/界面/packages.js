"use strict";
const Packs=(()=>{
 const titles={all:"全部",ready:"待回传",returned:"已回传",outdated:"题目已更新"};
 let rows=[],filter="all",limit=6,sequence=0;
 const urls=new Map();
 function release(slot){
   for(const url of urls.get(slot)||[])URL.revokeObjectURL(url);
   urls.delete(slot);
 }
 function files(panel,p,fresh=false){
   const slot=fresh?"new":"saved",links=[];
   release(slot);urls.set(slot,links);
   function link(label,name,content,type){
     const a=node("a",label,"download-link");
     a.download=name;a.href=URL.createObjectURL(new Blob([content],{type}));
     links.push(a.href);panel.append(a);
   }
   panel.replaceChildren();
   if(p.archive){
     link("下载旧题 TXT","旧题-"+p.pack_id+".txt",p.worksheet,"text/plain;charset=utf-8");
     panel.append(node("p","原题仅供回看，已过期的答案无法回传。","muted"));
   }else{
     panel.append(node("p",(fresh?"已生成 ":"已找回 ")+p.count+" 道题 · 包号 "+p.pack_id,"packId"));
     link("HTML 交互练习","离线练习-"+p.pack_id+".html",p.html,"text/html;charset=utf-8");
     link("TXT 讲义与题目","离线练习-"+p.pack_id+".txt",p.worksheet,"text/plain;charset=utf-8");
     link("空白 JSON 模板","空白模板-"+p.pack_id+".json",JSON.stringify(p.template,null,2),"application/json");
     panel.append(node("p","打开 HTML 可载入同一包的答案 JSON。若手机无法运行 HTML，可保存 TXT 和模板手动作答。","muted"));
   }
   if(p.missing_lecture)panel.append(node("p","旧包没有保存讲义，本次仅提供当时的题目。","packWarning"));
 }
 function say(text,error=false){
   const box=$("packNotice");box.textContent=text;box.className=error?"incorrect":"muted";
 }
 async function load(){
   if(currentAccount?.role!=="learner")return;
   const ticket=++sequence;
   $("packShelf").setAttribute("aria-busy","true");say("正在查找离线包…");
   try{
     const data=await api("/api/offline/list");
     if(ticket!==sequence)return;
     rows=data;say("");paint();
   }catch(e){
     if(ticket===sequence){rows=[];paint();say(e.message,true)}
   }finally{if(ticket===sequence)$("packShelf").removeAttribute("aria-busy")}
 }
 async function setup(row=null){
   await refresh();
   const same=row&&(row.course==="全部"||courseMap.has(row.course));
   if(row&&!same){
     say("原课程已不可选，请点「新建练习包」另选课程。",true);return;
   }
   if(row){
     $("course").value=row.course;updateChapter(row.chapter);$("count").value=row.count;
     note(row.chapter&&$("chapter").value!==row.chapter?"原章节已调整，请重新选择章节。":"已带入原练习范围，请核对后再生成新版。");
   }else note("");
   $("offlineLinks").replaceChildren();release("new");
   choosePanel("practice",false);
   $("offlinePack").closest("details").open=true;
   $("course").focus({preventScroll:true});$("startForm").scrollIntoView({block:"start"});
 }
 function renderRow(r){
   const box=node("section",undefined,"packRow"),main=node("div",undefined,"packMain");
   box.dataset.state=r.state;
   const description=node("div",undefined,"packInfo"),head=node("div",undefined,"packName");
   const label=node("span",titles[r.state],"packState");
   head.append(label,node("strong",r.course==="全部"?"综合练习":r.course));
   description.append(head,node("div",(r.chapter?r.chapter+" · ":"")+r.count+" 道题 · "+format(r.created),"packMeta"),
     node("div","包号 "+r.pack_id,"packId"));
   const actions=node("div",undefined,"packActions"),extra=node("div",undefined,"offline-links packFiles");
   extra.hidden=true;
   main.append(description,actions);box.append(main,extra);
   if(r.state==="returned"){
     const view=action("查看答卷",async()=>showResult(await api("/api/results/"+encodeURIComponent(r.pack_id))));
     view.classList.add("packResult");actions.append(view);
   }else{
     const expired=r.state==="outdated";
     if(expired)description.append(node("small",r.changed+" 道题已更新，旧包无法计分。","packWarning"));
     const download=action(expired?"回看旧题":"重新下载",async()=>{
       const result=await api("/api/offline/download",{pack_id:r.pack_id});
       if(!box.isConnected)return;
       for(const other of document.querySelectorAll(".packFiles")){other.hidden=true;other.replaceChildren()}
       files(extra,result);extra.hidden=false;
       extra.querySelector("a").focus();
     });
     download.classList.add("packDownload");actions.append(download);
     if(expired){
       const newer=action("重新选题",()=>setup(r));newer.classList.add("packRenew");actions.append(newer);
     }else{
       const input=node("input");input.type="file";input.accept=".json,application/json";input.hidden=true;
       const send=action("回传答案",()=>input.click());send.className="sendPack";
       input.addEventListener("change",async()=>{
         const file=input.files[0];if(!file)return;
         send.disabled=true;
         try{
           if(file.size>2000000)throw Error("答案文件超过 2 MB。");
           if(!await importText(await file.text(),r.pack_id))say($("message").textContent,true);
           else{filter="returned";limit=6;say("")}
         }catch(e){say(e.message,true)}
         finally{input.value="";send.disabled=false}
       });
       actions.append(send,input);
     }
   }
   return box;
 }
 function paint(){
   release("saved");
   const tabs=$("packTabs"),list=$("packRows");
   tabs.replaceChildren();list.replaceChildren();
   const term=$("findPack").value.trim().toLowerCase();
   const found=rows.filter(r=>(r.course+" "+r.chapter+" "+r.pack_id).toLowerCase().includes(term));
   for(const [key,name] of Object.entries(titles)){
     const n=key==="all"?found.length:found.filter(r=>r.state===key).length;
     const b=action(name+" "+n,()=>{filter=key;limit=6;paint();tabs.querySelector('[aria-pressed="true"]').focus()});
     b.dataset.filter=key;b.setAttribute("aria-pressed",String(key===filter));tabs.append(b);
   }
   const matches=found.filter(r=>filter==="all"||r.state===filter);
   if(!matches.length){
     list.append(node("p",!rows.length?"还没有离线练习。点「新建练习包」选择课程和题数。":
       term?"未找到匹配的离线包，请检查包号或筛选条件。":"当前分类没有离线包。","muted"));
   }
   for(const r of matches.slice(0,limit))list.append(renderRow(r));
   if(matches.length>limit)list.append(action("再显示 "+Math.min(10,matches.length-limit)+" 份",()=>{limit+=10;paint()}));
 }
 document.getElementById("findPack").addEventListener("input",()=>{limit=6;say("");paint()});
 document.getElementById("reloadPacks").addEventListener("click",load);
 document.getElementById("newPack").addEventListener("click",()=>setup().catch(e=>say(e.message,true)));
 document.getElementById("seePacks").addEventListener("click",()=>{
   note("");filter="all";limit=6;document.getElementById("findPack").value="";
 });
 return {load,files};
})();
