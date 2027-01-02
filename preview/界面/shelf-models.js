/* Small, self-contained illustrations. All coordinates are in the model's own viewBox. */
(() => {
"use strict";
const ink="#163e3c", sea="#13786f", wash="#b9e5d8", sun="#f0b453", rust="#a34423", blue="#425f9b";
function el(tag,attrs={},value){
  const s=document.createElementNS("http://www.w3.org/2000/svg",tag);
  for(const [k,v] of Object.entries(attrs))s.setAttribute(k,v);
  if(value!==undefined)s.textContent=value;
  return s;
}
function canvas(w,h){
  const svg=el("svg",{viewBox:"0 0 "+w+" "+h,"aria-hidden":"true",focusable:"false",
    fill:"none","stroke-linejoin":"round","stroke-linecap":"round"});
  function draw(tag,props,msg){const v=el(tag,props,msg);svg.append(v);return v}
  const path=(d,stroke=ink,width=2,fill="none",extra={})=>draw("path",{d,stroke,"stroke-width":width,fill,...extra});
  const line=(x,y,a,b,c=ink,width=2,dash="")=>path("M"+x+" "+y+"L"+a+" "+b,c,width,"none",dash?{"stroke-dasharray":dash}:{});
  const dot=(cx,cy,r,fill=sea,stroke="none",sw=1.5)=>draw("circle",{cx,cy,r,fill,stroke,"stroke-width":sw});
  const box=(x,y,width,height,fill=wash,rx=4,stroke="none")=>draw("rect",{x,y,width,height,fill,rx,stroke,"stroke-width":1.5});
  const txt=(x,y,t,fill=ink,size=14,anchor="middle")=>draw("text",{x,y,fill,"font-size":size,"font-weight":600,"text-anchor":anchor},t);
  function arrow(x,y,u,v,c=sea,w=2.6){
    const r=Math.atan2(v-y,u-x);
    line(x,y,u,v,c,w);
    for (const k of [-.48,.48])line(u,v,u-8*Math.cos(r+k),v-8*Math.sin(r+k),c,w);
  }
  return {svg,draw,path,line,dot,box,txt,arrow};
}
function art(){
  const {svg,draw,dot,path,line}=canvas(380,205);
  // Bookplate. The orbital lines, page edges and binding are separate vector strokes.
  draw("ellipse",{cx:195,cy:180,rx:134,ry:13,fill:"#103d39",opacity:.6});
  dot(199,96,84,"#29605a");dot(231,44,28,"#ffcb77");
  path("M30 113C-4 17 184 40 282 93S346 189 283 179","#82b9a9",1,"none",{"stroke-dasharray":"4 6"});
  path("M75 158C28 77 317 11 334 59C350 105 159 181 75 158","#91b5a7",1.2);
  dot(317,50,5,"#f1a686");dot(80,89,6,"#f9dd95");
  for(const [x,y,r] of [[102,37,8],[297,102,6],[57,148,4],[274,21,4],[347,89,4],[137,72,3]]){
    path("M"+(x-r)+" "+y+"h"+(2*r)+"M"+x+" "+(y-r)+"v"+(2*r),"#ffdfa3",2);
  }
  path("M102 161Q83 114 62 110Q55 136 102 161M89 147Q105 122 90 110Q78 122 89 147","none",0,"#77ad83");
  path("M295 152Q296 121 326 108Q329 138 295 152M309 139Q337 127 348 143Q323 157 309 139","none",0,"#8bbe91");
  path("M65 136L164 91L316 132L215 184Z","#112f31",2,"#ec9169");
  path("M65 136Q59 148 69 156L216 197L215 184Z","#112f31",2,"#bf6952");
  path("M215 184L316 132Q311 141 315 146L216 197Z","#112f31",2,"#f7dec0");
  line(231,182,298,148,"#d2a987",1.5);
  path("M83 123L186 83L301 116L195 167Z",ink,2,"#65bbb0");
  path("M83 123Q76 132 86 139L195 180L195 167Z",ink,2,"#3e9687");
  path("M195 167L301 116Q296 123 300 130L195 180Z",ink,2,"#ecf5e9");
  line(103,138,140,152,"#d8e8cc",3);
  path("M89 99Q149 99 179 125Q211 82 280 76L301 120Q233 134 193 159L98 128Z",ink,2,"#fdebc9");
  path("M91 91Q140 84 185 118Q215 82 279 71L298 107Q244 122 191 151Q148 122 99 118Z",ink,2,"#fff9e9");
  path("M185 118Q215 82 279 71L298 107Q244 122 191 151Z","none",0,"#fae5c0");
  path("M91 91Q151 78 185 118L191 151Q158 116 99 118Z","#e9c795",1,"#fff9e9");
  for(let k=0;k<3;k++){
    path("M"+(111+k*2)+" "+(98+6*k)+"q30 -1 55 15","#cb9d68",1.2);
    path("M"+(211+k*2)+" "+(108+6*k)+"q29 -17 59 -23","#cb9d68",1.2);
  }
  path("M165 133L168 162L159 155L149 156L150 126Z",ink,1,"#ee9156");
  path("M159 43L198 63L161 96L159 43L189 29L224 48L198 63L196 91L161 96M224 48L196 91","#b4e7d3",1.6);
  for(const [x,y] of [[159,43],[198,63],[161,96],[189,29],[224,48],[196,91]])dot(x,y,3,"#fff4c9");
  return svg;
}
const marks={
  read:"M4 6Q9 4 12 8Q16 4 21 6V19Q16 17 12 21Q9 17 4 19ZM12 8V21",
  search:"M17 10a7 7 0 1 1-14 0a7 7 0 1 1 14 0M15 15L21 21",
  pin:"M6 4Q6 3 7 3H17Q18 3 18 4V21L12 17L6 21Z",
  next:"M4 12H20M14 6L20 12L14 18",back:"M20 12H4M10 6L4 12L10 18",
  out:"M13 4H20V11M20 4L10 14M9 5H4V20H19V15",
  map:"M6 7a2 2 0 1 1 0 -4a2 2 0 1 1 0 4M8 5H16C21 5 21 12 16 12H8C3 12 3 19 8 19H16M14 16L17 19L14 22",
  pages:"M3 5Q8 3 12 7Q16 3 21 5V18Q16 16 12 20Q8 16 3 18ZM12 7V20M6 9L9 10M6 12L9 13M15 10L18 9M15 13L18 12",
  text:"M6 8H18M6 12H15M6 16H11M3 3H21V21H3Z",
  done:"M4 12L10 18L20 6",reset:"M4 4V10H10M5 10a8 8 0 1 1 1 7",
  print:"M7 8V3H17V8M7 17H3V8H21V17H17M7 13H17V21H7ZM17 11H18",
  note:"M5 16L17 4L20 7L8 19L4 20ZM14 7L17 10",
  close:"M5 5L19 19M19 5L5 19",time:"M12 3A9 9 0 1 1 11.99 3ZM12 7V12L16 14"
};
function icon(type,fill=false){
  const {svg,path}=canvas(24,24);
  path(marks[type],"currentColor",1.8,fill?"currentColor":"none");
  svg.setAttribute("class","ys-icon");
  return svg;
}
const subjects=[
 ["数学","高等数学","线性代数"],
 ["语文","学术写作","人文与社会","历史","道德与法治","思想政治"],
 ["科学","物理","自然科学","工程基础","化学"],
 ["英语","学习方法","心理学","艺术","设计与表达"],
 ["信息技术","计算机","人工智能","统计学","研究方法","经济与管理"],
 ["生物","地理"]
];
const theme=t=>Math.max(0,subjects.findIndex(k=>k.includes(t.subject)));
function emblem(t){
  const {svg,path,dot,line,box,txt,draw}=canvas(64,56);
  const c="currentColor",k="var(--ys-tint)";
  switch(theme(t)){
  case 0:
    if(t.id==="m8"||t.id==="m5"||t.id==="m9"){
      path("M6 44H49V9ZM42 44V37H49",c,2,k);dot(6,44,3,c);dot(49,9,3,c);dot(49,44,3,c);
    }else if(t.id==="n3"||t.id==="n5"||t.id==="n6"||t.id==="m6"){
      dot(28,30,19,k,c,2);path("M28 11V30H47",c);
      path("M33 6V25H52A19 19 0 0 0 33 6Z",c,2,"#fff3cc");
    }else if(t.grade>=8){
      path("M8 45H57M16 50V6M7 42Q19 48 28 34T51 8",c);
      line(11,50,53,14,c,1.5,"3 3");dot(30,31,4,"#ffcb6b",c);
    }else{
      dot(37,21,14,k,c);path("M6 44L22 11L41 44ZM22 44V11",c,2,"#fff5dc");
    }break;
  case 1:
    path("M7 14Q24 10 32 18Q39 10 57 14V46Q42 42 32 48Q21 42 7 46ZM32 18V48",c,2,k);
    path("M13 23Q20 21 26 25M13 30Q20 28 26 32M39 25Q45 21 51 23M39 32Q45 28 51 30",c,1.5);
    path("M42 12V27L46 23L50 25V12Z",c,1.5,"#ffe3a8");break;
  case 2:
    if(t.id==="s2"||t.id==="s3"){
      dot(20,19,12,"#ffdc88",c);path("M16 36C3 35 7 21 19 22C21 7 44 9 43 22C57 17 61 36 50 36Z",c,2,"#fff");
      path("M21 41L18 47M33 41L30 47M45 41L42 47",c);
    }else{
      for(const r of [0,60,120])draw("ellipse",{cx:32,cy:28,rx:26,ry:10,stroke:c,"stroke-width":1.65,transform:"rotate("+r+" 32 28)"});
      dot(32,28,4,c);dot(13,35,3,"#ffcd6a",c);
    }break;
  case 3:
    path("M23 14H55V37H48V44L39 37H23Z",c,2,k);
    path("M7 8H39V30H24L16 37V30H7Z",c,2,"#fff9e8");
    if(t.subject==="英语")txt(23,24,"Aa",c,14);
    else for(let i=0;i<3;i++)dot(15+i*8,19,2,c);
    line(28,43,38,43,c,1.6);break;
  case 4:
    for(let j=0;j<3;j++)box(10+15*j,34-j*9,10,12+j*9,k,2,c);
    path("M10 23L26 11L36 17L54 4M46 4H54V12",c);break;
  case 5:
    dot(32,28,21,k,c);path("M11 28H53M32 7Q12 28 32 49Q52 28 32 7M16 15Q32 25 48 15M16 41Q32 31 48 41",c,1.6);
    dot(48,16,4,"#ffd674",c);break;
  }
  svg.setAttribute("class","ys-emblem");
  return svg;
}
const num=v=>Number(v.toFixed(5));
function graph(ctx,fx,fy,low,high,fn,c=sea){
  const d=Array.from({length:81},(_,i)=>{
    const x=low+(high-low)*i/80;
    return (i?"L":"M")+num(fx(x))+" "+num(fy(fn(x)));
  });
  ctx.path(d.join(""),c,2.5);
}
function axes(ctx,x,y,right,top){
  ctx.arrow(x,y,right,y,ink,1.4);ctx.arrow(x,y,x,top,ink,1.4);
}
// [question, starting index, last index, draw]. Each caption is also a text alternative.
const models={
 n0:["给小熊装 4 颗纽扣。每按一下「＋」就从桌上放进一颗，够了就停。",0,5,({dot,box,txt},v)=>{
   box(10,27,156,86,"#e6f0ff",10,blue);
   for(let i=0;i<v;i++)dot(32+i*28,70,10,sea);
   for(let i=0;i<5-v;i++)dot(202+i*28,70,10,sea);
   txt(88,135,"蓝盒里");txt(258,135,"桌上");
   return "盒里有 "+v+" 颗（"+"零一二三四五"[v]+"），桌上有 "+(5-v)+" 颗。"+
     (v===4?"正好，停手。":v===5?"多拿了一颗。按一下「−」放回桌上。":"还没到四，再放一颗。");
 }],
 "n0-ten":["上排固定 5 颗。按「＋」添一颗，按「−」拿走一颗。先猜总数，再动手核对。",0,5,({box,dot,txt},v)=>{
   const total=5+v,word=["五","六","七","八","九","十"][v];
   for(let i=0;i<10;i++){
     const x=20+42*(i%5),y=i<5?25:76;
     box(x,y,38,42,"#fff",6,sea);
     if(i<total)dot(x+19,y+21,13,i<5?sea:sun);
   }
   txt(282,59,total+" 颗",ink,22);txt(282,95,"空 "+(10-total)+" 格");
   return "上排 5 颗，下排 "+v+" 颗，共 "+total+" 颗（"+word+"），空 "+(10-total)+" 格。"+
     (v?"5＋"+v+"＝"+total+"。拿走下排的 "+v+" 颗，"+total+"−"+v+"＝5。":"再添一颗，从六开始数。");
 }],
 n1:["从右边移几颗，刚好凑满一盒？",0,2,({dot,box,txt},v)=>{
   box(20,26,182,78,"#fff",10,sea);
   for(let i=0;i<10;i++)dot(42+i%5*34,48+34*Math.floor(i/5),12,i<8?sea:i<8+v?sun:"#eef3ee",i<8+v?"none":"#819f97");
   for(let i=0;i<5-v;i++)dot(241+i%3*32,48+34*Math.floor(i/3),12,sun);
   txt(112,131,8+v+" 颗");txt(273,131,5-v+" 颗");
   return "移了 "+v+" 颗，"+(8+v)+" ＋ "+(5-v)+" ＝ 13。"+(v===2?"凑满十，盒外剩 3 颗。":"还空 "+(2-v)+" 个窝。");
 }],
 n2:["从 13 往左退，什么时候正好到 10？",0,8,({line,txt,dot,arrow},v)=>{
   const x=n=>23+(n-4)*29;
   line(17,81,328,81);
   for(let i=4;i<=14;i++){line(x(i),77,x(i),86);txt(x(i),107,i,i===10?rust:ink)}
   if(v)arrow(x(13),63,x(13-v),63);
   dot(x(13-v),81,6,sun,ink);txt(x(13-v),45,13-v);
   return "退了 "+v+" 步，现在在 "+(13-v)+"。还要退 "+(8-v)+" 步。";
 }],
 m2:["转个方向，纽扣变多了吗？",0,1,({dot,box},v)=>{
   for(let i=0;i<(v?4:3);i++)box(v?96+40*i:96,v?15:15+40*i,v?35:155,v?115:35,wash,9,sea);
   for(let i=0;i<12;i++)dot(113+i%4*40,32+40*Math.floor(i/4),10,sea);
   return v?"4 列，每列 3 颗。4 × 3 ＝ 12。":"3 排，每排 4 颗。3 × 4 ＝ 12。";
 }],
 n3:["把一张纸平分成 4 格，试着涂一涂。",3,4,({box,txt},v)=>{
   for(let i=0;i<4;i++){
     box(29+72*i,31,70,64,i<v?sea:"#fff",3,sea);
     txt(64+72*i,69,"¼",i<v?"#fff":ink,18);
   }
   txt(172,125,v+" / 4",ink,17);
   return "涂了 "+v+" 份，还剩 "+(4-v)+" 份。"+["一份也没涂。","这是四分之一。","这时正好是一半。","差一格就满了。","合起来正好是一整张。"][v];
 }],
 n5:["两条纸一样长，取相同的份数比一比。",2,3,({box,txt},v)=>{
   for(const n of [3,4]){
     const y=n===3?23:82;
     for(let i=0;i<n;i++)box(18+i*240/n,y,240/n-2,35,i<v?(n===3?sea:sun):"#fff",3,ink);
     txt(296,y+23,v+" / "+n);
   }
   return "各取 "+v+" 份，分别长 "+(4*v)+" 和 "+(3*v)+" 厘米。"+(v?"同样长的纸，分得越细，每一份越短。":"都还没取。");
 }],
 m3:["改变长方形的长度，观察边和面。",3,5,({box,txt},v)=>{
   const n=v+1;
   for(let i=0;i<n*2;i++)box(172-20*n+i%n*40,32+Math.floor(i/n)*40,40,40,wash,0,"#fff");
   box(172-20*n,32,40*n,80,"none",0,sea);txt(172,22,n+" 厘米");txt(172,138,2*n+" 格");
   return "长 "+n+" 厘米，宽 2 厘米。沿边一圈是 "+(2*n+4)+" 厘米，铺满要 "+2*n+" 平方厘米。";
 }],
 d4:["不增减积木，怎样让三座塔一样高？",0,4,({box,line,txt},v)=>{
   const ns=[2+Math.min(3,v),4+(v===4?1:0),9-v];
   ns.forEach((n,i)=>{
     for(let j=0;j<n;j++)box(67+i*85,111-j*12,43,10,i===2?sun:sea,2);
     txt(88+i*85,140,n);
   });
   line(42,60,298,60,ink,1.6,"4 4");
   return "从第三座塔移出 "+v+" 块。"+ns.join(" ＋ ")+" ＝ 15。"+(v===4?"每座正好 5 块。":"虚线标出平均高度。");
 }],
 m4:["从 12 点开始转，注意两根指针的夹角。",3,6,({dot,line,txt,path},v)=>{
   dot(141,74,58,"#fff",ink);
   for(let i=0;i<12;i++)dot(141+50*Math.sin(i*Math.PI/6),74-50*Math.cos(i*Math.PI/6),2,sea);
   const s=Math.sin(v*Math.PI/6),c=Math.cos(v*Math.PI/6);
   if(v)path("M141 74V42A32 32 0 0 1 "+(141+32*s)+" "+(74-32*c)+"Z",sea,1,wash);
   line(141,74,141,32,ink,3);line(141,74,141+42*s,74-42*c,rust,3);dot(141,74,4,sun,ink);
   txt(248,81,30*v+"°",ink,22);
   return "从 12 顺时针转 "+v+" 大格，每格 30°，一共 "+(30*v)+"°。";
 }],
 m5:["把一块同样的三角形倒过来拼上去。",0,1,({path,line,txt},v)=>{
   path("M75 115L117 25H267L225 115Z",ink,1,"none",{"stroke-dasharray":"3 5"});
   path("M75 115L117 25L225 115Z",sea,2,wash);
   if(v)path("M117 25H267L225 115Z",rust,2,"#ffdfab");
   line(117,25,117,115,ink,1.2,"3 4");txt(131,81,"4");txt(150,136,"6");txt(160,106,"12");if(v)txt(203,50,"12");
   return v?"两块拼成底 6、高 4 的平行四边形。6 × 4 ＝ 24 平方厘米。":"这一块正好占平行四边形的一半，面积是 12 平方厘米。";
 }],
 n6:["同样差 20 本，调换起点会怎样？",0,1,({box,txt,arrow},v)=>{
   for(let i=0;i<2;i++){
     const n=80+20*(i===v?0:1);
     box(67,25+58*i,2*n,33,i?sun:wash);txt(34,47+58*i,i?"现在":"原来");
     txt(79+2*n,48+58*i,n+" 本",ink,14,"start");
   }
   arrow(34,55,34,82,ink,1.4);
   return v?"从 100 到 80。减少 20 本，占原来 100 本的 20%。":"从 80 到 100。增加 20 本，占原来 80 本的 25%。";
 }],
 d6:["分完五份贴纸，两人各得多少张？",2,5,({box,txt,dot},v)=>{
   for(let i=0;i<5;i++){
     const left=20+i*61;
     box(left,30,57,69,i<v?wash:"#ffe1ad");
     for(let j=0;j<6;j++)dot(left+19+j%2*19,45+Math.floor(j/2)*19,6,i<v?sea:rust);
     txt(left+29,122,i<v?"甲":"乙");
   }
   return "每份 6 张。甲拿 "+v+" 份得 "+6*v+" 张，乙拿 "+(5-v)+" 份得 "+(30-6*v)+" 张。";
 }],
 n7:["从终点 2 出发，反着走回去。",0,3,({line,dot,txt,arrow},v)=>{
   const x=i=>89+i*37;
   line(13,82,329,82);
   for(let i=-2;i<=6;i++){line(x(i),78,x(i),86);txt(x(i),105,i)}
   arrow(x(5),37,x(2),37,rust);txt(x(3.5),25,"原来走 −3",rust);
   if(v)arrow(x(2),63,x(2+v),63);
   dot(x(2+v),82,6,sun,ink);
   return "反向走了 "+v+" 格，来到 "+(2+v)+"。"+(v===3?"从 5 向左走 3 格，正好回到 2。":"试试走满 3 格。");
 }],
 n8:["多印一次，页数会怎么变？",3,5,(ctx,v)=>{
   const {dot,txt,line}=ctx,x=n=>49+49*n,y=n=>121-n*6.4;
   axes(ctx,49,121,321,10);
   for(let i=0;i<=5;i++){
     line(x(i),121,x(i),y(5+2*i),"#93b9af",1.3,"3 4");
     dot(x(i),y(5+2*i),i===v?6:4,i===v?sun:sea,ink);txt(x(i),141,i);
   }
   txt(318,141,"次",ink,12);txt(22,18,"页");txt(26,y(5)+5,5);
   txt(x(v),Math.max(17,y(5+2*v)-12),5+2*v);
   return "打印 "+v+" 次，已有 5 张，加上 "+2*v+" 张，一共 "+(5+2*v)+" 张。只能整次打印。";
 }],
 n9:["选两个到对称轴一样远的点。",2,4,(ctx,v)=>{
   const {dot,line,txt}=ctx,x=n=>172+(n-2)*65,y=n=>127-20*n,f=n=>(n-2)**2+1,d=v/2;
   axes(ctx,x(0),127,332,9);graph(ctx,x,y,0,4,f);
   line(x(2),127,x(2),10,ink,1.3,"4 4");txt(198,22,"x = 2",ink,13);
   const b=y(f(2+d));
   line(x(2-d),b,x(2+d),b,rust,1.8,"4 3");
   for(const a of new Set([2-d,2+d])){dot(x(a),b,5,sun,ink);txt(x(a),144,a)}
   return d?"x 取 "+(2-d)+" 或 "+(2+d)+"，与 2 都相差 "+d+"，y 都是 "+f(2+d)+"。":"两个点在顶点重合，y 最小是 1。";
 }],
 n11:["从第一排到第 n 排，跨过几次？",3,4,({dot,txt},v)=>{
   for(let i=0;i<5;i++){
     const n=5+i*3;
     txt(39,28+i*25,"第 "+(i+1)+" 排",i===v?rust:ink,12);
     for(let j=0;j<n;j++)dot(78+j*14,24+i*25,5,i===v?sun:i>v?"#d6ded9":sea);
   }
   return "第 "+(v+1)+" 排比第 1 排多跨 "+v+" 次，共有 5 ＋ "+v+" × 3 ＝ "+(5+v*3)+" 个位置。";
 }],
 n12:["让第二个点从两边靠近 x＝2，观察斜率。",6,7,(ctx,v)=>{
   const {dot,txt,line}=ctx,x=n=>39+n*76,y=n=>128-11.5*n,h=[-1,-.5,-.1,-.01,.01,.1,.5,1][v];
   axes(ctx,39,128,320,10);graph(ctx,x,y,0,3.15,n=>n*n);
   line(x(1),y(0),x(3.35),y(9.4),ink,1.5,"4 4");
   const m=4+h;
   line(x(2-4/m),y(0),x(3.15),y(4+1.15*m),rust,2);
   dot(x(2),y(4),5,sea,ink);dot(x(2+h),y((2+h)**2),4.5,sun,rust);
   txt(69,35,"h = "+h,ink,15,"start");txt(69,59,"斜率 "+num(m),rust,15,"start");
   txt(x(2),145,"2");line(x(2),y(4)+6,x(2),127,sea,1,"3 3");
   return "h 取 "+h+"，橙色割线的斜率为 "+num(m)+"。虚线的斜率是 4，h 越接近 0，两条线越贴近。";
 }],
 m11:["逆时针转动，分别读出横、纵坐标。",1,12,({dot,line,txt},v)=>{
   const x=Math.cos(v*Math.PI/6),y=Math.sin(v*Math.PI/6),u=99+x*58,b=74-y*58;
   dot(99,74,58,"#fff",ink);line(31,74,167,74,ink,1);line(99,6,99,142,ink,1);line(99,74,u,b,ink);
   line(99,74,u,74,sea,4);line(u,74,u,b,rust,4);dot(u,b,5,sun,ink);
   txt(247,46,v*30+"°",ink,19);
   txt(247,80,"cos ≈ "+num(x),sea,15);txt(247,107,"sin ≈ "+num(y),rust,15);
   return v*30+"° 时，横坐标约为 "+num(x)+"，纵坐标约为 "+num(y)+"。留意经过坐标轴时符号的变化。";
 }],
 m8:["在三条边上铺同样大的方格，比较面积。",2,2,({box,txt,path,line},v)=>{
   // Each 12-unit cell has identical area, even on the rotated hypotenuse.
   const square=(x,y,n,u,w,color)=>{
     const p=(i,j)=>[num(x+i*u[0]+j*w[0]),num(y+i*u[1]+j*w[1])].join(" ");
     for(let i=0;i<n;i++)for(let j=0;j<n;j++)
       path("M"+p(i,j)+"L"+p(i+1,j)+"L"+p(i+1,j+1)+"L"+p(i,j+1)+"Z","#fff",.8,color);
   };
   square(138,98,3,[12,0],[0,12],sea);
   if(v>0)square(174,50,4,[12,0],[0,12],sea);
   if(v>1)square(138,98,5,[7.2,-9.6],[-9.6,-7.2],sun);
   path("M138 98H174V50Z",ink,1.8,"#fff");
   path("M168 98V92H174",ink,1);
   line(136,117,102,117,ink,1.2);txt(81,121,"3² = 9",ink,13);
   if(v>0){line(224,74,245,74,ink,1.2);txt(276,78,"4² = 16",ink,13)}
   if(v>1){line(102,53,84,53,ink,1.2);txt(54,57,"5² = 25",ink,13)}
   return ["边长 3，面积是 9。","边长 4，面积是 16。","9 ＋ 16 ＝ 25，正好等于斜边上正方形的面积。"][v];
 }],
 m9:["边长放大几倍，小照片能铺进去几张？",2,3,({box,txt},v)=>{
   const n=v+1;
   for(let j=0;j<n*n;j++)box(173-28*n+j%n*56,73-14*n+Math.floor(j/n)*28,54,26,j?wash:sun,1,ink);
   txt(35,78,2*n);txt(173,146,4*n);
   return "长和宽都变成原来的 "+n+" 倍，可以铺 "+n*n+" 张小照片。面积变成了 "+8*n*n+"。";
 }],
 d8:["最长的一次等车时间改变了，中位数也变吗？",6,8,({dot,line,txt},v)=>{
   const n=8+5*v,mean=(12+n)/5,x=a=>24+a*6;
   line(24,99,324,99);for(let i=0;i<=50;i+=10){line(x(i),96,x(i),103);txt(x(i),124,i)}
   for(const [i,t] of [2,3,3,4,n].entries())dot(x(t),[76,61,46,31,76][i],5,i===2?sun:sea,ink);
   line(x(mean),16,x(mean),98,rust,2,"4 4");txt(202,26,"平均 "+mean+" 分钟",rust);
   txt(202,49,"中位数 3 分钟");txt(x(n),65,n,sea,12);
   return "等了 2、3、3、4、"+n+" 分钟。平均数是 "+mean+"，中间那次仍是 3。";
 }],
 d9:["想要几个正面？圈出相符的情况。",1,2,({dot,box,txt},v)=>{
   for(let i=0;i<4;i++){
     const a=i<2,b=i%2===0,x=19+78*i;
     box(x,22,69,96,Number(a)+Number(b)===v?wash:"#fff",10,Number(a)+Number(b)===v?sea:"#baccc7");
     for(let j=0;j<2;j++){
       const head=j===0?a:b;
       dot(x+34,48+j*44,17,head?sun:"#eee",ink);txt(x+34,53+j*44,head?"正":"反");
     }
   }
   return "上下两枚硬币可区分。恰好 "+v+" 个正面有 "+(v===1?2:1)+" 种，概率是 "+(v===1?"2/4":"1/4")+"。";
 }],
 d11:["看到「已知骑车」后，谁还在候选范围里？",0,1,({dot,txt,box},v)=>{
   box(39,12,266,27,"#fae1ad");
   for(let j=0;j<40;j++)dot(55+26*(j%10),26+26*Math.floor(j/10),8,j<6?blue:j<10?rust:v?"#e1e6e4":"#6a9991");
   txt(172,136,v?"候选 10 人":"候选 40 人");
   return v?"只留第一排的骑车者，蓝帽骑车者占 6/10。":"从全部 40 人里选，既骑车又戴蓝帽的有 6 人，占 6/40。";
 }],
 st13:["让两个点离中心更远，均值变不变？",1,5,({dot,line,txt},v)=>{
   const x=i=>27+29*i;
   line(20,92,324,92);
   for(let i=0;i<=10;i++){line(x(i),89,x(i),97);txt(x(i),116,i)}
   line(172,35,172,89,rust,2,"3 4");txt(172,21,"均值 5",rust);
   line(x(5-v),60,x(5+v),60,sea,2);
   for(const a of [5-v,5+v])dot(x(a),60,7,sun,ink);
   return "这两个数是 "+(5-v)+" 和 "+(5+v)+"。均值仍是 5，总体方差是 "+v*v+"，总体标准差是 "+v+"。";
 }],
 st14:["翻转提问方向，分母会变成多少？",0,1,({txt,dot,box},v)=>{
   txt(62,39,"甲线");txt(62,82,"乙线");
   if(v)box(86,16,229,82,wash,7,sea);else box(86,61,229,37,"#ffdfab",7,rust);
   for(let j=0;j<19;j++)dot(101+(j<9?j:j-9)*22,j<9?34:77,7,j<9?sea:rust);
   txt(172,129,v?"全部 19 件蓝标":"乙线 100 件中的 10 件蓝标");
   return v?"只看全部蓝标，甲线 9 件、乙线 10 件。从蓝标中抽到乙线的概率是 10/19。":"每个点代表一件蓝标。乙线有 100 件产品，其中 10 件蓝标，占 10%。";
 }],
 r1:["先找谁，再补上动作和地点。",0,2,({box,txt},v)=>{
   ["小鸭","在池塘里","游泳"].forEach((part,i)=>{
     const x=[43,128,224][i],index=[0,2,1][i];
     box(x,45,80,41,index<=v?(index===v?"#ffe3ab":wash):"#fff");
     txt(x+40,71,part,ink,16);
     if(index<=v)txt(x+40,112,["谁","在哪里","做什么"][i],sea,13);
   });
   return ["先找做事的。这里是小鸭。","小鸭做什么？小鸭游泳。","小鸭在哪里游泳？在池塘里。"][v];
 }],
 e0:["每列一个字母。先猜下一行，再按「＋」揭开。按「−」可以盖回去。",0,3,({box,txt},v)=>{
   const rows=[["大写","F","N"],["小写","f","n"],["字母名","/ef/","/en/"],["词首音","file  /f/","note  /n/"]];
   rows.forEach(([label,left,right],i)=>{
     const y=5+i*36;
     txt(48,y+20,label);
     [left,right].forEach((value,j)=>{
       const x=94+j*124;
       box(x,y,116,31,i>v?"#eef3ee":j?"#ffe3ab":wash);
       txt(x+58,y+21,i>v?"？":value,ink,i<2?21:16);
     });
   });
   return rows.slice(0,v+1).map(([label,a,b])=>label+"："+a+"、"+b).join("。")+"。";
 }],
 e1:["先用手指按空格分词。按「＋」核对，再按一次换句子。按「−」可退回重猜。",0,5,({box,txt},v)=>{
   const [who,words,meaning,why]=[
     ["小林对小美说","I am Lin","我 是 小林","大写的 I 单独就是一个词，这里指小林。"],
     ["小林对小美说","You are Mei","你 是 小美","句首的 You 和 you 是同一个词。三个字母合起来指小美。"],
     ["小美对小林说","I am Mei","我 是 小美","换了说话人，I 现在指小美。句末的小点是句号，不另算一个词。"]
   ][Math.floor(v/2)];
   const sentence=who+"「"+words+".」";
   txt(172,24,who,sea,17);
   if(v%2===0){
     txt(172,80,words+".",ink,32);
     const ask="有几个词？第一个词指谁？";
     txt(172,129,ask,ink,17);
     return sentence+ask;
   }
   const gloss=meaning.split(" ");
   const cards=words.split(" ");
   cards.forEach((word,i)=>{
     const x=16+i*104;
     box(x,39,92,93,i?wash:"#ffe3ab",9);
     txt(x+46,77,word,ink,26);
     txt(x+46,113,gloss[i],ink,18);
   });
   txt(324,77,".",ink,26);
   return sentence+"按空格分成三个词。"+cards.map((word,i)=>word+"（"+gloss[i]+"）").join("、")+"。"+why;
 }],
 e8:["把中间的修饰语盖住，句子还读得通吗？",0,2,({box,txt,line},v)=>{
   box(15,35,85,39,wash);box(239,35,82,39,wash);box(104,35,131,39,v===1?"#d7dfdd":"#ffe6b8");
   txt(58,60,"The girl",ink,15);txt(279,60,"sings.",ink,15);
   txt(170,60,v===1?"…":"who wears red",ink,15);
   if(v===2){line(99,22,169,22,rust);line(169,22,169,32,rust)}
   txt(170,109,v===1?"女孩唱歌。":"穿红衣的女孩唱歌。",ink,16);
   return ["先读整句，找出句子说的是谁。","主干是 The girl sings.（女孩唱歌。）","who wears red（穿红衣的）补充说明是哪位女孩。"][v];
 }],
 s8:["比较振动的快慢和幅度。",0,2,(ctx,v)=>{
   const n=v===1?4:2,a=v===2?48:24;
   ctx.line(18,72,326,72,ink,1.3);
   graph(ctx,x=>18+x*308,y=>72-y*a,0,1,x=>Math.sin(x*n*2*Math.PI));
   ctx.txt(172,143,"同样的 0.01 秒");
   return v===0?"振动 2 次，频率是 200 赫兹。":v===1?"振动 4 次，频率是 400 赫兹，音调更高。":"仍振动 2 次，频率是 200 赫兹。幅度更大，通常听起来更响。";
 }],
 ph8:["把向右的力改一改，合力指向哪里？",2,4,({box,txt,arrow,line},v)=>{
   const a=v+4;
   line(22,104,322,104);
   box(136,49,67,54,"#f7cc8b",3,ink);
   arrow(136,76,52,76,rust,3);arrow(203,76,203+a*14,76,sea,3);
   txt(91,57,"6 牛",rust);txt(252,57,a+" 牛",sea);
   txt(172,132,a===6?"水平合力为零":("水平合力向"+(a<6?"左":"右")+" "+Math.abs(a-6)+" 牛"));
   return a===6?"两边的力抵消。速度不变，可能是静止，也可能匀速直线运动。":"水平合力不为零，速度会改变。力的方向告诉你速度怎样变化。";
 }],
 ph9:["电压和电阻各改变一次，观察电流。",0,2,({box,txt,path,line},v)=>{
   const volt=[6,3,3][v],r=[3,3,6][v];
   path("M60 58V32H136M206 32H281V113H60V87",sea,2.5);
   line(44,58,76,58);line(51,85,69,85,ink,3);
   box(136,19,70,26,"#ffe1b1",3,ink);
   txt(171,37,r+" 欧");txt(30,77,volt+" 伏");txt(171,84,"电流 "+volt/r+" 安",ink,17);
   line(125,113,222,113,rust,volt/r*4);
   return "直流电路模型中，"+volt+" 伏 ÷ "+r+" 欧 ＝ "+volt/r+" 安。";
 }],
 ch9:["改哪一个系数，才能让两边一样多？",0,2,({txt,dot,line},v)=>{
   const a=v===2?2:1,b=v?2:1;
   txt(172,28,(a===2?"2":"")+"H₂ ＋ O₂   →   "+(b===2?"2":"")+"H₂O",ink,19);
   line(172,43,172,126,"#a9c4be",1.5,"3 3");
   for(let i=0;i<2;i++){
     const c=44+166*i;
     for(let j=0;j<(i?b:a)*2;j++)dot(c+j*24,63,8,sea);
     for(let j=0;j<(i?b:2);j++)dot(c+j*24,94,8,sun);
     txt(c+37,128,2*(i?b:a)+" 氢 · "+(i?b:2)+" 氧");
   }
   return ["先数氧原子，右边少 1 个。","右边取 2 个水分子，氧配平了，左边还少 2 个氢原子。","左右各有 4 个氢原子和 2 个氧原子。只改分子前的系数。"][v];
 }],
 i5:["在 15 页中找第 11 页。每一步留下哪些页？",0,3,({txt,box,arrow},v)=>{
   const [lo,hi,mid]=[[1,15,8],[9,15,12],[9,11,10],[11,11,11]][v];
   for(let i=1;i<=15;i++){
     const x=15+(i-1)*21;
     box(x,51,19,37,i===mid?sun:i>=lo&&i<=hi?wash:"#e1e7e4",3);txt(x+9,74,i,ink,12);
   }
   arrow(24+(mid-1)*21,24,24+(mid-1)*21,47);
   txt(172,121,"当前范围 "+lo+" 至 "+hi+" 页");
   return ["11 大于 8，排除 1 至 8。","11 小于 12，排除 12 至 15。","11 大于 10，只留下 11。","找到了。最多只需要看 4 个页码。"][v];
 }],
 cs14:["每次只比较两列最前面的数。",0,6,({box,txt},v)=>{
   const seq=[1,2,4,5,7,8],next=seq[v];
   [[2,5,8],[1,4,7],seq].forEach((row,i)=>{
     txt(40,34+i*43,["甲","乙","结果"][i]);
     const left=i===2?row.slice(0,v):row.filter(n=>n>=next);
     left.forEach((n,j)=>{
       const x=71+j*42;
       box(x,13+i*43,36,30,n===next?sun:i<2&&j>0?"#e4eae8":wash);
       txt(x+18,34+i*43,n);
     });
   });
   return next?"下一步把 "+next+" 放在结果末尾。每一列原本都有序。":"两列都已取完，得到 1、2、4、5、7、8。";
 }],
 cs15:["从 A 开始，每次多看一层。",0,2,({line,dot,txt},v)=>{
   const nodes=[[62,72,0],[164,29,1],[164,114,1],[274,72,2]];
   for(const [i,j] of [[0,1],[0,2],[1,3],[2,3]])line(...nodes[i].slice(0,2),...nodes[j].slice(0,2),nodes[j][2]<=v?sea:"#b8c9c5",2);
   nodes.forEach(([x,y,n],i)=>{
     dot(x,y,18,n===v?sun:n<v?wash:"#fff",ink);
     txt(x,y+5,"ABCD"[i],ink,15);if(n<=v)txt(x+32,y+5,n,sea);
   });
   return ["A 到起点自身的距离是 0。","先发现 B 和 C，距离都记作 1。","从 B 或 C 可以到 D。第一次发现时记为 2，之后不重复入队。"][v];
 }],
 m10:["从同一个起点比较路程和位移。",1,2,({arrow,txt,line},v)=>{
   arrow(112,119,184,119);
   if(v)arrow(184,119,184,23);
   if(v===2){arrow(112,119,184,23,rust);txt(124,63,"5 米",rust)}
   line(176,119,176,111,ink,1);line(176,111,184,111,ink,1);
   txt(147,140,"向东 3 米");if(v)txt(233,74,"向北 4 米");
   return ["第一段位移是 (3,0) 米。","首尾相连，总位移向量是 (3,4) 米。","沿两条边走了 7 米，起点到终点的距离是 5 米。"][v];
 }],
 la15:["把向量分成水平和竖直两部分。",1,2,({arrow,txt,line},v)=>{
   line(38,119,311,119,ink,1.5);arrow(104,119,176,23,ink);
   txt(103,65,"(3,4)");
   if(v){arrow(104,119,176,119,sea,3);txt(138,139,"(3,0)",sea)}
   if(v===2){arrow(176,119,176,23,rust);txt(207,74,"(0,4)",rust)}
   return ["原向量是 (3,4)。","沿水平方向的投影是 (3,0)。","竖直剩余量与投影垂直。两部分相加得到 (3,4)。"][v];
 }],
 ca13:["从左右靠近 1，观察那个空心点。",1,4,(ctx,v)=>{
   const {dot,txt,line}=ctx,h=[.8,.4,.1,.01,.001][v],x=a=>172+118*a,y=a=>75-55*a;
   line(32,75,312,75,ink,1,"3 4");line(172,9,172,137,ink,1,"3 4");
   line(x(-1),y(-1),x(1),y(1),sea,2.5);
   for(const k of [-h,h])dot(x(k),y(k),3.5,sun,rust,1);
   dot(172,75,5,"#fff",ink);
   txt(72,26,"x → 1");txt(268,118,"y → 2");txt(212,95,"(1, 2)",ink,12);
   return "x 分别是 "+num(1-h)+"、"+num(1+h)+"，函数值为 "+num(2-h)+"、"+num(2+h)+"。原式在 1 处没有定义。";
 }],
 ai6:["从南门沿箭头走。先猜第 5 格在哪儿，再按＋逐格核对。",0,6,({line,dot,txt,arrow},v)=>{
   const stops=[[60,124,"南门"],[60,90],[60,56,"钟楼"],[119,56],[178,56],[237,56,"白桥"],[237,22,"花坛"]];
   stops.forEach(([x,y,name],i)=>{
     if(i){
       const [a,b]=stops[i-1],dx=Math.sign(x-a),dy=Math.sign(y-b);
       if(i<=v)arrow(a+dx*7,b+dy*7,x-dx*9,y-dy*9,i===6?rust:sea,2);
       else line(a,b,x,y,"#92a6a2",2,"4 4");
     }
     dot(x,y,i===v?7:4,i===v?sun:i<v?sea:"#fff",ink);
     if(name)txt(x+(i<3?-31:32),y+5,name);
     if(i===1||i===2)txt(x+18,y+(i===1?5:20),i,ink,12);
     else if(i===6)txt(x-18,y+5,i,ink,12);
     else if(i)txt(x,y+23,i,ink,12);
   });
   txt(207,106,"原上限 5 格",ink,14);
   txt(207,132,v===6?"试走多 1 格":"已走 "+v+" 格",v===6?rust:sea,15);
   const place=stops[v][2];
   return v===6?"试走到花坛要 6 格，超过原上限 1 格。先问对方是否同意。":
     "已走 "+v+" 格"+(place?"，在"+place:"")+"。"+(v===5?"已到上限，离花坛还差 1 格。":"再走一步看看。");
 }],
 ai15:["每次都用新位置的斜率，再往下走一步。",0,5,(ctx,v)=>{
   const {txt,dot,line}=ctx,x=n=>29+n*47,y=n=>123-14*n,w=i=>3-2/2**i;
   axes(ctx,29,123,314,10);graph(ctx,x,y,.3,5.7,n=>(n-3)**2);
   for(let i=0;i<=v;i++){
     const a=w(i),b=(a-3)**2;
     if(i)line(x(w(i-1)),y((w(i-1)-3)**2),x(a),y(b),rust,1.4,"2 3");
     dot(x(a),y(b),i===v?5:3,i===v?sun:sea,ink);
   }
   txt(174,32,"第 "+v+" 次更新后");txt(174,53,"w = "+w(v),rust);txt(170,142,"3");txt(309,142,"w");
   return "参数 w 取 "+w(v)+"，损失是 "+(w(v)-3)**2+"，此时导数是 "+2*(w(v)-3)+"。";
 }]
};
for(const [name,unit,quantity,base,height,total] of [
  ["ph12","米","力",.2,10,"焦耳"],["ca14","秒","速度",3,6,"米"]
]){
  models[name]=["改变横轴上的终点，看看面积怎样积累。",6,6,(ctx,v)=>{
    const {txt,path,line,dot}=ctx,ratio=v/6,x=52+229*ratio,y=119-98*ratio;
    axes(ctx,52,119,308,8);
    path("M52 119L"+x+" "+y+"V119Z",sea,1.5,wash);
    line(52,119,281,21,sea,2.5);dot(x,y,4,sun,ink);
    txt(29,25,height);txt(52,140,"0");
    if(v)txt(Math.max(105,x),140,num(base*ratio)+" "+unit);txt(252,88,quantity);
    return "底约 "+num(base*ratio)+" "+unit+"，高约 "+num(height*ratio)+(name==="ca14"?" 米/秒":" 牛")+"，三角形面积约为 "+num(base*height*ratio*ratio/2)+" "+total+"。";
  }];
}
// One step-by-step plate per chapter. No illustrations or fonts are fetched.
const bookModels={
 book1:["小熊走到桌前，再转弯。转弯时小熊换位置了吗？",1,3,({box,line,txt,dot,arrow},v)=>{
   box(38,7,270,134,"#fff",8,"#9abcb0");box(92,13,105,16,ink);txt(144,26,"黑板","#fff",12);
   box(105,36,79,26,"#fbdfac",5,rust);txt(144,54,"小桌子",rust,12);
   box(239,68,49,28,blue,4);txt(264,86,"蓝盒","#fff",12);
   line(111,141,176,141,"#f4f8f4",4);txt(86,132,"门口",ink,12);
   const x=v===3?218:144,y=v?86:120;
   if(v)line(144,120,144,86,sea,2,"2 4");
   if(v===3)line(144,86,x,y,sea,2,"2 4");
   dot(x-8,y-8,5,sun,ink);dot(x+8,y-8,5,sun,ink);dot(x,y,11,"#eebe82",ink);
   dot(x-4,y-2,1.5,ink);dot(x+4,y-2,1.5,ink);dot(x,y+3,2,ink);
   if(v<2)arrow(x,y-11,x,v?65:90);
   else if(v===2)arrow(159,86,189,86);
   return ["从门口开始，面朝黑板。","先往前走，在桌子前停下。","在原地向右转。脚还在同一个地方。","再往前走，到蓝盒子旁边。"][v];
 }],
 book2:["比较三次记录，找出哪块颜色在变。",1,2,({path,box,txt,line},v)=>{
   line(57,15,287,15);box(105,16,133,100,"#b5dcf3",4,blue);
   if(v===0)box(106,17,131,98,blue,4);
   if(v===1)path("M154 33C170 28 181 53 200 50S232 83 190 93S135 50 154 33","none",0,blue);
   if(v===0)path("M112 116Q94 140 112 140T112 116",blue,1,blue);
   for(const x of [124,210])box(x,8,10,19,sun,3,ink);
   txt(59,73,"第 "+(v+1)+" 轮",ink,13);
   return ["角上有水滴，中间还是深蓝色。","水滴不见了，中间还留着一块深蓝色。","深蓝色的地方也变浅了。"][v];
 }],
 book3:["沿着路标走，最后把地图转半圈。",3,4,({line,dot,txt,arrow,path},v)=>{
   const x=a=>v===4?299-a*42:44+a*42,y=a=>v===4?27+a*32:122-a*32;
   for(let a=0;a<7;a++)line(x(a),y(0),x(a),y(3),"#d9e4de",1);
   for(let a=0;a<4;a++)line(x(0),y(a),x(6),y(a),"#d9e4de",1);
   const stations=[[2,0,"南门"],[2,2,"钟楼"],[5,2,"白桥"],[5,3,"花坛"]];
   stations.forEach(([a,b,name],i)=>{
     if(i&&i<=v)arrow(x(stations[i-1][0]),y(stations[i-1][1]),x(a),y(b),sea,2);
     dot(x(a),y(b),5,i<=v?sun:"#fff",ink);
     txt(x(a)+7,y(b)+(v===4?-8:15),name,ink,12,"start");
   });
   dot(x(0),y(2),6,blue);txt(x(0),y(2)-10,"水池",blue,12);
   path(v===4?"M16 39V70M10 61L16 70L22 61":"M16 71V40M10 49L16 40L22 49",rust,2);
   txt(16,v===4?88:31,"北",rust,12);
   return ["从南门出发。","向北两格，在钟楼停。","向东三格，走到白桥。","再向北一格，到花坛。","图转了半圈。北朝纸的下方，花坛依然在白桥北边。"][v];
 }],
 book4:["从近到远，一根一根画灯杆。",3,3,({line,dot,txt,path},v)=>{
   line(20,24,323,24,"#9db7b1",1.5);
   path("M23 137L233 24L322 137",sea,2,"#dae6e2");
   line(172,137,233,24,"#fff",2,"7 6");dot(233,24,4,rust);
   for(let i=0;i<v;i++){
     const x=54+179*i/3,y=24+(233-x)*113/210,h=(3-i)*26;
     line(x,y,x,y-h,ink,3);line(x,y-h,x+11,y-h,ink,3);dot(x+11,y-h+4,5,sun,ink);
     txt(x-4,y-h/2,6-i*2+" 厘米",ink,11,"end");
   }
   txt(258,16,"远点",rust,12);
   return ["先把两条路边伸向同一个远点。","第一根灯杆在纸上长 6 厘米。","第二根在纸上长 4 厘米。","第三根在纸上长 2 厘米。它们在现实中可能一样高。"][v];
 }],
 book5:["只改第二条彩带的总长，观察涂色部分。",0,2,({box,txt,line},v)=>{
   const n=12+4*v;
   for(const [i,total,pieces] of [[0,12,3],[1,n,4]]){
     const y=20+i*61,w=total*13/pieces;
     for(let j=0;j<pieces;j++)box(22+j*w,y,w-1,27,j<2?(i?sun:sea):"#fff",3,ink);
     txt(22,y+44,(i?"2/4":"2/3")+"，整条 "+total+" 厘米",ink,12,"start");
     txt(26+total*13,y+18,(i?total/2:8)+" 厘米",ink,12,"start");
   }
   line(126,11,126,111,rust,1.5,"3 3");
   return "第一段长 8 厘米，第二段长 "+n/2+" 厘米。"+["第一段更长。","两段一样长。","第二段反而更长。"][v];
 }],
 book6:["把扇形分得更细，观察弧边和斜边。",0,3,({path,dot,line,txt},v)=>{
   const n=[8,16,32,64][v],angle=Math.PI/n,r=59,half=r*Math.sin(angle),h=r*Math.cos(angle),start=171-(n+1)*half/2;
   for(let j=0;j<n;j++){
     const x=start+j*half,y=j%2?44:44+h,k=j%2?1:-1;
     path("M"+(x+half)+" "+y+"L"+x+" "+(y+k*h)+"A"+r+" "+r+" 0 0 "+(j%2?0:1)+" "+(x+2*half)+" "+(y+k*h)+"Z",
       "#fff",.7,j%2?sea:"#f3bf72");
   }
   line(start,26,start+n*half,26,ink,1.4);txt(171,17,"上边的弧长合计 πr",ink,12);
   line(295,44,295,44+h,ink,1.5);txt(312,77,"≈ r",ink,12);
   txt(172,137,n+" 片",sea,14);
   return "分成 "+n+" 片，每片都有两条半径。分得越细，重排的图形越接近长方形。";
 }],
 book7:["沿两条不同的路，从乙站走到丁站。",0,2,({line,txt,dot,arrow},v)=>{
   for(const y of [36,108])line(84,y,270,y,sea,1.7);
   for(const x of [107,241])line(x,26,x,125,sea,1.7);
   txt(48,40,"北纬 32°",ink,12);txt(48,112,"北纬 30°",ink,12);
   txt(107,141,"东经 110°",ink,12);txt(241,141,"东经 113°",ink,12);
   if(v===1){arrow(241,99,241,45,rust);arrow(233,36,115,36,rust)}
   if(v===2){arrow(233,108,115,108,rust);arrow(107,99,107,45,rust)}
   for(const [x,y,k] of [[107,108,"甲"],[241,108,"乙"],[241,36,"丙"],[107,36,"丁"]]){
     dot(x,y,5,sun,ink);txt(x+(x===107?-14:14),y-8,k);
   }
   return ["先读行，再读列。丁和丙同纬度，和甲同经度。","乙到丙往北，丙到丁往西。","乙到甲往西，甲到丁往北。图上的等长线段未必代表相同实际路程。"][v];
 }],
 book8:["依次放进四个直角三角形，中间剩下什么？",4,4,({path,box,txt,dot},v)=>{
   const lo=47,hi=173,t=9,b=135,pts=[[101,t],[hi,63],[119,b],[lo,81]],corners=[[hi,t],[hi,b],[lo,b],[lo,t]];
   box(lo,t,126,126,"#fff",0,ink);
   if(v===4)path("M"+pts.join("L")+"Z",sea,2,wash);
   for(let i=0;i<4;i++){
     if(i<v)path("M"+pts[i]+"L"+corners[i]+"L"+pts[(i+1)%4]+"Z",ink,1.4,i%2?"#f5ce90":"#f8dfbb");
     dot(...pts[i],3,sea);
   }
   txt(74,24,"3",ink,12);txt(139,24,"4",ink,12);txt(163,45,"3",ink,12);
   if(v===4)txt(110,78,"c²",ink,21);
   txt(254,45,"外框 7 × 7",ink,15);txt(254,78,"放入 "+v+" 块",ink,15);
   txt(254,112,"剩下 "+(49-6*v),sea,16);
   return v===4?"中间是边长为 c 的正方形，面积等于 49−24＝25。":"每一块都占 6 个面积单位。现在还剩 "+(49-6*v)+" 个面积单位。";
 }],
 book9:["把「每周总人次」切换成「每日平均人次」。",0,1,({txt,box,line},v)=>{
   const values=v?[40,30]:[120,150],labels=["上周","本周"];
   txt(172,21,v?"每天平均到馆人次":"一周到馆总人次");
   line(74,32,74,131);
   values.forEach((n,i)=>{
     txt(45,61+48*i,labels[i]);box(74,42+48*i,n*(v?5:1.4),26,i?sun:sea,3);
     txt(82+n*(v?5:1.4),61+48*i,n,ink,14,"start");
   });
   return v?"按开放天数平均，上周每天 40 人次，本周每天 30 人次。":"按周统计，本周比上周多 30 人次。";
 }],
 book10:["把样本里的两组人数换回全校的比例。",0,2,({txt,box,line},v)=>{
   const first=[.5,.4,.25][v],start=28,w=288,a=w*first;
   txt(172,19,["按样本人数","按全校人数","改变全校构成"][v]);
   box(start,49,a,39,"#cae7dd",0);box(start+a,49,w-a,39,"#ffe3b9",0);
   box(start,49,a*.8,39,sea,0);box(start+a,49,(w-a)*.3,39,rust,0);
   line(start+a,45,start+a,93,ink,1.5);
   txt(start+a/2,41,"常去 "+num(first*100)+"%",ink,12);txt(start+(a+w)/2,41,"较少去 "+num((1-first)*100)+"%",ink,12);
   txt(172,111,"深色表示支持",ink,12);txt(172,135,"合计 "+num(30+first*50)+"%",sea,15);
   return ["两组各占样本的一半，直接合并得到 55%。","常去的占 40%，较少去的占 60%，估计全校支持比例为 50%。","常去的只占 25% 时，估计全校支持比例降到 42.5%。"][v];
 }],
 book11:["按顺序写一行，再把另一行倒过来。",1,2,({txt,box,line},v)=>{
   const f=[5,8,11,14],b=v?[14,11,8,5]:f;
   for(let i=0;i<4;i++){
     const x=85+i*56;
     box(x,16,49,30,wash);box(x,53,49,30,"#ffdfa9");txt(x+24,36,f[i]);txt(x+24,73,b[i]);
     if(v===2)txt(x+24,122,b[i]+f[i],sea,18);
   }
   txt(49,36,"顺序");txt(49,73,v?"倒序":"顺序");
   if(v===2){line(30,94,308,94);txt(49,122,"和")}
   return ["同一排座位数写了两遍。","第二行倒过来。第一行每次加 3，第二行每次减 3。","每列合计 19，四列共 76。这是两遍的总数，除以 2 得到 38。"][v];
 }],
 book12:["同一时刻，左图看位置，右图看速度。",2,6,(ctx,v)=>{
   const {line,txt,dot,path}=ctx,t=v*.5;
   const xs=a=>30+a*40,ys=a=>114-a*9,xv=a=>197+a*40,yv=a=>114-a*13.5;
   axes(ctx,30,114,162,15);axes(ctx,197,114,329,15);
   graph(ctx,xs,ys,0,3,x=>x*x);
   path("M197 114L"+xv(t)+" "+yv(2*t)+"V114Z","none",0,wash);
   line(197,114,317,33,sea,2.5);
   for(const [x,y] of [[xs(t),ys(t*t)],[xv(t),yv(2*t)]]){
     line(x,y,x,114,rust,1.5,"3 3");dot(x,y,4,sun,ink);txt(x,135,t+" 秒",ink,12);
   }
   const a=Math.max(0,t-.4),b=Math.min(3,t+.4);
   line(xs(a),ys(t*t+2*t*(a-t)),xs(b),ys(t*t+2*t*(b-t)),rust,2.4);
   txt(94,16,"位置 "+t*t+" 米",ink,12);txt(263,16,"速度 "+2*t+" 米/秒",ink,12);
   return "第 "+t+" 秒，位置图上切线的斜率是 "+2*t+"。速度图阴影面积表示从起点到现在的位移 "+t*t+" 米。";
 }],
 book13:["一句一句标出摘要里真正给出的信息。",0,3,({txt,box,line,dot},v)=>{
   const pieces=["研究问题","分组办法","观察结果","研究边界"],targets=["标题能否加快查找？","40 名志愿者随机分组","42 秒与 57 秒","没有测试回忆表现"];
   line(31,23,31,124,sea,2);
   for(let i=0;i<4;i++){
     const y=23+i*33;
     dot(31,y,9,i===v?sun:i<v?wash:"#fff",ink);
     if(i===v)box(45,y-14,279,29,wash,5);
     txt(89,y+5,pieces[i],i===v?sea:ink,13);
     txt(223,y+5,i<=v?targets[i]:"…",ink,13);
   }
   return ["whether 引出研究者想知道的事，此时没有给结论。","randomly assigned 指随机分组，样本来自志愿者。","median 表示中位数，两组相差 15 秒。","did not test recall 表示没有测回忆，不能据此断言记忆更好。"][v];
 }],
 book14:["切换已知条件，圈出现在能抽的那一堆。",0,2,({txt,box,line},v)=>{
   const left=26,base=46,w=292;
   txt(172,21,["全体 1 000 件","只看乙线 100 件","只看蓝标 19 件"][v]);
   const a=[.9,.9,9/19][v];
   box(left,base,w*a,36,wash,0,sea);box(left+w*a,base,w*(1-a),36,sun,0,rust);
   txt(left+w*a/2,base+23,["甲 900","无蓝标 90","甲 9"][v]);
   txt(left+w*(1+a)/2,base+23,["乙","蓝","乙 10"][v],ink,13);
   txt(172,116,["乙线 100 件，占 10%","蓝标 10 件，占 10%","乙线 10 件，占 10/19"][v],rust,14);
   return ["全体里看乙线，分母为 1 000。","乙线里看蓝标，分母为 100。","所有蓝标里看乙线，分母为 19。"][v];
 }],
 book15:["先合起来看，再按天气分开看。",0,2,(ctx,v)=>{
   const {dot,line,txt}=ctx,x=n=>48+2.6*n,y=n=>117-3.3*n;
   axes(ctx,48,117,321,12);
   const points=[[20,8],[30,7],[80,25],[90,24]];
   if(!v)line(x(25),y(7.5),x(85),y(24.5),"#9bafa5",1.5,"4 4");
   if(v){
     const [[a,b],[c,d]]=points.slice(2*v-2,2*v);
     line(x(a),y(b),x(c),y(d),ink,2);
   }
   points.forEach(([a,b],i)=>{
     const eligible=!v||Math.floor(i/2)===v-1;
     dot(x(a),y(b),5,eligible?(i<2?blue:sun):"#dadeda",eligible?ink:"none");
     if(eligible)txt(x(a)+(i%2?12:-12),y(b)+(i%2?21:-10),b,ink,12);
   });
   txt(26,17,"伞数",ink,12);txt(283,139,"饮料杯数",ink,12);
   txt(125,27,["全部四天","只看凉天","只看热天"][v]);
   return ["两个热天整体在右上，两个凉天整体在左下。","凉天从 20 到 30 杯，借伞数从 8 到 7。","热天从 80 到 90 杯，借伞数从 25 到 24。组内各两次观察仍不足以判断原因。"][v];
 }],
 book16:["先挑出每个人的第一次，再看谁成功了。",0,2,({txt,box,line},v)=>{
   const rows=[["甲 1","成功","30 秒"],["乙 1","超时","60 秒"],["乙 2","成功","20 秒"],["丙 1","成功","50 秒"]];
   rows.forEach(([name,status,time],i)=>{
     const y=16+31*i,keep=!((v>0&&i===2)||(v===2&&i===1));
     box(20,y,304,27,keep?(i===1?"#ffdfb1":wash):"#e0e6e3");
     txt(62,y+19,name);txt(140,y+19,status);txt(236,y+19,time);
     if(!keep)line(43,y+13,279,y+13,rust,1.8);
   });
   return ["原始记录共四行。","保留 3 位参与者的首次记录，成功比例为 2/3。","两次首次成功用时分别为 30、50 秒，平均 40 秒。"][v];
 }]
};
window.XYShelfModels={art,icon,theme,emblem,models,bookModels,canvas};
})();
