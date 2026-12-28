"use strict";
const Trial=(()=>{
 const box=c=>node("div",undefined,c);
 const help=t=>node("small",t,"trHelp");
 const button=(text,run,cls="quiet")=>{const b=action(text,run);b.className=cls;return b};
 const why={
   missing:["还缺一道配套题","当前题库中，这一章的同知识点没有不同题干的题。"],
   used:["现有配套题都出现过了","已打开、放弃、交卷、发到离线包或在追问中使用过的题干，都不作为这一次的新题。"],
   archived:["题目已改版或下架","保留当时的练习，不能据此判断当前版本的表现。"],
   changed:["首答顺序有变化","这道题或相同题干在另一份答卷中已有更早的提交，或两份答卷先后不明。"],
   clock:["请核对服务电脑的时间","再讲、开题与提交的时间先后无法确认。请核对时间后再查看。"],
   blank_source:["原题还没有有效作答","请先在指导练习中实际作答，再验证同一知识点。"],
   unsettled:["先核对之前的作答","这个知识点还有待批改的题目，或两次作答的先后无法确认。"],
   correct_first:["先订正这个知识点的错题","回到「学习记录」检查还没订正的题。订正后再打开这里。"],
   retell:["到了下一次再讲时间","先凭记忆回答，提交后再打开旧对照。也可以在再讲页主动选择回看。"]
 };
 const states={draft:"已开题 · 可续答",correct:"首次答对",wrong:"首次失分",blank:"首次空答",pending:"等待老师批改"};
 function assistance(x){
   if(x.hint)return "请求过"+Guide.hintLabel(x.hint);
   const declared=x.reflection?.support;
   return !declared||declared==="未记录"?"未记录外部帮助":"自报"+declared;
 }
 const memory=d=>d.peeked?"打开过上次记录":"自报"+d.support;
 function entry(x,go){
   const el=box("trEntry"),copy=box("");
   copy.append(node("strong","第 "+x.round+" 次再讲 · 新题验证"),node("p",x.trial==="submitted"?
     "回看首答和理由，核对漏掉的条件有没有用上。":x.trial==="draft"?"继续这道题，保留之前写的判断依据。":"把刚才补充的条件用到同知识点的另一道题里。"));
   el.append(copy,button(x.trial==="submitted"?"对照再讲与首答":x.trial==="draft"?"继续新题验证":"用新题验证",go,"trPrimary trOpen"));
   return el;
 }
 function report(parent,r,ready){
   const banner=box("trReport"),x=r.trial;
   banner.append(node("strong","来自第 "+x.round+" 次再讲"),button("对照再讲与首答",async()=>{
     if(await ready())await open(x.attempt_id,x.round);
   },"quiet trProof"));parent.append(banner);
 }
 function block(parent,title,content,cls=""){
   const el=box("trBlock "+cls);el.append(node("strong",title),node("p",content));parent.append(el);
 }
 function share(root,d){
   const t=d.practice,panel=node("details",undefined,"trShare"),choices=box("trOptions");
   panel.append(node("summary",t?"把对照带给 Dot 或老师":"请 Dot 或老师帮忙"));
   const preview=node("textarea"),status=help("");
   preview.readOnly=true;preview.id="trPreview";preview.rows=6;preview.setAttribute("aria-label","复制预览");
   status.setAttribute("role","status");
   function opt(text){
     const l=node("label"),el=node("input");el.type="checkbox";el.onchange=render;
     l.append(el,document.createTextNode(text));choices.append(l);return el;
   }
   const say=opt("附上再讲原话和遗漏"),work=t?opt("附上新题、作答和理由"):null,rule=d.criterion?opt("附上观察要求"):null;
   function render(){
     const lines=[d.course+" / "+d.chapter+" / "+d.skill,"第 "+d.round+" 次再讲 · "+memory(d)];
     if(say.checked)lines.push("我的问题",d.question,"我的解释",d.answer||"这次没有写下解释。","具体依据或遗漏",d.detail,"补充后的说法",d.correction);
     if(rule?.checked)lines.push("要观察的动作",d.criterion);
     if(t){
       lines.push((states[d.state]||why[d.state][0])+" · "+assistance(t));
       if(work.checked)lines.push("题目",t.prompt,...(t.options||[]),"我的作答",display(t.response,t),"作答时的理由",t.reasoning||"未填写");
       lines.push("请先听我解释，再指出哪一句能证明我用上了关键条件。若证据不足，请追问一句，不要直接给答案。");
     }else if(["missing","used"].includes(d.state)){
       lines.push("我需要这个知识点的另一道题。请换一个情境，保留需要判断的关键条件，并给出可以核对的标准。请把答案留给核对的人。");
     }else lines.push("请帮我确定一个在下一道题里可以观察到的动作。先不给答案，让我独立写出判断依据。");
     preview.value=lines.join("\n");status.textContent="";
   }
   const clip=button("复制预览内容",async()=>{
     try{await navigator.clipboard.writeText(preview.value);status.textContent="已复制，请自行粘贴。"}
     catch{preview.focus();preview.select();status.textContent="已选中文字，请手动复制。"}
   });
   panel.append(choices,preview,help("只复制预览中的文字，不会自动发送。"),clip,status);
   root.append(panel);render();
 }
 function advice(d){
   if(why[d.state])return why[d.state][1];
   if(d.state==="blank")return "这次没有提交答案。下一步先指出题目中的第一个条件。";
   if(d.state==="pending")return "简答已交卷。老师批改后，再回来看得分和评语。";
   if(d.state==="wrong")return d.outcome==="条件和理由都讲清了"?
     "上次核对时认为已经讲清，这次仍然失分。请指出新题里第一个判断不同的地方。":
     "对照上次遗漏和本次理由。先找出第一个没有用上的条件，再订正这道题。";
   if(d.state==="correct"){
     const x=d.practice;
     if(x.hint||["看过提示","对照示范"].includes(x.reflection?.support))return "这次答对了，也有提示或示范记录。下一次先合上资料，独立解释。";
     if(!x.reasoning?.trim())return "答对了，但没有留下理由。请先讲清用了哪个条件，再核对是否做到。";
     return "这道新题答对了。请圈出理由中真正用到关键条件的那一句，再请指导者核对。";
   }
   return "";
 }
 async function open(aid,n){
   const dialog=$("trialDialog");
   if(active||busy||dialog.open)return;
   let dirty=false,saving=false;
   const close=()=>{
     if(saving||dirty&&!confirm("尚未开题，确定放弃编辑的观察要求吗？"))return false;
     dialog.close();return true;
   };
   const before=e=>{if(dirty||saving){e.preventDefault();e.returnValue=true}};
   dialog.oncancel=e=>{e.preventDefault();close()};
   dialog.onclose=()=>{window.removeEventListener("beforeunload",before);dialog.replaceChildren()};
   window.addEventListener("beforeunload",before);
   dialog.replaceChildren(node("p","正在核对题库和首次作答…","trWait"));dialog.showModal();
   try{
     const key={attempt_id:aid,round:n},d=await api("/api/guide/trial/open",key);
     if(!dialog.open)return;
     const top=box("trTop"),identity=box(""),body=box("trBody"),t=d.practice;
     const title=node("h2",t?"说过的条件，用上了吗？":"把方法用到一道新题里");
     title.id="trialTitle";title.tabIndex=-1;
     identity.append(node("small","第 "+n+" 次再讲"+(d.skill?"　/　"+d.skill:"")),title);
     top.append(identity,button("关闭",close,"quiet trClose"));
     dialog.replaceChildren(top,body);
     if(d.state==="retell"){
       block(body,...why.retell);body.append(button("去隔天再讲",()=>{if(close())return Recall.open(aid)},"trPrimary"));return;
     }
     const attribution=name=>name==="本人"||name==="自己"?"自己核对":"转记 "+name+" 的反馈";
     const goal=box("trGoal");
     goal.append(node("small",d.course+"　/　"+d.chapter),node("h3",d.question));body.append(goal);
     const pair=box("trPair"),left=box("trSide"),right=box("trSide trTarget"),tools=box("trTools");
     left.append(node("h3","01　再讲时的解释"),help("间隔 "+Retention.gap(d.gap)+" · "+memory(d)));
     block(left,"我的原话",d.answer||"没有写下解释。");
     block(left,attribution(d.reviewer)+" · "+d.outcome,d.detail,"trGap");
     block(left,"补充后的说法",d.correction);
     pair.append(left,right);body.append(pair);
     if(t){
       const score=t.score==null?"待批改":t.score+" / "+t.points+" 分";
       right.append(node("h3","02　"+(states[d.state]||why[d.state][0])),help(score+" · "+assistance(t)));
       block(right,"题目",t.prompt);
       block(right,"我的作答",display(t.response,t),"trResponse");
       block(right,"作答时的理由",t.reasoning||"本次未填写判断依据。");
       if(t.feedback)block(right,"老师评语",t.feedback);
       const details=node("details",undefined,"trEvidence");
       details.append(node("summary","查看题目选项和帮助记录"));
       for(const option of t.options||[])details.append(node("p",option));
       if(t.hint)block(details,"请求提示前",display(t.hint.response,t)+"　"+(t.hint.reasoning||"未写理由"));
       details.append(help(assistance(t)+"，自评填写的帮助情况为「"+(t.reflection?.support||"未记录")+"」。"));right.append(details);
       block(body,"要观察的动作 · "+d.mentor,d.criterion,"trRule");
       block(body,"下一步怎样核对",advice(d),"trAdvice");
       if(d.check){
         block(body,attribution(d.check.reviewer)+" · "+d.check.verdict,d.check.note+(d.check.next_task?"\n下次练习　"+d.check.next_task:""),"trRule");
       }
       if(["correct","wrong"].includes(d.state)){
         tools.append(button(d.check?"回看指导对照":"记录指导反馈",()=>{if(close())Compare.open(t.attempt_id,true)},"trPrimary trCheck"));
       }
       tools.append(button("查看这份答卷",()=>{if(close())return Daily.evidence(t.attempt_id,t)},"quiet trPaper"));
     }else if(why[d.state]){
       right.append(node("h3","02　"+why[d.state][0]),node("p",why[d.state][1]));
       if(["missing","used"].includes(d.state)){
         block(right,"如何补题","请内容管理员先核对课程、章节和知识点。默认课程可点「导入 21 道再讲验证题」，已用过该包时请另备一道新题。","trGap");
         right.append(help("可以先请指导者口头出题。只有在题库里实际交卷才有新题成绩。"));
       }
       if(d.target_attempt)right.append(help("旧草稿仍可从首页继续，但不能用来证明本轮首次独立应用。"));
     }else{
       const resume=d.state==="draft";
       right.append(node("h3",resume?"02　继续上次的新题":"02　这次要看哪一步？"));
       const mentor=node("select"),criterion=node("textarea");
       if(resume){
         block(right,"本次要求 · "+d.mentor,d.criterion);
         right.append(help("继续作答会恢复原草稿和已请求的提示。"));
       }else{
         right.append(help("已找到同一章、同一知识点的新题。先约定怎样算做到。"));
         for(const v of ["","自主练习","Dot","指导老师"])mentor.append(new Option(v||"请选择",v));
         mentor.id="trMentor";criterion.id="trCriterion";criterion.rows=4;criterion.maxLength=600;
         criterion.placeholder="例如，先说出题目要判断的对象，再指出一个可以排除的情况。";
         const who=node("label","要求来自"),what=node("label","这次要观察什么");
         who.htmlFor=mentor.id;what.htmlFor=criterion.id;
         right.append(who,mentor,what,criterion,help("这句话会出现在题目上方。请把解法留给自己。"));
         right.oninput=()=>{dirty=true;status.textContent=""};
       }
       const status=node("p","","trStatus");status.setAttribute("role","status");
       const launch=button(resume?"继续作答":"开始新题验证",async()=>{
         const source=resume?d.mentor:mentor.value,rule=resume?d.criterion:criterion.value.trim();
         if(!source||!rule){status.textContent="请选择来源，并写下这次要观察的动作。";return}
         if(busy||active||saving)return;
         busy=saving=mentor.disabled=criterion.disabled=true;
         try{
           const paper=await api("/api/guide/trial/start",{...key,target_id:d.target_id,target_version:d.target_version,mentor:source,criterion:rule});
           dirty=false;dialog.close();showQuiz(paper);note("本轮验证已与再讲记录关联。先试着自己判断。");
         }catch(e){status.textContent=e.message}
         finally{busy=saving=mentor.disabled=criterion.disabled=false}
       },"trPrimary trStart");
       right.append(launch,status,help("按题库正常评分。每轮保留一份答卷，重做不会覆盖首答。"));
     }
     body.append(tools);share(t?body:left,d);
     title.focus({preventScroll:true});dialog.scrollTop=0;
   }catch(e){dialog.close();throw e}
 }
 return {entry,report,open};
})();
