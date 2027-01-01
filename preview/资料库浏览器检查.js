/* Injected into a disposable copy by 测试资料库浏览器.py. No network beyond loopback. */
(async()=>{
"use strict";
const audit=top.document.body.dataset;
audit.audit="START";
const check=(ok,step)=>{if(!ok)throw Error(step)};
const one=selector=>document.querySelector(selector);
const all=selector=>Array.from(document.querySelectorAll(selector));
const contains=(s,k)=>one(s)?.textContent.includes(k);
const tick=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const ready=async(fn,msg)=>{
  for(let i=0;i<500;i++){if(fn())return;await tick(30)}
  throw Error("timeout "+msg);
};
const click=selector=>{
  const b=one(selector);check(b&&!b.disabled,"cannot click "+selector);b.click();
};
const input=(selector,value,ev="input")=>{
  const el=one(selector);check(el,"missing "+selector);el.value=value;
  el.dispatchEvent(new Event(ev,{bubbles:true}));
};
const dimension=stage=>{
  // On Windows the outer Chrome window includes its frame. Embedded phone widths must be exact.
  check(top===window?Math.abs(innerWidth-probeWidth)<32:innerWidth===probeWidth,"viewport "+innerWidth);
  check(document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,"body width "+stage);
  if(one("#appNav")?.clientWidth)check(one("#appNav").scrollWidth<=one("#appNav").clientWidth+1,"navigation "+stage);
  for(const el of all(".xyShelf,.ys-hero,.ys-course,.ys-reader,.ys-mini,.ys-section,.ys-answer,.ys-terms,.ys-source-key,.ys-tab,.ys-reveal,.ys-fields,.ys-chapter,.ys-tags,.ys-week,.ys-table,.ys-book-open,.ys-prose,.ys-exercise,#shelfToday")){
    if(el.clientWidth)check(el.scrollWidth<=el.clientWidth+1,stage+" "+el.className+": "+el.scrollWidth+"/"+el.clientWidth);
  }
};
const mark='[data-lesson="n3"]',shelf='[data-go="shelf"]',dashboard='[data-go="today"]';
const tabs=key=>click('[data-tab="'+key+'"]');
const answer=i=>click('[data-choice="'+i+'"]');
const noteText="平均分成四份 <纸> & <p>片段</p>";
const feedback=()=>one(".ys-feedback");
const ok=()=>{check(!one(".ys-alert:not([hidden])"),"error box");audit.audit="PASS"};
async function publicCheck(){
  await ready(()=>one(".ys-open"),"catalogue");
  const data=await XYShelf.load();
  const models=XYShelfModels.models;
  check(data.lessons.length>=182&&Object.keys(models).length>=30,"missing lessons");
  check(!one("#appNav")&&!one(".ys-schedule button"),"public mode");
  dimension("directory");
  check(one("[data-lesson=e0]"),"starter English visible");
  for(const id of ["n0","e0","ai6"]){
    const pick='[data-start="'+id+'"]';
    check(one(pick)?.getClientRects().length,id+" starter visible");
    click(pick);
    check(contains(".ys-chapter",data.lessons.find(t=>t.id===id).title),id+" starter lesson");
    click(".ys-reading-top button");
    check(document.activeElement===one(pick),id+" starter return");
  }
  input(".ys-search-field","零基础英语");
  check(one(".ys-starters").hidden,"hide starters during search");
  click("[data-lesson=e0]");
  check(contains(".ys-out","大写：F、N")&&!contains(".ys-out","/en/"),"letters first");
  const nextRow=()=>all(".ys-slider button")[1].click();
  nextRow();check(contains(".ys-out","小写：f、n"),"same columns");
  nextRow();check(contains(".ys-out","字母名：/ef/、/en/"),"letter names");
  nextRow();check(contains(".ys-out","file  /f/、note  /n/"),"initial sounds");
  click(".ys-section-title .ys-cover");
  all(".ys-section-title .ys-cover").find(b=>b.textContent==="遮住回想").click();
  check(!contains(".ys-out","/en/")&&all(".ys-step p").every(p=>p.hidden),"recall without answers");
  click(".ys-flow .ys-reveal");check(!one(".ys-step p").hidden,"reveal first pair");
  answer(0);await ready(()=>contains(".ys-try","原来那一列"),"letter hint");
  answer(1);await ready(()=>contains(".ys-feedback","订正成功"),"letter retry");
  click('[data-slot="1"]');answer(2);
  await ready(()=>contains(".ys-feedback","换了情境"),"new word");
  click(".ys-bottom .ys-primary");check(contains(".ys-chapter","我和你"),"continue to pronouns");
  const cards=[["I am Lin.","指小林","I我am是Lin小林"],["You are Mei.","指小美","You你are是Mei小美"],["I am Mei.","现在指小美","I我am是Mei小美"]];
  for(const [i,[sentence,hint,pairs]] of cards.entries()){
    if(i)nextRow();
    check(contains(".ys-out",sentence)&&!one(".ys-picture rect")&&!contains(".ys-out",hint),"guess "+sentence);
    nextRow();
    check(all(".ys-picture rect").length===3&&contains(".ys-out",hint),"word cards "+sentence);
    check(contains(".ys-picture",pairs+"."),"word meanings "+sentence);
    check(one(".ys-range").getAttribute("aria-valuetext")===one(".ys-out").textContent,"accessible "+sentence);
  }
  click(".ys-section-title .ys-cover");check(contains(".ys-out","I am Lin.")&&!one(".ys-picture rect"),"cover cards");
  const sounds=one(".ys-out + details");
  check(sounds&&!sounds.open&&sounds.firstElementChild.textContent.includes("选练"),"word sounds optional");
  sounds.firstElementChild.click();
  check(sounds.open&&sounds.innerText.includes("I → /aɪ/")&&sounds.innerText.includes("you → /juː/")&&
    sounds.innerText.includes("不计分"),"whole word sounds");
  dimension("word sounds");
  sounds.firstElementChild.click();nextRow();nextRow();
  check(!sounds.open&&contains(".ys-out","You are Mei."),"recall with next sentence");
  answer(0);await ready(()=>contains(".ys-try","先看是谁在说"),"speaker hint");
  answer(1);await ready(()=>contains(".ys-feedback","订正成功"),"speaker retry");
  click('[data-slot="1"]');answer(0);await ready(()=>contains(".ys-feedback","换了情境"),"listener");
  click(".ys-reading-top button");click(".ys-count button");
  input('[data-field="grade"]',"13","change");
  check(all(".ys-course").every(el=>el.textContent.includes("大一"))&&all(".ys-course").length>=10,"university");
  input('[data-field="subject"]',"高等数学","change");
  check(!!one('[data-lesson=ca13]'),"major");
  click(".ys-count button");click(".ys-model-filter");
  check(contains(".ys-count",String(Object.keys(models).length)),"model count");
  click(".ys-model-filter");
  input(".ys-search-field","AI 提示词");click("[data-lesson=ai6]");
  const basics=one(".ys-practice > details.ys-source-key"),key=basics.querySelector("details");
  check(!basics.open&&!key.open&&basics.firstElementChild.textContent==="参数量、token 和上下文是什么？","optional AI card");
  basics.firstElementChild.click();
  check(basics.open&&!key.open&&basics.textContent.includes("纸笔自查，不计分"),"recall before checking");
  key.firstElementChild.click();
  check(key.open&&key.textContent.includes("仍是 2 个参数")&&key.textContent.includes("分类先试乙")&&!feedback(),"paper only");
  dimension("AI card");key.firstElementChild.click();basics.firstElementChild.click();
  check(contains(".ys-out","在南门"),"route starts at zero");
  for(let i=0;i<5;i++)all(".ys-slider button")[1].click();
  check(contains(".ys-out","在白桥")&&contains(".ys-out","还差 1 格"),"route limit");
  all(".ys-slider button")[1].click();
  check(contains(".ys-out","超过原上限 1 格"),"extra step needs agreement");
  answer(0);await ready(()=>contains(".ys-try","谁同意"),"prompt conflict");
  answer(1);await ready(()=>contains(".ys-feedback","订正成功"),"ask before changing");
  click('[data-slot="1"]');answer(0);
  await ready(()=>contains(".ys-feedback","共同日期"),"use updated evidence");
  check(contains(".ys-practice .ys-tip","不计分")&&all(".ys-practice [data-lesson]").length===1,"optional prompt practice");
  click(".ys-practice [data-lesson=l3]");
  check(contains(".ys-chapter","三个关键词")&&one(".ys-aside [data-lesson=l5]"),"retell then find the mistake");
  click(".ys-reading-top button");click("[data-lesson=ai6]");
  check(contains(".ys-bottom .ys-primary","比较选择的代价"),"name the original route");
  click(".ys-bottom .ys-primary");check(contains(".ys-chapter","放弃的选择"),"keep the economics route");
  click(".ys-reading-top button");click(".ys-count button");
  input(".ys-search-field","分数");check(one(mark),"fraction search");
  input(".ys-search-field","不存在的名词xyz");check(one(".ys-empty"),"no-result");
  click(".ys-empty button");tabs("sources");
  input('[data-field="kind"]',"translated","change");
  check(contains(".ys-count",String(data.sources.filter(s=>s.kind.includes("译")).length)),"translation count");
  input(".ys-search-field","hypotenuse");
  check(contains('[data-source="squares"] .ys-terms',"斜边"),"bilingual search");
  input(".ys-search-field","water vapor");
  check(one('[data-source="cycle"]'),"English search");
  const card=one('[data-source="cycle"]');
  card.querySelector("summary").click();
  check(card.querySelector("blockquote").lang==="en"&&card.querySelector(".ys-zh").textContent.includes("水蒸气"),"translation");
  check(card.querySelector("a").rel.includes("noreferrer"),"attribution");
  const reference=card.querySelector(".ys-source-key");
  check(!reference.open&&card.querySelectorAll(".ys-terms dt[lang=en]").length===2,"reading task");
  reference.querySelector("summary").click();
  check(reference.open&&reference.innerText.includes("凝结"),"explanation");
  dimension("source");
  card.querySelector(".ys-mini").click();
  check(one(".ys-reading"),"linked lesson");click(".ys-reading-top button");
  check(one('[data-source="cycle"]')&&one(".ys-search-field").value==="water vapor","preserve search");
  click(".ys-count button");tabs("lessons");click("[data-lesson=n12]");
  const routes=one(".ys-aside .ys-select");
  check(routes.options.length>1,"multiple routes");
  input(".ys-aside .ys-select","path16","change");
  check(one(".ys-aside [data-lesson=la13]"),"switch route");
  click(".ys-reading-top button");tabs("books");
  check(all(".ys-book-open").length===12,"book list");dimension("books");
  click(".ys-more button");check(all(".ys-book-open").length===data.books.length,"all chapters");
  input(".ys-search-field","英文摘要");click('[data-book="book13"]');
  check(contains(".ys-prose","Forty volunteers")&&contains(".ys-prose","志愿者"),"bilingual example");
  click(".ys-exercise .ys-original summary");
  check(one(".ys-exercise details").open,"hint");
  click(".ys-book-fold");check(one(".ys-prose p").hidden&&one(".ys-table").hidden&&!one(".ys-exercise details").open,"hide chapter");
  click(".ys-book-fold");check(!one(".ys-table").hidden,"show chapter");
  click(".ys-reading-top button");click(".ys-count button");
  click('[data-book="book1"]');click(".ys-aside [data-lesson=g1]");
  check(contains(".ys-book-suggestion","小熊"),"lesson to book");
  click(".ys-book-suggestion");check(one(".ys-long"),"linked reading");
  click(".ys-reading-top button");check(contains(".ys-chapter","教室图"),"return to lesson");
  click(".ys-reading-top button");tabs("routes");dimension("route");
  input(".ys-search-field","装纽扣");
  check(one(".ys-route-list button").dataset.lesson==="n0","count before making ten");
  click(".ys-route-list [data-lesson=n0]");
  check(contains(".ys-out","0 颗（零）"),"empty box");
  for(let i=0;i<4;i++)all(".ys-slider button")[1].click();
  check(contains(".ys-out","正好")&&all(".ys-picture circle").length===5,"stop at four");
  answer(1);await ready(()=>contains(".ys-try","每颗只点一次"),"count hint");
  answer(2);await ready(()=>contains(".ys-feedback","订正成功"),"count retry");
  click('[data-slot="1"]');answer(1);
  await ready(()=>contains(".ys-feedback","换了情境"),"count in a new setting");
  click(".ys-bottom .ys-primary");
  check(contains(".ys-chapter","十格里的纽扣")&&one(".ys-aside [data-lesson=n0]"),"count on from five");
  const tenStep=()=>all(".ys-slider button")[1].click();
  for(let i=0;i<=5;i++){
    if(i)tenStep();
    check(all(".ys-picture rect").length===10&&all(".ys-picture circle").length===5+i&&
      contains(".ys-out","共 "+(5+i)+" 颗")&&contains(".ys-out","空 "+(5-i)+" 格"),"ten frame "+i);
  }
  click(".ys-slider button");click(".ys-slider button");
  check(contains(".ys-out","5＋3＝8")&&contains(".ys-out","8−3＝5"),"eight in the frame");
  for(let i=0;i<3;i++)click(".ys-slider button");
  check(contains(".ys-out","共 5 颗"),"remove three from eight");
  answer(1);await ready(()=>contains(".ys-try","两排的点"),"count both rows");
  answer(0);await ready(()=>contains(".ys-feedback","订正成功"),"correct total");
  click('[data-slot="1"]');answer(1);
  await ready(()=>contains(".ys-feedback","换了情境"),"take from the total");
  click(".ys-bottom .ys-primary");
  check(contains(".ys-chapter","8 加 5")&&one(".ys-aside [data-lesson=n0-ten]"),"return to ten frame");
  const placeCard=one(".ys-pit details");
  check(placeCard&&!placeCard.open&&!placeCard.textContent.includes("今日学习"),"optional offline place value");
  placeCard.firstElementChild.click();
  check(placeCard.open&&placeCard.innerText.includes("十个一合成一个十")&&placeCard.innerText.includes("14（十四）"),"check the full box");
  dimension("place value");
  const recall=all(".ys-section-title .ys-cover").find(b=>b.textContent==="遮住回想");
  recall.click();check(!placeCard.getClientRects().length,"hide the open card during recall");
  recall.click();check(placeCard.getClientRects().length,"show card after recall");
  click(".ys-reading-top button");click(".ys-count button");
  click(".ys-route-list "+mark);check(contains(".ys-route-caption","1 /"),"named path");
  check(contains(".ys-out","3 份"),"fraction model");
  click(".ys-slider button");check(contains(".ys-out","一半"),"fraction illustration");
  click(".ys-section-title .ys-cover");check(contains(".ys-out","3 份"),"reset");
  click(".ys-flow .ys-reveal");check(one(".ys-step p").hidden,"recall cover");
  click(".ys-flow .ys-reveal");check(!one(".ys-step p").hidden,"reveal");
  click(".ys-reading-top .ys-mark");
  await ready(()=>one(".ys-reading-top .ys-mark").getAttribute("aria-pressed")==="true","pin");
  answer(1);await ready(()=>one(".ys-try"),"wrong");
  answer(0);await ready(()=>contains(".ys-feedback","订正成功"),"retry");
  check(contains(".ys-feedback","第一次选 B"),"feedback");
  click(".ys-question .ys-btn");answer(0);check(contains(".ys-feedback","重练答对"),"repeat");
  click('[data-slot="1"]');click(".ys-question .ys-link");await ready(()=>one(".ys-right"),"peek");
  answer(data.lessons.find(t=>t.id==="n3").checks[1].answer);
  await ready(()=>contains(".ys-feedback","对照解析"),"assisted");
  input(".ys-notes textarea",noteText);
  const preview=one(".ys-discuss textarea");
  check(!preview.value.includes(noteText),"private by default");
  click(".ys-check input");check(preview.value.includes(noteText),"opt-in");
  click(".ys-check input");check(!preview.value.includes(noteText),"opt-out");
  click(".ys-notes button");await ready(()=>contains(".ys-notes .ys-meta","已暂存"),"local note");
  check(!one(".ys-schedule button"),"no offline reminder");dimension("question");
  click(".ys-reading-top button");tabs("mine");
  check(contains(".ys-snippet",noteText)&&!one(".ys-snippet p"),"safe text");
  click(mark);
  check(contains(".ys-feedback","订正成功")&&one(".ys-notes textarea").value===noteText,"progress");
  check(one(".ys-handout").offsetHeight===0&&!one(".ys-handout").textContent.includes(noteText),"print content");
  // Inspect every lesson in the actual public renderer. Search the UI directly for key user flows above.
  const reader=window.XYShelf.create(one(".xyShelf"),data);
  function graphicCheck(key){
      const range=one(".ys-range");
      for(let n=0;n<=Number(range.max);n++){
        input(".ys-range",String(n));
        const graphic=one(".ys-picture svg");
        check(!/NaN|undefined|Infinity/.test(graphic.outerHTML)&&one(".ys-out").textContent.trim(),key+" model "+n);
        for(const label of graphic.querySelectorAll("text")){
          const r=label.getBBox();
          check(r.x>=-1&&r.x+r.width<=345&&r.y>=-1&&r.y+r.height<=152,key+" clipped "+label.textContent);
        }
      }
  }
  for(const book of data.books){
    reader.book(book,false);
    check(contains(".ys-prose",book.solution)&&contains(".ys-exercise",book.retell)&&all(".ys-table tr").length===book.table.length,book.id);
    check(one(".ys-plate"),"missing model "+book.id);graphicCheck(book.id);dimension(book.id);
  }
  for(const t of data.lessons){
    reader.read(t,{record:false,write:false});
    check(contains(".ys-chapter",t.title)&&all(".ys-step").length===3&&all(".ys-answer").length===3,t.id+" body");
    check(all(".ys-source").length===t.sources.length,t.id+" source");
    for(const el of all(".ys-source")){
      const s=data.sources.find(r=>r.id===el.dataset.source);
      const key=el.querySelector(".ys-source-key");
      check(!key.open&&key.querySelector("p").textContent===s.example,t.id+" guide");
      key.open=true;
      check(el.querySelectorAll(".ys-terms dd").length===(s.terms||[]).length,t.id+" vocabulary");
    }
    check(one(".ys-handout").textContent.includes(t.checks[1].why),t.id+" handout");
    if(models[t.id]){
      graphicCheck(t.id);
    }
    if(t.id==="i6")check(!one(".ys-step p p"),"safe markup");
    if(probeWidth<400||models[t.id])dimension(t.id);
  }
  check(!performance.getEntriesByType("resource").some(x=>/^https?:/.test(x.name)),"offline network access");
}
async function accountCheck(){
  await ready(()=>one("#pairing")&&!one("#pairing").hidden||one("#learningApp")&&!one("#learningApp").hidden,"account");
  if(!one("#pairing").hidden){
    await api("/api/login",probeCredentials);
    await enterAccount();
  }
  await ready(()=>one("#shelfToday button"),"today entry");
  if(probeStage==="start"){
    check(contains("#shelfToday","去选课"),"new learner");click("#shelfToday button");
    await ready(()=>one(".ys-open"),"account shelf");dimension("app");
    click(mark);answer(1);
    await ready(()=>one(".ys-try"),"not yet");
    answer(0);await ready(()=>contains(".ys-feedback","订正成功"),"fixed");
    click(".ys-schedule .ys-btn");await ready(()=>contains(".ys-schedule","已约"),"schedule");
    input(".ys-notes textarea",noteText);click(".ys-notes button");
    await ready(()=>contains(".ys-notes .ys-meta","已保存"),"stored");
    click(".ys-reading-top .ys-mark");await ready(()=>one(".ys-mark").getAttribute("aria-pressed")==="true","pinned");
    dimension("saved");
    click(dashboard);await ready(()=>contains("#dayStrip","资料库自查与订正"),"today self-study");
    check(contains("#shelfToday","继续阅读"),"recent");
    click('[data-go="records"]');await ready(()=>one(".ys-week"),"weekly");
    click(".ys-week summary");check(contains(".ys-week","后来订正")&&!contains(".ys-week",noteText),"weekly detail");
    dimension("weekly");click(".ys-week button");
    await ready(()=>!one("[data-panel=shelf]").hidden&&feedback(),"jump from weekly");
    check(one(".ys-notes textarea").value===noteText,"weekly link");
  }else{
    check(contains("#shelfToday","去换题"),"due");click("#shelfToday button");
    await ready(()=>one('[data-slot="1"][aria-pressed="true"]'),"jump to second");
    check(one(".ys-notes textarea").value===noteText,"persist note");
    check(one(".ys-mark").getAttribute("aria-pressed")==="true","persist pin");
    check(!feedback(),"fresh question");dimension("due");
    const t=(await XYShelf.load()).lessons.find(t=>t.id==="n3");
    answer(t.checks[1].answer);await ready(()=>contains(".ys-feedback","换了情境"),"second answer");
    check(!one(".ys-schedule button"),"no reminder");
    click(".ys-reading-top button");tabs("mine");check(contains(".ys-course","两题已完成"),"both solved");
    click(dashboard);await ready(()=>!contains("#shelfToday","去换题"),"dashboard cleared");
    click(shelf);await ready(()=>one(".ys-course"),"navigate again");dimension("after");
  }
}
try{
  if(probeStage==="public")await publicCheck();else await accountCheck();
  ok();
}catch(err){audit.audit="FAIL "+String(err.message).slice(0,110)+" "+(err.stack?.split("\n")[1]?.split(":").slice(-2).join(":")||"")}
})();
