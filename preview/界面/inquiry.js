"use strict";
const Inquiry=(()=>{
 const states={recall:"待再讲",asked:"待出例",ready:"待解释",explained:"待核对",reviewed:"已复盘"};
 const SUPPORT=["独立解释","看过提示","对照过示范"];
 const authors=["Dot","指导老师","自己"];
 const box=cls=>node("div",undefined,cls);
 const help=t=>node("small",t,"iqHelp");
 function field(parent,id,label,control){
   const name=node("label",label);name.htmlFor=id;control.id=id;
   parent.append(name,control);return control;
 }
 function area(parent,id,label,placeholder,max,rows,value=""){
   const el=node("textarea");el.maxLength=max;el.rows=rows;el.placeholder=placeholder;el.value=value||"";
   return field(parent,id,label,el);
 }
 function select(parent,id,label,choices,value){
   const el=node("select");el.append(new Option("请选择",""));
   for(const name of choices)el.append(new Option(name,name));
   el.value=value||"";
   return field(parent,id,label,el);
 }
 function quote(parent,title,text,cls=""){
   const el=box("iqQuote "+cls);
   el.append(node("strong",title),node("p",text));parent.append(el);
 }
 function prompt(parent,q){
   const el=node("details",undefined,"iqPrompt");el.append(node("summary","回看原题"),node("p",q.prompt));
   for(const option of q.options||[])el.append(node("div",option));
   parent.append(el);
 }
 function trace(parent,r){
   const g=r.guide,h=g.hint,q=r.items[0];
   parent.append(node("h3",h?"对照两次尝试，你发现了什么？":"你还想弄清哪一步？"));
   const attempt=(title,v,reason,cls)=>quote(parent,title+"　·　"+display(v,q),reason||"未记录判断依据",cls);
   if(h)attempt("提示前",h.response,h.reasoning,"first");
   attempt("交卷时",q.response,g.reasoning,"last");
   prompt(parent,q);
 }
 function question(parent,row){
   quote(parent,"我的问题",row.question,"last");
   if(row.guess.trim())quote(parent,"当时的猜想",row.guess,"first");
 }
 function example(parent,row){
   quote(parent,row.author+"出的新例",row.scenario,"last");
   quote(parent,"核对标准",row.criterion,"first");
 }
 function explanation(parent,row){
   quote(parent,"首次解释 · 自报"+row.support,row.explanation,"last");
 }
 function share(parent,row,q,check){
   const panel=box("iqShare"),head=node("strong",check?"请指导者核对":"请指导者出一个新例");
   const opts=box("iqOpts"),preview=node("textarea"),status=help("");
   status.setAttribute("role","status");
   const include=(label)=>{
     const el=node("input"),item=node("label");el.type="checkbox";item.append(el,document.createTextNode(label));opts.append(item);
     el.onchange=render;return el;
   };
   const guess=!check&&row.guess.trim()?include("附上猜想"):null;
   const source=!check?include("附上原题"):null;
   const answer=check?include("附上首次解释和帮助情况"):null;
   function render(){
     const lines=["我的问题",row.question];
     if(guess?.checked)lines.push("我的猜想",row.guess);
     if(source?.checked)lines.push("原题",q.prompt,...(q.options||[]));
     if(check){
       lines.push("新例",row.scenario,"核对标准",row.criterion);
       if(answer.checked)lines.push("我的解释（"+row.support+"）",row.explanation);
       lines.push("请按标准指出有依据的一步，再追问一个还缺少的条件。先让我自己修正。");
     }else lines.push("请给我一个只改变关键条件的新例和一条核对标准，先不要给答案。等我解释后，再追问这条规则适用的范围。");
     preview.value=lines.join("\n");status.textContent="";
   }
   preview.readOnly=true;preview.rows=5;preview.id="iqPreview";preview.setAttribute("aria-label","将要复制的完整内容");
   const copy=action("复制给 Dot 或老师",async()=>{
     try{await navigator.clipboard.writeText(preview.value);status.textContent="已复制，请自行粘贴给指导者。"}
     catch{preview.focus();preview.select();status.textContent="已选中，请手动复制。"}
   });
   panel.append(head,opts,preview,help("只复制预览里的文字，不会自动发送。"),copy,status);
   parent.append(panel);render();
 }
 async function open(selected=null){
   const dialog=$("inquiryDialog");
   if(active||busy||dialog.open)return;
   let menu=[],result,row,dirty=false,saving=false,changed=false;
   const leave=()=>!saving&&(!dirty||confirm("当前输入还未保存，确定要放弃这些修改吗？"));
   const before=e=>{if(dirty||saving){e.preventDefault();e.returnValue=true}};
   const close=()=>{if(leave())dialog.close()};
   dialog.oncancel=e=>{e.preventDefault();close()};
   dialog.onclose=()=>{
     window.removeEventListener("beforeunload",before);dialog.replaceChildren();
     if(changed)api("/api/dashboard").then(renderToday).catch(e=>note(e.message,true));
   };
   window.addEventListener("beforeunload",before);
   dialog.replaceChildren(node("p","正在读取本次练习…","iqWait"));dialog.showModal();
   async function load(aid){
     const r=await api("/api/results/"+encodeURIComponent(aid));
     if(!r.guide)throw Error("请从指导练习进入追问。");
     if(!dialog.open)return;
     result=r;row=r.guide.inquiry;paint();
   }
   function paint(edit=null,message=""){
     dirty=false;
     const aid=result.attempt_id,q=result.items[0];
     const mode=edit||row?.stage||"new";
     const retell=async()=>{close();await Recall.open(aid)};
     const top=box("iqTop"),identity=box("iqIdentity"),heading=node("h2","我的追问");
     heading.id="inquiryHeading";heading.tabIndex=-1;
     identity.append(node("small",q.course+"　/　"+q.skill),heading);
     const exit=action("关闭",close);exit.id="iqClose";
     top.append(identity,exit);
     const list=node("select");list.id="iqPicker";list.setAttribute("aria-label","选择个人追问");
     const entries=menu.filter(x=>x.attempt_id!==aid);
     if(entries.length){
       list.append(new Option(row?states[row.stage]+" · "+q.skill+" · "+row.question.slice(0,48):"本次练习 · "+q.skill,aid));
       for(const x of entries)list.append(new Option(states[x.stage]+" · "+x.skill+" · "+x.label,x.attempt_id));
       list.onchange=async()=>{
         const next=list.value;list.value=aid;if(!leave())return;
         try{lock(true);await load(next)}catch(e){warn(e.message)}finally{lock(false)}
       };
       top.insertBefore(list,exit);
     }
     const steps=node("ol",undefined,"iqSteps"),step=mode==="recall"?4:["new","asked","ready","explained","reviewed"].indexOf(mode);
     ["提出问题","换个例子","解释依据","核对反馈"].forEach((name,i)=>{
       const item=node("li",undefined,i<step?"done":i===step?"now":"");
       if(i===step)item.setAttribute("aria-current","step");
       item.append(node("span",i<step?"✓":String(i+1)),document.createTextNode(name));steps.append(item);
     });
     const grid=box("iqBody"),left=box("iqLeft"),right=box("iqRight"),buttons=box("iqActions");
     const status=node("p",message,"iqStatus");status.setAttribute("role","status");
     const warn=msg=>{status.textContent=msg;status.classList.add("iqError");status.scrollIntoView({block:"nearest"})};
     const lock=on=>{saving=on;dialog.querySelectorAll("button,select,textarea,input").forEach(el=>el.disabled=on)};
     const put=(id,label,fn,primary=true)=>{
       const el=action(label,async()=>{try{await fn()}catch(e){warn(e.message)}});
       el.id=id;if(primary)el.className="iqMain";buttons.append(el);
     };
     async function save(action,fields,msg){
       if(saving)return;
       if(Object.entries(fields).some(([k,v])=>k!=="guess"&&!v.trim())){warn("请补齐必填内容，并选好相应的选项。");return}
       const revision=row?.revision||0;
       lock(true);
       try{
         row=await api("/api/guide/inquiry",{attempt_id:aid,action,revision,...fields});
         menu=[{attempt_id:aid,stage:row.stage,skill:q.skill,label:row.question.slice(0,48)},...entries];
         changed=true;paint(null,msg);
       }finally{lock(false)}
     }
     grid.append(left,right);
     right.oninput=()=>{dirty=true;status.classList.remove("iqError");status.textContent="还有修改未保存。"};
     if(mode==="recall"){
       quote(left,"我当时的问题",row.question,"last");
       right.append(node("h3","现在能自己讲清吗？"),node("p","已到再讲时间。先凭记忆回答，再对照上次的解释和反馈。"));
       right.append(help("想先看原话时，可在再讲页点「先看上次记录」。这次会注明看过记录。"));
       put("iqRetell","去隔天再讲",retell);
     }else if(mode==="new"){
       trace(left,result);
       right.append(node("h3","写下你真正想问的"),help("选一个条件。把它换掉，你还会用同样的方法吗？"));
       const ask=area(right,"iqAsk","我的问题","如果把……换成……，为什么还可以这样判断？",800,3,row?.question);
       const prior=result.guide.reflection?.detail;
       if(prior?.trim()){
         const recall=node("details",undefined,"iqPrompt");
         const reuse=action("用这句提问",()=>{
           if(ask.value.trim())return;
           ask.value=prior;ask.dispatchEvent(new Event("input",{bubbles:true}));ask.focus();
         });
         reuse.id="iqReuse";reuse.hidden=!!ask.value.trim();
         ask.oninput=()=>{reuse.hidden=!!ask.value.trim()};
         recall.append(node("summary","查看我在自评里写下的话"),node("p",prior),reuse);
         left.append(recall);
       }
       const guess=area(right,"iqGuess","我的猜想（选填）","我觉得只有在……时才成立，因为……",600,2,row?.guess);
       put("iqSave","保存问题，整理给指导者",()=>save("ask",{question:ask.value,guess:guess.value},"已保存原话。等收到新例再继续。"));
       right.append(help("保存到个人记录。下一步可预览要分享的文字。"));
     }else if(mode==="asked"){
       share(left,row,q,false);
       right.append(node("h3","换一个条件再试"),help("把 Dot 或老师给的新例记在这里，也可以自己出题。先不看答案，等解释后再核对。"));
       const author=select(right,"iqAuthor","谁出的例子",authors,row.author);
       const scenario=area(right,"iqScenario","没做过的新例","只写条件和要解决的问题，先不填解法。",1200,3,row.scenario);
       const criterion=area(right,"iqCriterion","怎样算讲清楚","例如，能说清哪个条件变了，为什么影响结论。",600,2,row.criterion);
       put("iqSet","开始解释",()=>save("example",{author:author.value,scenario:scenario.value,criterion:criterion.value},"新例已保存。先自己试一遍。"));
       if(!row.scenario)put("iqEdit","改问题",()=>{if(leave())paint("new")},false);
     }else if(mode==="ready"){
       left.append(node("h3","现在换你来讲"));
       example(left,row);
       const fold=node("details",undefined,"iqPrompt");fold.append(node("summary","回看问题和猜想"));question(fold,row);left.append(fold);
       right.append(node("h3","写出自己的判断依据"),help("先作判断，再说出依据。试着解释，换掉哪个条件后结论会改变。"));
       const explanation=area(right,"iqExplain","我的解释","我认为……，因为题目中的……。如果……",1600,5,row.explanation);
       const support=select(right,"iqSupport","这次用了什么帮助",SUPPORT,row.support);
       const body=()=>({explanation:explanation.value,support:support.value});
       right.append(help("提交后保留首次解释。还没想好，可以先存草稿。"));
       put("iqSubmit","提交并保留解释",()=>save("explain",body(),"解释已保留。可以带着它请指导者核对。"));
       put("iqDraft","存草稿",()=>save("draft",body(),"草稿已保存，可以关闭后再继续。"),false);
       if(!row.explanation)put("iqFix","改新例",()=>{if(leave())paint("asked")},false);
     }else if(mode==="explained"){
       explanation(left,row);share(left,row,q,true);
       right.append(node("h3","对照标准，检查解释"),node("p",row.criterion,"iqRule"));
       const duo=box("iqDuo"),from=box(""),conclusion=box("");duo.append(from,conclusion);right.append(duo);
       const who=select(from,"iqReviewer","反馈来自",authors,row.reviewer);
       const verdict=select(conclusion,"iqVerdict","核对结果",["能解释","仍需练习","证据不足"],row.verdict);
       const feedback=area(right,"iqFeedback","具体反馈","哪句话有依据？还漏了哪个条件？",1000,2,row.feedback);
       quote(right,"回到最初的问题",row.question,"last");
       const takeaway=area(right,"iqTakeaway","我现在怎样回答最初的问题","用自己的话补上规则的适用条件，或写下还需验证的地方。",600,3,row.takeaway);
       right.append(help("由你转记或自查，不参与评分或复习排期。"));
       put("iqRecord","保存复盘",()=>save("review",{reviewer:who.value,verdict:verdict.value,feedback:feedback.value,takeaway:takeaway.value},"已保存。点「隔天再讲」可查看下次时间和对照记录。"));
     }else{
       left.append(node("h3","从问题到解释"));question(left,row);
       example(left,row);explanation(left,row);
       right.append(node("h3","再答一次最初的问题"),node("p",row.takeaway,"iqAnswer"));
       quote(right,(row.reviewer==="自己"?"自己核对":row.reviewer+" 的反馈（转记）")+" · "+row.verdict,row.feedback,"first");
       const advised=row.verdict==="能解释"&&row.support==="独立解释"?"下次合上这份记录，找一道新题再讲一次。":"把仍需帮助的条件带回指导练习，再用一道题检验。";
       right.append(node("p",advised,"iqRule"),help("这是个人复盘记录，未计入成绩、独立换题或到期复习。"));
       right.append(help("回题库时只带入核对标准。开题前可调整要求和标准。"));
       put("iqPractice","带标准回题库",async()=>{
         close();
         await Guide.open({question_id:q.id,version:q.version,report_id:aid},{
           fromInquiry:true,mentor:"自主练习",criterion:row.criterion,
           summary:"我想再试一次独立解释，请先听我说判断依据。",
           task:"先不看提示作答，再说明用了哪个条件。这个条件改变后，结论还成立吗？"
         });
       });
       put("iqRetell","隔天再讲",retell,false);
       put("iqRevise","修改复盘",()=>paint("explained"),false);
       put("iqFinish","完成",close,false);
     }
     if(edit)put("iqCancel","取消修改",()=>{if(leave())paint()},false);
     right.append(buttons,status);
     dialog.replaceChildren(top,steps,grid);
     dialog.scrollTop=0;heading.focus({preventScroll:true});
   }
   try{
     menu=await api("/api/guide/inquiries");
     if(!dialog.open)return;
     await load(selected||menu[0]?.attempt_id);
   }catch(e){dialog.close();throw e}
 }
 return {open};
})();
