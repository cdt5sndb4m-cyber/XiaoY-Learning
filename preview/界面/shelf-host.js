/* Account integration. The standalone HTML never imports this file. */
(() => {
"use strict";
let owner,reader,loading,request,dirty=false;
const present=key=>currentAccount?.role==="learner"&&currentAccount.id===key;
function button(text,click){
  const b=node("button",text,"quiet");
  b.type="button";b.addEventListener("click",click);return b;
}
function jump(item,slot){
  request={item,slot};
  choosePanel("shelf");
}
function fulfill(){
  if(!reader||currentPanel!=="shelf"||!present(owner))return;
  if(!request){
    const target=$("studyShelf").querySelector("h2");
    if(target)target.focus({preventScroll:true});
    return;
  }
  const {item,slot}=request;
  request=null;
  const lesson=reader.lessons.get(item.id);
  if(!lesson||item.edition&&item.edition!==lesson.edition){
    reader.home();
    note("这条记录对应旧版短课。保留了当时的记录，请从目录打开新版。");return;
  }
  reader.open(item.id,slot);
}
async function enter(){
  if(!present(currentAccount?.id))return;
  const id=currentAccount.id,root=$("studyShelf");
  if(owner!==id){
    reader=loading=null;owner=id;root.replaceChildren();
  }
  if(reader){
    // Navigation calls enter just before the panel becomes visible.
    queueMicrotask(fulfill);
    return;
  }
  if(loading)return;
  root.replaceChildren(node("p","正在打开中文资料和个人书架…","ys-muted"));
  const get=()=>{
    if(!present(id))throw new Error("账号已变更，请重新进入。");
    return api("/api/shelf");
  };
  try{
    loading=Promise.all([window.XYShelf.load(),get()]);
    const [data,initial]=await loading;
    if(!present(id))return;
    reader=window.XYShelf.create(root,data,{initial,refresh:get,
      // The reader records the successful open order just after this callback.
      today:data=>queueMicrotask(()=>{if(present(id))today(data)}),
      submit:p=>{
        if(!present(id))throw new Error("账号已变更，请重新进入。");
        dirty=true;
        return api("/api/shelf/change",p);
      }});
    fulfill();
  }catch(err){
    if(present(id))root.replaceChildren(node("p",err.message,"ys-alert"),button("重新打开",enter));
  }finally{if(owner===id)loading=null}
}
function today(data){
  const box=$("shelfToday");
  if(!box)return;
  box.hidden=!data||!!data.unavailable;
  if(box.hidden)return;
  if(!data.next&&data.tied){
    const {opened,items}=data.tied;
    const last=reader&&present(owner)&&items.find(item=>
      reader.order.get(item.id)===reader.openedCount&&reader.records[item.id]?.opened===opened);
    if(!last){
      const choices=node("div",undefined,"stack");
      choices.append(node("strong","最近打开了这几节短课，想继续读哪一节？"));
      for(const item of items)choices.append(button(item.title,()=>jump(item)));
      box.replaceChildren(choices);return;
    }
    data={...data,last};
  }
  const title=data.next?"有 "+data.due+" 节课可以换题了":data.last?"继续读上次的短课":"自学资料库";
  const tip=data.next?.title||data.last?.title||"从小学到大学，选一个想弄懂的问题，读例子、动手看、换题试一试。";
  const copy=node("div");
  copy.append(node("strong",title),node("p",tip));
  const go=button(data.next?"去换题":data.last?"继续阅读":"去选课",()=>{
    if(data.next)jump(data.next,1);
    else if(data.last)jump(data.last);
    else choosePanel("shelf");
  });
  box.replaceChildren(copy,go);
}
function weekly(panel,rows){
  if(!rows?.length)return;
  const box=node("details",undefined,"ys-week");
  const captions={first:"首次答对",assisted:"看解析后首次答对",retry:"首次答错",fixed:"后来订正"};
  const seen=new Set();
  const events=rows.filter(row=>{
    const key=[row.id,row.edition,row.slot].join("/");
    if(seen.has(key))return false;
    seen.add(key);return true;
  });
  const count=kind=>rows.filter(r=>r.kind===kind).length;
  box.append(node("summary","自学资料库 · "+events.length+" 道题，"+count("fixed")+" 道完成订正"),
    node("p","未先看解析就答对 "+count("first")+" 道，先看解析再答对 "+count("assisted")+" 道，首次答错 "+count("retry")+" 道。"+
      "订正按订正时间另记，同一题反复练习不会多算。"));
  for(const r of events){
    const line=node("div");
    line.append(node("span",r.title+" · "+(r.slot?"换题":"自查")+" · "+captions[r.kind]),button("回看",()=>jump(r,r.slot)));
    box.append(line);
  }
  panel.append(box);
}
async function sync(){
  if(!reader||!dirty||!present(owner))return;
  dirty=false;
  const id=owner;
  try{
    await reader.pending;
    const snapshot=await api("/api/dashboard");
    if(present(id)&&!active)renderToday(snapshot);
  }catch(err){
    dirty=true;
    if(present(id))note(err.message,true);
  }
}
window.XYShelfHost={enter,today,weekly,jump,sync};
})();
