"use strict";
const Confidence=(()=>{
 const levels=["没把握","有些把握","很有把握"];
 const names={miss:"很有把握，仍有失分",unsure:"没把握，实际答对",help:"有提示或帮助记录",pending:"等待批改",blank:"未作答",archived:"历史题版",other:"其他已评作答"};
 const prompts={
   miss:"当时是哪条线索让你很有把握？再读一遍题目，看看有没有漏掉一个条件。",
   unsure:"这次你用到了哪条线索？试着解释为什么可以排除另一个答案。",
   help:"请求帮助之前，你已经确定了什么？剩下哪一步还需要自己再试？",
   pending:"等老师批改后，再和交卷前的判断一起核对。",
   blank:"保留当时的判断。这次没有交出答案，先不判断把握是否准确。",
   archived:"原题已经换版。这份记录只供回看，不和新版合并。"
 };
 const box=cls=>node("div",undefined,cls),small=t=>node("small",t);
 const labelText=p=>levels[p.level-1];
 const resultText=x=>x.status==="blank"?"未答":x.status==="pending"?"待批改":(x.status==="correct"?"答对":"未得满分")+" · "+x.score+"/"+x.points+" 分";
 function question(d){
   const p=d.before.prediction,x=d.after||d.before;
   if(d.after&&(!d.ordered||p.kind==="archived"))return "时间顺序或题版无法核实，只回看两份记录。";
   if(p.kind==="archived"||!d.after&&p.kind==="blank")return prompts[p.kind];
   if(x.status==="pending"||x.status==="blank")return prompts[x.status];
   if(x.hint_match===false&&x.status==="correct")return "提示前的选择和交卷答案不同。哪条条件让你改了主意？试着不看提示再讲一次。";
   if(x.hint_match===true&&x.status==="wrong")return "提示前的选择符合参考答案。后来是哪一步让你改变了判断？";
   if(x.hint_match===true)return "提示前已选对。你当时还想确认什么？能自己找出核对的依据吗？";
   if(x.hint||x.prediction?.assisted||["看过提示","对照示范"].includes(x.reflection?.support))return prompts.help;
   if(d.after){
     if(x.status==="wrong")return "对照这次约定的检查动作，找出仍不确定的一步。你担心的地方和实际卡住的地方一样吗？";
     if(!x.prediction)return "这次没有记录把握。试着指出你用来核对答案的依据。";
     if(x.prediction.level===1)return "这次答对了，为什么仍觉得没把握？请用自己的话说出判断依据。";
     return "这次实际检查了哪一步？如果题目换个条件，原来的依据还成立吗？";
   }
   return ask(p);
 }
 const ask=p=>prompts[p.kind]||(p.status==="correct"?"如果题里有一条条件变了，你还会选同一个答案吗？":"哪一步让你犹豫？看一看那一步和实际失分有没有关系。");
 const btn=(label,fn,cls="quiet")=>{const b=action(label,fn);b.className=cls;return b};
 const key=(aid,q)=>({attempt_id:aid,question_id:q.question_id??q.id,version:q.version});
 const answered=v=>v!=null&&(typeof v!=="string"||v.trim())&&(!Array.isArray(v)||v.length>0);
 function init(paper){
   if(paper.mode!=="exam")paper.predictions=Object.assign(Object.create(null),paper.predictions||{});
 }
 function answer(paper,i){
   if(!paper.predictions||i!==activeIndex||paper.guide?.hint)return;
   const id=paper.questions[i].id,previous=paper.predictions[id];
   if(previous)delete paper.predictions[id];
   const root=$("confidenceBox");
   if(!previous&&!root.hidden&&answered(answers()[id]))return;
   paint(paper,i,!!previous);
 }
 function paint(paper,i,reset=false){
   const root=$("confidenceBox"),locked=paper.guide?.hint;
   root.replaceChildren();root.hidden=true;
   if(!paper.predictions)return;
   const id=paper.questions[i].id,selected=paper.predictions[id];
   if(locked){
     root.hidden=false;
     root.append(node("strong","请求提示前 · "+(selected?labelText(selected):"没有记录把握")),
       small("已保留当时的状态。你仍可以修改答案和理由。"));
     if(selected?.risk)root.append(node("p",selected.risk,"cfRiskText"));
     return;
   }
   if(!answered(answers()[id]))return;
   root.hidden=false;
   const intro=box("cfIntro"),choices=box("cfChoices"),extra=box("cfExtra");
   intro.append(node("strong","这题能答对吗？"),small("可跳过 · 不影响得分"));
   choices.setAttribute("role","group");choices.setAttribute("aria-label","交卷前对这道题的把握");
   const hint=small(reset?"答案已修改，请重新判断把握。":"改动答案会清除本题的把握和易错点。");
   function choose(level){
     paper.predictions[id]={level,risk:paper.predictions[id]?.risk||""};
     hint.textContent="改动答案会清除本题的把握和易错点。";
     update();Drafts.changed();
   }
   for(const [n,name] of levels.entries()){
     const b=node("button",name,"cfLevel");b.type="button";b.dataset.level=n+1;
     b.onclick=()=>choose(n+1);choices.append(b);
   }
   const label=node("label","最可能错在哪一步？"),risk=node("textarea"),tools=box("cfLine");
   label.htmlFor=risk.id="cfRisk";risk.rows=2;risk.maxLength=180;
   risk.value=selected?.risk||"";risk.placeholder="选填。写下一处想在交卷后核对的地方。";
   risk.oninput=()=>{paper.predictions[id].risk=risk.value;Drafts.changed(300)};
   const clear=btn("清除判断",()=>{
     delete paper.predictions[id];risk.value="";update();Drafts.changed();choices.firstChild.focus();
   },"quiet cfClear");
   tools.append(label,clear);extra.append(tools,risk);
   function update(){
     const value=paper.predictions[id]?.level;
     extra.hidden=!value;
     for(const b of choices.children)b.setAttribute("aria-pressed",String(Number(b.dataset.level)===value));
   }
   update();root.append(intro,choices,extra,hint);
 }
 function label(parent,x){
   if(x.confidence_level)parent.append(small((x.hint?"提示前":"交卷前")+" · "+levels[x.confidence_level-1]));
 }
 function pill(x,p){
   const el=node("span",labelText(p)+"　→　"+resultText(x),"cfPill");
   el.dataset.kind=p.kind;return el;
 }
 function result(parent,r,ready){
   const items=r.items.filter(q=>q.prediction);
   const self=r.guide?.step==="calibrate";
   if(!items.length&&!self)return;
   const block=node("section",undefined,"cfResult");
   block.append(node("h3",self?"自查后，我的判断变了吗？":"和交卷前的把握比一比"));
   const show=async k=>{if(!ready||await ready())await open(k)};
   if(self){
     const g=r.guide;
     block.append(btn("核对两次判断",()=>show(key(g.source_id,{id:g.source_question,version:g.source_version})),"cfPairBtn"));
   }
   for(const q of items){
     const p=q.prediction,link=box("cfLine"),copy=box("cfText");
     copy.append(small((r.items.indexOf(q)+1)+" · "+q.skill+(p.hinted?" · 提示前的判断":p.assisted?" · 有帮助记录":"")),pill({...q,status:p.status},p));
     if(p.risk)copy.append(node("p","当时担心　"+p.risk,"cfRiskText"));
     link.append(copy,btn(p.follow_id?"看自查记录":"核对判断",()=>show(key(r.attempt_id,q)),"quiet cfReview"));
     block.append(link);
   }
   parent.append(block);
 }
 function week(panel,d){
   if(!d?.records.length)return;
   const root=node("section",undefined,"cfWeek"),head=box("cfLine"),bands=box("cfBands"),list=box("cfList");
   head.append(node("h3","把握和结果一致吗？"),small("共记录 "+d.records.length+" 次"));
   for(const [i,c] of d.cells.entries()){
     const card=box("cfBand"),bar=node("progress");
     bar.max=c.total||1;bar.value=c.correct;
     bar.setAttribute("aria-label",levels[i]+" · "+c.total+" 次中 "+c.correct+" 次满分");
     card.append(small(levels[i]),node("strong",c.total?c.correct+" / "+c.total:"—"),bar);bands.append(card);
   }
   const included=d.cells.reduce((n,c)=>n+c.total,0);
   root.append(head,bands,small("满分次数 / 计入次数。当前题版计入 "+included+" 次，重做另计。请求提示或记录了帮助的作答单列。"));
   const counts=d.counts,tags=box("cfTags"),filters=[["all","全部"],["miss","有把握却失分"],["unsure","没把握却答对"],["help","有帮助"]];
   let chosen="all",limit=3;
   function render(){
     tags.replaceChildren();list.replaceChildren();
     for(const [name,title] of filters){
       const n=name==="all"?d.records.length:counts[name];if(!n)continue;
       const b=btn(title+" "+n,()=>{chosen=name;limit=3;render();tags.querySelector('[aria-pressed="true"]').focus()});
       b.setAttribute("aria-pressed",String(chosen===name));tags.append(b);
     }
     const rows=d.records.filter(x=>chosen==="all"||x.kind===chosen);
     for(const x of rows.slice(0,limit)){
       const item=box("cfLine"),copy=box("cfText"),time=new Date(x.submitted*1000).toLocaleString("zh-CN",{timeZone:"Asia/Shanghai",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false});
       copy.append(small(x.course+" · "+x.skill+" · "+time+(x.kind==="archived"?" · 历史版":x.assisted?" · 有帮助记录":"")),
         node("p",x.prompt,"cfQuestion"),pill(x,x));
       item.append(copy,btn(x.follow_id?"看自查记录":"核对判断",()=>open(key(x.attempt_id,x)),"quiet cfReview"));
       list.append(item);
     }
     if(rows.length>limit)list.append(btn("再看几条",()=>{limit+=5;render()}));
   }
   render();root.append(tags,list);
   const excluded=["pending","blank","archived"].filter(k=>counts[k]).map(k=>names[k]+" "+counts[k]+" 次");
   if(excluded.length)root.append(small("暂不统计 · "+excluded.join("，")));
   panel.append(root);
 }
 function sample(x,title){
   const p=x.prediction,section=box("cfSample");
   section.append(small(title+(x.hint?" · 请求提示前的把握":"")),p?pill(x,p):node("strong","未记把握 · "+resultText(x)));
   if(p?.risk)section.append(node("p","当时担心　"+p.risk,"cfRiskText"));
   if(x.hint){
     section.append(node("p","提示前作答　"+display(x.hint.response,x)));
     if(typeof x.hint_match==="boolean")section.append(small(x.hint_match?"提示前的选择符合参考答案":"提示前的选择与参考答案不同"));
   }
   section.append(node("p","交卷答案　"+display(x.response,x)));
   if(x.reasoning)section.append(node("p","判断依据　"+x.reasoning));
   if(x.feedback)section.append(node("p","批改意见　"+x.feedback));
   const support=x.reflection?.support;
   if(x.hint||support&&support!=="未记录"||p?.assisted)section.append(small([
     x.hint?"请求过系统提示":"",support&&support!=="未记录"?"自报"+support:"",p?.assisted&&!x.hint?"有帮助记录":""
   ].filter(Boolean).join(" · ")));
   return section;
 }
 function share(root,d){
   const panel=node("details",undefined,"cfShare"),options=box("cfTools"),preview=node("textarea");
   preview.readOnly=true;preview.rows=5;preview.setAttribute("aria-label","给指导者的核对提问");
   function opt(t){const l=node("label"),el=node("input");el.type="checkbox";l.append(el,document.createTextNode(t));options.append(l);return el}
   const risk=opt("附上易错点"),work=opt("附上题目、作答和依据");
   const status=small("");
   function update(){
     const lines=[d.skill+" · 把握核对"];
     if(work.checked)lines.push(d.before.prompt);
     for(const [name,x] of [["原作答",d.before],["同题自查",d.after]]){
       if(!x)continue;
       const p=x.prediction;
       lines.push(name+" · "+(p?labelText(p):"未记录把握")+" · "+resultText(x));
       if(x.hint||p?.assisted||["看过提示","对照示范"].includes(x.reflection?.support))lines.push(x.hint?(p?"请求过系统提示，把握记于提示前。":"请求过系统提示。"):"有帮助记录。");
       if(risk.checked&&p?.risk)lines.push("当时担心　"+p.risk);
       if(work.checked)lines.push("作答　"+display(x.response,x),"依据　"+(x.reasoning||"未记录"));
     }
     lines.push("请先问我当时为什么这样判断，再帮我选一个能检查的动作。先别给答案。");
     preview.value=lines.join("\n");status.textContent="请核对预览后自行分享。";
   }
   options.onchange=update;update();
   panel.append(node("summary","请 Dot 或老师追问一步"),options,preview,btn("复制提问",async()=>{
     try{await navigator.clipboard.writeText(preview.value);status.textContent="已复制，尚未发送。"}
     catch{preview.focus();preview.select();status.textContent="请手动复制选中的文字。"}
   }),status);root.append(panel);
 }
 async function open(k){
   const dialog=$("confidenceDialog");
   if(active||busy||dialog.open)return;
   let dirty=false,saving=false;
   const close=()=>{
     if(saving||dirty&&!confirm("放弃尚未保存的检查动作？"))return false;
     dialog.close();return true;
   };
   const before=e=>{if(saving||dirty){e.preventDefault();e.returnValue=true}};
   window.addEventListener("beforeunload",before);
   dialog.oncancel=e=>{e.preventDefault();close()};
   dialog.onclose=()=>{window.removeEventListener("beforeunload",before);dialog.replaceChildren()};
   dialog.replaceChildren(node("p","正在核对原答卷…"));dialog.showModal();
   try{
     const d=await api("/api/confidence/open",k);if(!dialog.open)return;
     const p=d.before.prediction,header=box("cfTop"),copy=box("cfText"),body=box("cfBody"),pair=box("cfPair");
     const title=node("h2",d.after?"自查后，判断变了吗？":p.kind==="other"?"回看当时的判断":names[p.kind]);
     title.id="cfTitle";title.tabIndex=-1;
     copy.append(small(d.course+"　/　"+d.skill),title);header.append(copy,btn("关闭",close,"quiet cfClose"));
     dialog.replaceChildren(header,body);
     pair.append(sample(d.before,"原作答"));
     if(d.after)pair.append(sample(d.after,"同题自查"));
     const probe=box("cfProbe");
     probe.append(node("strong",d.after?"再问自己":"先想一想"),node("p",question(d)));
     body.append(node("p",d.before.prompt,"cfPrompt"),pair,probe);
     if(d.guide){
       const task=box("cfTask");
       task.append(small(d.guide.mentor+" · 自查动作"),node("strong",d.guide.criterion));body.append(task);
     }
     if(d.check)body.append(node("p",(d.check.reviewer==="本人"?"本人核对":"转记 "+d.check.reviewer+" 的反馈")+" · "+d.check.verdict+"　"+d.check.note,"cfCheckNote"));
     if(!d.after)share(body,d);
     const controls=box("cfTools"),msg=node("p","","cfMessage");msg.setAttribute("role","status");
     if(d.after){
       if(d.after.status==="correct"&&d.ordered&&p.kind!=="archived")controls.append(btn("自主检查",()=>{if(close())return Method.open(d.after.attempt_id)},"mdOffer"));
       controls.append(btn(d.check?"回看指导反馈":"对照两次作答",()=>{if(close())Compare.open(d.after.attempt_id,true)},"cfCompare"));
       body.append(small("同题重做可能受上次讲解影响。请结合判断依据，换个情境再检验。"));
     }else if(!["archived","pending","blank"].includes(p.kind)){
       const form=box("cfForm"),mentor=node("select"),criterion=node("textarea");
       if(!d.guide){
         const who=node("label","动作来源"),what=node("label","这次先检查哪一步？");
         who.htmlFor=mentor.id="cfMentor";what.htmlFor=criterion.id="cfCriterion";
         for(const s of ["","自主练习","Dot","指导老师"])mentor.append(new Option(s||"请选择",s));
         criterion.rows=2;criterion.maxLength=600;criterion.placeholder="例如，先圈出题目问的对象，再排除一个不符合的选项。";
         const left=box("cfField"),right=box("cfField");
         left.append(who,mentor);right.append(what,criterion);form.append(left,right);
         form.oninput=form.onchange=()=>{dirty=true;msg.textContent=""};body.append(form);
       }
       controls.append(btn(d.guide?"继续同题自查":"保存并同题自查",async()=>{
         const chosen=d.guide||{mentor:mentor.value,criterion:criterion.value.trim()};
         if(!chosen.mentor||!chosen.criterion){msg.textContent="请选择来源，并写下一个具体的检查动作。";(!chosen.mentor?mentor:criterion).focus();return}
         if(saving||busy||active)return;
         saving=busy=mentor.disabled=criterion.disabled=true;
         try{
           const paper=await api("/api/confidence/start",{...k,...chosen});
           dirty=false;dialog.close();showQuiz(paper);
         }catch(e){msg.textContent=e.message}
         finally{saving=busy=mentor.disabled=criterion.disabled=false}
       },"cfStart"));
     }
     controls.append(btn("看原答卷",()=>{if(close())return Daily.evidence(k.attempt_id,k)},"quiet cfOriginal"));
     body.append(controls,msg);
     if(d.after)share(body,d);
     title.focus({preventScroll:true});dialog.scrollTop=0;
   }catch(e){dialog.close();throw e}
 }
 return {init,paint,answer,result,label,week,open};
})();
