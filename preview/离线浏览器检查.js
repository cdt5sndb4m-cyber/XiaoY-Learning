// Added to a temporary loopback test site only.
(async()=>{
 const stage=new URLSearchParams(top.location.search).get("stage"),out=top.document.body.dataset;
 const expect=(v,label)=>{if(!v)throw Error(label)};
 const get=sel=>document.querySelector(sel);
 const wait=async(fn,label)=>{
   for(let i=0;i<700;i++){
     if(fn())return;
     await new Promise(resolve=>setTimeout(resolve,25));
   }
   throw Error(label+" "+$("message").textContent.slice(0,65));
 };
 const next=stageName=>{
   expect(innerWidth===expectedWidth&&document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"width");
   out.audit=stageName?"NEXT "+stageName:"PASS "+stage;
 };
 out.audit="RUN "+stage;
 try{
   if(stage==="login"){
     await wait(()=>!$("pairing").hidden,"login");
     await api("/api/login",fixtureCredentials);return next("create");
   }
   await wait(()=>!$("learningApp").hidden,"learner");
   choosePanel("practice");
   if(stage==="create"){
     $("course").value="基础英语";updateChapter();$("count").value="2";
     $("offlinePack").closest("details").open=true;$("offlinePack").click();
     await wait(()=>get("#offlineLinks .download-link"),"create");
     expect($("offlineLinks").querySelectorAll("a").length===3,"links");
     return next("shelf");
   }
   $("seePacks").click();
   await wait(()=>document.querySelectorAll(".packRow").length===3,"shelf");
   const ready=get('.packRow[data-state="ready"]'),expired=get('.packRow[data-state="outdated"]');
   expect(ready&&expired&&get('.packRow[data-state="returned"]'),"all states");
   if(stage==="shelf"){
     const search=$("findPack");
     search.value="基础数学";search.dispatchEvent(new Event("input"));
     expect(document.querySelectorAll(".packRow").length===1&&get(".packRenew"),"search");
     get(".packDownload").click();await wait(()=>get(".packFiles a"),"archive");
     expect(document.querySelectorAll(".packFiles a").length===1&&!get(".sendPack"),"archive only");
     get(".packRenew").click();await wait(()=>currentPanel==="practice","reset");
     expect($("course").value==="基础数学"&&$("count").value==="2"&&$("offlinePack").closest("details").open,"prefill");
     $("seePacks").click();
     await wait(()=>document.querySelectorAll(".packRow").length===3&&!$("packShelf").hasAttribute("aria-busy"),"reload");
     return next("return");
   }
   const blobs=new Map(),createURL=URL.createObjectURL;
   URL.createObjectURL=b=>{const url=createURL(b);blobs.set(url,b);return url};
   get('[data-filter="ready"]').click();
   get(".packDownload").click();
   await wait(()=>get(".packFiles a"),"assets");
   URL.createObjectURL=createURL;
   const links=[...document.querySelectorAll(".packFiles a")];
   expect(links.length===3&&links[2].download.startsWith("空白模板-"),"download names");
   const template=JSON.parse(await blobs.get(links[2].href).text());
   expect(ready.textContent.includes(template.pack_id)&&links.every(a=>a.download.includes(template.pack_id)),"identity");
   expect((await blobs.get(links[0].href).text()).includes("resumeFile"),"resume");
   const input=get(".packActions input");
   function send(packet){
     const dt=new DataTransfer();
     dt.items.add(new File([JSON.stringify(packet)],"答案.json",{type:"application/json"}));
     input.files=dt.files;input.dispatchEvent(new Event("change"));
   }
   send({...template,pack_id:"another"});
   await wait(()=>$("packNotice").textContent.includes("不匹配"),"wrong file");
   expect((await api("/api/dashboard")).attempt_count===1,"no attempt");
   const previous=window.confirm;
   let question="";
   window.confirm=message=>{question=message;return false};
   send({...template,answers:{"eng-001":0,"eng-002":null}});
   await wait(()=>$("packNotice").textContent.includes("取消回传"),"cancel partial");
   expect(question.includes("1 道题未答")&&(await api("/api/dashboard")).attempt_count===1,"partial count");
   question="";
   send({...template,answers:{"eng-001":0,"eng-002":false}});
   await wait(()=>!$("results").hidden,"return");
   expect(!question,"false and zero are valid");
   window.confirm=previous;
   $("back").click();
   await wait(()=>currentPanel==="data"&&!$("packShelf").hasAttribute("aria-busy")&&document.querySelectorAll(".packResult").length===2,"returned filter");
   get(".packResult").click();await wait(()=>!$("results").hidden,"view report");
   expect((await api("/api/dashboard")).attempt_count===2,"count");
   expect((await api("/api/offline/list")).length===3,"no duplicate packs");
   next();
 }catch(e){out.audit="FAIL "+stage+" "+e.message.slice(0,150)}
})();
