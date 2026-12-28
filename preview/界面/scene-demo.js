// Two stand-alone examples kept separate from the learner's unseen cases.
(()=>{
 const demoCases=[
   {name:"凑十加法",prompt:"花圃的第一排有 7 株花苗，第二排有 5 株。第一排正好能种 10 株。要把第一排种满，应从第二排移几株？移完第二排剩几株？",
    graphic:{kind:"ten",a:7,b:5},
    items:[{label:"第一排空位",value:"3 株",note:"10 − 7"},{label:"第二排剩下",value:"2 株",note:"5 − 3"},{label:"总数没有变",value:"12 株",note:"10 + 2"}],
    reason:"第一排还差三株，第二排就要少三株。移过去的三株已经算在十株里。",ask:"如果第二排只有两株，够不够把第一排种满？"},
   {name:"I 和 you 的指代",prompt:"排球场上，Leo 对 Nia 说 “I will pass the ball to you.” 这句话里，I 和 you 分别指谁？",
    graphic:{kind:"talk",a:"Leo",b:"Nia"},
    items:[{label:"说话的人",value:"Leo",note:"I"},{label:"听话的人",value:"Nia",note:"you"}],
    reason:"这一句是 Leo 说的。Leo 用 I 指自己，用 you 指他正说话的对象 Nia。",ask:"换成 Nia 对 Leo 说同一句话，谁会接到球？"}
 ];
 const records=demoCases.map(()=>({written:["",""],done:false}));
 const dlg=$("picDialog"),box=cls=>node("div",undefined,cls);
 const btn=(label,run,cls="quiet")=>{const b=node("button",label,cls);b.type="button";b.onclick=run;return b};
 // The portable page holds two private, in-memory practice histories. No learner API.
 const tips=[
   {goal:"先数空位，再看第二排够不够移。",items:[{label:"需要",value:"3 株"},{label:"现在只有",value:"2 株"},{label:"第一排",value:"差 1 株"}],
    reason:"七株加两株只有九株。即使都移过去，也还差一株。"},
   {goal:"每当换人开口，先重新确定 I，再沿着传球方向找 you。",graphic:{kind:"talk",a:"Nia",b:"Leo"},
    items:[{label:"现在说话",value:"Nia",note:"I"},{label:"听的人",value:"Leo",note:"you"},{label:"接到球",value:"Leo"}],
    reason:"换成 Nia 开口，她打算把球传给对方 Leo。"}
 ];
 function practice(i){
   const original=demoCases[i],state=records[i],sample=tips[i],id="offline"+i;
   const stamp=()=>Math.floor(Date.now()/1000);
   state.follow??={id,skill:original.name,stage:"prepare",revision:0,origin:state.at,choice:"practice",suggestion:sample.goal,
     original:{prompt:original.prompt,judgment:state.written[0],reason:state.written[1],support:"unknown"},
     ask:original.ask,draft:{mentor:"self",goal:"",keep:"",prompt:""}};
   async function send(op,data){
     const d=state.follow;
     if(op==="open")return d;
     const values=data.values;
     if(op==="save")return state.follow={...d,saved:true,draft:values};
     if(d.stage==="prepare"){
       if(!values.mentor||!values.goal.trim())throw Error("请选建议来源，并写下一件可以做出来的事。");
       return state.follow={...d,stage:"try",plan:values,prompt:values.prompt.trim()||d.ask,
         context:values.prompt.trim()?null:original.prompt,saved:false,draft:{judgment:"",reason:"",support:"unknown"}};
     }
     if(d.stage==="try"){
       if(!values.judgment.trim()||!values.reason.trim())throw Error("请先写下判断和理由。");
       return state.follow={...d,stage:"check",attempt:values,submitted:stamp(),example:d.context?sample:null,
         saved:false,draft:{result:"",quote:"",note:""}};
     }
     if(!values.result)throw Error("请选择是否在首答中找到了依据。");
     const quote=values.quote.trim();
     if(values.result==="found"&&(!quote||!d.attempt.reason.includes(quote)))throw Error("请从这次提交的理由中摘一句原话。");
     return state.follow={...d,stage:"done",saved:false,draft:{...values,quote}};
   }
   dlg.close();return PictureCoach.open(id,{send,back:()=>draw(i)});
 }
 function draw(i){
   const item=demoCases[i],state=records[i],head=box("picHead"),copy=box("picCopy"),body=box("picBody"),tools=box("picTools");
   const title=node("h2",item.name);title.id="caseHeading";title.tabIndex=-1;
   copy.append(node("small","新情境　/　离线体验 "+(i+1)+" · 共 2 题"),title);
   head.append(copy,btn("关闭",()=>dlg.close()));
   const prompt=box("scPrompt");
   prompt.append(node("strong",item.prompt));body.append(prompt);
   if(!state.done){
     body.append(node("small","先写判断和理由，再看图核对。内容只保留在当前页面，刷新后清空。"));
     const status=node("p","","picMessage picBad");status.setAttribute("role","status");
     const fields=["我的判断","我用到的条件和理由"].map((text,j)=>{
       const wrap=box("picSlot"),label=node("label",text),el=node("textarea");
       label.htmlFor=el.id="demoField"+j;el.rows=2;el.maxLength=600;el.value=state.written[j];el.autocomplete="off";
       el.oninput=()=>{state.written[j]=el.value;status.textContent=""};wrap.append(label,el);body.append(wrap);return el;
     });
     body.append(status);
     tools.append(btn("看图核对",()=>{
       const missing=fields.find(el=>!el.value.trim());
       if(missing){status.textContent="请把判断和理由都写下来，没把握也可以写卡在哪里。";missing.focus();return}
       state.written=fields.map(el=>el.value);state.done=true;state.at=Math.floor(Date.now()/1000);draw(i);
     },"picSubmit"));
   }else{
     const answer=box("scResponse"),proof=box("scBridge"),ask=box("picPrompt");
     answer.append(node("small","我的第一遍"),node("strong",state.written[0]),node("p",state.written[1]));
     proof.append(node("strong","一种参考思路"),Visual.diagram(item),node("p",item.reason));
     prompt.append(Visual.retell(dlg,answer,proof));
     ask.append(node("strong","和 Dot 或老师讲一讲"),node("p",item.ask));
     body.append(answer,proof,ask);
     const status=state.follow?.stage;
     tools.append(btn(status==="done"?"看我的变化":status?"继续指导再练":"带着建议再练",()=>practice(i),"picSubmit demoCoach"),
       btn("重做原题",()=>{
         if(state.follow&&!confirm("重做会清空本页这道题和再练记录，确认重做吗？"))return;
         records[i]={written:["",""],done:false};draw(i)
       },"quiet demoReset"));
   }
   tools.append(btn(i?"试试数学":"试试英语",()=>draw(1-i),"quiet demoSwap"));
   body.append(tools);dlg.replaceChildren(head,body);
   if(!dlg.open)dlg.showModal();
   dlg.scrollTop=0;title.focus({preventScroll:true});
 }
 $("tryScene").onclick=()=>draw(0);
})();
