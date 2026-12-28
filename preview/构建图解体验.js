"use strict";
// One portable, data-free file built with the same visual practice as the learner app.
const fs=require("node:fs"),path=require("node:path");
const source=name=>fs.readFileSync(path.join(__dirname,"界面",name),"utf8");
const output=path.join(__dirname,"小小Y图解体验.html");
const experiments=JSON.parse(fs.readFileSync(path.join(__dirname,"动手实验.json"),"utf8"));
// Check the relationships as well as the presence of a target. Rendering a
// pretty board would not catch an incorrect target or a mismatched alternate.
function checkExperiment(e){
 const check=x=>{if(!x)throw Error("请核对实验内容 "+e.lesson+" · "+e.title)};
 const {a,b,goal:g}=e;
 check([e.title,e.prompt,e.hint,e.praise,e.ask].every(s=>typeof s==="string"&&s.trim()));
 check(g.length&&g.every(Number.isInteger));
 if(e.limit!==undefined){
   check(g.length===1&&g[0]>0&&g[0]<=e.limit);
   const expected={ten:10-a,fill:10-a,bundle:10,plus:a+b,compare:a-b};
   if(e.kind==="minus"){
     const count=Number(e.prompt.match(/借(?:走|出)\s*(\d+)/)?.[1]);
     expected.minus=e.prompt.includes("两个小队各借走")?2*count:count;
   }
   check(expected[e.kind]===g[0]);
   if(e.kind==="ten"||e.kind==="bundle")check(e.limit===b);
   if(e.kind==="minus")check(e.limit===a);
 }else if(e.kind==="balance"){
   check(e.start.length===3&&g.length===3&&g.every(n=>n===g[0])&&3*g[0]===e.start.reduce((n,x)=>n+x,0));
 }else if(e.kind==="tiles"){
   check(e.cells.length===g.length&&g.every((n,i)=>n===Number(e.cells[i]==="full")));
 }else if(e.kind==="letters"){
   const word=e.letters.map((c,i)=>g[i]?c===c.toUpperCase()?c.toLowerCase():c.toUpperCase():c).join("");
   check(e.letters.length===g.length&&g.every(n=>n===0||n===1)&&word===(e.prompt.includes("大写")?word.toUpperCase():word.toLowerCase()));
 }else if(e.kind==="order"){
   check(g.length===e.cards.length&&new Set(g).size===g.length&&g.every(n=>e.cards[n]));
   if(e.bounds){
     const letters=[e.bounds[0],...g.map(i=>e.cards[i]),e.bounds[1]].join("");
     check("ABCDEFGHIJKLMNOPQRSTUVWXYZ".includes(letters));
   }else check(e.slots.length===g.length);
 }else{
   check(g.length===e.rows.length&&g.every(n=>e.options[n]));
   if(e.kind==="memory")check(new Set(g).size===3);
   if(e.kind==="shapes"){
     check(e.options[g[0]].slice(1)!==e.options.find((_,i)=>i!==g[0]).slice(1));
     for(const [j,k] of [[0,1],[1,0]])check(e.options.filter(x=>x[k]===e.options[g[j]][k]).length===1);
   }
 }
}
// Oral prompts are teaching materials. Keep them out of saved manipulation snapshots.
const questions=[...experiments.list,...experiments.variants];
const oral=JSON.parse(fs.readFileSync(path.join(__dirname,"实验口述.json"),"utf8"));
if(Object.keys(oral).length!==questions.length||new Set(questions.map(e=>e.ask)).size!==questions.length)
 throw Error("请核对实验与口述追问的数量");
for(const item of questions){
 checkExperiment(item);
 const cue=oral[item.ask];
 if(cue?.lesson!==item.lesson||!["given","lead","example","listen"].every(k=>typeof cue[k]==="string"&&cue[k].trim())||
    cue.given.includes(cue.example)||cue.lead.includes(cue.example))throw Error("请核对追问 "+item.ask);
}
const labFile=path.join(__dirname,"界面","lab-data.js");
const labSource="// Generated from 动手实验.json and 实验口述.json by 构建图解体验.js\nconst LabData="+JSON.stringify({...experiments,oral}).replace(/</g,"\\u003c")+";\n";
const page=`<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>小小Y · 看图记忆</title>
<style>
*{box-sizing:border-box}
:root{color:#143555;background:#f4f7fa;font:16px/1.6 system-ui,"Microsoft YaHei",sans-serif}
body,h1,h2,p{margin:0}
main{max-width:1080px;padding:26px 24px 45px;margin:auto}
button,select{cursor:pointer;font:inherit}
button{font-weight:650;border-radius:10px;background:#146c62;color:white;border:1px solid transparent;padding:9px 15px}
button.quiet{background:#f1f6fa;border-color:#c8dce5;color:#235274}
button:focus-visible,select:focus-visible{outline:3px solid #b87c1f;outline-offset:3px}
button:disabled{opacity:.54;cursor:default}
small{color:#557186;font-size:14px}
header{display:flex;justify-content:space-between;align-items:center;margin-bottom:20px;gap:10px}
header strong{display:flex;align-items:center;gap:10px}
header b{color:white;background:#116b61;font-size:23px;display:grid;place-items:center;border-radius:12px;width:44px;height:44px}
.intro{background:linear-gradient(115deg,#143350,#165e5b);color:white;display:flex;gap:22px;border-radius:22px;padding:28px 32px;align-items:center;justify-content:space-between}
.intro p{margin:7px 0 18px;color:#dcf6ef}
.intro button{background:white;color:#105752}
.intro small{color:#d6f4ec}
.intro h1{font-size:clamp(24px,4vw,32px);letter-spacing:1px}
.intro .vzTray{gap:9px;padding:14px}
.intro .vzTray i{width:26px}
nav{display:flex;gap:8px;flex-wrap:wrap;margin:22px 0}
nav button{color:#37566c;background:white;border-color:#cedee6;font-size:14px}
nav [aria-pressed=true]{background:#16685f;color:white;border-color:#16685f}
#gallery{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.card{position:relative;display:grid;justify-items:start;text-align:left;align-content:start;gap:9px;color:#1a4059;padding:18px;background:#fff;border:1px solid #cfdee6;border-radius:16px;min-height:146px}
.card:hover{border-color:#208274;box-shadow:0 6px 16px #21635a12}
.card strong{font-size:18px}
.card small{font-weight:500}
.card b{display:inline-flex;align-items:center;min-height:38px;padding:4px 12px;background:#e6f5f1;border-radius:10px;color:#13675d;font-size:17px;letter-spacing:1px}
.card:nth-child(3n+2) b{background:#fff1d8;color:#8c5615}
.card:nth-child(3n+3) b{background:#e8f0fa;color:#245487}
[hidden]{display:none!important}
@media(max-width:850px){#gallery{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:660px){main{padding:15px 13px}.intro{padding:18px}.intro .vzTray{display:none}#gallery{grid-template-columns:1fr;gap:10px}.card{min-height:0;gap:4px}.card b{position:absolute;right:12px;top:10px;font-size:14px}.card strong{margin-top:12px}nav{margin:15px 0;gap:6px}nav button{padding:8px 12px}header{margin-bottom:14px}header small{font-size:12px}}
${source("visual.css")}
${source("picture.css")}
${source("coach.css")}
${source("lab.css")}
.intro #tryScene{background:#ffe1a4;color:#5d3e12}
.intro .labIntro{display:flex;align-items:center;gap:18px;justify-content:space-between;background:#ffffff0e;color:#fff9e7;border:1px solid #ffffff45;padding:16px 20px;border-radius:16px;text-align:left}
.labIntro:hover{background:#ffffff1e}
.labIntro span{display:grid;gap:3px}
.labIntro b{font-size:18px}
.labBars{display:flex;gap:5px;align-items:flex-end;padding-bottom:5px;border-bottom:2px solid #b5e6de}
.labBars i{width:22px;height:22px;background:repeating-linear-gradient(#9acbff 0 9px,#ffffff00 9px 11px);border-radius:3px}
.labBars i:nth-child(2){height:44px;background:repeating-linear-gradient(#91f0ce 0 9px,#ffffff00 9px 11px)}
.labBars i:last-child{height:99px;background:repeating-linear-gradient(#ffdb8c 0 9px,#ffffff00 9px 11px)}
#labCount{background:#ffffff12;color:#e5fff4;border:1px solid #a8e7d8}
.startGroup{display:flex;gap:7px;flex-wrap:wrap}
.card b{max-width:100%}
@media(max-width:850px){.intro{display:grid;grid-template-columns:minmax(0,1fr);gap:14px}.intro .labIntro{padding:10px 14px}.labBars i{height:10px}.labBars i:nth-child(2){height:20px}.labBars i:last-child{height:45px}.labBars i{background:repeating-linear-gradient(#9acbff 0 4px,transparent 4px 5px)}.labBars i:nth-child(2){background:repeating-linear-gradient(#91f0ce 0 4px,transparent 4px 5px)}.labBars i:last-child{background:repeating-linear-gradient(#ffdb8c 0 4px,transparent 4px 5px)}.labIntro b{font-size:16px}}
@media(max-width:660px){.intro h1{font-size:22px}.intro p{font-size:15px;margin-bottom:12px}.startGroup button{padding:8px 10px;font-size:14px;flex:auto;min-height:43px}.intro .labIntro{gap:8px}.intro .labIntro small{font-size:13px}.labBars i{width:16px}.card small{max-width:calc(100% - 110px)}}
@media(max-width:360px){header{gap:6px}header strong{font-size:14px;gap:6px}header b{flex:none;width:34px;height:34px;font-size:19px}header small{font-size:11px;text-align:right;max-width:9em;line-height:1.4}.intro{padding:15px}.intro h1{font-size:20px;letter-spacing:0;text-wrap:balance}.intro .labIntro{padding:10px}.labIntro b{font-size:15px}.labBars i{width:12px}nav button{padding-inline:9px}}
#picDialog textarea{resize:vertical}
#picDialog .picSlot{align-content:start}
header strong small{display:block;text-align:left;max-width:none;font-weight:450;color:#426079}
#labPlan{min-height:42px;display:flex;align-items:center;gap:7px;border-color:#aacdc9;background:#fff;color:#165f56;padding:7px 13px;font-size:15px}
#labPlan:hover{background:#e6f5ef}
.lbPrepPick,.lbPrepRounds{display:flex;gap:10px;align-items:center}
.lbPrepPick label{font-size:15px;color:#385e70}
.lbPrepPick select{min-width:0;flex:1;max-width:100%;font-weight:650;background:white;color:#183e55;border:1px solid #aecada;border-radius:10px;padding:9px 5px;min-height:44px}
.lbPrepRounds{gap:5px}
#labDialog .lbPrepRounds [aria-pressed=true]{color:white;background:#10675d;border-color:#10675d}
.lbPrepTopic{display:grid;gap:6px;background:#eff6fa;border-radius:14px;padding:15px 16px}
#labDialog .lbPrepTopic small{color:#315e7a;font-weight:650}
@media(max-width:660px){
 .lbPrepPick{display:grid;grid-template-columns:auto minmax(0,1fr)}
 .lbPrepRounds{grid-column:1/-1}
 .lbPrepRounds button{flex:1}
 .lbPrepTopic{padding:11px 13px}
 #labPlan{font-size:14px;padding-inline:10px}
}
</style>
<main>
<header><strong><b>Y</b><span>小小Y · 知识图解<small>离线自练　·　不记录成绩</small></span></strong><button id="labPlan"><svg aria-hidden="true" width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"><path d="M10 5Q6 2 1.5 3v13q4.5-1 8.5 1.5 4-2.5 8.5-1.5V3Q14 2 10 5v12.5"/></svg>备课卡</button></header>
<section class="intro"><div><small>21 个知识点　/　42 个例子</small><h1>看懂一张图，合上再讲一遍</h1><p>移一移、合上图，再讲讲为什么。</p><div class="startGroup"><button id="demo">试试凑十</button><button id="tryScene">试个新情境</button><button id="labCount">21 个动手实验</button></div></div><button class="labIntro" id="labIntro"><span><small>平均值　/　动手试</small><b>移积木，分均匀　→</b></span><div class="labBars" aria-hidden="true"><i></i><i></i><i></i></div></button></section>
<nav aria-label="选择类别"></nav><section id="gallery" aria-label="图解练习"></section>
<noscript>请在浏览器中打开文件并允许此页面运行脚本。</noscript>
</main>
<dialog id="picDialog" aria-labelledby="caseHeading"></dialog>
<dialog id="visualDialog" aria-labelledby="visualTitle"></dialog>
<script>
"use strict";
const active=null,$=id=>document.getElementById(id);
function node(tag,txt,cls){const el=document.createElement(tag);if(txt!==undefined)el.textContent=txt;if(cls)el.className=cls;return el}
${source("visual.js")}
const groups={math:"数学",num:"数学",tile:"数学",eng:"英语",alpha:"英语",data:"数据",idea:"逻辑",habit:"学习方法",work:"工作",ai:"AI 素养"};
const motifs=["8 + 5","7 + □","10 + 5","▥ ◩","＋","－","＞","K ↔ k","F G H","Hello","I → you","am / are","Mei → Kai","▃ ▅ ▇","0 ≠ 空","因 → 果","● ■ ●","看 → 想","试 → 改","谁 → 做","原文 ↔ 摘要"];
function show(group){
 for(const b of document.querySelectorAll("nav button"))b.setAttribute("aria-pressed",String(b.textContent===group));
 $("gallery").replaceChildren();
 Visual.deck.forEach((lesson,i)=>{
   const name=groups[lesson.book];if(group!=="全部"&&name!==group)return;
   const btn=node("button",undefined,"card"),symbol=node("b",motifs[i]);
   symbol.setAttribute("aria-hidden","true");btn.append(symbol,node("small",name+"　/　"+lesson.skill),node("strong",lesson.title));
   btn.onclick=()=>Visual.open(lesson);$("gallery").append(btn);
 });
}
for(const group of ["全部",...new Set(Object.values(groups))]){
 const b=node("button",group);b.onclick=()=>show(group);document.querySelector("nav").append(b);
}
$("demo").onclick=()=>Visual.open();show("全部");
${labSource}
${source("lab.js")}
$("labCount").onclick=()=>TinyLab.open();$("labIntro").onclick=()=>TinyLab.open("data/平均值");
$("labPlan").onclick=()=>TinyLab.prepare();
${source("coach.js")}
${source("scene-demo.js")}
</script></html>
`;
// Freeze the same worked examples in the learner server's local catalogue.
const deck=require("node:vm").runInNewContext(source("visual.js")+"\nVisual.deck");
const lessons=Object.fromEntries(deck.map(x=>[x.book+"/"+x.skill,{skill:x.skill,course:x.course,
  rule:x.rule,ask:x.ask,examples:[x.make(0),x.make(1)]}]));
if(experiments.variants.length!==deck.length||experiments.variants.some((item,i)=>item.lesson!==experiments.list[i]?.lesson||item.kind!==experiments.list[i].kind))throw Error("第二轮实验未对齐");
if(experiments.list.length!==deck.length||experiments.list.some((item,i)=>item.lesson!==deck[i].book+"/"+deck[i].skill))throw Error("实验与图解顺序不一致");
if(Object.keys(lessons).length!==deck.length)throw Error("图解标识重复");
const manifest=path.join(__dirname,"图解索引.json");
const content=JSON.stringify({edition:1,lessons},null,2)+"\n";
if(process.argv.includes("--check")){
 if(fs.readFileSync(labFile,"utf8")!==labSource)throw Error("请同步生成动手实验");
 if(fs.readFileSync(manifest,"utf8")!==content)throw Error("请重新生成图解索引");
 if(fs.readFileSync(output,"utf8")!==page)throw Error("请重新生成图解体验页");
}else{fs.writeFileSync(labFile,labSource);fs.writeFileSync(output,page);fs.writeFileSync(manifest,content)}
console.log("图解体验页与当前课程组件一致。");
