"use strict";
// Each board renders the same state for practice and later inspection.
// The first checked state is retained even when the learner resets the pieces.
const TinyLab=(()=>{
 const deck=LabData.list,edition=LabData.edition;
 const portable=!!document.getElementById("gallery");
 const box=cls=>node("div",undefined,cls),small=s=>node("small",s),strong=s=>node("strong",s),p=s=>node("p",s);
 const skill=e=>e.lesson.split("/").slice(1).join("/"),find=id=>deck.find(x=>x.lesson===id);
 const btn=(s,run,cls="quiet")=>{const el=node("button",s,cls);el.type="button";el.onclick=run;return el};
 const same=(v,w)=>v.length===w.length&&v.every((n,i)=>n===w[i]);
 const records=new Map(),variants=new Map();
 const alternate=id=>LabData.variants.find(x=>x.lesson===id);
 const help={before:"首次核对前看过提示",after:"调整时看过提示",none:"未点提示"};
 const groups=["数学","数学","数学","数学","数学","数学","数学","英语","英语","英语","英语","英语","英语","数据","数据","逻辑","逻辑","学习方法","学习方法","工作","AI 素养"];
 const tag=r=>r.adjusted?"调整后完成":"首次核对达成";
 const clock=t=>new Date(t*1000).toLocaleString("zh-CN",{timeZone:"Asia/Shanghai",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false});
 let dialog,content,heading,epoch=0,storing=false,refreshNeeded=false,user=null;
 function remember(list){
   records.clear();variants.clear();
   for(const r of list||[])if(r.edition===edition&&find(r.lesson))(r.variant?variants:records).set(r.lesson,r);
 }
 function counter(e,v){
   const n=v[0];
   switch(e.kind){
     case "ten":return "移入 "+n+" 颗，左盘 "+(e.a+n)+" 颗，右盘 "+(e.b-n)+" 颗";
     case "fill":return "点亮 "+n+" 扇，合计 "+(e.a+n)+" 扇";
     case "bundle":return "穿了 "+n+" 颗，散珠 "+(e.b-n)+" 颗";
     case "minus":return "借出 "+n+" 个，还剩 "+(e.a-n)+" 个";
     case "compare":return "第二条添了 "+n+" 格，现在有 "+(e.b+n)+" 格";
     case "plus":return "合计选择了 "+n+" 枚";
   }
 }
 function summary(e,v){
   switch(e.kind){
     case "balance":return v.join("、")+" 块";
     case "tiles":return "选了 "+v.reduce((a,b)=>a+b,0)+" 格";
     case "letters":return e.letters.map((c,i)=>v[i]?flip(c):c).join("");
     case "order":return v.map(i=>e.cards[i]).join(" → ");
     case "talk":case "rows":case "memory":case "shapes":return v.map(i=>e.options[i]).join("　/　");
     default:return counter(e,v);
   }
 }
 const flip=c=>c===c.toLowerCase()?c.toUpperCase():c.toLowerCase();
 function initial(e){
   if(e.kind==="balance")return e.start.slice();
   if(e.kind==="order")return [];
   if(e.options)return e.rows.map(()=>-1);
   return e.goal.map(()=>0);
 }
 function dots(total,base,name,kind,slots=0,stars=0){
   const plate=box("lbPlate"),tray=box("lbTray "+kind);
   tray.setAttribute("aria-hidden","true");
   for(let i=0;i<Math.max(total,slots);i++){
     const bit=node("i",i<stars?"★":"",i>=total?"vacant":slots&&i>=slots?"over":i>=base?"warm":"");
     tray.append(bit);
   }
   plate.append(tray,strong(name));return plate;
 }
 function counterView(root,e,v,act){
   const n=v[0],scene=box("lbScene"),tools=box("lbControls");
   let label="移入",undo="退回";
   switch(e.kind){
     case "ten":
       scene.append(dots(e.a+n,e.a,"左盘　"+(e.a+n),"",10),strong("←"),dots(e.b-n,0,"右盘　"+(e.b-n),""));break;
     case "fill":
       scene.append(dots(e.a+n,e.a,"一共亮了 "+(e.a+n)+" 扇","lbSquare",10));label="点亮";undo="关掉";break;
     case "bundle":
       scene.append(dots(n,0,"一串　"+n,"",10),strong("←"),dots(e.b-n,e.b,"散珠　"+(e.b-n),""));label="穿上";undo="取下";break;
     case "compare":
       scene.classList.add("lbRibbons");
       scene.append(dots(e.a,e.a,"第一条　"+e.a,"lbTape",10),dots(e.b+n,e.b,"第二条　"+(e.b+n),"lbTape",10));
       label="添上";undo="取下";break;
     case "minus":
       scene.append(dots(e.a-n,e.a,"篮里　"+(e.a-n),"",e.a),strong("→"),dots(n,0,"场上　"+n,""));label="借出";undo="放回";break;
     case "plus":
       scene.append(dots(e.a,e.a,"第一盒　"+e.a,"lbBadge",0,2),strong("＋"),dots(e.b,0,"第二盒　"+e.b,"lbBadge"));
       label="加";undo="减";break;
   }
   root.append(scene);
   if(!act)return;
   const sub=btn("−  "+undo+" 1",()=>act([n-1]),"quiet lbSub"),add=btn("＋  "+label+" 1",()=>act([n+1]),"lbAdd");
   sub.disabled=n===0;add.disabled=n===e.limit;
   const count=strong((e.kind==="plus"?"合计 ":"")+n);
   tools.append(sub,count,add);root.append(tools);
 }
 function balance(root,e,v,act,local){
   const scene=box("lbTowers");scene.style.setProperty("--stack-units",Math.max(9,...v));
   for(const [i,n] of v.entries()){
     const left=local.source===i;
     const stage=act?btn("",()=>{
       if(local.source===null){
         if(!n)return;
         local.source=i;act(v,false);return;
       }
       const next=v.slice();next[local.source]--;next[i]++;
       local.source=null;act(next);
     },"quiet lbTower"):box("lbTower");
     const colour=["Blue","Mint","Gold"][i];
     stage.classList.add("lb"+colour);
     const stack=box("lbStack");stack.setAttribute("aria-hidden","true");
     for(let j=0;j<n;j++)stack.append(node("i"));
     stage.append(strong(String(n)),stack,small("甲乙丙"[i]+(left?" · 已选":"")));
     if(act){
       stage.setAttribute("aria-pressed",String(left));stage.setAttribute("aria-label","甲乙丙"[i]+"塔 "+n+" 块，"+(left?"取消选择":local.source===null?"取一块":"放到这里"));
       stage.disabled=local.source===null&&!n;
     }
     scene.append(stage);
   }
   root.append(scene);
   if(act)root.append(small(local.source===null?"先选一座塔取出一块。":"从"+"甲乙丙"[local.source]+"塔移到哪里？再点同一座塔可以取消。"));
 }
 function flipBoard(root,e,v,act){
   const tiles=e.kind==="tiles",panel=box(tiles?"lbTiles":"lbLetters");
   for(const [i,on] of v.entries()){
     const text=tiles?"":on?flip(e.letters[i]):e.letters[i];
     const bit=act?btn(text,()=>act(v.map((x,j)=>j===i?1-x:x)),"quiet lbPiece"):node("div",text,"lbPiece");
     bit.dataset.on=String(!!on);
     if(act)bit.setAttribute("aria-pressed",String(!!on));
     if(tiles){
       bit.classList.add("lb"+e.cells[i]);
       bit.setAttribute("aria-label","第 "+(i+1)+" 格，"+({full:"完全覆盖",half:"一半覆盖",empty:"未覆盖"})[e.cells[i]]);
       if(on)bit.append(node("b","✓"));
     }else bit.setAttribute("aria-label","第 "+(i+1)+" 位，"+(text===text.toUpperCase()?"大写 ":"小写 ")+text);
     panel.append(bit);
   }
   root.append(panel);
   if(tiles)root.append(small(summary(e,v)));
 }
 function sequence(root,e,v,act){
   const line=box("lbOrder"+(e.bounds?" lbRoute":""));
   if(e.bounds)line.append(strong(e.bounds[0]));
   for(let i=0;i<e.cards.length;i++){
     const slot=box("lbSlot"),word=e.cards[v[i]];
     if(e.slots)slot.append(small(e.slots[i]));
     if(word!==undefined){
       const chip=act?btn(word,()=>act(v.filter((_,j)=>j!==i)),"lbPlaced"):strong(word);
       if(act)chip.setAttribute("aria-label","取回 "+word);
       slot.append(chip);
     }else slot.append(node("span",String(i+1),"lbEmpty"));
     line.append(slot);
   }
   if(e.bounds)line.append(strong(e.bounds[1]));
   root.append(line);
   if(act){
     const bank=box("lbChoices");
     e.cards.forEach((word,i)=>{const chip=btn(word,()=>act([...v,i]),"quiet lbCard");chip.disabled=v.includes(i);bank.append(chip)});
     root.append(bank,small("点选下方卡片依次放入。点已放好的卡片可以取回。"));
   }
 }
 function symbol(e,i){
   const part=box("lbSymbol lbShape"+(e.shapes?.[i]||i));part.setAttribute("aria-hidden","true");return part;
 }
 function picture(index){
   const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg");
   svg.setAttribute("viewBox","0 0 96 68");svg.setAttribute("class","lbDrawing");svg.setAttribute("aria-hidden","true");
   const paths=[
     [["#e4f3fb","M0 0H96V68H0Z"],["#176d88","M10 43H87L72 57H26Z"],["#37546d","M45 5H49V46H45Z"],
      ["#f3ae42","M42 7V38H13Z"],["#258a80","M53 12L78 38H53Z"],["#62aeda","M0 58Q12 51 24 58T48 58T72 58T96 58V68H0Z"]],
     [["#e6f5f1","M0 0H96V68H0Z"],["#f4be5b","M73 8a9 9 0 1 0 .01 0Z"],["#238378","M0 61L36 6L73 61Z"],
      ["#105d59","M29 61L63 21L96 61Z"],["#fff","M23 26L36 6L48 24L41 23L36 29L30 24Z"],["#fff","M54 32L63 21L72 32L63 29Z"]],
     [["#1a4166","M0 0H96V68H0Z"],["#ffd684","M48 8A26 26 0 1 0 71 47A26 26 0 0 1 48 8Z"],
      ["#fff","M68 12L70 18L76 20L70 22L68 28L66 22L60 20L66 18ZM19 38L20 41L23 42L20 43L19 46L18 43L15 42L18 41Z"]]
   ];
   for(const [color,d] of paths[index]){
     const path=document.createElementNS(ns,"path");path.setAttribute("fill",color);path.setAttribute("d",d);svg.append(path);
   }
   return svg;
 }
 function memoryDeck(root,e,act,local){
   const row=box("lbMemo");
   for(const index of [1,2,0]){
     const cell=box("lbMemoCell");
     cell.append(picture(index),node("span",e.rows[index]),strong(e.options[e.goal[index]]));row.append(cell);
   }
   root.append(row,btn("盖住代号，打乱顺序",()=>{local.covered=true;act(initial(e),false)},"lbCover"));
 }
 function choices(root,e,v,act,local){
   if(e.kind==="memory"&&act&&!local.covered){memoryDeck(root,e,act,local);return}
   const rows=box("lbRows");
   for(const [i,label] of e.rows.entries()){
     const row=box("lbChoiceRow"),caption=box("lbPhrase"),chips=box("lbChoices");
     if(e.kind==="talk"){
       const actors=box("lbActors"),sender=e.people[i],other=e.people[1-i];
       actors.append(node("b",sender),node("span","→"),node("span",other));
       caption.append(actors);
     }
     if(e.kind==="memory"){caption.classList.add("lbPictureLabel");caption.append(picture(i))}
     caption.append(strong(label));row.append(caption);
     for(const [j,word] of e.options.entries()){
       if(!act&&v[i]!==j)continue;
       const chip=act?btn("",()=>act(v.map((n,k)=>k===i?j:n)),"quiet lbPick"):box("lbPick");
       if(e.kind==="shapes")chip.append(symbol(e,j));
       chip.append(node("span",word));chip.dataset.choice=String(j);
       if(act)chip.setAttribute("aria-pressed",String(v[i]===j));
       chips.append(chip);
     }
     chips.setAttribute("role","group");chips.setAttribute("aria-label",label);row.append(chips);rows.append(row);
   }
   root.append(rows);
 }
 function board(e,v,act,local={}){
   const panel=box("lbBoard");
   if(e.kind==="balance")balance(panel,e,v,act,local);
   else if(e.kind==="order")sequence(panel,e,v,act);
   else if(e.kind==="tiles"||e.kind==="letters")flipBoard(panel,e,v,act);
   else if(e.options)choices(panel,e,v,act,local);
   else counterView(panel,e,v,act);
   return panel;
 }
 function cue(e,v){
   const first=v.findIndex((x,i)=>x!==e.goal[i]),n=v[0],delta=Math.abs(n-e.goal[0]);
   switch(e.kind){
     case "ten":case "fill":case "bundle":
       return (n<e.goal[0]?"还有 "+delta+" 个位置空着。":"已经超过十个位置，多了 "+delta+" 个。")+"看一看边框，再调整。";
     case "plus":return n>e.goal[0]?"你选的总数比两盒加起来还多。检查带星星的有没有数两遍。":"还有徽章没有计入。试着挨个指过去。";
     case "minus":return "你拿出了 "+n+" 个，看看和要借走的数量相差多少。";
     case "compare":return "第二条比第一条"+(n<e.goal[0]?"短":"长")+"了 "+delta+" 格。两端还没有对齐。";
     case "tiles":{
       const extra=v.some((on,i)=>on&&!e.goal[i]);
       return extra?"选中了一块没有被完全盖住的格子。先取掉它，保留整格。":"还有完全盖住的格子没点亮。";
     }
     case "letters":return "再看看第 "+(first+1)+" 位。它现在是小写还是大写？";
     case "order":return (first?"前 "+first+" 张已经到位。":"")+"再检查第 "+(first+1)+" 张，把它取回来换个位置。";
     case "balance":return "最高和最低还差 "+(Math.max(...v)-Math.min(...v))+" 块。总数一直没变，再移一块试试。";
     default:{
       const ok=v.filter((n,i)=>n===e.goal[i]).length;
       return (ok?"有 "+ok+" 行已经对应好了。":"")+"请再看第 "+(first+1)+" 行。"+(
        e.kind==="talk"?"箭头从说话人指向听话人。":e.kind==="shapes"?"这一行只用一个标准。":e.kind==="memory"?"想想「"+e.rows[first]+"」和哪个词放在一起。":"回到原文找能确认的信息。");
     }
   }
 }
 function mini(e,v,scale){
   const visual=box("lbMini");
   visual.setAttribute("aria-hidden","true");
   if(e.kind==="balance"){
     for(const [i,n] of v.entries()){
       const col=box("lbMiniTower lb"+["Blue","Mint","Gold"][i]);
       col.style.setProperty("--rows",scale);
       for(let j=0;j<n;j++)col.append(node("i"));
       visual.append(col);
     }
   }else if(e.kind==="tiles"||e.kind==="letters"){
     flipBoard(visual,e,v,null);
   }else if(e.limit){
     const line=box("lbMiniStrip");
     for(let i=0;i<e.limit;i++)line.append(node("i",undefined,i<v[0]?"lbOn":""));
     visual.append(line);
   }else return null;
   return visual;
 }
 function changeLine(e,a,b){
   if(e.kind==="balance"){
     const changes=b.map((n,i)=>n!==a[i]?("甲乙丙"[i]+"塔"+(n>a[i]?"多":"少")+"了 "+Math.abs(n-a[i])+" 块"):"").filter(Boolean);
     return changes.join("，")+"。前后都是 "+b.reduce((m,n)=>m+n,0)+" 块。";
   }
   if(e.kind==="tiles"){
     const more=b.filter((x,i)=>x&&!a[i]).length,less=a.filter((x,i)=>x&&!b[i]).length;
     return [more?"补选了 "+more+" 个整格":"",less?"取消了 "+less+" 个不完整或空白的格子":""].filter(Boolean).join("，")+"。";
   }
   if(e.limit)return "和第一次核对时相比，你把数量"+(b[0]>a[0]?"增加了 ":"减少了 ")+Math.abs(b[0]-a[0])+"。";
   const changed=b.map((x,i)=>x!==a[i]?i+1:0).filter(Boolean);
   return "第 "+changed.join("、")+(e.kind==="order"||e.kind==="letters"?" 个位置":" 行")+"有了变化，试着讲讲你为什么这样调整。";
 }
 function replay(e,data){
   const trace=box("lbTrace");
   trace.append(small((data.adjusted?"调整后完成":"第一次核对就达成了目标")+"　·　"+help[data.hint]));
   if(data.adjusted){
     const before=box("lbCompare"),beforeTitle=small("首次核对"),after=small("调整后");
     const start=box("lbBefore"),end=box("lbAfter");
     start.append(beforeTitle,strong(summary(e,data.initial)));
     end.append(after,strong(summary(e,data.final)));
     const scale=Math.max(...data.initial,...data.final),first=mini(e,data.initial,scale);
     if(first){
       start.querySelector("small").after(first);
       end.querySelector("small").after(mini(e,data.final,scale));
     }
     before.append(start,node("b","→"),end);
     trace.append(before,node("p",changeLine(e,data.initial,data.final),"lbDelta"));
     const old=node("details",undefined,"lbOld");
     old.append(node("summary","展开第一次的操作图"),board(e,data.initial,null));
     trace.append(old);
   }
   return trace;
 }
 function pairView(base,next){
   const area=box("lbTransfer"),pair=box("lbCompare");
   const changed=base.adjusted&&!next.adjusted;
   const scale=Math.max(...base.initial,...next.initial);
   const headline=changed?"换了条件，你第一次核对就达成了目标":next.adjusted?"这次经过调整，你达到了新目标":
     "两组条件下，第一次核对都达成了目标";
   area.append(small("两次实验　/　对照各自首次核对的结果"),strong(headline));
   for(const [i,r] of [base,next].entries()){
     const c=box(i?"lbAfter":"lbBefore");
     c.append(small(i?"换条件":"原实验"),strong(tag(r)));
     const graph=mini(r.snapshot,r.initial,scale);
     if(graph)c.append(graph);
     c.append(p(summary(r.snapshot,r.initial)),small(help[r.hint]));
     if(r.adjusted)c.append(small("调整后　"+summary(r.snapshot,r.final)));
     if(i)pair.append(node("b","→"));pair.append(c);
   }
   area.append(pair,small("两次任务不同。提示情况只记录本页的提示按钮，不能判断是否有人帮忙。"));
   const prompts=node("details",undefined,"lbOld");
   prompts.append(node("summary","两次条件哪里变了？"),p("上一次　"+base.snapshot.prompt),p("这一次　"+next.snapshot.prompt));
   area.append(prompts);return area;
 }
 function secondButton(id){
   if(variants.has(id))return btn("回看两次实验",()=>read({lesson:id},edition,true),"lbNext");
   return btn("换条件再试",()=>again(id),"lbNext");
 }
 async function again(id){
   if(storing)return;
   const token=++epoch;
   try{
     const baseline=portable?records.get(id):await api("/api/picture/lab-open",{lesson:id,edition});
     if(token===epoch&&dialog.open)start(alternate(id),baseline);
   }catch(err){if(token===epoch&&dialog.open)content.prepend(p(err.message))}
 }
 function saved(d){
   const e=d.snapshot;
   page(d.variant?"两次实验之间":"第一次存下的变化",skill(e));
   const stamp=small(clock(d.finished)+"　·　北京时间　·　自练记录");
   content.append(stamp,strong(e.title));
   const nodes=[replay(e,d),board(e,d.final,null),p(e.praise)];
   if(d.variant)nodes.unshift(pairView(d.previous,d));
   review(e,nodes,d.edition);
   const footer=box("lbFooter");
   if(d.variant)footer.append(btn("回看原实验",()=>read(e,d.edition),"quiet lbOriginal"));
   else if(d.edition===edition)footer.append(secondButton(e.lesson));
   if(d.edition===edition)footer.append(btn("再操作一次",()=>start(e,d.previous),"quiet lbAgain"));
   footer.append(btn("全部小实验",map,"quiet lbHome"));
   content.append(footer);up();
 }
 function oralTools(card,e,ed){
   const cue=LabData.oral?.[e.ask];
   if(ed!==edition||!cue||cue.lesson!==e.lesson)return ()=>{};
   const tools=box("lbOralTools"),lead=box("lbOralLead"),guide=box("lbOralGuide"),share=box("lbOralShare");
   lead.append(small("先想这一步"),p(cue.lead));
   guide.append(small("一种说法"),p(cue.example),node("small","听到这一步，值得肯定","lbOralPoint"),p(cue.listen));
   // The preview is made exclusively from the public lesson. Never include attempts,
   // hint history, user names, observations or the reference explanation.
   const copy=node("p",[
     "请先只问我下面的问题，等我讲完。听到有依据的地方，请引用我的原话说说好在哪里。若没讲清，请只给一条线索，让我再试。",
     "条件　"+cue.given,"追问　"+e.ask
   ].join("\n\n"),"lbOralCopy");
   const select=btn("选中提问卡",()=>{
     const selection=window.getSelection(),range=document.createRange();
     range.selectNodeContents(copy);selection.removeAllRanges();selection.addRange(range);
   },"quiet lbOralSelect");
   share.append(small("只含题目和请教要求。请自行复制给 Dot 或老师。"),copy,select);
   card.append(tools);
   function switcher(panel,label,close,name){
     panel.id=name+"Panel";
     const control=btn(label,()=>show(panel.hidden?panel:null),"quiet "+name);
     control.setAttribute("aria-controls",panel.id);
     tools.append(control);card.append(panel);
     return {panel,label,close,control};
   }
   const parts=[
     switcher(lead,"给一点线索","收起线索","lbOralHint"),
     switcher(guide,"讲完再核对","收起再讲","lbOralReveal"),
     switcher(share,"查看提问卡","收起提问卡","lbOralCard")
   ];
   function show(next){
     for(const {panel,label,close,control} of parts){
       const open=panel===next;
       panel.hidden=!open;
       control.setAttribute("aria-expanded",String(open));
       control.textContent=open?close:label;
     }
     if(next){
       // Only move this dialog. A nested reader or lesson page must keep its position.
       const top=dialog.querySelector(".lbHead").getBoundingClientRect().bottom+10;
       const bottom=dialog.querySelector(".lbFooter").getBoundingClientRect().top-10;
       const gap=next.getBoundingClientRect().bottom-bottom;
       const room=tools.getBoundingClientRect().top-top;
       if(gap>0)dialog.scrollTop+=Math.min(gap,Math.max(0,room));
     }
   }
   show(null);
   return ()=>show(null);
 }
 function review(e,nodes,ed=edition){
   const group=box("lbProof"),bar=box("lbReviewTools"),card=box("lbAsk"),prompt=p(e.prompt);
   group.append(...nodes);
   card.append(small("说给 Dot 或老师听"),node("strong",e.ask,"lbOralTitle"));
   const resetOral=oralTools(card,e,ed);
   const speak=btn("遮住操作图再讲",()=>{
     group.hidden=!group.hidden;
     resetOral();
     speak.setAttribute("aria-expanded",String(!group.hidden));
     speak.textContent=group.hidden?"展开操作图核对":"遮住操作图再讲";
     dialog.scrollTop=0;
   },"quiet lbSpeak");
   speak.setAttribute("aria-expanded","true");
   bar.append(speak);
   const i=Visual.deck.findIndex(x=>x.book+"/"+x.skill===e.lesson);
   if(i>=0&&!$("picDialog").open){
     const learn=btn("看配套图解",()=>{
       if(storing)return;
       dialog.close();
       if($("visualDialog").open){
         const pick=$("vzPick");pick.value=String(i);pick.dispatchEvent(new Event("change"));
       }else Visual.open(Visual.deck[i]);
     },"quiet lbConnect");
     bar.append(learn);
     if(!portable)bar.append(small("可在图解里约隔天还原。"));
   }
   content.append(prompt,bar,group,card);
 }
 function payload(e,r){return {lesson:e.lesson,edition,variant:!!r.variant,initial:r.initial,final:r.final,hint:r.hint}}
 function localRecord(e,r){return {...payload(e,r),adjusted:!same(r.initial,r.final),finished:Math.floor(Date.now()/1000),snapshot:e,previous:r.previous}}
 function brief(e,r){return {lesson:e.lesson,edition,adjusted:!same(r.initial,r.final),hint:r.hint}}
 async function store(e,data,button,status){
   if(storing)return;
   storing=true;button.disabled=true;
   try{
     let created=true;
     const saved=data.variant?variants:records;
     if(portable){
       if(!saved.has(e.lesson))saved.set(e.lesson,localRecord(e,data));else created=false;
       badge();
     }else{
       const result=await api("/api/picture/lab-save",payload(e,data));
       if(user!==currentAccount?.id)throw Error("当前账号有变，请刷新。");
       created=result.created;saved.set(e.lesson,result.record);refreshNeeded=true;
     }
     status.textContent=created?(portable?"已放进本页的实验足迹，刷新后清空。":"已存入实验足迹和学习周报。"):"已经保留最早存下的那一次。";
     const readButton=btn("看已存记录",()=>read(e,edition,!!data.variant),"quiet lbRead");
     if(data.variant)button.replaceWith(readButton);else button.replaceWith(secondButton(e.lesson),readButton);
   }catch(err){button.disabled=false;status.textContent=err.message}
   finally{storing=false}
 }
 function victory(e,r){
   page(r.variant?"换了条件，再看看变化":"这一步，你做到了",skill(e));
   const note=box("lbPraise"),old=(r.variant?variants:records).get(e.lesson),footer=box("lbFooter"),status=small("");
   note.append(small(r.adjusted?"从第一次到调整后":"第一次核对就达成目标"),strong(e.praise));
   const nodes=[note,board(e,r.final,null),replay(e,r)];
   if(r.variant)nodes.unshift(pairView(r.previous,{...r,snapshot:e}));
   review(e,nodes);
   status.setAttribute("role","status");status.className="lbStatus";
   if(!old){
     const save=btn(portable?"放进本页足迹":"存入实验足迹",()=>store(e,r,save,status),"lbSave");
     footer.append(save);
     status.textContent=(r.variant?"":"存下后可以换条件再试。")+(portable?"只在本页保留，刷新后清空。":"只保留本版首次存下的记录，不计分。");
   }else{
     status.textContent="之前存下的对照会保留，重复练习不覆盖。";
     if(!r.variant)footer.append(secondButton(e.lesson));
     footer.append(btn("看已存记录",()=>read(e,edition,!!r.variant),"quiet lbRead"));
   }
   footer.append(btn("再试一次",()=>start(e,r.previous),"quiet lbAgain"),btn("全部小实验",map,"quiet lbHome"));
   content.append(status,footer);up();
 }
 function start(e,base=null){
   if(storing||!e)return;
   page(e.title,skill(e)+(base?" · 换条件":""));
   const area=box("lbArea"),feedback=box("lbLive"),tip=box("lbTip"),footer=box("lbFooter"),question=p(e.prompt);
   let value=initial(e),first=null,hint="none",tries=0;
   const local={source:null,covered:false};
   feedback.setAttribute("role","status");tip.hidden=true;question.className="lbQuestion";
   function draw(newValue,change=true){
     const oldButtons=[...area.querySelectorAll("button")],focus=oldButtons.indexOf(document.activeElement);
     value=newValue;
     area.replaceChildren(board(e,value,draw,local));
     const hidden=e.kind==="memory"&&!local.covered;
     submit.hidden=assist.hidden=reset.hidden=hidden;
     if(change){feedback.dataset.state="";feedback.textContent=first?"可以再次核对。第一次的操作图已经保留。":""}
     if(e.kind==="balance"&&local.source!==null)feedback.textContent="";
     if(focus>=0){
       const controls=[...area.querySelectorAll("button")];
       const target=controls[focus];
       (target&&!target.disabled?target:controls.find(x=>!x.disabled))?.focus({preventScroll:true});
     }
   }
   function showHint(){
     if(hint==="none")hint=first?"after":"before";
     tip.replaceChildren(strong("试试看"),p(e.hint));tip.hidden=false;
     if(e.kind==="memory"){
       local.covered=false;draw(initial(e));tip.hidden=true;
     }
     assist.textContent=e.kind==="memory"?"再看一次代号":"已展开提示";
     if(e.kind!=="memory")assist.disabled=true;
   }
   function check(){
     if(local.source!==null){feedback.textContent="先选一座放下积木，或点回原来的塔取消。";return}
     if(value.length!==e.goal.length||value.includes(-1)){feedback.textContent=e.kind==="order"?"还有空位，把卡片都放好再核对。":"还有没选的行，请每行选一个。";return}
     if(!first&&same(value,initial(e))){feedback.textContent="先动手试一步，再核对变化。";return}
     if(!first)first=value.slice();
     if(same(e.goal,value)){
       victory(e,{...brief(e,{initial:first,final:value,hint}),initial:first,final:value.slice(),variant:!!base,previous:base});return;
     }
     tries++;feedback.dataset.state="retry";feedback.textContent=cue(e,value);
     if(tries>1&&!tip.hidden)feedback.textContent+=" 留意上面的提示。";
   }
   const submit=btn("核对这一步",check,"lbCheck");
   const reset=btn("重新摆放",()=>{local.source=null;draw(initial(e));feedback.textContent=first?"可以重新摆，第一次核对的操作图仍然保留。":"已还原。"},"quiet lbReset");
   const assist=btn(e.kind==="memory"?"再看一次代号":"给一点提示",showHint,"quiet lbHelp");
   footer.append(submit,assist,reset,btn("全部实验",map,"quiet lbHome"));
   content.append(question,area,tip,feedback,footer);
   draw(value);up();
 }
 async function read(e,ed=edition,variant=false){
   if(storing)return;
   const token=++epoch;
   try{
     const row=portable?(variant?variants:records).get(e.lesson):await api("/api/picture/lab-open",{lesson:e.lesson,edition:ed,variant});
     if(token===epoch&&dialog.open)saved(row);
   }catch(err){
     if(token===epoch&&dialog.open)content.prepend(p(err.message));
   }
 }
 function map(){
   if(storing)return;
   page("动手实验","知识图解");
   const total=records.size,adjusted=[...records.values()].filter(x=>x.adjusted).length;
   const intro=box("lbIntro"),count=strong(total+" / "+deck.length),bar=node("progress");
   bar.max=deck.length;bar.value=total;bar.setAttribute("aria-label","已保存 "+total+" 个实验");
   intro.append(count,p(total?"已存 "+total+" 个实验，其中 "+adjusted+" 个经调整后达成目标。另有 "+variants.size+" 个完成了换条件练习。":"选一项动手试。核对后可以把第一次和调整后的操作图存到这里。"),bar);
   content.append(intro,small(portable?"本页的实验足迹只保留到刷新。":"保留本版首次存下的记录，随时可以再练。自练不计入成绩。"));
   const grid=box("lbGrid");
   deck.forEach((e,i)=>{
     const r=records.get(e.lesson),paired=variants.has(e.lesson),tile=btn("",()=>r?read(e,edition,paired):start(e),"quiet lbTile");
     tile.dataset.index=String(i);tile.dataset.stored=String(!!r);
     tile.append(small((r?"✓ ":"")+groups[i]),strong(skill(e)),node("span",paired?"已换条件 · 看两轮":r?tag(r)+" · 回看":e.title));
     grid.append(tile);
   });
   if(total){
     const filter=box("lbFilter"),toggle=btn("只看已存",()=>{
       const hide=toggle.getAttribute("aria-pressed")!=="true";
       toggle.setAttribute("aria-pressed",String(hide));toggle.textContent=hide?"查看全部":"只看已存";
       for(const tile of grid.children)tile.hidden=hide&&tile.dataset.stored!=="true";
     },"quiet lbOnly");
     toggle.setAttribute("aria-pressed","false");
     filter.append(toggle,small("点已保存的卡片，回看自己的变化。"));content.append(filter);
   }
   content.append(grid);up();
 }
 function page(title,label,mode="自练"){
   epoch++;
   heading.textContent=title;dialog.querySelector(".lbCategory").textContent=label+"　/　"+mode;
   content.replaceChildren();
 }
 function up(){dialog.scrollTop=0;heading.focus({preventScroll:true})}
 function badge(){
   const root=$("labCount");
   if(root)root.textContent=records.size?"实验足迹　"+records.size+" / "+deck.length:"21 个动手实验";
 }
 function mount(){
   if(dialog?.open||(!portable&&(active||busy)))return false;
   user=portable?null:currentAccount?.id;refreshNeeded=false;storing=false;
   if(!dialog){
     dialog=node("dialog");dialog.id="labDialog";dialog.setAttribute("aria-labelledby","labHeading");
     const header=box("lbHead"),labels=box("lbLabels");
     heading=node("h2");heading.tabIndex=-1;heading.id="labHeading";
     labels.append(node("small","","lbCategory"),heading);
     header.append(labels,btn("关闭",()=>{if(!storing)dialog.close()},"quiet lbClose"));
     content=box("lbBody");dialog.append(header,content);document.body.append(dialog);
     dialog.oncancel=ev=>{if(storing)ev.preventDefault()};
     dialog.onclose=async()=>{
       if(dialog.open)return;
       epoch++;content.replaceChildren();
       if(refreshNeeded&&user===currentAccount?.id){
         const owner=user;
         try{
           const fresh=await api("/api/dashboard");
           if(owner===currentAccount?.id&&!active){
             renderToday(fresh);
             if(currentPanel==="records"&&!$("home").hidden&&!Compare.showing())Daily.week();
           }
         }catch(e){note(e.message,true)}
       }
     };
   }
   dialog.showModal();
   return true;
 }
 function open(lesson,review=false,ed=edition,variant=false){
   if(!mount())return;
   if(review){page("正在读取操作图…","实验足迹");read({lesson},ed,variant)}
   else if(lesson&&find(lesson))start(find(lesson));
   else map();
 }
 // Public material only. Preparing a question never creates a practice record.
 let planIndex=deck.findIndex(e=>e.lesson==="data/平均值");
 function prepare(){
   if(!portable||!mount())return;
   page("先听学员讲，再给线索","指导备课","21 个知识点");
   const picker=box("lbPrepPick"),label=node("label","选知识点"),select=node("select"),rounds=box("lbPrepRounds");
   select.id=label.htmlFor="lbPrepChoice";
   for(const [i,e] of deck.entries()){
     const option=node("option",groups[i]+"　·　"+skill(e));option.value=String(i);select.append(option);
   }
   select.value=String(planIndex);
   const topic=box("lbPrepTopic"),card=box("lbAsk"),footer=box("lbFooter");
   const first=btn("原实验",()=>choose(false),"quiet lbPrepFirst"),second=btn("换条件",()=>choose(true),"quiet lbPrepSecond");
   function choose(variant){
     const lesson=deck[planIndex],e=variant?alternate(lesson.lesson):lesson;
     first.setAttribute("aria-pressed",String(!variant));
     second.setAttribute("aria-pressed",String(variant));
     topic.replaceChildren(small("口述条件　·　"+e.title),p(LabData.oral[e.ask].given));
     card.replaceChildren(small("先问这一句"),node("strong",e.ask,"lbOralTitle"));
     oralTools(card,e,edition);
     dialog.scrollTop=0;
   }
   select.onchange=()=>{planIndex=select.selectedIndex;choose(false)};
   rounds.setAttribute("role","group");rounds.setAttribute("aria-label","选择口述题");
   rounds.append(first,second);picker.append(label,select,rounds);
   topic.setAttribute("aria-live","polite");
   footer.append(btn("打开原实验",()=>start(deck[planIndex]),"lbPrepGo"),
     btn("看配套图解",()=>{dialog.close();Visual.open(Visual.deck[planIndex])},"quiet lbPrepVisual"));
   content.append(picker,topic,card,small("备课不留足迹。实际操作时，存下原实验才能换条件。"),footer);
   choose(false);up();
 }
 function home(root,rows){
   remember(rows);
   const text=records.size?"实验足迹 "+records.size+" / "+deck.length:"动手实验";
   root.append(btn(text,()=>open(),"quiet lbLaunch"));
 }
 function win(root,day,rows=[]){
   const cutoff=Date.parse(day+"T00:00:00+08:00")/1000;
   const item=rows.find(x=>x.finished>=cutoff&&x.finished<cutoff+86400);
   if(!item)return;
   const text="「"+skill(item)+"」"+(item.variant?"换条件后，":"")+(item.adjusted?"你调整后达成了目标":"首次核对就达成目标")+"　›";
   const show=btn(text,()=>open(item.lesson,true,item.edition,item.variant),"quiet tdWin labToday");
   show.title="回看本次自练 · "+help[item.hint];root.append(show);
 }
 function week(root,rows){
   if(!rows?.length)return;
   const group=node("section",undefined,"picWeek lbWeek");
   group.append(node("h3","动手实验 · 这周存下 "+rows.length+" 次"),small("每项的原实验和换条件练习各保留本版首次存下的操作图。可展开对照，讲讲为什么这样改。"));
   for(const x of rows){
     const row=box("picLine"),words=box("picCopy");
     words.append(strong(skill(x)+(x.variant?" · 换条件":"")),small(clock(x.finished)+" · "+tag(x)+" · "+help[x.hint]));
     row.append(words,btn("看操作图",()=>open(x.lesson,true,x.edition,x.variant),"quiet lbReview"));group.append(row);
   }
   root.append(group);
 }
 return {open,home,week,win,badge,find,deck,prepare};
})();
