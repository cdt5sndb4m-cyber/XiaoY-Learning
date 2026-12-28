"use strict";
// Worked examples for ungraded recall. They never read a live paper or write a rating.
const Visual=(()=>{
 const courses={math:"数学起步 · 从十个一到跨过十",eng:"英语起步 · 读懂两个人的自我介绍",tile:"方格实验",work:"专业通用 · 做一次可核对的交接",ai:"AI 素养 · 核对一段自动摘要",num:"基础数学",alpha:"基础英语",idea:"逻辑与表达",habit:"学习方法",data:"数据分析入门"};
 const deck=[];
 function lesson(book,skill,title,rule,ask,make){deck.push({book,skill,title,rule,ask,make,course:courses[book]})}
 const q=(label,right,...others)=>({label,right:String(right),options:[right,...others].map(String)});
 const panel=(label,value,note="")=>({label,value:String(value),note});
 const example=(cue,items,questions,graphic=null)=>({cue,items,questions,graphic});
 lesson("math","凑十加法","先把十格填满","把第二堆分成两份。移过去的已经算在十里面，只加剩下的。","为什么不能再把第二堆整个加一遍？",i=>{
   const [a,b]=i?[6,7]:[8,5],move=10-a,left=b-move;
   return example(a+" + "+b+"，从第二堆移几枚到第一堆？",[
     panel("补满十",move+" 枚","10 − "+a+" = "+move),panel("还剩下",left+" 枚",b+" − "+move+" = "+left),panel("合起来",a+b,"10 + "+left+" = "+(a+b))],
     [q("移几枚",move,move+1,move-1),q("还剩几枚",left,b,move),q("一共几枚",a+b,10+b,a+b+1)],{kind:"ten",a,b});
 });
 lesson("math","补到十","空位就是还缺的数","每行五格，两行一共十格。数空位，再把原有的和补上的合起来检查。","从起点往后数，为什么第一步不能再数起点？",i=>{
   const a=i?3:7;
   return example("十格框里已经有 "+a+" 枚。",[panel("已经放好",a+" 枚"),panel("还有空位",10-a+" 格"),panel("填满以后",10+" 枚")],
     [q("需要补几枚",10-a,a,11-a),q("填满后共几枚",10,9,11)],{kind:"fill",a,b:10-a});
 });
 lesson("math","十个一和一个十","一整框，几个散的","满十个就打成一包。十位数整包，个位数散的，总数不变。","把整包重新拆开，数量会变吗？",i=>{
   const b=i?8:5;
   return example("一包十枚，另有 "+b+" 枚散放。",[panel("十位","1","一整包"),panel("个位",b,"散放的"),panel("一共",10+b,"10 + "+b)],
     [q("十位上的 1 表示几枚",10,1,b),q("合起来是多少",10+b,1+b,10*b+1)],{kind:"bundle",a:10,b});
 });
 lesson("tile","整格数","哪些格子能算进去？","整格必须被完全覆盖。两块半格的面积可以相加，但都不能计入整格数。","两块半格能凑出一个单位的面积，为什么整格数不变？",i=>{
   const a=i?5:3;
   return example("一张纸盖住 "+a+" 个整格和两个半格。",[panel("完整覆盖",a+" 格"),panel("各盖一半","2 格"),panel("计入整格数",a+" 格")],
     [q("整格数",a,a+1,a+2),q("面积相当于几格",a+1,a,a+2)],{kind:"grid",a});
 });
 for(const skill of ["加法","减法","比较大小"]){
   const add=skill==="加法",minus=skill==="减法";
   lesson("num",skill,add?"两堆合在一起":minus?"拿走后还剩多少？":"排齐以后看哪边多",
     add?"把两堆放在一起，每一枚只数一次。":minus?"从原来的数量里去掉拿走的，再把剩下的和拿走的合起来核对。":"两行从左边对齐，先一一配对，再看谁还有多余的。",
     add?"把两堆交换位置再数，总数会变吗？":minus?"怎样用加法检查结果？":"把两行对调，要怎样改比较符号？",i=>{
       const [a,b]=i?[6,2]:[5,3],left=!add&&!minus&&i?b:a,right=!add&&!minus&&i?a:b;
       return example(add?a+" 枚又放入 "+b+" 枚。":minus?a+" 枚拿走 "+b+" 枚。":"甲有 "+left+" 枚，乙有 "+right+" 枚。",
         [panel(add?"第一堆":minus?"原有":"甲",left),panel(add?"第二堆":minus?"拿走":"乙",right),panel(add?"合计":minus?"剩下":"比较",add?a+b:minus?a-b:left+(i?" < ":" > ")+right)],
         add?[q("两堆合计",a+b,a-b,a+b+1),q("去掉第二堆还剩",a,a+b,b)]:
         minus?[q("剩下几枚",a-b,a+b,a),q("放回拿走的后有几枚",a,b,a+b)]:
         [q("哪一行多",i?"乙":"甲",i?"甲":"乙","一样多"),q("相差几枚",a-b,a+b,b+2+(i?1:0))],
         {kind:minus?"minus":add?"dots":"compare",a:left,b:right});
   });
 }
 lesson("alpha","大小写","同一个字母，两种写法","先找同一列，再按要求读上排或下排。换写法时，字母本身和顺序不变。","如果改成找下一个字母，你要换列吗？",i=>{
   const line=i?"RST":"JKL",a=line[1],b=a.toLowerCase();
   return example(i?"把小写 "+b+" 改成大写，再反向检查。":"把大写 "+a+" 改成小写，再反向检查。",
     Array.from(line,t=>panel(t===a?"同一列":"邻列",t+" ↕ "+t.toLowerCase())),
     i?[q("大写形式",a,line[0],line[2]),q("再换回小写",b,"r","t")]:[q("小写形式",b,"j","l"),q("再换回大写",a,line[2],line[0])]);
 });
 lesson("alpha","字母顺序","往前一格，往后一格","从左到右按字母顺序排列。先定位题目给的字母，再看左邻或右邻。","如果把字母都改成小写，左右的顺序会变化吗？",i=>{
   const [a,b,c]=i?"UVW":"FGH";
   return example("以 "+b+" 为起点，找出前后相邻的字母。",[panel("前一个",a),panel("起点",b),panel("后一个",c)],
     [q("前一个",a,b,c),q("后一个",c,a,b)]);
 });
 lesson("alpha","常用词","把话放回场景里","见面时打招呼，得到帮助时致谢，离开时告别。","如果刚见面就说再见，对方会怎么理解？",i=>{
   const hello=i?"Hi":"Hello",bye=i?"Bye":"Goodbye";
   return example(i?"新同学进门，随后又离开。":"早上见到邻居，邻居帮你捡起了笔。",[panel("见面",hello),panel("致谢","Thanks"),panel("告别",bye)],
     [q("先打招呼",hello,bye,"Thanks"),i?q("离开时",bye,hello,"Thanks"):q("得到帮助后","Thanks",hello,bye)]);
 });
 for(const skill of ["I 和 you 的指代","I am 与 You are 的搭配","换人后的短句含义"]){
   const pair=skill.includes("搭配");
   lesson("eng",skill,pair?"主语和动词要配对":"换个说话人，箭头也要换",
     pair?"介绍自己用 I am，指向对面的人用 You are。":"一对一说话时，I 指说话人，you 指听话人。换个人开口，两个词所指的人也跟着换。",
     "现在请对面的人开口，完整说一遍两句话。",i=>{
       const a=i?"Kai":"Mei",b=i?"Mei":"Kai";
       return example(a+" 对 "+b+" 说话，先介绍自己，再指向对方。",
         [panel("说话人",a,"I am "+a+"."),panel("听话人",b,"You are "+b+".")],
         pair?[q("I ___ "+a,"am","are","is"),q("You ___ "+b,"are","is","am")]:
         [q("I 指谁",a,b),q("You 指谁",b,a)],{kind:"talk",a,b});
     });
 }
 lesson("data","平均值","高的匀给低的","把总量平均分给每一组，先加再除。移多补少时总量不变。","如果再加一天，为什么要重新算除数？",i=>{
   const v=i?[1,5,6]:[2,3,4],mean=i?4:3;
   return example("三天各读了 "+v.join("、")+" 页。",[panel("总量",mean*3+" 页"),panel("平分成","3 份"),panel("每天平均",mean+" 页")],
     [q("三天合计",mean*3,mean,mean*3+1),q("每天平均",mean,mean+1,mean*3)],{kind:"bars",v,mean});
 });
 function flow(book,skill,title,rule,ask,scenes){
   lesson(book,skill,title,rule,ask,i=>{
     const [cue,rows,queries]=scenes[i];
     return example(cue,rows.map(row=>panel(...row)),queries.map(row=>q(...row)));
   });
 }
 flow("data","数据质量","空白和零不一样","零是已确认没有，空白可能还没有记录。先核实，再决定是否参与计算。","把所有空白都写成零，结果可能会怎样变化？",[
   ["周一确认没有花钱，周二还没填。",[["周一","0 元","确认没有"],["周二","空白","尚未记录"],["下一步","查周二"]],[["周一怎么填","0","空白"],["哪天需核实","周二","周一"]]],
   ["周四未登记，周五确认没有借书。",[["周四","空白","尚未记录"],["周五","0 本","确认没有"],["下一步","查周四"]],[["周四应保留","空白","0"],["哪天确认是零","周五","周四"]]]
 ]);
 flow("idea","解释思路","让理由连上结论","先说观察到的事实，再说依据的规则，最后说出结论。","拿掉中间那条规则，别人还能跟上你的判断吗？",[
   ["只收蓝色纸片，手里有一张红纸。",[["事实","红纸"],["规则","只收蓝色"],["结论","不收"]],[["判断看什么","颜色","大小"],["应不应该收","不收","收"]]],
   ["只收圆形纽扣，红纽扣是圆的。",[["事实","圆纽扣"],["规则","只收圆形"],["结论","收"]],[["判断看什么","形状","颜色"],["应不应该收","收","不收"]]]
 ]);
 flow("idea","找不同","先选标准，再找例外","同一组物品，按颜色和形状分类可能有不同答案。","改一个分类标准，能让另一件东西变成例外吗？",[
   ["红圆、红方、蓝圆，按颜色分类。",[["红圆","●"],["红方","■"],["蓝圆","●"]],[["哪一个不同","蓝圆","红方","红圆"],["共同点","红色","圆形"]]],
   ["红圆、红方、蓝圆，按形状分类。",[["红圆","●"],["红方","■"],["蓝圆","●"]],[["哪一个不同","红方","红圆","蓝圆"],["共同点","圆形","红色"]]]
 ]);
 flow("habit","主动回忆","把记得的先取出来","先遮住材料，自己试着复述，再打开对照漏掉了什么。","不翻回去，你能说出今天最关键的两步吗？",[
   ["读完一段讲义，想知道合上书还能说出什么。",[["先","合上书"],["再","自己讲"],["最后","对原文"]],[["讲之前","合上书","抄原文"],["讲完以后","核对遗漏","一直重读"]]],
   ["想知道能不能凭记忆画出一条流程。",[["先","遮住图"],["再","自己画"],["最后","查缺口"]],[["第一步","遮住图","照着描"],["核对什么","遗漏的步骤","纸张大小"]]]
 ]);
 flow("habit","学习复盘","只改一个可检查的动作","对照目标找出具体卡点，再约定下次如何检查。","下次做完题，哪句话能证明你试过这个动作？",[
   ["读题时把“至少”看成“正好”。",[["目标","读清限制"],["卡点","漏了至少"],["下次","圈限定词"]],[["卡在哪里","读条件","写数字"],["下次试试","圈限定词","多写一页"]]],
   ["讲题时只报了答案，没说为什么。",[["目标","解释思路"],["卡点","缺少理由"],["下次","补一句因为"]],[["缺少什么","理由","题号"],["下次试试","补一句因为","重复答案"]]]
 ]);
 flow("work","交接动作与验收条件","交给谁，怎么查","一次交接交代负责人、动作、期限和可检查的结果。","对方明天怎么证明这件事完成了？",[
   ["小青周五前整理书目，交一份编号表。",[["负责人","小青"],["动作","整理书目"],["期限","周五前"],["交付物","编号表"]],[["谁来做","小青","未说明"],["拿什么验收","编号表","周五"]]],
   ["周三前由阿明清点画笔，提交库存单。",[["负责人","阿明"],["动作","清点画笔"],["期限","周三前"],["交付物","库存单"]],[["何时完成","周三前","周五前"],["拿什么验收","库存单","画笔颜色"]]]
 ]);
 flow("ai","摘要与原文的对应","原话能支持这句摘要吗？","把时间、范围和确定程度逐项对齐。只保留原文能支持的说法。","请指出摘要多说了哪一层意思。",[
   ["原文写“打算周六开放”。摘要写“周六已经开放”。",[["原文","打算开放"],["摘要","已经开放"],["差异","计划变事实"]],[["原文只说明","计划","已完成"],["能确认开放了吗","不能","能"]]],
   ["原文写“部分展台提供讲解”。摘要写“每个展台都有讲解”。",[["原文","部分"],["摘要","每个"],["差异","范围扩大"]],[["原文限定","部分","全部"],["能确认每个都有吗","不能","能"]]]
 ]);
 const box=cls=>node("div",undefined,cls),button=(s,fn,cls="quiet")=>{const b=node("button",s,cls);b.type="button";b.onclick=fn;return b};
 const match=(course,skill)=>deck.find(x=>x.course===course&&x.skill===skill);
 const forBook=(book,skill)=>book.revision===1?match(book.title,skill):null;
 function dots(n,m=0,empty=0){
   const tray=box("vzTray");
   for(let i=0;i<n+m+empty;i++)tray.append(node("i",undefined,i<n?"":i<n+m?"gold":"empty"));
   return tray;
 }
 function illustration(g,moved=null){
   const el=box("vzArt");
   el.setAttribute("aria-hidden","true");
   const arrow=node("strong","→","vzArrow");
   if(["ten","fill","bundle"].includes(g.kind)){
     const {a,b}=g,move=10-a;
     function step(after){
       const grid=box("vzStage"),wrap=box("vzPieces");
       const amount=after?(moved??move):0,left=b-amount;
       wrap.append(dots(a,amount,move-amount));
       if(left)wrap.append(node("b","+"),dots(0,left));
       grid.append(wrap,node("strong",(a+amount)+(left?" + "+left:"")+" = "+(a+b)));return grid;
     }
     el.append(step(false));
     if(g.kind!=="bundle")el.append(arrow,step(true));
   }else if(g.kind==="grid"){
     const grid=box("vzGrid");
     for(let i=0;i<10;i++)grid.append(node("i",i<g.a?i+1:"",i<g.a?"whole":i<g.a+2?"half":""));
     el.append(grid);
   }else if(g.kind==="talk"){
     for(const [i,v] of [g.a,g.b].entries()){
       if(i)el.append(arrow);
       const person=box("vzPerson");person.append(node("b",i?"you":"I"),node("span",v));el.append(person);
     }
   }else if(g.kind==="bars"){
     function bars(vals){
       const wrap=box("vzBars");
       vals.forEach(n=>{const bar=node("b",n);bar.style.height=n*12+22+"px";wrap.append(bar)});return wrap;
     }
     el.append(bars(g.v),arrow,bars([g.mean,g.mean,g.mean]));
   }else if(g.kind==="minus"){
     const from=dots(g.a-g.b,g.b);from.classList.add("vzMinus");el.append(from,arrow,dots(g.a-g.b));
   }else el.append(dots(g.a),node("b",g.kind==="compare"?"与":"+"),dots(0,g.b));
   return el;
 }
 function tryMoving(root,g,guide){
   let moved=0;
   const diagram=root.querySelector(".vzDiagram"),steps=diagram.querySelector(".vzNodes"),tray=box("vzMove");
   const status=node("strong");status.setAttribute("role","status");
   const controls=box("vzTools");
   const move=button("移入一枚",()=>{moved++;paint()},"vzMoveOne");
   const undo=button("撤回一枚",()=>{moved--;paint()},"quiet vzUndo");
   const reset=button("重来",()=>{moved=0;paint()},"quiet vzReset");
   const back=button("看完整图",()=>{tray.remove();steps.hidden=false;guide.hidden=false;diagram.firstChild.replaceWith(illustration(g))},"quiet");
   controls.append(move,undo,reset,back);tray.append(status,controls);
   function paint(){
     const gap=10-g.a-moved;
     steps.hidden=guide.hidden=gap!==0;
     move.disabled=!gap;undo.disabled=reset.disabled=!moved;
     status.textContent=gap?"还空 "+gap+" 格。右边还有 "+(g.b-moved)+" 枚。":
       "填满了！移了 "+moved+" 枚，总数仍是 "+(g.a+g.b)+"。";
     diagram.firstChild.replaceWith(illustration(g,moved));
   }
   guide.before(tray);paint();move.focus({preventScroll:true});
 }
 function diagram(e){
   const wrap=box("vzDiagram");
   if(e.graphic)wrap.append(illustration(e.graphic));
   const row=box("vzNodes");
   for(const [i,x] of e.items.entries()){
     const part=box("vzNode");
     part.append(node("small",x.label),node("strong",x.value));
     if(x.note)part.append(node("span",x.note));
     if(["红方","红圆","蓝圆"].includes(x.label))part.classList.add(i===2?"blueShape":"redShape");
     row.append(part);
   }
   wrap.append(row);return wrap;
 }
 function open(lesson=deck[0]){
   const modal=$("visualDialog");if(active||modal.open)return;
   let index=0,stage=0,e,missed=0,peek=false;
   const head=box("vzHead"),nav=box("vzNav"),root=box("vzBody"),heading=node("h2","知识图解"),pick=node("select");
   heading.id="visualTitle";pick.id="vzPick";pick.setAttribute("aria-label","选择知识点");
   const groups=new Map();
   for(const [i,x] of deck.entries()){
     if(!groups.has(x.course)){const group=node("optgroup");group.label=x.course;groups.set(x.course,group);pick.append(group)}
     groups.get(x.course).append(new Option(x.skill,String(i)));
   }
   pick.onchange=()=>{lesson=deck[Number(pick.value)];reset(0)};
   head.append(heading,button("关闭",()=>modal.close(),"quiet vzClose"));
   nav.append(pick,node("small","图解自练 · 不计分"));
   modal.replaceChildren(head,nav,root);modal.onclose=()=>{if(!modal.open)modal.replaceChildren()};
   function reset(which,blind=false){
     index=which;peek=false;missed=0;e=lesson.make(index);
     pick.value=String(deck.indexOf(lesson));show(blind?1:0);
   }
   function show(n){
     stage=n;root.replaceChildren();
     const steps=box("vzSteps");
     ["看懂关系","遮图还原","说给别人听"].forEach((s,i)=>{
       const tag=node("span",(i<stage?"✓ ":i+1+"  ")+s);
       if(i===stage)tag.setAttribute("aria-current","step");steps.append(tag);
     });
     const title=node("h3",n===1?"凭记忆补出来":n===2?"你还原了这张图":lesson.title);
     title.tabIndex=-1;root.append(steps,title,node("p",e.cue,"vzCue"));
     if(n===1)challenge();
     else{
       if(n===2){
         const good=box("vzGood");good.setAttribute("role","status");
         good.append(node("strong",peek?"回看后补全了所有关系":missed?"修正了卡住的地方":"第一次就全部选对了"),
           node("p",e.questions.map(x=>x.label+" → "+x.right).join("　·　")));
         root.append(good);
       }
       root.append(diagram(e));
       const guide=box("vzTip");
       guide.append(node("strong",n===2?"和 Dot 或老师讲一讲":"看图时留意"),node("p",n===2?lesson.ask:lesson.rule));root.append(guide);
       const actions=box("vzTools");
       if(!n)actions.append(button(peek?"再遮住试试":"遮住图，自己还原",()=>show(1),"vzTest"));
       else actions.append(button("遮住图再讲一次",()=>{
         const picture=root.querySelector(".vzDiagram"),b=actions.firstChild;
         picture.hidden=!picture.hidden;b.textContent=picture.hidden?"展开图核对":"遮住图再讲一次";
       },"vzSpeak"));
       if(!n&&["ten","fill"].includes(e.graphic?.kind)){
         const tryIt=button("自己移一移",()=>{
           const old=root.querySelector(".vzMove");
           if(old){old.querySelector(".vzReset").click();return}
           tryMoving(root,e.graphic,guide);
         },"quiet vzTry");
         actions.append(tryIt);
       }
       if(typeof TinyLab!=="undefined")actions.append(button("动手实验",()=>TinyLab.open(lesson.book+"/"+lesson.skill),"quiet vzLab"));
       if(typeof PictureRecall!=="undefined")PictureRecall.offer(actions,lesson,index);
       actions.append(button(n===2?"换个例子直接试":lesson.book==="eng"?"交换说话人":"换个例子",()=>reset(1-index,n===2),"quiet vzSwap"));root.append(actions);
     }
     modal.scrollTop=0;title.focus({preventScroll:true});
   }
   function challenge(){
     const answers=[],groups=[],live=box("vzStatus"),tools=box("vzTools");
     live.setAttribute("role","status");live.textContent="先在脑中画一遍，再选出每一步。";
     const check=button("核对还原",()=>{
       if(e.questions.some((_,i)=>!answers[i])){live.textContent="还有没选的步骤。";groups[answers.findIndex(x=>!x)].querySelector("button").focus();return}
       let correct=0;const retry=[];
       for(const [i,row] of groups.entries()){
         const ok=answers[i]===e.questions[i].right;
         row.dataset.state=ok?"ok":"miss";
         row.querySelector("small").textContent=ok?"✓ 已对":"再试试";
         if(ok){correct++;for(const b of row.querySelectorAll("button"))b.disabled=true}
         else{retry.push(e.questions[i].label);answers[i]=null}
       }
       if(correct===groups.length){show(2);return}
       missed++;
       live.textContent=(correct?"已保留答对的 "+correct+" 步。":"还可以再试。")+"再想想「"+retry[0]+"」。"+(missed>=2?"可以回看图解，再合上试一次。":"");
       groups[answers.findIndex(x=>!x)].querySelector("button").focus();
     },"vzCheck");
     for(const [i,q] of e.questions.entries()){
       const row=box("vzQuery"),label=box("vzLabel"),choices=box("vzChoices");
       answers.push(null);groups.push(row);
       label.append(node("strong",(i+1)+"　"+q.label),node("small",""));
       choices.setAttribute("role","group");choices.setAttribute("aria-label",q.label);
       const start=Math.floor(Math.random()*q.options.length);
       const order=q.options.slice(start).concat(q.options.slice(0,start));
       for(const s of order){
         const b=button(s,()=>{
           answers[i]=s;for(const x of choices.children)x.setAttribute("aria-pressed",String(x===b));
           row.dataset.state="";label.lastChild.textContent="已选";
         },"quiet vzChoice");
         b.setAttribute("aria-pressed","false");choices.append(b);
       }
       row.append(label,choices);root.append(row);
     }
     tools.append(check,button("回看图解",()=>{peek=true;show(0)},"quiet vzPeek"));
     root.append(live,tools);
   }
   reset(0);modal.showModal();root.querySelector("h3").focus({preventScroll:true});
 }
 function home(root,d){
   const skill=d.path?.steps?.find(x=>x.id===d.path.next?.skill);
   const related=skill&&deck.find(x=>x.book===skill.source.course&&x.skill===skill.name);
   const masked=d.picture_coach?.items.some(x=>x.stage==="try"&&!x.paused)||d.picture_cases?.length||d.pictures?.some(x=>x.stage==="first")||d.guide?.method_hidden||d.methods.some(x=>!x.submitted)||d.transfers.some(x=>!x.submitted)||d.recall?.due;
   const win=d.today.gain,course=win&&d.history.find(x=>x.attempt_id===win.attempt_id)?.course;
   const recent=win?.version===1&&match(course,win.skill);
   const choice=masked?null:(related||recent||match(d.guide?.course,d.guide?.skill)||deck[0]);
   const demo=box("vzPreview"),copy=box("tdCopy"),tools=box("tdTools");
   if(!choice){
     copy.append(node("h3","先试一遍，交卷后再看图"),node("p","有约好的练习。先收起图解，给自己一次凭记忆作答的机会。"));
     tools.append(button("自行选择图解",()=>open(deck[0]),"quiet vzHome"));
     root.replaceChildren(node("small","知识图解"),copy,tools);return;
   }
   copy.append(node("h3",choice.title),node("p","先看一遍，再遮住图，试着还原每一步。"));
   demo.append(copy);
   const mini=box("vzMini");mini.setAttribute("aria-hidden","true");
   if(choice.book==="math")mini.append(dots(8,2));
   else if(choice.skill==="大小写")mini.append(node("b","K"),node("span","↔"),node("b","k"));
   else if(choice.book==="eng")mini.append(node("b","I"),node("span","→"),node("b","you"));
   else if(choice.book==="tile")mini.append(illustration({kind:"grid",a:4}));
   else mini.append(node("b","A"),node("span","→"),node("b","B"));
   demo.append(mini);
   tools.append(button("看图记忆",()=>open(choice),"vzHome"),node("small",deck.length+" 个知识点可选"));
   root.replaceChildren(node("small","知识图解　/　"+choice.skill),demo,tools);
 }
 function reference(root,x){
   const card=x.version===1&&match(x.course,x.skill);
   if(card&&x.status==="graded")root.append(button("图解 · "+x.skill,()=>open(card),"quiet vzLink"));
 }
 function feedback(root,r){
   const actual=r.items.filter(x=>x.response!=null&&String(x.response).trim()!=="");
   if(!actual.length)return;
   const right=actual.filter(x=>x.status==="graded"&&x.score===x.points);
   const won=right.find(x=>x.recovered),help=r.guide?.hint;
   const words=r.guide?.reasoning?.trim();
   let x=won||right[0]||actual[0],title,body;
   if(won){
     title="这道题，你改对了";
     body="「"+x.skill+"」这道题以前有过失分，这次拿到了满分。试着说说这次多检查了什么。";
   }else if(right.length&&["method","transfer","verify"].includes(r.guide?.step)){
     title="这次换题，你答对了";
     body="在「"+x.skill+"」的新题里，你给出了正确答案。再说说新题和原题有什么共同点。";
   }else if(right.length){
     title="你答对了「"+x.skill+"」这道题";
     body=right.length>1?"这份作答里有 "+right.length+" 道题拿到满分。挑一道，合上讲解再讲一遍。":"试着说出让你确定答案的那条线索。";
   }else if(words){
     title="你留下了自己的判断依据";
     body="现在可以对照这句话找出下一步。先检查题目里的条件有没有用全。";
   }else if(actual.every(v=>v.status==="pending")){
     title="你的回答已经留下来了";body="等老师批改后，再一起核对这次的思路。";
   }else{
     title="你留下了可以核对的作答";body="先挑「"+x.skill+"」这一题，找出第一处拿不准的地方。";
   }
   const wrap=box("vzFeedback"),copy=box("tdCopy"),mark=node("span",won?"↗":right.length?"✓":"✎","vzMark");
   mark.setAttribute("aria-hidden","true");
   copy.append(node("strong",title),node("span",body));
   if(help)copy.append(node("small","这次请求过系统提示。下次可以先试着回忆这一步。"));
   const review=actual.find(v=>v.status==="graded"&&v.score<v.points&&v.version===1&&match(v.course,v.skill))||x;
   const card=review.status==="graded"&&review.version===1&&match(review.course,review.skill);
   wrap.append(mark,copy);
   if(card)wrap.append(button("看图练「"+card.skill+"」",()=>open(card),"quiet vzFromResult"));
   root.append(wrap);
 }
 function retell(dialog,reply,proof){
   const button=node("button","遮住答案，再讲一次","quiet scRetell");
   button.type="button";button.setAttribute("aria-expanded","true");
   button.onclick=()=>{
     const hide=!reply.hidden;
     reply.hidden=proof.hidden=hide;
     button.textContent=hide?"展开答案，核对理由":"遮住答案，再讲一次";
     button.setAttribute("aria-expanded",String(!hide));
     dialog.scrollTop=0;
   };
   return button;
 }
 return {open,home,forBook,reference,feedback,deck,diagram,dots,retell};
})();
