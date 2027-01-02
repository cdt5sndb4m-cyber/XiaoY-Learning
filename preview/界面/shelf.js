/* The public reader and the learner workspace use the same view and lesson data. */
(() => {
"use strict";
const {icon,art,theme,emblem,models,bookModels,canvas}=window.XYShelfModels;
function e(tag,css="",value){
  const el=document.createElement(tag);
  if(css)el.className=css;
  if(value!==undefined)el.textContent=value;
  return el;
}
function btn(label,run,css="ys-btn",mark=""){
  const b=e("button",css);
  b.type="button";
  if(mark)b.append(icon(mark));
  if(label)b.append(document.createTextNode(label));
  b.addEventListener("click",run);
  return b;
}
function select(name,rows,active,run){
  const list=e("select","ys-select");
  list.setAttribute("aria-label",name);
  for(const [k,v] of rows)list.add(new Option(v,String(k)));
  list.value=String(active);
  list.onchange=()=>run(list.value);
  return list;
}
function labelled(tag,css,label){
  const el=e(tag,css);
  el.setAttribute("aria-label",label);
  return el;
}
function pressed(button,active){button.setAttribute("aria-pressed",String(active));return button}
function focusTop(target,scroll=true){
  if(!target.isConnected||!target.getClientRects().length)return;
  target.tabIndex=-1;target.focus({preventScroll:true});
  if(scroll)target.scrollIntoView({block:"start"});
}
const meta=text=>e("span","ys-meta",text);
const badge=text=>e("span","ys-badge",text);
const date=stamp=>new Date(stamp*1000).toLocaleString("zh-CN",{month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false});
const blank=()=>({seq:0,pin:false,note:"",opened:0,due:0,quiz:[{},{}]});
const done=s=>s.quiz.filter(q=>q.solved).length;
const stages=["全部","小学","初中","高中","大学"];
const stage=t=>t.grade<=6?1:t.grade<=9?2:t.grade<=12?3:4;
const tabs=[
  ["lessons","短课","read"],["books","读本","pages"],["routes","学习路线","map"],["sources","延伸资料","text"],["mine","我的书架","pin"]
];
const clean=value=>String(value).normalize("NFKC").toLowerCase().replace(/[\s·，。！？、‘’“”《》]/gu,"");
const starter=["n3","s2","e0","e8","n12","r9","st14","i5","b10","cs15","r1","d8","ac16"];
const gradeAlias=["小一","小二","小三","小四","小五","小六","初一","初二","初三","高一","高二","高三","大一","大二","大三","大四"];
const aliases={"高等数学":"高数 微积分","线性代数":"线代","语文":"语文 阅读","计算机":"计算机 编程","信息技术":"信息科技 编程","人工智能":"AI 机器学习","英语":"English"};
const byId=items=>new Map(items.map(t=>[t.id,t]));
const textOf=(s)=>[s.title,s.author,s.kind,s.original||"",s.zh,s.guide,s.example,...(s.terms||[]).flat()].join(" ");
const asUnique=list=>Array.from(new Set(list));
function rememberLesson(state,lesson,change){
  // Public mode keeps practice in this page only. It never uses a learner's cookie or disk.
  const {op,slot,value,answer}=change,now=Math.floor(Date.now()/1000);
  if(op==="open")state.opened=now;
  if(op==="pin")state.pin=value;
  if(op==="note")state.note=value.trim();
  if(op==="peek")state.quiz[slot].peek=true;
  if(op==="choose"){
    const q=state.quiz[slot];
    if(q.solved)return;
    if(q.first===undefined)Object.assign(q,{first:answer,firstAt:now,assisted:Boolean(q.peek)});
    q.last=answer;q.tries=(q.tries||0)+1;
    if(lesson.checks[slot].answer===answer)q.solved=now;
  }
  state.seq++;
}
function external(s){
  const link=e("a","ys-ext","打开来源页");
  link.href=s.url;link.target="_blank";link.rel="noopener noreferrer";link.referrerPolicy="no-referrer";
  link.setAttribute("aria-label","打开来源页 · "+s.title+"（新窗口）");link.append(icon("out"));
  return link;
}
class Library{
  constructor(root,data,adapter){
    this.root=root;this.data=data;this.adapter=adapter;
    this.books=byId(data.books);
    this.lessons=byId(data.lessons);this.sources=byId(data.sources);this.routes=byId(data.routes);
    this.records=adapter?.initial.records||Object.create(null);
    this.offset=adapter?adapter.initial.clock-Date.now()/1000:0;
    this.pending=Promise.resolve();this.drafts=new Map();this.order=new Map();
    this.filters={stage:0,grade:0,subject:"",search:"",kind:"",mine:"all",model:false};
    this.openedCount=0;this.tab="lessons";this.limit=12;this.scrollY=0;this.screen=e("div","ys-screen");
    this.msg=e("div","ys-alert");this.msg.setAttribute("role","alert");this.msg.hidden=true;
    root.replaceChildren(this.msg,this.screen);
    this.readings=new Map(data.sources.map(s=>[s.id,data.lessons.filter(t=>t.sources.includes(s.id))]));
    this.readers=new Map(data.lessons.map(t=>[t.id,data.books.filter(book=>book.lessons.includes(t.id))]));
    this.paths=new Map(data.lessons.map(t=>[t.id,data.routes.filter(route=>route.lessons.includes(t.id))]));
    this.index=new Map(data.lessons.map(t=>[t.id,clean([
      this.grade(t),gradeAlias[t.grade-1],stages[stage(t)],t.subject,aliases[t.subject]||"",t.title,t.idea,
      ...t.keys,...t.steps,t.ask,t.pitfall,...t.checks.map(q=>q.prompt),
      ...t.sources.map(key=>textOf(this.sources.get(key)))
    ].join(" "))]));
    this.picks=new Map(starter.map((key,i)=>[key,i]));
    if(!adapter){
      history.scrollRestoration="manual";
      window.addEventListener("popstate",()=>this.fromAddress());
      this.fromAddress();
    }else this.home();
  }
  now(){return Math.floor(Date.now()/1000+this.offset)}
  grade(t){return this.data.grades[t.grade-1]}
  state(t){return this.records[t.id]||blank()}
  change(t,action){
    const run=async()=>{
      const s=this.state(t);
      if(this.adapter){
        const data=await this.adapter.submit({id:t.id,edition:t.edition,seq:s.seq,...action});
        if(!this.root.isConnected)return false;
        this.records[t.id]=data.state;
        this.offset=data.clock-Date.now()/1000;
        this.adapter.today(data.overview);
      }else{
        rememberLesson(s,t,action);this.records[t.id]=s;
      }
      if(action.op==="open")this.order.set(t.id,++this.openedCount);
      return true;
    };
    this.pending=this.pending.then(run).catch(err=>{
      this.error(err);return false;
    });
    return this.pending;
  }
  error(err){
    this.msg.hidden=false;
    this.msg.replaceChildren(e("span","",err.message||"未能保存，请再试一次。"));
    if(this.adapter)this.msg.append(btn("重新读取记录",async()=>{
      try{
        const data=await this.adapter.refresh();
        this.records=data.records;this.offset=data.clock-Date.now()/1000;
        this.msg.hidden=true;
        if(this.books.has(this.current?.id))this.book(this.current,false);
        else if(this.current)this.read(this.current,{record:false,write:false,route:this.route?.id});
        else this.home();
      }catch(error){this.error(error)}
    },"ys-btn","reset"));
    focusTop(this.msg);
  }
  fromAddress(){
    const chapter=this.books.get(location.hash.slice("#book/".length));
    if(location.hash.startsWith("#book/")&&chapter){
      if(!this.current)this.tab="books";
      this.book(chapter,false);return;
    }
    const found=/^#lesson\/([a-z0-9-]+)(?:\/([a-z0-9-]+))?$/.exec(location.hash);
    const t=found&&this.lessons.get(found[1]);
    if(t)this.read(t,{write:false,route:found[2]});
    else this.home(Boolean(this.current),false);
  }
  address(hash,title){
    if(this.adapter)return;
    document.title=(title?title+" · ":"")+"小小Y · 自学资料库";
    if(hash&&location.hash!==hash&&location.protocol!=="about:")history.pushState(null,"",hash);
  }
  open(key,slot,route){
    const t=this.lessons.get(key);
    if(!t)return;
    this.read(t,{slot,route});
  }
  heading(){
    const hero=e("div","ys-hero"),copy=e("div","ys-hero-copy"),brand=e("div","ys-brand");
    brand.append(icon("read"),e("span","","小小Y"),e("span","ys-vline"),e("span","",this.adapter?"个人学习空间":"开放阅读"));
    const h=e(this.adapter?"h2":"h1","","自学资料库");h.tabIndex=-1;
    const d=this.data;
    const stats=e("p","ys-stats");
    stats.append(e("span","","小学到大学"),e("span",""," · "+d.grades.length+" 个年级"),e("span",""," · "+d.lessons.length+" 节中文短课"),e("span",""," · "+d.sources.length+" 份延伸资料"));
    copy.append(brand,h,stats);
    this.search=labelled("input","ys-search-field","搜索资料库");
    this.search.type="search";this.search.autocomplete="off";
    this.search.placeholder="想学什么？试试分数、水循环、导数";
    this.search.value=this.filters.search;
    this.search.oninput=()=>{
      if(this.composing)return;
      this.filters.search=this.search.value;this.limit=12;this.results();
    };
    this.search.oncompositionstart=()=>{this.composing=true};
    this.search.oncompositionend=()=>{this.composing=false;this.search.oninput()};
    this.search.onkeydown=ev=>{
      if(ev.key==="Enter"&&!ev.isComposing){ev.preventDefault();focusTop(this.resultsBox)}
    };
    const wrap=e("div","ys-search");wrap.append(icon("search"),this.search);
    const picture=e("div","ys-art");picture.append(art());
    const starts=labelled("div","ys-tools ys-starters","零基础入门");
    starts.setAttribute("role","group");
    starts.append(e("span","","零基础"));
    for(const [id,label] of [["n0","数纽扣"],["e0","英语字母"],["ai6","AI 提示词"]]){
      const b=btn(label,()=>{this.startOrigin=id;this.open(id)},"ys-link");
      b.dataset.start=id;
      starts.append(b);
    }
    this.starts=starts;
    copy.append(wrap,starts);hero.append(copy,picture);
    return hero;
  }
  home(returning=false,write=true){
    const prev=this.current;
    this.current=null;this.route=null;
    this.address(returning&&write?"#library":"","");
    const menu=labelled("div","ys-tabs","浏览方式");
    menu.setAttribute("role","group");
    for(const [key,title,mark] of tabs){
      const b=btn(title,()=>{
        if(key===this.tab)return;
        this.tab=key;this.limit=12;
        this.menu();this.filterBar();this.results();
      },"ys-tab",mark);
      b.dataset.tab=key;
      if(key!=="mine")b.append(e("span","ys-tab-count",this.data[key].length));
      menu.append(b);
    }
    this.nav=menu;
    this.filterEl=e("div","ys-filter");
    this.resultsBox=e("div","ys-results");
    this.count=e("div","ys-count");this.count.setAttribute("role","status");
    this.items=e("div","ys-items");
    this.resultsBox.append(this.count,this.items);
    const footer=e("p","ys-foot",this.adapter?"笔记和自查只保存在当前学员的个人库。自查不计入考试成绩。":
      "开放阅读 · 无需登录。书签、作答和笔记仅在本页保留，刷新即清除。只有打开来源页时才会访问站外网站。");
    this.screen.replaceChildren(this.heading(),menu,this.filterEl,this.resultsBox,footer);
    this.menu();this.filterBar();this.results();
    const start=this.startOrigin;
    this.startOrigin=null;
    if(returning&&start&&prev?.id===start&&!this.starts.hidden){
      this.starts.querySelector('[data-start="'+start+'"]').focus({preventScroll:true});
      window.scrollTo(0,this.scrollY);
      return;
    }
    if(returning){
      const target=prev&&this.items.querySelector('[data-lesson="'+prev.id+'"],[data-book="'+prev.id+'"]');
      if(target){target.focus({preventScroll:true});window.scrollTo(0,this.scrollY)}
      else focusTop(this.nav);
    }
  }
  menu(){
    for(const b of this.nav.children)pressed(b,b.dataset.tab===this.tab);
    this.search.placeholder=({lessons:"想学什么？试试分数、水循环、导数",books:"搜读本里的问题，如路线卡、概率、摘要",sources:"搜索来源、中文译文或英文关键词",routes:"试试从图形到微积分、读论文",mine:"搜索读过的课和自己的笔记"})[this.tab];
  }
  grades(){
    return this.data.grades.map((g,i)=>[i+1,g]).filter(([i])=>!this.filters.stage||stage({grade:i})===this.filters.stage);
  }
  groupOK(t){
    const f=this.filters;
    return (!f.stage||stage(t)===f.stage)&&(!f.grade||t.grade===f.grade);
  }
  update(reset=false){
    if(reset){
      Object.assign(this.filters,{stage:0,grade:0,subject:"",search:"",kind:"",mine:"all",model:false});
      this.search.value="";
    }
    this.limit=12;this.filterBar();this.results();
  }
  filterBar(){
    const f=this.filters,bar=this.filterEl;
    const top=e("div","ys-filter-row"),ages=labelled("div","ys-ages","学段");
    ages.setAttribute("role","group");
    const change=(key,value)=>{
      f[key]=value;
      if(key==="stage")f.grade=0;
      this.update();
      bar.querySelector('[data-field="'+key+'"]'+(key==="stage"?'[aria-pressed="true"]':""))?.focus({preventScroll:true});
    };
    stages.forEach((name,i)=>{
      const b=pressed(btn(name,()=>change("stage",i),"ys-chip"),f.stage===i);
      b.dataset.field="stage";ages.append(b);
    });
    const fields=e("div","ys-fields");
    const picker=(label,key,opts,number=false)=>{
      const box=select(label,opts,f[key],val=>change(key,number?Number(val):val));
      box.dataset.field=key;fields.append(box);
    };
    const scope=this.tab==="books"?this.data.books.filter(b=>this.groupOK(b)).flatMap(b=>b.lessons.map(k=>this.lessons.get(k))):
      this.data.lessons.filter(t=>this.groupOK(t));
    const subjects=asUnique(scope.map(t=>t.subject));
    if(!subjects.includes(f.subject))f.subject="";
    picker("年级","grade",[[0,"全部年级"],...this.grades()],true);
    picker("学科","subject",[["","全部学科"],...subjects.map(s=>[s,s])]);
    top.append(ages,fields);bar.replaceChildren(top);
    if(this.tab==="sources"){
      const kinds=asUnique(this.data.sources.map(s=>s.kind));
      picker("来源类型","kind",[["","全部类型"],["translated","含中译"],...kinds.map(k=>[k,k])]);
    }else if(this.tab==="mine"){
      picker("书架分类","mine",[["all","全部记录"],["pin","已收藏"],["note","有笔记"],["fix","待订正"],["ready","到时换题"],["later","已预约"],["done","两题完成"]]);
      bar.append(e("p","ys-guidance",this.adapter?
        "按最近阅读排列。换题时间到了，会在今日学习里提醒你。":
        "这里保留本页的阅读、收藏、作答和笔记，刷新后清除。想长期保留，可在学习系统中登录使用。"));
    }else if(this.tab==="lessons"){
      const b=pressed(btn("可动图解",()=>change("model",!f.model),"ys-chip ys-model-filter"),f.model);
      b.dataset.field="model";fields.append(b);
    }else if(this.tab==="books"){
      bar.append(e("p","ys-guidance","一篇讲清一个问题。每篇都有对照表、自学提示和完整解法，任选年级开始。"));
    }else if(this.tab==="routes"){
      bar.append(e("p","ys-guidance","每条路线把不同年级的短课连起来。可以直接跳到感兴趣的一步，卡住时再往前补。"));
    }
  }
  filtered(){
    const f=this.filters,words=f.search.trim().split(/\s+/).map(clean);
    const match=str=>words.every(w=>str.includes(w));
    const fits=t=>this.groupOK(t)&&(!f.subject||t.subject===f.subject);
    const onShelf=t=>{
      const s=this.state(t);
      return ({all:!!(s.opened||s.pin||s.note||s.quiz.some(q=>q.peek||q.tries)),pin:s.pin,note:!!s.note,
        fix:s.quiz.some(q=>q.tries&&!q.solved),ready:s.due&&s.due<=this.now(),later:s.due>this.now(),done:done(s)===2})[f.mine];
    };
    if(this.tab==="books")return this.data.books.filter(b=>{
      const courses=b.lessons.map(k=>this.lessons.get(k));
      return this.groupOK(b)&&(!f.subject||courses.some(t=>t.subject===f.subject))&&
        match(clean([this.grade(b),gradeAlias[b.grade-1],stages[stage(b)],b.title,b.lead,...b.sections.flat(),
          ...b.table.flat(),b.prompt,b.hint,b.solution,b.retell,...courses.map(t=>t.subject+t.title)].join(" ")));
    });
    if(this.tab==="routes")return this.data.routes.filter(route=>{
      const eligible=route.lessons.map(k=>this.lessons.get(k)).filter(fits);
      return eligible.length && match(clean(route.title+route.goal)+eligible.map(t=>this.index.get(t.id)).join(" "));
    });
    if(this.tab==="sources")return this.data.sources.filter(s=>{
      if(f.kind&&f.kind!==s.kind&&!(f.kind==="translated"&&s.kind.includes("译")))return false;
      const eligible=this.readings.get(s.id).filter(fits);
      return eligible.length && match(clean(textOf(s)+eligible.map(t=>this.grade(t)+t.subject+t.title+t.idea).join(" ")));
    });
    const mine=this.tab==="mine";
    const courses=this.data.lessons.filter(t=>{
      if(!fits(t)||!(mine?onShelf(t):!f.model||models[t.id]))return false;
      return match(this.index.get(t.id)+(mine?clean(this.state(t).note):""));
    });
    if(mine){
      const priority=t=>Number(this.state(t).due>0&&this.state(t).due<=this.now());
      return courses.sort((a,b)=>priority(b)-priority(a)||this.state(b).opened-this.state(a).opened||
        (this.order.get(b.id)||0)-(this.order.get(a.id)||0));
    }
    if(f.search.trim()){
      const score=t=>words.reduce((v,w)=>v+(clean(t.title).includes(w)?4:clean(t.idea+t.keys.join("")).includes(w)?2:0),0);
      return courses.sort((a,b)=>score(b)-score(a));
    }
    if(!f.subject&&!f.stage&&!f.grade)courses.sort((a,b)=>(this.picks.get(a.id)??500)-(this.picks.get(b.id)??500));
    return courses;
  }
  results(more=false){
    if(this.current)return;
    const all=this.filtered(),f=this.filters,mine=this.tab==="mine";
    const filter=f.stage||f.grade||f.subject||f.search||this.tab==="sources"&&f.kind||mine&&f.mine!=="all"||this.tab==="lessons"&&f.model;
    this.starts.hidden=this.tab!=="lessons"||Boolean(filter);
    const title=({lessons:filter?"筛选结果":"从一个问题开始",books:"从小学到大学的自学读本",routes:"跨年级路线",sources:"中文导读与来源",mine:"我的书架"})[this.tab];
    const units=({lessons:"节短课",books:"篇读本",routes:"条路线",sources:"份资料",mine:"节短课"})[this.tab];
    this.count.replaceChildren(e("h3","",title),meta("共 "+all.length+" "+units));
    if(filter)this.count.append(btn("清除筛选",()=>{this.update(true);this.search.focus({preventScroll:true})},"ys-link ys-quiet","reset"));
    else if(this.tab==="lessons")this.count.append(meta("任选一课，随时看解析"));
    const grid=this.items;
    grid.className="ys-items ys-grid-"+this.tab;
    if(!more)grid.replaceChildren();
    grid.querySelector(".ys-more")?.remove();
    if(!all.length){
      const box=e("div","ys-empty");
      const fresh=mine&&!filter;
      box.append(icon(fresh?"pin":"search"),e("h4","",fresh?"先挑一个想弄懂的问题":"暂时没找到相符的内容"),
        e("p","",fresh?"读过的短课会出现在这里，点书签可以收藏。":"可以换一个关键词，或去掉学段、学科限制。"),
        btn(fresh?"去选短课":"查看全部",()=>{
          if(fresh){this.tab="lessons";this.menu()}
          this.update(true);focusTop(this.resultsBox);
        },"ys-primary"));
      grid.append(box);return;
    }
    const start=grid.childElementCount;
    for(const t of all.slice(start,this.limit)){
      const card=this.tab==="sources"?this.source(t,true):this.tab==="routes"?this.path(t):this.tab==="books"?this.bookCard(t):this.card(t);
      grid.append(card);
    }
    if(all.length>this.limit){
      const more=e("div","ys-more");
      more.append(btn("再看 "+Math.min(12,all.length-this.limit)+" "+units,()=>{
        this.limit+=12;this.results(true);
      },"ys-btn"),meta("已显示 "+this.limit+" / "+all.length));
      grid.append(more);
    }
    if(more)focusTop(grid.children[start]);
  }
  bookmark(t){
    const b=btn("",async()=>{
      if(b.disabled)return;
      b.disabled=true;
      if(await this.change(t,{op:"pin",value:!this.state(t).pin})){
        render();
        if(!this.current&&this.tab==="mine"&&["pin","all"].includes(this.filters.mine)){
          let i=[...this.items.querySelectorAll(".ys-mark")].indexOf(b);
          this.results();
          const pins=this.items.querySelectorAll(".ys-mark");
          (pins[Math.min(i,pins.length-1)]||this.nav.querySelector('[aria-pressed="true"]')).focus({preventScroll:true});
        }
      }
      b.disabled=false;
    },"ys-mark");
    const render=()=>{
      const active=this.state(t).pin;
      b.title=(active?"取消收藏":"收藏")+" · "+t.title;
      b.setAttribute("aria-label",b.title);pressed(b,active);b.replaceChildren(icon("pin",active));
    };
    render();return b;
  }
  card(t){
    const s=this.state(t),mine=this.tab==="mine";
    const card=e("article","ys-course ys-c"+theme(t));
    const head=e("div","ys-row"),metaBox=e("div","ys-tag");
    metaBox.append(e("span","",this.grade(t)),e("span","",t.subject));
    head.append(metaBox,this.bookmark(t));
    const open=btn("",()=>this.open(t.id,s.due&&s.due<=this.now()?1:undefined),"ys-open");
    open.setAttribute("aria-label","学习 · "+t.title);
    open.dataset.lesson=t.id;
    const sym=e("div","ys-symbol");sym.append(emblem(t));
    const text=e("div","ys-title-line");text.append(e("h4","",t.title),sym);
    open.append(text,e("p","ys-intro",t.idea));
    const foot=e("div","ys-row ys-card-foot"),tags=e("div","ys-tags");
    if(done(s)===2)tags.append(badge("两题已完成"));
    else if(s.quiz.some(q=>q.tries&&!q.solved))tags.append(badge("待订正"));
    else if(s.due)tags.append(badge(s.due<=this.now()?"到时换题":date(s.due)+" 换题"));
    else if(done(s))tags.append(badge("已完成 1 题"));
    else if(models[t.id])tags.append(badge("可动图解"));
    if(s.note)tags.append(badge("有笔记"));
    else if(t.sources.some(k=>this.sources.get(k).kind.includes("译")))tags.append(badge("有中译"));
    else if(!tags.childElementCount)tags.append(badge("三步例子"));
    const go=e("span","ys-go",s.opened?"继续":"学一课");go.append(icon("next"));
    foot.append(tags,go);open.append(foot);
    card.append(head,open);
    if(mine&&s.note)card.append(e("p","ys-snippet",s.note));
    return card;
  }
  lessonButton(t,route,position){
    const b=btn("",()=>this.open(t.id,undefined,route),"ys-mini");
    if(position!==undefined)b.append(e("span","ys-index",String(position+1).padStart(2,"0")));
    b.append(meta(this.grade(t)),e("span","ys-mini-title",t.title));
    if(done(this.state(t))===2){
      const check=icon("done");
      b.append(check);b.setAttribute("aria-label",this.grade(t)+" "+t.title+" 两题已完成");
    }else b.append(icon("next"));
    b.dataset.lesson=t.id;
    return b;
  }
  bookCard(book){
    const first=this.lessons.get(book.lessons[0]),card=e("article","ys-section ys-volume ys-c"+theme(first));
    const open=btn("",()=>this.book(book),"ys-book-open");
    open.dataset.book=book.id;
    const cover=e("div","ys-spine");
    cover.append(e("span","",String(book.grade).padStart(2,"0")),emblem(first));
    const copy=e("div","ys-volume-copy");
    copy.append(badge(this.grade(book)),e("h4","",book.title),e("p","ys-intro",book.lead));
    const go=e("span","ys-go","读这一篇");go.append(icon("next"));
    copy.append(go);open.append(cover,copy);card.append(open);
    return card;
  }
  book(book,write=true,from=null){
    if(!this.current)this.scrollY=window.scrollY;
    const r=this.route?.id;
    this.current=book;this.route=null;
    this.address(write?"#book/"+book.id:"",book.title);
    const reader=e("div","ys-reading ys-long"),top=e("div","ys-row ys-reading-top");
    const back=from?btn("回到短课",()=>this.read(from,{route:r,record:false}),"ys-link","back"):
        btn("返回目录",()=>this.home(true),"ys-link","back");
    top.append(back,btn("打印读本",()=>window.print(),"ys-link","print"));
    const first=this.lessons.get(book.lessons[0]);
    const cover=e("div","ys-section ys-chapter ys-c"+theme(first)),copy=e("div","ys-chapter-copy");
    const h=e(this.adapter?"h2":"h1","",book.title);h.tabIndex=-1;
    copy.append(e("div","ys-tag","自学读本　／　"+this.grade(book)),h,e("p","",book.lead));
    const symbol=e("div","ys-chapter-mark");symbol.append(emblem(first));
    cover.append(copy,symbol);
    const layout=e("div","ys-reader"),article=e("article","ys-section ys-prose"),aside=e("div","ys-aside");
    const guide=this.section("在这篇里","text"),links=this.section("配套短课","read");
    links.append(e("p","ys-muted","卡住时回看一个例子，也可以去做两道自查，记下你的理解。"));
    for(const key of book.lessons)links.append(this.lessonButton(this.lessons.get(key)));
    const nav=(name,section,i)=>{
      const button=btn("",()=>focusTop(section),"ys-mini");
      button.append(e("span","ys-index",String(i+1).padStart(2,"0")),e("span","",name));
      guide.append(button);
    };
    book.sections.forEach(([name,text],i)=>{
      const heading=e("h3","",name);
      article.append(heading,e("p","",text));nav(name,heading,i);
      if(i===1){
        const table=labelled("table","ys-table",book.title+" · 对照表");
        const head=table.createTHead(),body=table.createTBody();
        book.table.forEach((cells,j)=>{
          const row=(j?body:head).insertRow();
          cells.forEach((value,col)=>{
            const cell=e(!j||!col?"th":"td","",value);
            if(!j||!col)cell.scope=j?"row":"col";
            row.append(cell);
          });
        });
        if(bookModels[book.id]){
          const chart=this.model(book);
          chart.classList.add("ys-plate");
          article.append(chart);
        }
        article.append(table);
      }
    });
    const challenge=e("div","ys-exercise");
    challenge.append(e("h3","","自己试试"),e("p","",book.prompt));
    for(const [name,text] of [["给我一个提示",book.hint],["看完整解法",book.solution]]){
      const details=e("details","ys-original");
      details.append(e("summary","",name),e("p","",text));challenge.append(details);
    }
    const task=e("div","ys-tip");task.append(e("strong","","合上再讲　"),book.retell);
    challenge.append(task);
    nav("自己试试",challenge,book.sections.length);
    article.append(challenge);
    const fold=btn("合上正文，凭记忆再讲",()=>{
      const hide=!article.firstElementChild.hidden;
      for(const child of article.children)if(child!==challenge)child.hidden=hide;
      for(const details of challenge.querySelectorAll("details"))details.open=false;
      guide.hidden=hide;
      fold.textContent=hide?"重新打开正文":"合上正文，凭记忆再讲";
      pressed(fold,hide);focusTop(hide?challenge:article);
    },"ys-btn ys-book-fold");
    challenge.append(pressed(fold,false));
    aside.append(guide,links);
    layout.append(article,aside);
    const end=e("div","ys-row ys-bottom"),next=this.data.books[this.data.books.indexOf(book)+1];
    end.append(btn("回到目录",()=>this.home(true),"ys-btn","back"));
    if(next)end.append(btn("下一篇 · "+this.grade(next),()=>this.book(next),"ys-primary","next"));
    reader.append(top,cover,layout,end);
    this.screen.replaceChildren(reader);
    h.focus({preventScroll:true});window.scrollTo(0,0);
  }
  path(route){
    const card=e("article","ys-section ys-path");
    const lessons=route.lessons.map(k=>this.lessons.get(k));
    const ready=lessons.filter(t=>done(this.state(t))===2).length;
    const caption=e("div","ys-row");
    caption.append(badge(this.grade(lessons[0])+" → "+this.grade(lessons.at(-1))),meta(ready+" / "+lessons.length+" 节完成两题"));
    const list=e("div","ys-route-list");
    lessons.forEach((t,i)=>list.append(this.lessonButton(t,route.id,i)));
    card.append(caption,e("h4","",route.title),e("p","ys-intro",route.goal),list);
    return card;
  }
  source(s,directory=false){
    const card=e("article","ys-section ys-source");
    card.dataset.source=s.id;
    const head=e("div","ys-row");head.append(badge(s.kind),external(s));
    card.append(head,e("h4","",s.title),e("p","ys-by",s.author),e("p","ys-zh",s.zh));
    if(s.original){
      const original=e("details","ys-original");
      const quote=e("blockquote","",s.original);quote.lang="en";
      original.append(e("summary","","对照英文原句"),quote);card.append(original);
    }
    if(s.terms){
      const terms=e("dl","ys-terms");
      for(const [en,zh] of s.terms){
        const term=e("dt","",en);term.lang="en";
        terms.append(term,e("dd","",zh));
      }
      card.append(terms);
    }
    const hint=e("p","ys-tip");
    hint.append(e("strong","","带着问题读　"),s.guide);
    const answer=e("details","ys-original ys-source-key");
    answer.append(e("summary","","核对参考解答"),e("p","",s.example));
    card.append(hint,answer);
    if(directory){
      const list=e("div","ys-related"),links=this.readings.get(s.id);
      const extra=e("details","ys-original");extra.append(e("summary","","再看 "+(links.length-2)+" 节关联短课"));
      links.forEach((t,i)=>(i<2?list:extra).append(this.lessonButton(t)));
      if(links.length>2)list.append(extra);
      card.append(list);
    }
    return card;
  }
  section(title,mark=""){
    const part=e("section","ys-section"),h=e("h3","ys-section-title");
    if(mark)h.append(icon(mark));
    h.append(title);part.append(h);return part;
  }
  read(t,{slot,route,write=true,record=true}={}){
    if(!this.current)this.scrollY=window.scrollY;
    this.current=t;
    const paths=this.paths.get(t.id);
    this.route=paths.find(r=>r.id===route)||paths[0];
    this.address(write?"#lesson/"+t.id+(route&&this.route?"/"+this.route.id:""):"",t.title);
    if(record)this.change(t,{op:"open"});
    const top=e("div","ys-row ys-reading-top");
    const back=btn("返回"+tabs.find(r=>r[0]===this.tab)[1],()=>this.home(true),"ys-link","back");
    const toolbox=e("div","ys-tools");toolbox.append(btn("打印讲义",()=>window.print(),"ys-link","print"),this.bookmark(t));
    top.append(back,toolbox);
    const header=e("div","ys-section ys-chapter ys-c"+theme(t));
    const title=e("div","ys-chapter-copy");
    const h=e(this.adapter?"h2":"h1","",t.title);h.tabIndex=-1;
    const info=e("div","ys-tag");
    info.append(e("span","",stages[stage(t)]+" · "+this.grade(t)),e("span","",t.subject));
    title.append(info,h,e("p","",t.idea));
    const symbol=e("div","ys-chapter-mark");symbol.append(emblem(t));header.append(title,symbol);
    const layout=e("div","ys-reader"),main=e("div","ys-main"),aside=e("div","ys-aside");
    const anchors=e("div","ys-anchor");
    const steps=this.example(t);
    if(models[t.id])main.append(this.model(t));
    main.append(steps);
    const self=this.practice(t,slot),notes=this.notes(t);
    main.append(self,this.handout(t),notes);
    const nav=this.next(t);
    for(const book of this.readers.get(t.id)){
      const b=btn("",()=>this.book(book,true,t),"ys-book-suggestion");
      b.append(meta("配套读本 · "+this.grade(book)),e("strong","",book.title),icon("next"));
      aside.append(b);
    }
    if(nav)aside.append(nav);
    const discuss=this.discuss(t,notes.querySelector("textarea"));
    aside.append(discuss);
    const links=e("div","ys-links");
    if(t.sources.length){
      links.append(e("h3","","延伸资料"),meta("中文导读可直接阅读。打开来源页需要联网。"));
      for(const key of t.sources)links.append(this.source(this.sources.get(key)));
      aside.append(links);
    }
    const anchor=(label,target)=>anchors.append(btn(label,()=>focusTop(target),"ys-jump"));
    anchor("例子",steps);anchor("自查",self);anchor("笔记",notes);anchor("问老师",discuss);
    if(t.sources.length)anchor("资料",links);
    layout.append(main,aside);
    const reader=e("div","ys-reading");
    reader.append(top,header,anchors,layout,this.bottom(t));
    this.screen.replaceChildren(reader);
    if(slot!==undefined)focusTop(self);else{h.focus({preventScroll:true});window.scrollTo(0,0)}
  }
  example(t){
    const section=this.section("跟着例子走一遍","read");
    const row=section.firstElementChild,flow=e("div","ys-flow"),pit=e("div","ys-pit");
    const hint=e("p","ys-muted","先在心里讲一遍，再点每一步核对。");
    let covered=false;
    const reveals=[true,true,true];
    const redraw=()=>{
      for(let i=0;i<3;i++){
        const box=flow.children[i],b=box.firstChild;
        box.lastChild.hidden=!reveals[i];
        b.setAttribute("aria-expanded",String(reveals[i]));
        b.lastChild.textContent=reveals[i]?"收起":"揭开";
      }
      cover.textContent=covered?"展开全部":"遮住回想";
      hint.hidden=!covered;pit.hidden=covered;
    };
    const cover=btn("",()=>{
      covered=!covered;reveals.fill(!covered);redraw();
    },"ys-btn ys-cover");
    row.append(cover);
    t.keys.forEach((key,i)=>{
      const part=e("div","ys-step");
      const b=btn("",()=>{
        reveals[i]=!reveals[i];covered=reveals.includes(false);redraw();
      },"ys-reveal");
      b.append(e("span","ys-circle",String(i+1)),e("strong","",key),meta(""));
      part.append(b,e("p","",t.steps[i]));flow.append(part);
    });
    pit.append(e("strong","","容易混淆　"),t.pitfall);
    if(t.id==="n1"){
      const card=e("details","ys-original");
      card.append(e("summary","","选练 · 装满一盒，盒外还有 4 颗。一共几颗？拿走几颗就剩 10 颗？先自己说，再展开核对。"),
        e("p","","每颗豆是一个一，装满一盒，十个一合成一个十。图里凑满一盒，外面还剩 3 颗，合起来写作 13（十三）。十位上的 1 表示一个十，个位上的 3 表示三个一。"),
        e("p","","换成盒外有 4 颗，合起来写作 14（十四）。从这 14 颗里拿走盒外的 4 颗，就剩盒里的 10 颗。"));
      if(this.adapter)card.append(e("p","ys-muted","还想练一练？在「今日学习 → 知识图解 → 看图记忆」里选「十个一和一个十」。"));
      pit.append(card);
    }
    if(t.id==="e2"){
      const card=e("details","ys-original"),key=e("details","ys-original");
      card.append(e("summary","","选练 · F 和 file 前各填 a 还是 an？（纸笔自查，不计分）"),
        e("p","","在纸上写「___ F（一个字母 F）」和「___ file（一个文件）」。先填空，再写下你判断时用的第一个音，说说理由。"),
        e("p","","小提示：字母 F 的名字读 /ef/，单词 file 读 /faɪl/。斜线里记的是声音。/e/ 是元音，/f/ 是辅音。"));
      key.append(e("summary","","写完再核对"),
        e("p","","an F（一个字母 F）：字母名 /ef/ 从元音 /e/ 开始。"),
        e("p","","a file（一个文件）：单词 /faɪl/ 从辅音 /f/ 开始。"),
        e("p","","选 a 还是 an，要看紧跟着的词读出来的第一个音，不能只看首字母。合上答案，交换顺序再配一次。这里只核对文字，不测听辨或发音。"));
      card.ontoggle=()=>{if(!card.open)key.open=false};
      card.append(key);pit.append(card);
    }
    const explain=e("p","ys-tip");
    explain.append(e("strong","","换你来讲　"),t.ask);
    section.append(hint,flow,pit,explain);redraw();
    return section;
  }
  model(t){
    const [prompt,start,limit,draw]=models[t.id]||bookModels[t.id];
    const section=this.section("动手看一看"),bar=e("div","ys-slider"),picture=e("div","ys-picture");
    const desc=e("output","ys-out");
    desc.setAttribute("aria-live","polite");
    const range=labelled("input","ys-range",prompt);
    range.type="range";range.min=0;range.max=limit;range.step=1;range.value=start;
    const render=value=>{
      const v=Math.max(0,Math.min(value,limit)),ctx=canvas(344,150);
      range.value=v;
      desc.textContent=draw(ctx,v);
      range.setAttribute("aria-valuetext",desc.textContent);
      picture.replaceChildren(ctx.svg);
      less.disabled=v===0;more.disabled=v===limit;
    };
    range.oninput=()=>render(Number(range.value));
    const less=btn("−",()=>render(Number(range.value)-1),"ys-btn"),more=btn("＋",()=>render(Number(range.value)+1),"ys-btn");
    less.setAttribute("aria-label","往前一步");more.setAttribute("aria-label","往后一步");
    bar.append(less,range,more);
    section.firstChild.append(btn("复位",()=>render(start),"ys-link ys-cover","reset"));
    section.append(e("p","",prompt),picture,bar,desc);render(start);
    if(t.id==="e1"){
      const sounds=e("details","ys-original"),pairs=e("dl","ys-terms");
      sounds.append(e("summary","","选练 · I 和 you 要逐个报字母名吗？（约 5 分钟）"),
        e("p","","只看句首的词。斜线里记的是声音，斜线不用读。先试第一行就好。"));
      pairs.append(e("dt","","I → /aɪ/"),e("dd","","和字母 I 同音。嘴张开再滑向较小的口形，连成一拍。"),
        e("dt","","you → /juː/"),e("dd","","单独读这个词，y 取 /j/，ou 合起来取 /uː/。舌面前部靠近上腭，马上圆唇滑到长音，连成一拍。"));
      sounds.append(pairs,e("p","ys-tip","把 /aɪ/ 和 /juː/ 分别写在两张纸上。收起选练，按图解的「复位」，给首词配卡。按两次「＋」换句再配，展开核对。You 和 you 配同一张卡，别逐个报字母名。"),
        e("p","ys-muted","只核对纸上的配对，不计分。听辨和发音请另找老师核对。"));
      sounds.append(e("p","ys-tip","I am Lin.（我是小林。）介绍名字。I walk.（我走。）说的是动作，这句不用加 am。想再练练，可读配套读本《小熊怎样找到蓝盒子》里的「换个人说一说」。点「回到短课」→「下一课」→「资料」，看《经常做的事怎么说》。"));
      section.append(sounds);
    }
    return section;
  }
  handout(t){
    // A fixed print version never reflects an answer, a note or a user's bookmark.
    const block=this.section("两道自查题");
    block.classList.add("ys-handout");
    const key=e("div","ys-print-key");
    key.append(e("h4","","做完再核对"));
    t.checks.forEach((q,i)=>{
      const options=q.options.map((a,j)=>"ABC"[j]+"　"+a).join("　　 ");
      block.append(e("p","",(i+1)+". "+q.prompt),e("p","",options));
      key.append(e("p","",(i+1)+". "+"ABC"[q.answer]+"　"+q.why));
    });
    block.append(key);
    return block;
  }
  practice(t,initial){
    const part=this.section("试一试","done");
    part.classList.add("ys-practice");
    const switcher=e("div","ys-switch"),body=e("div","ys-question"),schedule=e("div","ys-schedule");
    const notice=e("p","ys-muted",this.adapter?"两题任选，首次作答和订正分开记录。可随时看解析，不计考试成绩。":
      "两题都能直接做，也能随时看解析。刷新页面后，本次练习会清除。");
    part.append(notice,switcher,body,schedule);
    if(t.id==="ai6"&&this.lessons.has("l3")){
      const tip=e("p","ys-tip");
      tip.append(e("strong","","选练 · 抓重点　"),"遮住路线例子，先写三个关键词，再给 AI 写一句要求。对照原文，漏了哪条限制？纸笔自查，不计分。想看示范，可以读下面的水滴例子。");
      part.append(tip,this.lessonButton(this.lessons.get("l3"),"path12"));
    }
    if(t.id==="ai6"){
      const card=e("details","ys-original ys-source-key"),key=e("details","ys-original");
      card.append(e("summary","","参数量、token 和上下文是什么？"),
        e("p","","参数是模型在训练中学到的数值。玩具模型按「输入乘 a 再加 b」计算。假设学到 a 是 2，b 是 1。这里有两个参数，2 和 1 是它们的值。说「5520 亿参数」，就是有 5520 亿个这样的数值。"),
        e("p","","词元（token）是模型读写文本的单位，每个词元对应的字数不固定。上下文是这次可参考的内容，容量指一次能容纳多少词元。实际用上哪些信息，要看模型和任务。能放进去，不等于永久记住。"),
        e("p","ys-tip","纸笔自查，不计分。遮住上文，写下玩具模型算十次后有几个参数。想知道一次能放多少词元，该看什么？"),
        e("p","","再看虚构例子。甲比乙参数多，同一批 10 道新分类题，甲答对 7 道，乙答对 9 道。同类任务先试谁？换成翻译呢？"));
      key.append(e("summary","","写完再核对"),
        e("p","","仍是 2 个参数，十次都用同一对数值。一次能放多少词元看上下文容量。分类先试乙，依据是这批题的得分。训练材料可能不同，参数多不保证每项都强。翻译要让两者试译同一批新句子，按同一标准评分。"));
      card.append(key);part.append(card);
    }
    const records=()=>this.state(t);
    const now=records();
    let slot=initial??(now.due&&now.due<=this.now()?1:now.quiz[0].solved&&!now.quiz[1].solved&&!now.due?1:0);
    let waiting=false;
    const practice=[null,null],choices=[];
    const update=async(action)=>{
      if(waiting)return;
      waiting=true;body.setAttribute("aria-busy","true");
      const saved=await this.change(t,action);
      body.removeAttribute("aria-busy");waiting=false;
      if(saved&&body.isConnected)render(true);
    };
    const showExplanation=()=>{
      if(practice[slot]){practice[slot].peek=true;render(true)}
      else update({op:"peek",slot});
    };
    const selectAnswer=answer=>{
      if(waiting)return;
      if(practice[slot]){
        const q=practice[slot];q.last=answer;
        q.solved=answer===t.checks[slot].answer;render(true);
      }else update({op:"choose",slot,answer});
    };
    const showSlot=i=>{
      if(waiting)return;
      slot=i;render();choices[i].focus({preventScroll:true});
    };
    ["自查","换个情境"].forEach((label,i)=>{
      const b=btn(label,()=>showSlot(i),"ys-chip");
      b.dataset.slot=i;choices.push(b);switcher.append(b);
    });
    const timing=()=>{
      schedule.replaceChildren();
      const s=records();
      if(!this.adapter||!s.quiz[0].solved||Object.keys(s.quiz[1]).length)return;
      const due=s.due,b=btn(due?"取消预约":"约 24 小时后再做",()=>update({op:"schedule",value:!due}),"ys-btn","time");
      const message=due?(due<=this.now()?"时间到了。试着不看例子做换题。":"已约 "+date(due)+"，到时在今日学习提醒。提前作答或看换题解析会取消预约。"):
        "想看看隔天还记不记得？可以先留着第二题。";
      schedule.append(e("p","",message),b);
      if(!slot)schedule.append(btn("现在换题",()=>showSlot(1),"ys-link","next"));
    };
    const render=(move=false)=>{
      const s=records(),q=t.checks[slot],fresh=practice[slot],hist=fresh||s.quiz[slot];
      const complete=!!hist.solved,seen=hist.peek||complete,attempted=hist.last!==undefined;
      choices.forEach((choice,i)=>{
        pressed(choice,i===slot);
        choice.textContent=(i===0?"自查":"换个情境")+(s.quiz[i].solved?" ✓":"");
      });
      body.replaceChildren();
      if(fresh)body.append(meta("正在重练 · 不改动已保存的首次结果"));
      const title=e("h4","",q.prompt);
      const list=e("div","ys-answers");list.setAttribute("role","group");list.setAttribute("aria-label",q.prompt);
      q.options.forEach((option,i)=>{
        const b=btn("",()=>selectAnswer(i),"ys-answer");
        b.append(e("span","ys-letter","ABC"[i]),e("span","",option));
        b.dataset.choice=i;
        if(hist.last===i&&i!==q.answer){
          b.classList.add("ys-wrong");b.append(e("span","ys-result-tag","再想想"));
        }
        if(i===q.answer&&seen){b.classList.add("ys-right");b.append(e("span","ys-result-tag","正确"))}
        if(complete)b.disabled=true;
        list.append(b);
      });
      body.append(title,list);
      const feedback=e("div","ys-feedback");
      feedback.setAttribute("role","status");
      if(complete){
        let result=fresh?"这次重练答对了。":hist.tries>1?"你找到了上次漏掉的地方，订正成功。":
          hist.assisted?"对照解析后，你选对了。":slot===0?"第一次就答对了。":"换了情境，你也答对了。";
        feedback.append(e("strong","",result));
        if(!fresh&&hist.tries>1)feedback.append(e("p","","第一次选 "+("ABC"[hist.first])+"，现在能选出 "+("ABC"[q.answer])+"。"));
      }else if(attempted){
        feedback.classList.add("ys-try");
        feedback.append(e("strong","","这次还差一步，可以换一个选项。"),e("p","",t.pitfall));
      }
      if(seen)feedback.append(e("p","","答案 "+("ABC"[q.answer])+"　"+q.why));
      if(feedback.childElementCount)body.append(feedback);
      const actions=e("div","ys-tools");
      if(!seen)actions.append(btn("直接看解析",showExplanation,"ys-link"));
      if(complete){
        actions.append(btn("重新练这题",()=>{practice[slot]={};render(true)},"ys-btn","reset"));
        if(!slot&&(!this.adapter||Object.keys(s.quiz[1]).length))actions.append(btn("换个情境试试",()=>showSlot(1),"ys-primary","next"));
      }
      if(fresh)actions.append(btn("返回首次记录",()=>{practice[slot]=null;render(true)},"ys-link"));
      body.append(actions);timing();
      if(move){
        const target=feedback.childElementCount?feedback:title;
        target.tabIndex=-1;target.focus({preventScroll:true});
        target.scrollIntoView({block:"nearest"});
      }
    };
    render();return part;
  }
  notes(t){
    const part=this.section("用自己的话记下来","note");
    part.classList.add("ys-notes");
    const area=labelled("textarea","ys-text","我的笔记");
    area.rows=4;area.maxLength=500;area.placeholder="我能讲清……，还想问……";
    area.value=this.drafts.get(t.id)??this.state(t).note;
    const msg=meta("");msg.setAttribute("role","status");
    const store=btn(this.adapter?"保存笔记":"暂存到本页",async()=>{
      if(store.disabled)return;
      const value=area.value;
      store.disabled=true;
      if(await this.change(t,{op:"note",value})){
        if(value===area.value){
          area.value=this.state(t).note;this.drafts.delete(t.id);
          msg.textContent=area.value?(this.adapter?"已保存在个人库":"已暂存，刷新后清除"):"已清空";
        }else sync();
      }else store.disabled=false;
    },"ys-primary");
    const sync=()=>{
      const clean=area.value===this.state(t).note;
      if(clean)this.drafts.delete(t.id);else this.drafts.set(t.id,area.value);
      msg.textContent=(clean?"":"未保存 · ")+area.value.length+" / 500";
      store.disabled=clean;
    };
    area.oninput=sync;sync();
    const row=e("div","ys-row");
    row.append(store,msg);
    part.append(e("p","ys-muted",this.adapter?"只有自己能在个人书架里看到笔记。清空后保存可删除。":
      "只在这页暂存，刷新或关闭会清除。重要笔记请另行复制。"),area,row);
    return part;
  }
  discuss(t,area){
    const part=this.section("问 Dot 或指导老师");
    part.classList.add("ys-discuss");
    const preview=labelled("textarea","ys-text","准备复制给 Dot 或老师的内容");
    preview.readOnly=true;preview.rows=7;
    const include=e("input");include.type="checkbox";
    const label=e("label","ys-check");label.append(include,"附上本课笔记");
    const status=e("span","ys-meta");status.setAttribute("role","status");
    const render=()=>{
      preview.value="我在学"+this.grade(t)+t.subject+"《"+t.title+"》。\n"+t.ask+
        (include.checked&&area.value.trim()?"\n我的想法："+area.value.trim():"")+
        "\n请先听我解释，只给一个小提示，等我回答后再指出具体哪一步有进步，最后换个例子考我。";
      status.textContent="";
    };
    render();include.onchange=render;
    area.addEventListener("input",()=>{if(include.checked)render()});
    const copy=btn("复制提问",async()=>{
      render();
      try{
        await navigator.clipboard.writeText(preview.value);
        status.textContent="已复制，请自行粘贴给对方。";
      }catch{
        preview.focus();preview.select();preview.setSelectionRange(0,preview.value.length);
        status.textContent="文字已选中，请用系统的复制功能。";
      }
    },"ys-btn");
    part.append(e("p","ys-muted","只复制你在下方看到的文字，不会自动发出。"),preview,label,copy,status);
    return part;
  }
  bottom(t){
    const footer=e("div","ys-row ys-bottom");
    footer.append(btn("回到目录",()=>this.home(true),"ys-btn","back"));
    if(this.route){
      const i=this.route.lessons.indexOf(t.id),next=this.route.lessons[i+1],r=this.route.id;
      const label=t.id==="ai6"?"下一课 · "+this.route.title:"下一课";
      if(next)footer.append(btn(label,()=>this.open(next,undefined,r),"ys-primary","next"));
    }
    return footer;
  }
  next(t){
    const part=this.section("接着学","map"),route=this.route;
    const links=new Set();
    const append=(label,key,r)=>{
      if(!key||links.has(key))return;
      links.add(key);part.append(meta(label),this.lessonButton(this.lessons.get(key),r));
    };
    if(route){
      const i=route.lessons.indexOf(t.id);
      const choices=this.paths.get(t.id);
      if(choices.length>1){
        const selector=select("换一条学习路线",choices.map(path=>[path.id,path.title]),route.id,id=>{
          this.route=this.routes.get(id);
          const changed=this.next(t);part.replaceWith(changed);
          this.screen.querySelector(".ys-bottom")?.replaceWith(this.bottom(t));
          changed.querySelector("select")?.focus({preventScroll:true});
          if(!this.adapter&&location.protocol!=="about:")history.replaceState(null,"","#lesson/"+t.id+"/"+id);
        });
        part.append(selector,meta("这条路线的第 "+(i+1)+" / "+route.lessons.length+" 步"));
      }else{
        part.append(e("p","ys-route-caption",route.title+" · "+(i+1)+" / "+route.lessons.length));
      }
      append("路线的上一步",route.lessons[i-1],route.id);
      append("路线的下一步",route.lessons[i+1],route.id);
    }
    append("先补一课",t.back);
    if(!links.size){
      const related=this.data.lessons.filter(k=>k.subject===t.subject&&k.id!==t.id);
      related.sort((a,b)=>Math.abs(a.grade-t.grade)-Math.abs(b.grade-t.grade));
      append("同学科再读一课",related[0]?.id);
    }
    return links.size?part:null;
  }
}
async function load(){
  const local=document.getElementById("shelf-data");
  if(local)return JSON.parse(local.textContent);
  const response=await fetch("shelf-data.json",{credentials:"omit"});
  if(!response.ok)throw new Error("无法读取内置资料，请检查资料文件。");
  return response.json();
}
window.XYShelf={load,create:(root,data,adapter)=>new Library(root,data,adapter)};
const root=document.querySelector("[data-shelf-public]");
if(root)load().then(data=>new Library(root,data)).catch(err=>{
  root.replaceChildren(e("p","ys-alert","资料库打开失败。"+(location.protocol==="file:"?"请从 preview 打开「小小Y自学资料库.html」。":err.message)));
});
})();
