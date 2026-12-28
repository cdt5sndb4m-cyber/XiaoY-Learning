"use strict";
const PictureRecall=(()=>{
 const box=cls=>node("div",undefined,cls),small=s=>node("small",s),p=s=>node("p",s);
 const btn=(s,fn,cls="quiet")=>{const b=action(s,fn);b.className=cls;return b};
 const names={scene:"换个情境，试着自己判断",solution:"你的判断依据是什么？",empty:"这组情境已经练过了",waiting:"已经约好，先收起图",first:"还记得图里的关系吗？",revise:"对照原图，再补一遍",explain:"换个例子，你会怎么讲？",done:"看看哪一步变清楚了",clock:"请核对设备时间"};
 const title=x=>names[x.stage],call=(op,p)=>api("/api/picture/"+op,p);
 const time=t=>new Date(t*1000).toLocaleString("zh-CN",{timeZone:"Asia/Shanghai",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false});
 let latest=[];
 function offer(root,lesson,index){
   const id=lesson.book+"/"+lesson.skill,old=latest.find(x=>x.lesson===id);
   const b=btn(old?"查看还原安排":"约 24 小时后还原",async()=>{
     const visual=$("visualDialog");
     if(active||busy||!visual.open)return;
     if(old){visual.close();return open(old.id)}
     const msg=small("正在保存…");msg.setAttribute("role","status");root.append(msg);
     try{
       const planned=await call("plan",{lesson:id,example:index,edition:1});
       await reloadHome();
       if(root.isConnected&&visual.open){visual.close();await open(planned.id)}
     }catch(e){if(msg.isConnected)msg.textContent=e.message;else note(e.message,true)}
   },"quiet picPlan");
   root.append(b);
 }
 async function reloadHome(){
   const d=await api("/api/dashboard");
   if(!active)renderToday(d);
 }
 function row(x){
   const line=box("picLine"),copy=box("picCopy");
   copy.append(node("strong",x.skill+" · "+(x.stage==="waiting"?"已预约":x.stage==="done"?"已完成":x.stage==="first"?"到时间了":"待继续")),
     small(x.stage==="waiting"?time(x.due)+" 起 · 北京时间":x.stage==="done"?time(x.finished)+" 完成":(x.saved?"草稿已保存 · ":"")+title(x)));
   const text={first:"开始还原",done:"看变化",revise:"继续订正",explain:"换例解释"};
   line.append(copy,btn(text[x.stage]||"查看安排",()=>open(x.id),"quiet picView"));
   if(x.scene)line.append(btn(x.scene==="scene"?"继续新情境":"看新情境",()=>open(x.id,true),"quiet scLink"));
   return line;
 }
 function home(root,items=[]){
   latest=items;
   if(!items.length)return;
   const area=box("picList");area.append(row(items[0]));
   if(items.length>1){
     const rest=node("details");rest.append(node("summary","还有 "+(items.length-1)+" 幅图"),...items.slice(1).map(row));area.append(rest);
   }
   root.append(area);
 }
 function progress(items){
   const group=box("picProgress");
   const columns=[["保留第一遍",items.length],["看图订正",items.filter(x=>x.stage==="explain"||x.stage==="done").length],
     ["换例解释",items.filter(x=>x.stage==="done").length]];
   for(const [label,value] of columns){
     const row=box("picCount"),bar=node("progress");
     bar.max=items.length;bar.value=value;bar.setAttribute("aria-label",label+" "+value+" 幅");
     row.append(node("span",label),bar,node("strong",value+" 幅"));group.append(row);
   }
   return group;
 }
 function week(root,items=[]){
   if(!items.length)return;
   const group=node("section",undefined,"picWeek");
   group.append(node("h3","隔天还原"),small("按第一次提交所在周回看。图解回忆单独记录，不计入试卷得分。"),...items.map(row));root.append(group);
 }
 const sources={seen:"以前见过这道题",memory:"只凭记忆",help:"借助提示",unknown:"未记录帮助情况"};
 function firstStep(body,d){
   const field=box("picHelp"),label=node("label","这次填写时（选填）"),select=node("select");
   label.htmlFor=select.id="picSupport";
   for(const [key,text] of [["unknown","暂不记录"],["memory","只凭记忆"],["help","看过资料或得到提示"]]){
     select.append(new Option(text,key));
   }
   select.value=d.support||"unknown";field.append(label,select);body.append(field);
 }
 function movement(g,text){
   if(!["ten","fill"].includes(g?.kind))return;
   const match=/^([0-9])\s*枚?$/.exec(text.normalize("NFKC").trim());
   if(!match||Number(match[1])>g.b)return;
   const count=Number(match[1]),filled=g.a+count,delta=10-filled;
   const step=box("picFrame"),pieces=box("picPieces");
   const description=delta>0?"还空 "+delta+" 格":delta<0?"多出 "+(-delta)+" 枚":"正好凑成十";
   pieces.setAttribute("aria-hidden","true");
   pieces.append(Visual.dots(g.a,Math.min(count,10-g.a),Math.max(0,delta)));
   if(delta<0)pieces.append(node("b","+"),Visual.dots(0,-delta));
   step.append(small(g.a+" + "+count),pieces,node("strong",description));
   if(!delta)step.classList.add("picFull");
   return step;
 }
 function roles(g,answers){
   const [me,you]=answers.map(x=>x.value);
   if(g?.kind!=="talk"||me===you||![g.a,g.b].includes(me)||![g.a,g.b].includes(you))return;
   const names=[g.a,g.b].sort(),group=box("picRoles");
   group.setAttribute("role","img");
   group.setAttribute("aria-label","按第一遍的填写，I 是 "+me+"，you 是 "+you);
   for(const [i,name] of names.entries()){
     if(i)group.append(node("strong",me===name?"←":"→","picArrow"));
     const person=box("picPerson"+(name===me?" picTalking":""));
     person.append(node("b",name===me?"I":"you"),node("strong",name));
     group.append(person);
   }
   return group;
 }
 function timeline(body,d){
   const prev=d.previous;
   if(!prev)return;
   if(!prev.steps?.length){
     body.append(small(({changed:"图解内容有更新，只看本轮记录。",time:"两轮的记录时间需要核对，暂不比较。"})[prev.kind]||
       "两轮的问题不同，本次只看当前例子。"));
     return;
   }
   const same=prev.kind==="same",section=box("picTrace"),top=box("picTraceTitle");
   top.append(node("strong","两轮的第一遍"),node("span",same?"同一个例子":"换了例子"));
   const steps=prev.steps,hit=steps.find(x=>!x.first.same&&x.revised.same&&d.first[x.index].same);
   const more=steps.find(x=>!d.first[x.index].same);
   const both=steps.find(x=>x.first.same&&d.first[x.index].same);
   const focus=hit||more||both||steps[0],label=d.labels[focus.index],topic="「"+label+"」";
   const note=box("picTraceNote");
   let message,question;
   if(hit){
     message=topic+"上轮订正后才与示例一致，这轮第一遍就写到了。";
     question=topic+"这一步，你是根据哪个条件决定怎么做的？";
   }else if(more){
     message=topic+"这次和示例写法不同，试着讲讲你的思路。";
     question=topic+"这一步，你会怎样用图里的条件检查？";
   }else if(both){
     message=topic+"两轮的第一遍都和各自的示例一致。";
     question=topic+"这一步，条件变了以后你会先看哪里？";
   }else{
     message=topic+"这轮第一遍就和示例一致。";
     question=topic+"这一步，你怎么找到答案的？";
   }
   const talk=d.original.graphic?.kind==="talk"&&steps.length===2&&d.labels[steps[0].index]==="I 指谁"&&d.labels[steps[1].index]==="You 指谁";
   if(talk&&!same&&steps.every(x=>x.first.same&&d.first[x.index].same)){
     message="换人开口后，你也把 I 和 you 换到了对应的人。";
     question="如果换回上轮的人开口，I 和 you 分别指谁？请试着说一句。";
   }
   if(d.support==="help")question=topic+"这一步，拿掉提示后你会怎么开始？";
   note.append(node("strong",message),small(d.support==="memory"?"你记录了这次只凭记忆填写。":
     d.support==="help"?"你记录了这次用过提示。下一次可以试着少看一步。":"这次没有记录是否用过提示。"));
   section.append(top,note);
   const pair=box("picTracePair");
   const cards=[
     ["上轮",prev.first_at,prev.support,prev.cue,prev.graphic,steps.map(x=>x.first),steps.map(x=>x.right)],
     ["本轮",d.first_at,d.support,d.cue,d.original.graphic,steps.map(x=>d.first[x.index]),steps.map(x=>d.original.questions[x.index].right)]
   ];
   const firstIndex=steps.findIndex(x=>x.index===0);
   const frames=firstIndex<0?[]:cards.map(c=>talk?roles(c[4],c[5]):movement(c[4],c[5][firstIndex].value));
   const showFrames=frames.length===2&&frames.every(Boolean);
   for(const [i,[round,at,support,cue,graphic,answers,rights]] of cards.entries()){
     const card=box("picRound");
     if(CSS.supports("grid-template-rows","subgrid"))card.style.gridRow="span "+(3+Number(showFrames)+steps.length);
     card.append(node("strong",round+"第一遍"),small(time(at)+" · "+(support==="unknown"?"未记录":sources[support])),p(cue));
     if(showFrames)card.append(frames[i]);
     for(const [k,step] of steps.entries()){
       const item=box("picEntry"),a=answers[k];
       const reference=!i&&!a.same&&step.revised.same?"订正后 "+step.revised.value:"示例为 "+rights[k];
       item.append(small(d.labels[step.index]),node("strong",a.value||"未填写"),small(a.same?"✓ 与示例一致":reference));
       if(a.same)item.classList.add("picMatch");
       card.append(item);
     }
     pair.append(card);
   }
   section.append(pair);
   const footer=small((same?"":"只对照两次都问到的步骤。")+"按文字核对，其他写法也可能正确。");
   section.append(footer);body.append(section);
   return question;
 }
 function replay(d){
   if(!d.revised||d.first[0].value===d.revised[0].value)return;
   const g=d.original.graphic,steps=[d.first,d.revised].map(row=>movement(g,row[0].value));
   if(!steps.every(Boolean)||steps[0].textContent===steps[1].textContent)return;
   const card=box("picReplay"),stages=box("picPair");
   card.append(node("strong",g.kind==="ten"?"按照两次写的移动数量摆一摆":"按照两次写的补入数量摆一摆"),stages);
   for(const [i,step] of steps.entries()){
     step.firstChild.prepend(i?"订正后 · ":"第一次 · ");stages.append(step);
   }
   return card;
 }
 function compare(body,d){
   const list=box("picCompare"),delta=d.first.map((x,i)=>!x.same&&d.revised?.[i].same?d.labels[i]:null).filter(Boolean);
   const kept=d.labels.filter((s,i)=>d.first[i].same);
   const headline=delta.length?"这次补上了「"+delta.join("、")+"」":kept.length===d.first.length?"第一遍就写出了图里的全部关系":
     kept.length?"第一遍的「"+kept.join("、")+"」已和图里一致":"第一遍已保留，看看哪一步需要补充";
   const win=box("picWin");
   win.append(node("strong",headline),small("只对照文字。写法不同也可能正确，请和指导者一起核对。"));body.append(win);
   if(d.stage==="done"){
     const frame=replay(d);if(frame)body.append(frame);
   }
   for(const [i,label] of d.labels.entries()){
     const item=box("picDiff");
     item.append(node("strong",label));
     const values=[["第一次",d.first[i]],["订正后",d.revised?.[i]],["图中示例",{value:d.original.questions[i].right}]];
     for(const [name,x] of values){
       if(!x)continue;
       const cell=box("picValue");
       cell.append(small(name),node("b",x.value||"未填写"));
       if(x.same===true){cell.classList.add("same");cell.append(small("✓ 一致"))}
       item.append(cell);
     }
     list.append(item);
   }
   body.append(list);
 }
 function diagram(body,d,expanded){
   const view=node("details",undefined,"picArt");view.open=expanded;
   view.append(node("summary",expanded?"原图 · 看完可以收起":"展开原图和第一遍"),p(d.cue),Visual.diagram(d.original),p(d.rule));
   if(!expanded)compare(view,d);
   body.append(view);
 }
 function outcome(body,d){
   const follow=timeline(body,d);
   if(follow){
     const review=node("details",undefined,"picArt picCurrent");
     review.append(node("summary","展开本轮第一遍、订正和示例"));compare(review,d);body.append(review);
   }else{
     body.append(node("strong",d.cue,"picCue"),small("第一遍 · "+sources[d.support]));
     compare(body,d);
   }
   const card=box("picOther");
   card.append(small("换个例子"),node("strong",d.other_cue),p(d.explanation));
   const show=node("details",undefined,"picArt");show.append(node("summary","看换例图解"),Visual.diagram(d.other));card.append(show);
   const original=node("details",undefined,"picArt");
   original.append(node("summary","回看原图"),p(d.cue),Visual.diagram(d.original),p(d.rule));
   body.append(original,card);
   const idx=d.first.findIndex((x,i)=>x.value!==d.revised[i].value);
   const question=follow||(idx>=0?"「"+d.labels[idx]+"」这一步，第一次和订正时的写法不同。你现在会用什么依据来检查？":d.ask);
   const tools=box("picPrompt"),status=small("只复制问题，不包含作答。");
   tools.append(node("strong","请 Dot 或老师追问一句"),p(question),
     btn("复制追问",async()=>{
       try{await navigator.clipboard.writeText(question);status.textContent="已复制，由你决定是否分享。"}
       catch{status.textContent="请手动选择上面的问题并复制。"}
     }),status);
   if(follow)body.querySelector(".picTrace").after(tools);
   else body.append(tools);
 }
 function fields(body,d){
   const first=d.stage==="first",explain=d.stage==="explain";
   if(first)body.append(node("strong",d.cue,"picCue"),p("先凭记忆填空。只写记得的部分也可以。提交后保留原话，再展开图核对。"));
   if(explain){
     body.append(node("strong",d.other_cue,"picCue"),p(d.ask));
   }else if(!first){
     compare(body,d);diagram(body,d,true);
     body.append(node("strong","看完原图，用自己的话再填一次。"));
   }
   const slots=box("picSlots");body.append(slots);
   const inputs=(explain?["我的解释"]:d.labels).map((label,i)=>{
     const part=box("picSlot"),el=node(explain?"textarea":"input"),name=node("label",label);
     name.htmlFor=el.id="picInput"+i;el.value=d.draft?.[i]||"";el.maxLength=explain?600:100;
     if(explain)el.rows=4;else{el.autocomplete="off";el.spellcheck=false}
     el.placeholder=explain?"写出换例后的判断和理由。":"在这里填写";
     part.append(name,el);slots.append(part);return el;
   });
   if(first)firstStep(body,d);
   if(explain)diagram(body,d,false);
   return inputs;
 }
 function sceneFields(body,d){
   const card=box("scPrompt");
   card.append(small("新情境　/　先独立想一想"),node("strong",d.prompt));
   body.append(card,p("先写下你的判断，再说说依据。提交后保留第一遍，展开示例供你核对。"));
   const answers=["我的判断","我用到的条件和理由"].map((title,i)=>{
     const wrap=box("picSlot"),field=node("textarea"),label=node("label",title);
     label.htmlFor=field.id="picInput"+i;
     field.rows=i?3:2;field.maxLength=600;field.value=d.draft[i];
     field.placeholder=i?"哪条信息让你这样想？还不确定时，可以写卡在哪里。":"写下你的答案或打算怎么做。";
     wrap.append(label,field);body.append(wrap);return field;
   });
   firstStep(body,d);
   const support=$("picSupport");
   support.append(new Option("以前见过这道题","seen"));support.value=d.support;
   return answers;
 }
 function coachQuestion(body,title,question){
   const card=box("picPrompt"),state=small("只复制这段话，由你决定是否分享。");
   card.append(node("strong",title),p(question),btn("复制这段话",async()=>{
     try{await navigator.clipboard.writeText(question);state.textContent="已复制，没有自动发送。"}
     catch{state.textContent="请手动选择上面的文字并复制。"}
   }),state);body.append(card);
 }
 function solution(body,d,review,enter){
   const q=d.solution,a=d.anchor,reply=box("scResponse"),proof=box("scBridge");
   reply.append(small("我的第一遍　/　"+sources[d.support]),node("strong",d.draft[0]),p(d.draft[1]));
   const intro=box("scPrompt");
   intro.append(small("当时的题目"),node("strong",d.prompt));
   intro.append(Visual.retell($("picDialog"),reply,proof));
   body.append(intro,reply);
   const detail=node("details",undefined,"picArt scOld");
   detail.append(node("summary","上次图解里，我怎样回答「"+a.label+"」"),p(a.cue),
     p("第一遍　"+(a.first||"未填写")),p("看图订正后　"+a.revised));
   proof.append(node("strong","对照原图里的「"+a.label+"」"),small("一种参考思路 · 请核对自己的理由"),Visual.diagram(q),p(q.reason),detail);
   body.append(proof);
   const self=box("scReview"),choices=box("scChoices");
   self.append(node("strong","对照后，你能讲清自己的依据吗？"),small("这是你的自评，不计分，也不会改写第一遍。"));
   for(const [value,label] of [["explain","能讲清楚"],["practice","想再练一次"],["ask","想请老师核对"]]){
     const choice=btn(label,()=>review(value),"quiet scChoice");
     choice.dataset.value=value;choice.setAttribute("aria-pressed",String(value===d.reflection));choices.append(choice);
   }
   const status=small("");status.className="scStatus";status.setAttribute("role","status");
   const link=btn("带这题请教",enter,"pcEnter");link.dataset.attached=String(d.attached);
   self.append(choices,status,link);body.append(self);showReflection(body,d.reflection);
   coachQuestion(body,"请 Dot 或老师接着问",q.ask);
 }
 function showReflection(body,value){
   const info=body.querySelector(".scStatus"),link=body.querySelector(".pcEnter"),tracked=link.dataset.attached==="true";
   link.hidden=!tracked&&!["ask","practice"].includes(value);
   link.textContent=tracked?"查看这次指导与再练":value==="ask"?"选原话，带这题请教":"选一个动作再练";
   info.textContent=tracked?"自评已记录。已有的指导与再练保留在本题。":({explain:"已记录。收起图解，试着再讲一次为什么。",practice:"已记录。可以带着一个检查动作再练一次。",ask:"已放到「今日学习」的指导区。只有你能看到，尚未发送。"})[value]||"";
   for(const b of body.querySelectorAll(".scChoice"))b.setAttribute("aria-pressed",String(value===b.dataset.value));
 }
 async function open(id,inScene=false){
   const dialog=$("picDialog");if(busy||active||dialog.open)return;
   let current,inputs=[],dirty=false,locked=false,saving=null,timer,changed=false,conflicted=false;
   const msg=node("p","","picMessage");msg.setAttribute("role","status");
   const warn=e=>{if(locked||dirty||saving){e.preventDefault();e.returnValue=true}};
   const key=()=>({id,revision:current.revision,stage:current.stage}),values=()=>inputs.map(el=>el.value);
   const context=()=>["first","scene"].includes(current.stage)?{support:$("picSupport").value}:{};
   function error(e){
     if(e.status===409){
       conflicted=true;
       for(const b of dialog.querySelectorAll(".picSubmit,.picUnsure,.picCancel"))b.hidden=true;
     }
     msg.textContent=e.message;msg.classList.add("picBad");
   }
   function setLocked(on){
     locked=on;
     for(const el of inputs)el.readOnly=on;
     if($("picSupport"))$("picSupport").disabled=on;
     for(const b of dialog.querySelectorAll("button"))b.disabled=on;
   }
   function dismiss(){
     clearTimeout(timer);window.removeEventListener("beforeunload",warn);dialog.close();dialog.replaceChildren();
     if(changed)reloadHome().then(()=>{
       if(currentPanel==="records"&&!$("home").hidden&&!Compare.showing())Daily.week();
     }).catch(e=>note(e.message,true));
   }
   async function save(){
     clearTimeout(timer);
     if(conflicted)return !dirty;
     if(saving)return saving;
     if(!dirty)return true;
     saving=(async()=>{
       try{
         msg.classList.remove("picBad");
         while(dirty){
           const sent=values(),extra=context();msg.textContent="正在保存…";
           current=await call(current.stage==="scene"?"scene-save":"save",{...key(),values:sent,...extra});
           changed=true;dirty=sent.some((value,i)=>value!==inputs[i].value)||extra.support!==context().support;
         }
         msg.textContent="草稿已保存";return true;
       }catch(e){error(e);return false}
       finally{saving=null}
     })();
     return saving;
   }
   async function leave(){
     if(locked)return;
     setLocked(true);
     if(!current||await save()){dismiss();return}
     if(confirm("这次修改还没能保存。确定放弃本页未保存的文字并退出吗？")){dismiss();return}
     setLocked(false);
   }
   async function finish(unsure=false){
     if(locked||conflicted)return;
     if(unsure&&values().some(x=>x.trim())){msg.textContent="你已经写下了一些内容，请保留第一遍。";return}
     if(unsure&&!confirm("将这次记为暂时想不起，再看图补全吗？"))return;
     setLocked(true);
     try{
       clearTimeout(timer);
       if(saving&&!await saving)return;
       const data={...key(),values:values(),...context()};
       const updated=current.stage==="scene"?await call("scene-submit",data):await call("submit",{...data,unsure});
       changed=true;dirty=false;draw(updated);
     }catch(e){error(e)}
     finally{setLocked(false)}
   }
   async function visit(toScene){
     if(locked||dirty||saving)return;
     setLocked(true);
     try{
       const data=await call(toScene?"scene":"open",{id});
       if(toScene)changed=true;
       conflicted=false;draw(data);
     }catch(e){
       msg.textContent=e.message;msg.classList.add("picBad");msg.scrollIntoView({block:"center"});
     }finally{setLocked(false)}
   }
   async function review(reflection){
     if(locked||current.stage!=="solution"||reflection===current.reflection)return;
     setLocked(true);
     try{
       current=await call("scene-review",{id,revision:current.revision,reflection});
       showReflection(dialog,current.reflection);changed=true;
     }catch(e){error(e);msg.scrollIntoView({block:"center"})}
     finally{setLocked(false)}
   }
   async function again(example){
     if(locked||current.stage!=="done")return;
     setLocked(true);
     try{
       const plan=await call("plan",{previous:current.id,example});
       changed=true;
       const next=plan.stage==="waiting"?plan:await call("open",{id:plan.id});
       id=plan.id;draw(next);
     }catch(e){
       msg.textContent=e.message;msg.classList.add("picBad");msg.scrollIntoView({block:"center"});
     }finally{setLocked(false)}
   }
   async function cancel(){
     if(locked||dirty||saving||!confirm("取消还没开始的这次还原安排？"))return;
     setLocked(true);
     try{await call("cancel",key());changed=true;dismiss()}
     catch(e){error(e)}
     finally{setLocked(false)}
   }
   function draw(d){
     current=d;inputs=[];
     msg.classList.remove("picBad");msg.textContent="";
     const head=box("picHead"),copy=box("picCopy"),titleEl=node("h2",title(d)),body=box("picBody"),tools=box("picTools");
     titleEl.id="picTitle";titleEl.tabIndex=-1;
     const scene=["scene","empty","solution"].includes(d.stage);
     copy.append(small((scene?"举一反三":"隔天还原")+"　/　"+d.skill),titleEl);
     head.append(copy,btn("关闭",leave,"quiet picClose"));
     dialog.replaceChildren(head,body);
     if(d.stage==="solution"||d.stage==="empty"){
       if(d.stage==="solution")solution(body,d,review,()=>{if(!locked){dismiss();return PictureCoach.open(d.id)}});
       else{
         body.append(p("本账号没有剩余的配套新情境。之前的记录仍可从对应的图解还原中查看。"));
         coachQuestion(body,"请指导者另出一道题","请围绕「"+d.skill+"」换一个我没有练过的情境。先只给题目，等我说出判断和理由，再给提示。");
       }
       tools.append(btn("完成",leave,"picReturn"),btn("回到图解对照",()=>visit(false),"quiet scBack"));
     }else if(d.stage==="waiting"){
       body.append(node("strong",time(d.due)+" 起 · 北京时间","picWin"),
         p("到时从「今日学习」打开。先不看图，写下记得的关系，再和原图对照，最后换一个例子讲给别人听。"),
         small("此次安排单独保存，不影响成绩或复习间隔。"));
     }else if(d.stage==="clock")body.append(p("设备时间早于上次保存时间。请核实时间后重新打开。"));
     else{
       const stages=box("picSteps"),i=["first","revise","explain","done"].indexOf(d.stage);
       ["空图回忆","对照订正","换例解释"].forEach((s,n)=>{
         const a=node("span",(n<i?"✓ ":n+1+" ")+s);
         if(n===i)a.setAttribute("aria-current","step");stages.append(a);
       });
       if(!scene)body.append(stages);
       if(d.stage==="done")outcome(body,d);
       else{
         inputs=scene?sceneFields(body,d):fields(body,d);
         msg.textContent=d.saved?"已恢复草稿":"输入后自动保存 · 与考试成绩分开";
         for(const el of [...inputs,$("picSupport")].filter(Boolean))el.oninput=()=>{
           dirty=true;clearTimeout(timer);
           const cancelBtn=tools.querySelector(".picCancel");if(cancelBtn)cancelBtn.hidden=true;
           if(conflicted)return;
           msg.textContent="待保存";timer=setTimeout(save,450);
         };
         tools.append(btn(({scene:"保留首答，看图核对",first:"保留第一遍，看原图",revise:"保存订正，换个例子",explain:"保存解释，看变化"})[d.stage],()=>finish(),"picSubmit"));
         if(d.stage==="first")tools.append(btn("暂时想不起",()=>finish(true),"quiet picUnsure"));
         tools.append(btn("保存并返回",leave,"quiet picLeave"));
       }
     }
     if(["first","waiting"].includes(d.stage)&&!d.saved)tools.append(btn("取消安排",cancel,"quiet picCancel"));
     if(d.stage==="done"||d.stage==="waiting")tools.append(btn("完成",leave,"picReturn"));
     if(d.stage==="done"){
       tools.append(btn(d.scene==="scene"?"继续新情境":d.scene==="solution"?"回看新情境":"试个新情境",()=>visit(true),"scStart"),
         btn("24 小时后再做原例",()=>again(d.example),"quiet picRepeat"),
         btn("24 小时后换例",()=>again(1-d.example),"quiet picSwitch"));
     }
     body.append(msg,tools);dialog.scrollTop=0;titleEl.focus({preventScroll:true});
   }
   dialog.oncancel=e=>{e.preventDefault();leave()};
   const loading=p("正在核对图解记录…");
   window.addEventListener("beforeunload",warn);
   dialog.replaceChildren(loading);dialog.showModal();
   try{const d=await call(inScene?"scene":"open",{id});if(loading.isConnected)draw(d)}
   catch(e){if(loading.isConnected){dismiss();throw e}}
 }
 return {open,offer,home,week,title,progress};
})();
