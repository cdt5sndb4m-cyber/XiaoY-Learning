"use strict";
// The reader holds only published lecture text. Recall and activities are local to the dialog.
const Reader=(()=>{
 const dialog=document.getElementById("sourceDialog");
 let catalogue=[],book,doc,rows,lines,cards,focus,section,notes,index,archived,mode;
 const compiled=c=>Lecture.parse(c.lecture+(c.extra?"\n\n"+c.extra:""));
 const btn=(label,fn,cls="quiet")=>{const b=node("button",label,cls);b.type="button";b.onclick=fn;return b};
 const jumps=()=>rows.filter(r=>r.kind==="section");
 const concepts=()=>rows.filter(r=>r.kind==="concept");
 const lookup=l=>rows.find(r=>r.line===l);
 const first=(r)=>concepts().find(x=>x.section===r.line)||r;
 function library(data){
   catalogue=data;
   const wrap=$("library");wrap.replaceChildren();
   if(currentAccount?.role!=="learner")return;
   for(const c of data){
     const card=btn("",()=>open(c),"bookCard");
     const tag=({math:"10",eng:"Aa",tile:"田",ai:"引",work:"交"})[c.id]||"课";
     const space=node("div",undefined,"bookInfo");
     try{
       const parsed=compiled(c);
       const count=Lecture.cards(parsed).length;
       const n=parsed.rows.filter(r=>r.kind==="concept"&&r.status==="supported").length;
       space.append(node("strong",c.title),node("small",(c.skills?"已发布 v"+c.revision+" · ":"")+
         (n?n+" 个知识点 · ":"")+(count?count+" 张回忆卡":"阅读原文")+(c.id==="tile"?" · 互动实验":"")));
     }catch{continue}
     card.dataset.book=c.id;
     card.append(node("span",tag,"bookCover"),space,node("span","›","bookArrow"));
     wrap.append(card);
   }
 }
 function reference(q){
   const holder=node("div",undefined,"bookReference");
   holder.append(node("small","来源："+q.source));
   const custom=/^(book\.[a-f0-9]{24})\./.exec(q.id);
   const c=catalogue.find(x=>x.title===q.course&&x.file&&x.revision===q.version);
   if(!custom&&!c)return holder;
   const go=action("查看原句",async()=>{
     const item=custom?await api("/api/edition",{id:custom[1],revision:q.version}):c;
     const line=custom?item.skills.find(s=>s.questions.some(r=>r.id===q.id))?.line:
       compiled(item).rows.find(r=>r.kind==="concept"&&r.parts[0]===q.skill&&
         q.source.includes(item.file+" v"+q.version+" L"+r.line+" "))?.line;
     if(!line)throw Error("此版本暂无可核对的原句。");
     open(item,{line},!c);
   });
   holder.append(go);return holder;
 }
 function open(course,anchor=null,old=false){
   const parsed=compiled(course);
   if(anchor&&(!parsed.rows.some(r=>r.line===anchor.line&&r.status==="supported")||
       (anchor.quote&&parsed.source.split("\n")[anchor.line-1]!==anchor.quote))){
     note("此引用与讲义不一致，请刷新后重试。",true);return;
   }
   book=course;doc=parsed;rows=doc.rows.filter(r=>r.status==="supported");lines=doc.source.split("\n");
   notes=new Map();cards=Lecture.cards(doc);archived=old;
   const r=lookup(anchor?.line)||concepts()[0]||jumps()[0]||{line:1,section:0};
   dialog.showModal();
   select(r);
 }
 function select(r){
   focus=r;section=r.kind==="section"?r.line:r.section;
   index=cards.findIndex(c=>c.line===r.line);
   if(index<0)index=Math.max(0,cards.findIndex(c=>lookup(c.line).section===section));
   show("text");
 }
 function tree(){
   const area=$("bookTree");
   area.replaceChildren(node("strong","知识树"),node("small",concepts().length+" 个知识点 · "+cards.length+" 张回忆卡"));
   const jump=node("select",undefined,"jumpTree"),entries=[];
   jump.setAttribute("aria-label","知识树 · 跳到章节或知识点");
   jump.onchange=()=>select(entries[jump.selectedIndex]);
   area.append(jump);
   const add=(row,label,cls)=>{
     const option=new Option((cls==="conceptLink"?"　↳ ":"")+label,String(row.line));
     entries.push(row);jump.append(option);
     if(row.line===focus.line)option.selected=true;
     const b=btn(label,()=>select(row),cls);
     b.dataset.line=row.line;
     if(row.line===focus.line)b.setAttribute("aria-current","step");
     area.append(b);
   };
   if(!jumps().length||jumps()[0].line>1)add({line:1,section:0},"导读","chapterLink");
   for(const r of rows){
     if(r.kind==="section")add(r,r.parts[0],"chapterLink");
     if(r.kind==="concept")add(r,r.parts[0],"conceptLink");
   }
   const selected=area.querySelector("[aria-current]");
   if(selected&&area.scrollHeight>area.clientHeight)area.scrollTop=selected.offsetTop-area.clientHeight/3;
   if(!selected)jump.value=String(section);
 }
 function show(next){
   mode=next;
   const recall=mode==="recall", tools=$("readerTools"), area=$("lessonLines"), foot=$("bookFoot");
   tools.replaceChildren();area.replaceChildren();foot.replaceChildren();
   area.className="mode-"+mode;
   $("bookTree").hidden=recall;
   $("bookLayout").classList.toggle("closedBook",recall);
   if(!recall)tree();
   const head=focus.kind==="concept"?focus.parts[0]:lookup(section)?.parts[0]||book.title;
   $("sourceHeading").textContent=mode==="map"?"全篇流程与对比":recall?"合上讲义回忆":head;
   const name=book.file||"课程原文", version=book.revision?" v"+book.revision:"";
   const extra=book.extra&&focus.line>book.lecture.split("\n").length;
   $("sourceLocation").textContent=(archived?"历史版本 · ":"")+book.title+" · "+
     (extra?"拓展阅读":name+version)+(recall?"":" · L"+focus.line);
   for(const [id,label,available] of [["text","讲义原文",true],["map","流程与对比",rows.some(r=>["flow","event","compare","prerequisite"].includes(r.kind))],
      ["lab","方格实验",book.id==="tile"],["recall","合上讲义回忆",cards.length]]){
     if(!available)continue;
     const b=btn(label,()=>show(id),"readerTab");
     b.dataset.view=id;b.setAttribute("aria-pressed",String(mode===id));tools.append(b);
   }
   const sketch=Visual.forBook(book,head);
   if(sketch&&!recall&&!archived)tools.append(btn("互动图解",()=>Visual.open(sketch),"readerTab openVisual"));
   if(mode==="text")read(area);
   if(mode==="map"){
     $("sourceLocation").textContent=(archived?"历史版本 · ":"")+book.title+(book.extra?"":" · "+name)+version;
     diagrams(area);
   }
   if(mode==="lab")lab(area);
   if(recall)recite(area);
   const target=archived?null:Paths.target(book,focus.line);
   if(target)foot.append(btn(target.label,()=>{dialog.close();target.run()},"readerGo"));
   area.scrollTop=0;
   if(mode==="text"){
     const line=area.querySelector(".definition");
     if(line&&line.offsetTop+line.offsetHeight>area.clientHeight)area.scrollTop=line.offsetTop-area.clientHeight/3;
   }
 }
 function read(area){
   const end=(jumps().find(r=>r.line>section)?.line||lines.length+1)-1;
   const parents=rows.filter(r=>r.kind==="prerequisite"&&r.parts[1]===focus.parts?.[0]);
   if(parents.length){
     const box=node("div",undefined,"readBefore");box.append(node("small","先修"));
     for(const p of parents){
       const prev=concepts().find(x=>x.parts[0]===p.parts[0]);
       if(prev)box.append(btn(p.parts[0]+" ↗",()=>select(prev)));
     }
     area.append(box);
   }
   for(let n=Math.max(1,section);n<=end;n++){
     const r=lookup(n),v=lines[n-1];
     if(!v.trim())continue;
     const row=node("div",undefined,n===focus.line?"definition":r?.kind==="goal"?"objective":r?.kind==="section"?"textChapter":"");
     const num=node("small","L"+n),origin=book.origins?.[n-1]?.at;
     row.append(num,node("span",r?.kind==="section"?v.replace(/^#{1,6}\s+/,""):v));
     if(origin&&origin!=="L"+n){
       num.title=origin;
       if(n===focus.line)row.lastChild.append(node("small",origin,"physicalOrigin"));
     }
     area.append(row);
   }
   const following=jumps().find(r=>r.line>section);
   if(following)area.append(btn("下一节 · "+following.parts[0]+" →",()=>select(first(following)),"quiet nextSection"));
 }
 function diagrams(area){
   const list=rows.filter(r=>["flow","event","compare","prerequisite"].includes(r.kind));
   for(const r of list){
     if(r.kind==="compare"&&r.parts.length<5)continue;
     const block=node("article",undefined,"diagram");
     const chapter=lookup(r.section);
     if(chapter?.kind==="section")block.append(node("small",chapter.parts[0]+" · ","diagramChapter"));
     block.append(btn(Lecture.labels[r.kind]+" · L"+r.line,event=>{
       select(r);
       if(event.detail===0){
         const line=area.querySelector(".definition");
         line.tabIndex=-1;
         line.focus({preventScroll:true});
       }
     },"lineRef"));
     const [a,b,key,x,y]=r.parts;
     if(r.kind==="compare"){
       block.append(node("h3",key));
       const grid=node("div",undefined,"compareCells");
       for(const [term,val] of [[a,x],[b,y]]){
         const side=node("div");side.append(node("strong",term),node("p",val));grid.append(side);
       }
       block.append(grid);
     }else{
       const flow=node("div",undefined,"flowNodes");
       r.parts.forEach((part,i)=>{
         if(i)flow.append(node("span","→"));
         const dest=concepts().find(x=>x.parts[0]===part);
         flow.append(dest?btn(part,()=>select(dest)):node("strong",part));
       });
       block.append(flow);
     }
     area.append(block);
   }
 }
 function recite(area){
   const card=cards[index];
   const box=node("article",undefined,"recallSheet"),input=node("textarea");
   input.placeholder="可以口述，也可以先把记得的内容写在这里。";
   input.setAttribute("aria-label","我的回忆");input.maxLength=4000;
   input.value=notes.get(index)||"";
   input.oninput=()=>notes.set(index,input.value);
   const answer=node("div",undefined,"recallAnswer");
   answer.hidden=true;
   answer.append(node("p",card.answer),btn("定位到原文 L"+card.line,()=>select(lookup(card.line))));
   const controls=node("div",undefined,"actions");
   const reveal=btn("查看原句",()=>{
     answer.hidden=!answer.hidden;reveal.textContent=answer.hidden?"查看原句":"收起原句";
     if(!answer.hidden)answer.scrollIntoView({block:"nearest"});
   },"revealCard");
   const turn=delta=>{index=(index+delta+cards.length)%cards.length;show("recall");$("lessonLines").querySelector("textarea").focus()};
   if(cards.length>1)controls.append(btn("上一张",()=>turn(-1)));
   controls.append(reveal);
   if(cards.length>1)controls.append(btn("下一张",()=>turn(1)));
   box.append(node("small","第 "+(index+1)+" / "+cards.length+" 张 · 自查不计分，关闭后清空文字。"),node("h3",card.question),input,controls,answer);
   area.append(box);
 }
 function lab(area){
   const patterns=["11202110","20120210","01121112"];
   const wrap=node("article",undefined,"tileLab"),grid=node("div",undefined,"tileBoard");
   grid.setAttribute("role","group");grid.setAttribute("aria-label","圈出被纸片完全覆盖的格子");
   const status=node("p",undefined,"tileResult"),actions=node("div",undefined,"actions");
   status.setAttribute("role","status");
   let k=0;
   function count(){status.textContent="第 "+(k+1)+" 组 · 已圈 "+grid.querySelectorAll('[aria-pressed="true"]').length+" 格"}
   function draw(){
     grid.replaceChildren();
     [...patterns[k]].forEach((fill,i)=>{
       const b=btn("",()=>{b.setAttribute("aria-pressed",String(b.getAttribute("aria-pressed")!=="true"));count()},"tileCell paint"+fill);
       b.setAttribute("aria-pressed","false");b.setAttribute("aria-label","第 "+(i+1)+" 格，"+["未覆盖","完全覆盖","覆盖一半"][fill]);
       grid.append(b);
     });
     count();
   }
   actions.append(btn("核对选格",()=>{
     let missed=0,extra=0;
     [...patterns[k]].forEach((v,i)=>{
       const picked=grid.children[i].getAttribute("aria-pressed")==="true";
       if(v==="1"&&!picked)missed++;
       if(v!=="1"&&picked)extra++;
     });
     status.textContent=missed||extra?"漏圈 "+missed+" 格，多圈 "+extra+" 格。看看边缘。":"找全了！共 "+[...patterns[k]].filter(v=>v==="1").length+" 个整格。";
   },"checkTiles"),btn("换一组",()=>{k=(k+1)%patterns.length;draw();grid.firstChild.focus()}));
   wrap.append(node("h3","哪些格子被纸片完全盖住了？"),node("p","条纹代表纸片。点一下圈选，再点一下取消。自查不计分。","muted"),grid,status,actions);
   draw();area.append(wrap);
 }
 dialog.addEventListener("close",()=>{
   if(dialog.open)return;
   for(const id of ["bookTree","lessonLines","readerTools","bookFoot","sourceLocation","sourceHeading"])$(id).replaceChildren();
   notes?.clear();book=doc=rows=cards=lines=focus=null;
 });
 return {open,library,reference};
})();
