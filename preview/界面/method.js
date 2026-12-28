"use strict";
const Method=(()=>{
 const labels={waiting:"已约好新题",ready:"今天可以试一道",draft:"继续上次的新题",correct:"答对 · 待核对",wrong:"未得满分 · 待核对",blank:"空答 · 证据不足",pending:"等待批改",archived:"题目已换版",changed:"作答记录有变化",clock:"时间待核实",missing:"需要补题",used:"需要另一道新题",retry_first:"先完成同题自查",blank_source:"先完成同题自查",unsettled:"还有待核实的作答",correct_first:"先订正同一知识点的错题"};
 const fields={before_reason:"提醒前的思路",before_answer:"提醒前的简答",final_reason:"交卷时的思路",final_answer:"交卷时的简答"};
 const box=cls=>node("div",undefined,cls),p=s=>node("p",s),small=s=>node("small",s);
 const btn=(s,fn,cls="quiet")=>{const b=action(s,fn);b.className=cls;return b};
 const when=t=>new Date(t*1000).toLocaleString("zh-CN",{timeZone:"Asia/Shanghai",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false});
 const waiting=x=>x.state==="waiting"?when(x.due)+" 起":labels[x.state];
 function row(x){
   const line=box("mdRow"),copy=box("mdCopy"),title=x.state==="reviewed"?x.label+" · "+x.decision:waiting(x);
   copy.append(small(x.course+" / "+x.skill+"　·　第 "+x.round+" 轮"),node("strong",title));
   const text=["correct","wrong","blank"].includes(x.state)?"核对依据":x.state==="ready"?"去做新题":x.state==="draft"?"继续练习":x.submitted?"查看记录":"查看安排";
   line.append(copy,btn(text,()=>open(x.source_id,x.round),"quiet mdView"));return line;
 }
 function list(root,items,max){
   root.append(...items.slice(0,max).map(row));
   if(items.length>max){
     const rest=node("details");rest.append(node("summary","另外 "+(items.length-max)+" 轮"),...items.slice(max).map(row));root.append(rest);
   }
 }
 function home(items=[]){
   const root=$("methodDesk");root.replaceChildren();root.hidden=!items.length;
   if(items.length){root.append(node("h3","自主检查"));list(root,items,1)}
 }
 function week(panel,items=[]){
   if(!items.length)return;
   const root=node("section",undefined,"mdWeek");
   root.append(node("h3","新题里用上了哪一步？"),small("按交卷周回看。答题结果和检查动作分别核对。"));
   list(root,items,3);panel.append(root);
 }
 function result(parent,r,ready){
   if(!r.method&&(r.pending||r.score!==r.max_points||!r.max_points))return;
   const wrap=box("mdRow mdResult"),copy=box("mdCopy"),m=r.method;
   copy.append(node("strong",m?"这次用上了约定的方法吗？":"换一道新题，还能想起这一步吗？"),
     small(m?"从作答原文找依据，再决定下一步。":"隔几天再尝试，开题时先收起检查动作。"));
   wrap.append(copy,btn(m?"核对自主检查":"自主检查",async()=>{
     if(await ready())await open(m?.source_id||r.attempt_id,m?.round||0);
   },m?"mdReview":"mdOffer"));parent.append(wrap);
 }
 function field(root,id,label,values,value="",placeholder=""){
   const wrap=box("mdField"),el=node(values?"select":"textarea"),name=node("label",label);
   name.htmlFor=el.id="md"+id;
   if(values)for(const x of values)el.append(new Option(x||"请选择",x));
   else{el.maxLength=600;el.rows=2;el.placeholder=placeholder}
   el.value=value;wrap.append(name,el);root.append(wrap);return el;
 }
 function interval(parent){return field(parent,"Days","多久以后再练？",["1 天","3 天","7 天"],"3 天")}
 function supply(body,d){
   if(!d.supply||d.supply==="ready")return;
   const hint=box("mdWarn");
   hint.append(node("strong",labels[d.supply]));
   if(["used","missing"].includes(d.supply)){
     hint.append(p("可以先约时间。开题需要一道同知识点、没有见过的新题。"));
     const ask=node("details");
     ask.append(node("summary","请内容管理员补题"),p("请给「"+d.course+" / "+d.chapter+" / "+d.skill+"」补充不同题干和情境的练习。可先检查换题、再讲验证和隔天换题题包。"));
     hint.append(ask);
   }else hint.append(p("满足条件后再打开安排，系统会重新检查。"));
   body.append(hint);
 }
 function offer(body,d,run){
   const intro=box("mdIntro"),form=box("mdForm"),pair=box("mdPair");
   intro.append(node("strong","只约一个看得见的动作"),p("换一道题，先收起这条提醒。交卷后，再从自己的答案或理由里找出用过它的那句话。"));
   const method=field(form,"Method","下次，我要怎么检查？",null,d.method);
   const mentor=field(pair,"Mentor","动作来源",["自主练习","Dot","指导老师"],d.mentor),days=interval(pair);
   form.append(pair);body.append(intro,form);supply(body,d);
   body.append(btn("约好下一次",()=>run("plan",{mentor:mentor.value,method:method.value.trim(),days:parseInt(days.value)}),"mdPlan"));
 }
 function tick(body,d,run){
   const card=box("mdIntro"),can=["ready","draft"].includes(d.state);
   card.append(node("strong",when(d.due)+" 起 · 北京时间"),p(can?"先自己作答，把想法写下来。卡住时可以请求一次提醒。":"先收起约定的方法，到时从「今天」打开这道练习。"));
   body.append(card);supply(body,d);
   const tools=box("mdTools");
   if(can)tools.append(btn(d.state==="ready"?"开始新题":"继续练习",()=>run("start"),"mdStart"));
   else tools.append(btn("重新检查",()=>run("open")));
   if(!d.attempt_id)tools.append(btn("取消安排",()=>{if(confirm("取消本轮安排？之前的核对记录会保留。"))return run("stop")},"quiet mdStop"));
   body.append(tools);
 }
 function question(d){
   const x=d.sample,r=d.review;
   if(x.status==="blank")return "先不选答案，你能指出题目要求你找什么吗？";
   if(x.status==="pending")return "你最希望老师核对哪一步？先指出那句话。";
   if(r?.verdict==="还没用上")return "下次读到题目里的哪个词，你会停下来做这一步？";
   if(!Object.keys(d.blocks).length||r?.verdict==="证据不足")
     return x.status==="correct"?"这次答对了。换个条件，你会怎样检查？下次把过程写在交卷前。":"你能先说出一个确定的条件，再写下打算怎么检查吗？";
   if(r?.verdict==="原文能看出"&&x.status==="wrong")return "这一步检查到了什么？从引用的那句话到最后的答案，哪里还需要再核对？";
   if(r?.label==="提醒后有依据")return "合上提醒，你能用自己的话再说一次刚才的检查顺序吗？";
   if(r?.label==="提醒前有依据")return "提醒前你已经写出了这一步，当时还想确认什么？";
   if(r?.support==="还得到过帮助")return "有人帮了哪一步？下次想先自己试哪一段？";
   if(d.hinted)return "对比提醒前和交卷时的两段话，哪一步是后来补上的？";
   if(x.status==="wrong")return "对照题目和你的理由，哪一个条件还没有核对？";
   return r?"如果题目换一个条件，你会保留哪一步，又要改哪一步？":"哪句话能看出你检查过答案？试着指出它。";
 }
 function share(root,d){
   const panel=node("details",undefined,"mdShare"),opt=node("input"),label=node("label"),preview=node("textarea"),status=small("");
   opt.type="checkbox";label.append(opt,document.createTextNode("附上约定动作、题目和作答原文"));
   preview.readOnly=true;preview.rows=4;preview.setAttribute("aria-label","给指导者的提问预览");
   function update(){
     const lines=["我刚做了一个新情境的练习。请先问我检查了哪一步，让我指出当时写过的依据，再和我商量下一次怎么练。"];
     if(opt.checked){
       lines.push("约定动作　"+d.method,"题目　"+d.sample.prompt,"请先这样问我　"+question(d));
       for(const [label,x] of [["提醒前",d.sample.hint],["交卷时",d.sample]]){
         if(x)lines.push(label+"　"+display(x.response,d.sample),"思路　"+(x.reasoning||"未写"));
       }
     }
     preview.value=lines.join("\n");status.textContent="仅生成预览，请自行决定是否分享。";
   }
   opt.onchange=update;update();
   panel.append(node("summary","请 Dot 或老师帮我核对"),label,preview,btn("复制提问",async()=>{
     try{await navigator.clipboard.writeText(preview.value);status.textContent="已复制，尚未发送。"}
     catch{preview.select();status.textContent="请手动复制选中的文字。"}
   }),status);root.append(panel);
 }
 function reviewForm(root,d,run){
   const form=box("mdForm"),pair=box("mdPair"),next=box("mdPair"),sourceBox=box("mdForm"),blocks=Object.keys(d.blocks);
   form.append(node("h3","核对检查动作"),pair);
   const reviewer=field(pair,"Reviewer","核对人",["本人","Dot","指导老师"],"本人");
   const support=field(pair,"Support","系统提醒以外的帮助",["未核实","没有其他帮助","还得到过帮助"],"未核实");
   const possible=blocks.length&&d.state!=="blank";
   const verdict=field(form,"Verdict","作答中有没有这一步？",possible?["","原文能看出","还没用上","证据不足"]:["证据不足"],possible?"":"证据不足");
   if(!possible)form.append(small("缺少答案或文字依据，暂时无法判断。"));
   const from=field(sourceBox,"Source","原文位置",blocks.map(k=>fields[k]),fields[blocks[0]]);
   const quote=field(sourceBox,"Quote","保留一句原话",null);
   const key=()=>blocks[from.selectedIndex];
   function fill(){quote.value=(d.blocks[key()]||"").trim().slice(0,600)}
   from.onchange=fill;fill();
   sourceBox.append(small("可删去前后多余的文字，留下连续的原句。"));form.append(sourceBox);
   const note=field(form,"Note","具体看到了什么？",null,"","写下检查了哪一步，或还缺什么依据。");
   form.append(next);
   const decision=field(next,"Decision","下一步",["","继续练","调整动作","结束"]),days=interval(next);
   const adjust=field(form,"Adjust","换成哪一个动作？",null,"","写下下一次能检查的动作。");
   function change(){
     sourceBox.hidden=verdict.value!=="原文能看出";
     days.parentElement.hidden=!decision.value||decision.value==="结束";
     adjust.parentElement.hidden=decision.value!=="调整动作";
   }
   decision.onchange=verdict.onchange=change;change();
   const submit=btn("保存核对",()=>run("review",{
     reviewer:reviewer.value,support:support.value,verdict:verdict.value,
     field:sourceBox.hidden?"":key(),quote:sourceBox.hidden?"":quote.value.trim(),note:note.value.trim(),
     decision:decision.value,adjust:adjust.parentElement.hidden?"":adjust.value.trim(),days:days.parentElement.hidden?0:parseInt(days.value)
   }),"mdSave");
   form.append(small("保存后不能修改。继续或调整会同时约好下一轮。"),submit);
   root.append(form);
   return k=>{
     verdict.value="原文能看出";change();from.value=fields[k];fill();
     quote.dispatchEvent(new Event("input",{bubbles:true}));quote.focus();quote.scrollIntoView({block:"center"});
   };
 }
 function evidence(body,d,run){
   const x=d.sample,r=d.review,grid=box("mdGrid"),left=box("mdColumn"),right=box("mdColumn"),intro=box("mdIntro");
   const score=x.status==="blank"?"未作答":x.status==="pending"?"待批改":(x.status==="correct"?"答对":"未得满分")+" · "+x.score+"/"+x.points+" 分";
   const grade=node("div",score,"mdBadge"),top=box("mdRow");
   top.append(node("strong","约定动作"),grade);
   intro.append(top,p(d.method),small((d.hinted?"请求过系统提醒":"未请求系统提醒")+"　·　"+(x.reflection?.support&&x.reflection.support!=="未记录"?"自评 "+x.reflection.support:r?"其他帮助已在核对记录中注明":"其他帮助另行核实")));
   if(["archived","clock","changed","retry_first"].includes(d.state))body.append(node("strong",labels[d.state]+"，仅保留记录供回看。","mdWarn"));
   body.append(intro,grid);grid.append(left,right);
   left.append(node("h3","当时怎么想的？"),p(x.prompt));
   let cite;
   if(r){
     const saved=box("mdSaved");
     saved.append(small((r.reviewer==="本人"?"本人核对":"转记 "+r.reviewer+" 的反馈")+" · "+r.support),node("h3",r.label));
     if(r.quote)saved.append(small(fields[r.field]),node("blockquote",r.quote));
     saved.append(p(r.note),node("strong",r.decision+(r.days?" · 约在 "+r.days+" 天后":"")));
     if(r.adjust)saved.append(p(r.adjust));
     if(d.latest>d.round)saved.append(btn("查看最新安排",()=>run("open",{round:0}),"mdNext"));
     right.append(saved);
   }else if(["correct","wrong","blank"].includes(d.state))cite=reviewForm(right,d,run);
   else right.append(p(d.state==="pending"?"简答题批改后，再回来核对。":"本轮暂时不能核对。"));
   for(const [tag,s] of [["before",x.hint],["final",x]]){
     if(!s)continue;
     const card=box("mdSample");
     card.append(node("strong",tag==="before"?"请求提醒前":"交卷时"));
     if(x.type!=="short"||!d.blocks[tag+"_answer"])card.append(p("作答　"+display(s.response,x)));
     for(const k of [tag+"_answer",tag+"_reason"]){
       const text=d.blocks[k];if(!text)continue;
       const para=p(""),at=r?.field===k?text.indexOf(r.quote):-1;
       if(at>=0)para.append(document.createTextNode(text.slice(0,at)),node("mark",r.quote),document.createTextNode(text.slice(at+r.quote.length)));
       else para.textContent=text;
       card.append(small(k.endsWith("_answer")?"简答原文":"思路原文"),para);
       if(cite&&d.state!=="blank")card.append(btn("引用这段",()=>cite(k),"quiet mdCite"));
     }
     if(!s.reasoning)card.append(small("未写判断依据"));
     left.append(card);
   }
   if(x.feedback)left.append(p("批改意见　"+x.feedback));
   const probe=box("mdProbe");
   probe.append(node("strong","一起想一想"),p(question(d)));left.append(probe);
   if(!r)left.append(small("得分与检查动作分开核对。没有请求系统提醒，也可能得到过其他帮助。"));
   share(left,d);
 }
 async function open(source_id,n=0){
   const dialog=$("methodDialog");
   if(active||busy||dialog.open)return;
   let saving=false,dirty=false,changed=false,current;
   const ask=()=>!dirty||confirm("放弃尚未保存的修改？");
   const close=()=>{if(!saving&&ask())return dismiss()};
   const warn=e=>{if(saving||dirty){e.preventDefault();e.returnValue=true}};
   window.addEventListener("beforeunload",warn);
   dialog.oncancel=e=>{e.preventDefault();close()};
   async function dismiss(){
     dialog.close();
     window.removeEventListener("beforeunload",warn);dialog.replaceChildren();
     if(!changed||active)return;
     try{
       const data=await api("/api/dashboard");
       if(active)return;
       renderToday(data);
       if(currentPanel==="records"&&!$("home").hidden&&!Compare.showing())Daily.week();
     }catch(e){note(e.message,true)}
   };
   const msg=node("p","","mdMessage");msg.setAttribute("role","alert");
   async function run(op,opts={}){
     if(saving||active||busy||op==="open"&&!ask())return;
     const d=current,key={source_id,round:d.round};
     if(op!=="open"&&op!=="plan")key.token=d.token;
     saving=true;msg.textContent="";
     const body=dialog.querySelector(".mdBody");body.inert=true;
     try{
       const data=await api("/api/method/"+op,{...key,...opts});
       if(op!=="open")changed=true;
       dirty=false;
       if(op==="start"){changed=false;dismiss();showQuiz(data)}
       else if(op==="stop")await dismiss();
       else draw(data);
     }catch(e){msg.textContent=e.message;msg.scrollIntoView({block:"nearest"})}
     finally{body.inert=false;saving=false}
   }
   function draw(d){
     current=d;
     const head=box("mdHead"),copy=box("mdCopy"),body=box("mdBody");
     const title=node("h2",d.state==="offer"?"把这一步带到新题里":d.sample?d.review?"这次留下了什么依据？":"新题里用上了吗？":labels[d.state]);
     title.id="mdTitle";title.tabIndex=-1;
     copy.append(small("自主检查　/　"+d.skill+(d.state==="offer"?"":"　·　第 "+d.round+" 轮")),title);
     head.append(copy,btn("关闭",close,"quiet mdClose"));dialog.replaceChildren(head,body);
     if(d.state==="offer")offer(body,d,run);
     else if(d.sample)evidence(body,d,run);
     else if(d.token)tick(body,d,run);
     else body.append(p("请回到学习记录，查看原题的作答和当前题版。"));
     const past=d.rounds.filter(x=>!x.stopped&&x.round!==d.round);
     if(past.length){
       const menu=node("details",undefined,"mdHistory"),nav=box("mdTools");
       menu.append(node("summary","其他轮次 · 展开历史会看到以前的动作"),nav);
       for(const item of past)nav.append(btn("第 "+item.round+" 轮"+(item.reviewed?" · 已核对":""),()=>run("open",{round:item.round})));
       body.append(menu);
     }
     body.append(msg);body.oninput=()=>{dirty=true;msg.textContent=""};
     title.focus({preventScroll:true});dialog.scrollTop=0;
   }
   dialog.replaceChildren(node("p","正在读取这次练习…"));dialog.showModal();
   try{const d=await api("/api/method/open",{source_id,round:n});if(dialog.open)draw(d)}
   catch(e){await dismiss();throw e}
 }
 return {home,week,result,open};
})();
