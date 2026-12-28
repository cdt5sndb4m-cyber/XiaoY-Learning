// Walk every activity using its buttons in the temporary file:// browser copy.
{
 const labRoot=()=>one("#labDialog"),pick=s=>labRoot().querySelector(s),many=s=>[...labRoot().querySelectorAll(s)];
 const tap=(s,i=0)=>{
   const el=many(s)[i];
   if(!el||el.disabled||el.hidden)throw Error("missing "+s+" "+i);
   el.click();
 };
 let current="start";
 function layout(){
   for(const el of [labRoot(),...many(".lbHead,.lbBody,.lbScene,.lbBoard,.lbFooter,.lbRows,.lbChoiceRow,.lbTray,.lbOrder,.lbChoices,.lbTowers,.lbCompare,.lbControls,.lbTower,.lbIntro,.lbGrid,.lbTrace,.lbTransfer,.lbSlot,.lbPiece,.lbPick,.lbPlate,.lbQuestion,.lbAsk,.lbOralTools,.lbOralGuide,.lbOralLead,.lbOralShare,.lbOralCopy")]){
     if(el.clientWidth>0&&el.scrollWidth>el.clientWidth+1){
       top.document.body.dataset.audit="FAIL lab "+current+" "+(el.className||el.id)+" "+el.scrollWidth+"/"+el.clientWidth;throw Error("overflow");
     }
   }
 }
 function oral(e){
   const q=LabData.oral[e.ask],card=pick(".lbAsk"),hidden=()=>!pick(".lbOralGuide").offsetHeight;
   check(q.lesson===e.lesson&&card.innerText.includes(e.ask)&&hidden());
   tap(".lbSpeak");check(pick(".lbProof").hidden&&card.offsetHeight&&!card.innerText.includes(q.example));
   tap(".lbOralHint");check(hidden()&&card.innerText.includes(q.lead));layout();
   tap(".lbOralReveal");check(!hidden()&&card.innerText.includes(q.example)&&card.innerText.includes(q.listen)&&!card.innerText.includes(q.lead));layout();
   tap(".lbOralReveal");check(hidden()&&pick(".lbProof").hidden);
   tap(".lbOralCard");layout();
   const preview=pick(".lbOralCopy").textContent;
   check(preview.includes(e.ask)&&preview.includes(q.given)&&[q.lead,q.listen,q.example,e.praise,"未点提示","调整时看过提示"].every(s=>!preview.includes(s)));
   tap(".lbOralSelect");check(getSelection().toString()===preview);getSelection().removeAllRanges();
   tap(".lbOralReveal");check(!pick(".lbOralShare").offsetHeight);
   tap(".lbSpeak");check(!pick(".lbProof").hidden&&hidden()&&!many(".lbOralTools button").some(el=>el.getAttribute("aria-expanded")==="true"));
 }
 function choose(e,v){
   if(e.kind==="balance"){
     tap(".lbTower",2);tap(".lbTower",2);
     if(e.start[0]===7){
       for(const dest of [1,1,2]){tap(".lbTower",0);tap(".lbTower",dest)}
     }else{
       for(let j=0;j<3;j++){tap(".lbTower",2);tap(".lbTower",0)}
       tap(".lbTower",2);tap(".lbTower",1);
     }
   }else if(e.kind==="order"){
     tap(".lbCard",0);tap(".lbPlaced");
     for(const n of v)tap(".lbCard",n);
   }else if(e.options){
     v.forEach((x,i)=>many(".lbChoiceRow")[i].querySelectorAll(".lbPick")[x].click());
   }else if(e.limit){
     tap(".lbAdd");tap(".lbSub");for(let j=0;j<v[0];j++)tap(".lbAdd");
   }else v.forEach((x,i)=>{if(x)tap(".lbPiece",i)});
 }
 one("#labPlan").click();
 const menu=pick("#lbPrepChoice");
 check(menu.options.length===21&&menu.selectedIndex===13);
 for(const [i,e] of TinyLab.deck.entries()){
   current="prepare "+i;
   menu.selectedIndex=i;menu.dispatchEvent(new Event("change"));
   check(!pick(".lbSave,.lbTrace,.lbTransfer")&&pick(".lbPrepFirst").getAttribute("aria-pressed")==="true");
   for(const [j,task] of [e,LabData.variants[i]].entries()){
     if(j)tap(".lbPrepSecond");
     const clue=LabData.oral[task.ask];
     check(pick(".lbPrepTopic").innerText.includes(clue.given)&&pick(".lbOralTitle").innerText===task.ask);
     check(pick(".lbOralGuide").hidden&&!pick(".lbBody").innerText.includes(clue.example));layout();
     tap(".lbOralCard");check(pick(".lbOralCopy").innerText.includes(task.ask));layout();
     tap(".lbOralReveal");check(pick(".lbAsk").innerText.includes(clue.listen));layout();
   }
 }
 tap(".lbPrepVisual");check(one("#visualDialog").open&&one("#vzPick").value==="20");one(".vzClose").click();
 one("#labPlan").click();tap(".lbPrepGo");
 check(pick(".lbQuestion").textContent===LabData.list[20].prompt&&!pick(".lbOralGuide"));
 tap(".lbClose");check(one("#labCount").textContent==="21 个动手实验");
 one("#labIntro").click();check(!!pick(".lbTower"));tap(".lbHome");
 check(many(".lbTile").length===21);layout();
 for(const [i,e] of TinyLab.deck.entries()){
   current=i+" "+e.kind;
   tap(".lbTile",i);layout();
   if(e.kind==="memory"){tap(".lbCover");layout()}
   if(e.kind==="order")choose(e,[...e.goal].reverse());
   if(e.options)choose(e,e.goal.map((n,j)=>j?n:(n+1)%e.options.length));
   if(e.limit)choose(e,[e.limit]);
   if(e.kind==="balance"){
     tap(".lbTower",2);tap(".lbTower",0);
     // Tall stacks must not shrink each block relative to a shorter neighbour.
     for(const i of [0,0,1,1,1]){tap(".lbTower",i);tap(".lbTower",2)}
     const sizes=many(".lbStack i").map(el=>el.getBoundingClientRect().height);
     check(sizes.length===15&&Math.max(...sizes)-Math.min(...sizes)<1);
     tap(".lbReset");tap(".lbTower",2);tap(".lbTower",0);
   }
   if(e.kind==='tiles'||e.kind==='letters')tap('.lbPiece');
   layout();tap(".lbCheck");check(pick(".lbLive").dataset.state==="retry");
   tap(".lbHelp");
   if(e.kind==="memory")tap(".lbCover");
   tap(".lbReset");choose(e,e.goal);layout();tap(".lbCheck");
   check(!!pick(".lbPraise")&&pick(".lbTrace").textContent.includes("调整时看过提示"));
   oral(e);
   tap(".lbOld summary");layout();tap(".lbSave");await settle();
   check(!!pick(".lbRead"));tap(".lbRead");await settle();
   check(pick(".lbTrace").textContent.includes("调整后完成")&&pick(".lbBody").textContent.includes(e.praise));
   layout();tap(".lbNext");await settle();
   const second=LabData.variants[i];current="second "+i;
   check(pick(".lbQuestion").textContent===second.prompt&&!pick(".lbTrace,.lbTransfer"));
   if(second.kind==="memory"){tap(".lbCover");check(many(".lbDrawing").length===3)}
   layout();choose(second,second.goal);tap(".lbCheck");layout();
   if(e.kind==="balance")check(many(".lbTransfer .lbMiniTower").length===6);
   check(pick(".lbTransfer").textContent.includes("第一次核对就达成")&&pick(".lbTransfer").textContent.includes("调整时看过提示"));
   oral(second);
   tap(".lbSave");await settle();tap(".lbRead");await settle();
   check(pick(".lbTransfer")&&pick(".lbBody").textContent.includes(second.praise));
   tap(".lbOriginal");await settle();check(!pick(".lbTransfer")&&pick(".lbBody").textContent.includes(e.praise));
   layout();tap(".lbHome");check(many('.lbTile[data-stored="true"]').length===i+1);
   tap(".lbOnly");check(many(".lbTile:not([hidden])").length===i+1);tap(".lbOnly");
 }
 check(one("#labCount").textContent.includes("21 / 21"));layout();
 tap(".lbTile",13);await settle();tap(".lbConnect");
 check(one("#visualDialog").open&&one("#vzPick").value==="13");one(".vzClose").click();
 one("#labCount").textContent="21 个动手实验";
}
