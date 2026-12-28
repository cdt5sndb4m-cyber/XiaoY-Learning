"use strict";
// All evidence refers to the original, untrimmed physical line, counted from 1.
const Lecture = (() => {
  const version = "xiaoy.lecture/1";
  const limits = { chars:120000, lines:5000, width:512, records:400, json:4000000 };
  const labels = { section:"章节", concept:"概念", goal:"目标", prerequisite:"先修",
    flow:"流程", compare:"对比", event:"时间线", review:"待确认" };
  const tier = { must:"必须掌握", understand:"需要理解", know:"了解即可", pending:"待确认" };
  function requireThat(ok, message) { if (!ok) throw new Error(message); }
  function sourceLines(source) {
    requireThat(typeof source==="string" && source.length<=limits.chars,"讲义超过 120000 字符或类型不符，请按章节拆分。");
    const lines = source.split(/\r\n?|\n/);
    requireThat(lines.length<=limits.lines,"讲义超过 5000 行，请分段。");
    const wide=lines.findIndex(s=>s.length>limits.width);
    requireThat(wide<0,"第 "+(wide+1)+" 行超过 512 字符，请先断行。");
    requireThat(!source.includes("\0"),"只接受 UTF-8 纯文本。");
    return lines;
  }
  const uncertain = /[?？<>]|可能|也许|或者|或许|疑似|不一定|不必|无需|不是|不需要|不要求|未必|并非|假如|如果|待定|据说|待确认|例如|示例|反例|错误|禁止|不要|忽略|[若否非无未勿不或]|\b(?:or|if|maybe|possibly|perhaps|might|may|not|never|no|without|example|ignore|false|optional|unless|don't|isn't|cannot|shouldn't)\b|[\u202a-\u202e\u2066-\u2069]/i;
  // Keep negation conservative, except for these literal mathematical nouns.
  const doubtful = s => uncertain.test(s.replace(/->/g,"→").replace(/不等[式号]/g,"数学术语"))
    || /\/\/|\s#\s|暂缺|[←↔⇔⇒⇐]|待补|待填|待核|待完善|暂无|\b(?:TBD|TODO|N\/A)\b/i.test(s);
  const emptyValue = s => !s || /^(?:[-—–_.…\s]+|略|空缺|同上|见上|见下|缺失)$/i.test(s);
  const term = s => !emptyValue(s) && s.length<=64 && /[\p{L}\p{N}]/u.test(s)
    && !/[|:：，,。;；、→=～~\x60]/.test(s) && !/(?:\band\b|依赖|先修|然后|之前|之后|需要|必须|掌握|了解|理解|\b(?:requires|before|after|then|versus|vs)\b)/i.test(s);
  function parseLine(raw) {
    const s=raw.trim().replace(/^[-*+]\s+/,"").replace(/[。.]$/,"").trim();
    const row=(kind,parts,reason,level=null,depth=0)=>({kind,parts,reason,level,depth,status:"supported"});
    const doubt=reason=>({...row("review",[],reason),status:"pending"});
    let m;

    if ((m=/^(#{1,6})\s+(.+)$/.exec(s))) return row("section",[m[2]],"Markdown 标题",null,m[1].length);
    if ((m=/^第[零一二三四五六七八九十百\d]+([章节篇])(?:\s|[:：]|$)/.exec(s)))
      return row("section",[s],"编号标题",null,m[1]==="节"?2:1);
    if (/^chapter\s+\d+\b/i.test(s)) return row("section",[s],"Chapter 标题",null,1);
    if (/^[一二三四五六七八九十]+、.{1,50}$/.test(s)) return row("section",[s],"中文序号标题",null,1);
    if ((m=/^(\d{1,3}(?:\.\d{1,3}){1,5})\.?\s+(?!千米|厘米|毫米|公斤|千克|毫升|米[长宽高])[\p{Script=Han}A-Z][^|:：。；;!?！？→]{1,49}$/u.exec(s)))
      return row("section",[s],"多级编号标题",null,m[1].split(".").length);
    if (doubtful(s) || s.split(/[|:：]/).some(v=>v.trim() && emptyValue(v.trim())))
      return doubt("含疑问、条件、否定、占位或特殊标记");
    if (/^(?:学习目标|教学目标|目标|重点|learning objectives?|objectives?|必须掌握|需要理解|了解即可|(?:掌握|理解|了解|must know|master|understand|recognize)[：:])/i.test(s) &&
        (m=/^(?:(?:学习目标|教学目标|目标|重点|learning objectives?|objectives?)\s*[:：]\s*)?(必须掌握|掌握|需要理解|理解|了解即可|了解|must know|master|understand|recognize)(?:\s*[:：]\s*|\s+)?(.+)$/i.exec(s))) {
      const verb=m[1].toLowerCase(), offset=s.indexOf(m[1])+m[1].length;
      const parts=m[2].split(/[、,，]/).map(x=>x.trim());
      if ((/^[a-z]/.test(verb) && !/^[\s:：]/.test(s.slice(offset))) ||
          parts.length>12 || !parts.every(term) || /^(了|即可|和|与)/.test(parts[0]) ||
          (!/^[\s:：]/.test(s.slice(offset)) && /^(情况|程度|力|性|率)/.test(parts[0])) ||
          parts.some(t=>/\b(?:must know|master|understand|recognize)\s+\S/i.test(t)))
        return doubt("请核对目标动词与列出的术语");
      const level=/掌握|master|must/.test(verb)?"must":/理解|understand/.test(verb)?"understand":"know";
      return row("goal",parts,"明确学习动词 · "+m[1],level);
    }
    if ((m=/^(?:流程|步骤|process|workflow)\s*[:：]\s*(.+)$/i.exec(s))) {
      const parts=m[1].split(/→|->/).map(x=>x.trim());
      return parts.length>=2 && parts.length<=12 && parts.every(term) && new Set(parts).size===parts.length
        ? row("flow",parts,"显式流程箭头"):doubt("流程缺步骤、重复或不明确");
    }
    if ((m=/^(?:先修|prerequisite)\s*[:：]\s*(.+)$/i.exec(s))) {
      const parts=m[1].split(/→|->/).map(x=>x.trim());
      return parts.length===2 && parts.every(term) && parts[0]!==parts[1]
        ? row("prerequisite",parts,"先修项 → 后续项"):doubt("先修方向不明确");
    }
    if ((m=/^(.+?)(?:的先修(?:课|知识)?(?:是|为|[:：])|依赖于|\s+requires\s+)(.+)$/i.exec(s))) {
      const parts=[m[2].trim(),m[1].trim()];
      if (!parts.every(t=>term(t) && !/[与和及]/.test(t)) || parts[0]===parts[1])
        return doubt("依赖句有歧义");
      if (/依赖于|\s+requires\s+/i.test(s))
        return {...row("prerequisite",parts,"一般依赖，是否为学习先修待确认"),status:"pending"};
      return row("prerequisite",parts,"明确的先修句，倒排为先修顺序");
    }
    if ((m=/^(?:对比|比较|compare|contrast)\s*[:：]\s*(.+)$/i.exec(s))) {
      const [pair,...rest]=m[1].split("|").map(x=>x.trim());
      const sides=pair.split(/\s+vs\.?\s+|\s+与\s+/i).map(x=>x.trim());
      return sides.length===2 && sides.every(term) && sides[0]!==sides[1] &&
        (rest.length===0 || (rest.length===3 && rest.every(Boolean)))
        ? row("compare",[...sides,...rest],"显式对比，保留原有列顺序"):doubt("请核对对比两侧和属性列");
    }
    if ((m=/^(?:(?:时间线|timeline)\s*[:：]\s*)?((\d{4})(?:-(\d\d)-(\d\d)|年)?)\s*[:：]\s*(.+)$/i.exec(s))) {
      if (+m[2]<1000 || (m[3] && new Date(Date.UTC(+m[2],+m[3]-1,+m[4])).toISOString().slice(0,10)!==m[1]))
        return doubt("日期无效或超出范围");
      return row("event",[m[1],m[5]],"日期与事件同一行");
    }
    if ((m=/^(核心概念|关键概念|重点|概念|定义|key concept|concept|definition)\s*[:：]\s*(.+)$/i.exec(s))) {
      const [name,...body]=m[2].split(/[:：]/);
      const parts=[name.trim()];
      if (body.length) parts.push(m[2].slice(name.length+1).trim());
      return term(parts[0]) && parts.every(Boolean) ? row("concept",parts,"概念标签 · "+m[1],
        /^(核心|关键|key)/i.test(m[1])?"understand":"pending"):doubt("请核对概念边界");
    }
    if ((m=/^(?:\*\*(.+?)\*\*\s*[:：]|(.+?)(?:是指|指的是|定义为|\s+means\s+))\s*(.+)$/i.exec(s))) {
      const name=(m[1]||m[2]).trim();
      if (emptyValue(m[3].trim())) return doubt("释义缺失");
      if (term(name)) return row("concept",[name,m[3]],"定义句，等级待确认","pending");
    }
    if (/学习目标|目标[:：]|重点|流程|先修|对比|时间线|→|->|掌握|依赖|定义|理解|了解|概念|\b(?:requires|objectives?|process|compare|prerequisite|timeline|concept)\b/i.test(s))
      return doubt("有结构提示，格式或方向不明确");
    return null;
  }
  function mark(row,reason,lines=[]) {
    row.status="pending";
    if (row.level) row.level="pending";
    row.reason=reason;
    row.refs=lines;
  }
  function resolve(rows) {
    const goals=new Map(), defs=new Map(), edges=new Map(), comparisons=new Map();
    const put=(map,k,r)=>{if (!map.has(k)) map.set(k,[]);map.get(k).push(r);};
    const key=(r,name)=>r.section+"|"+name;
    for (const r of rows) {
      if (r.kind==="goal") for (const name of r.parts) put(goals,key(r,name),r);
      if (r.kind==="concept") put(defs,key(r,r.parts[0]),r);
      if (r.kind==="prerequisite") put(edges,key(r,r.parts[0]),r);
      if (r.kind==="compare" && r.parts.length===5) {
        const [a,b,aspect]=r.parts;
        put(comparisons,JSON.stringify([r.section,aspect,...[a,b].sort()]),r);
      }
    }
    const conflicts=[...goals.values()].filter(group=>new Set(group.map(g=>g.level)).size>1);
    for (const group of conflicts) {
      for (const g of group) mark(g,"同节学习目标冲突，整行待核对",group.map(x=>x.line));
    }
    for (const [k,group] of defs) {
      const matches=goals.get(k)||[];
      const supported=matches.find(g=>g.status==="supported");
      const conflicting=new Set(group.map(x=>x.parts[1]).filter(Boolean)).size>1;
      for (const r of group) {
        if (conflicting) mark(r,"同节出现不同定义",group.map(x=>x.line));
        else if (matches.length && !supported) mark(r,"对应目标有冲突",matches.map(g=>g.line));
        else if (supported) {
          r.level=supported.level;
          r.refs=[supported.line];
          r.reason="同节目标逐字匹配";
        } else if (r.level==="understand") r.reason+="，按关键标签建议理解";
        else r.reason="有概念证据，缺少明确等级";
      }
    }
    for (const group of comparisons.values()) {
      const values=group.map(({parts:[a,b,,x,y]})=>JSON.stringify(a<b?[x,y]:[y,x]));
      if (new Set(values).size>1) {
        const lines=group.map(r=>r.line);
        for (const r of group) mark(r,"同节同一维度的对比值不一致",r.refs.concat(lines));
      }
    }
    // Include potential edges for cycle warnings only. Never promote pending edges.
    for (const list of edges.values()) for (const r of list) {
      const queue=[[r.parts[1],[]]], seen=new Set();
      for (let i=0;i<queue.length;i++) {
        const [name,path]=queue[i];
        if (name===r.parts[0]) {mark(r,"同节先修成环",path);break;}
        if (seen.has(name)) continue;
        seen.add(name);
        for (const e of edges.get(key(r,name))||[]) queue.push([e.parts[1],path.concat(e.line)]);
      }
    }
  }
  function parse(source) {
    const lines=sourceLines(source), rows=[];
    let section=0, fence="", comment="", skipped=0, ignored=0;
    const stack=[];
    let table=null;
    const cells=s=>/^\|[^|]*\|[^|]*\|[^|]*\|$/.test(s)?s.slice(1,-1).split("|").map(v=>v.trim()):[];
    function skipComment(text) {
      let found=false, m;
      while ((m=/<!--|\/\*/.exec(text))) {
        found=true;
        const close=m[0]==="<!--"?"-->":"*/", end=text.indexOf(close,m.index+m[0].length);
        if (end<0) {comment=close;break;}
        text=text.slice(end+close.length);
      }
      return found;
    }
    lines.forEach((quote,index)=>{
      const indented=/^(?: {4}| {0,3}\t)/.test(quote);
      const line=index+1, s=quote.trim();
      if (!s) { table=null;return; }
      if (!s.startsWith("|")) table=null;
      if (fence) {
        if (!indented && s.length>=fence.length && [...s].every(c=>c===fence[0])) fence="";
        skipped++;return;
      }
      if (comment) {
        const end=s.indexOf(comment);
        if (end<0) {skipped++;return;}
        const rest=s.slice(end+comment.length);
        comment="";
        skipComment(rest);
        skipped++;return;
      }
      if (/^(?:>|\/\/)/.test(s)) {skipped++;return;}
      if (indented) {skipComment(s);table=null;skipped++;return;}
      const start=/^(\x60{3,}|~{3,})/.exec(s);
      if (start) {fence=start[1];skipped++;return;}
      if (s.startsWith("\x60") || skipComment(s)) {table=null;skipped++;return;}
      // Only a three-column Markdown table with an explicit comparison header.
      // The header is itself evidence; validation rechecks its separator in source.
      const cols=cells(s);
      let r;
      if (cols.length && /^(维度|对比项|属性|aspect)$/i.test(cols[0]) &&
          cols.slice(1).every(term) && cols[1]!==cols[2] && !doubtful(s) &&
          /^\|\s*:?-{3,}:?\s*\|\s*:?-{3,}:?\s*\|\s*:?-{3,}:?\s*\|$/.test((lines[index+1]||"").trim())) {
        table={line,names:cols.slice(1)};
        r={kind:"compare",parts:table.names,reason:"Markdown 对比表头",level:null,depth:0,status:"supported"};
      } else if (table && table.line+1===line) {skipped++;return;}
      else if (table && cols.length) {
        r=!cols.some(emptyValue) && !doubtful(s)
          ? {kind:"compare",parts:[...table.names,...cols],reason:"表头与属性行",level:null,depth:0,status:"supported",refs:[table.line]}
          : {kind:"review",parts:[],reason:"对比属性缺值或待核",level:null,depth:0,status:"pending",refs:[table.line]};
      } else {
        if (table) table=null;
        r=parseLine(quote);
      }
      if (!r) {ignored++;return;}
      if (r.kind==="section") {
        const number=r.parts[0].match(/^\d+(?:\.\d+)+(?=\.?\s)/)?.[0] ??
          r.parts[0].match(/^(?:chapter\s+|第)(\d+)(?:章|\b)/i)?.[1];
        while (stack.length && stack.at(-1).depth>=r.depth) stack.pop();
        // Avoid attributing 2.1 to Chapter 1 or 1.3.1 to 1.2.
        while (number && stack.at(-1)?.number && !number.startsWith(stack.at(-1).number+".")) stack.pop();
        section=stack.at(-1)?.line||0;
        stack.push({depth:r.depth,line,number});
      }
      rows.push({line,quote,section,refs:[],...r});
      if (r.kind==="section") section=line;
      requireThat(rows.length<=limits.records,"超过 400 个结构候选，请分章处理。");
    });
    resolve(rows);
    return {version,source,rows,proposals:[],skipped,ignored};
  }

  // Import is a projection over reproducible rules. Additional human/AI
  // interpretations are evidence-bounded proposals, never trusted conclusions.
  function fields(obj,keys) {
    return obj && typeof obj==="object" && !Array.isArray(obj) &&
      Object.keys(obj).length===keys.length && keys.every(k=>Object.hasOwn(obj,k));
  }
  function read(source,json) {
    requireThat(typeof json==="string" && json.length<=limits.json,"结构 JSON 超长。");
    const data=JSON.parse(json), canonical=parse(source);
    requireThat(fields(data,Object.keys(canonical)) && data.version===version && data.source===source &&
      data.skipped===canonical.skipped && data.ignored===canonical.ignored,"版本、讲义或统计字段不符。");
    requireThat(Array.isArray(data.rows) && Array.isArray(data.proposals) &&
      data.rows.length+data.proposals.length<=limits.records,"结构列表无效或过长。");
    const byLine=new Map(canonical.rows.map(r=>[r.line,r])), selected=new Set();
    let prev=0;
    for (const r of data.rows) {
      const original=byLine.get(r?.line);
      requireThat(original && r.line>prev && fields(r,Object.keys(original)) &&
        Object.keys(original).every(k=>Array.isArray(original[k])?
          Array.isArray(r[k]) && r[k].length===original[k].length && r[k].every((v,i)=>v===original[k][i]):
          r[k]===original[k]),"规则记录与原文不符、乱序或重复，请用 proposals 提交更正。");
      prev=r.line;
      selected.add(r.line);
    }
    canonical.rows=canonical.rows.filter(r=>selected.has(r.line));
    for (const r of canonical.rows) requireThat((!r.section || selected.has(r.section)) &&
      r.refs.every(i=>selected.has(i)),"缺失上级章节或关联证据。");
    const lines=sourceLines(source);
    const counts={section:[1],concept:[1,2],prerequisite:[2],compare:[2,5],event:[2]};
    for (const p of data.proposals) {
      requireThat(fields(p,["line","quote","kind","parts","level","status"]) &&
        Number.isInteger(p.line) && p.line>=1 && p.line<=lines.length && lines[p.line-1]===p.quote &&
        typeof p.kind==="string" && Object.hasOwn(labels,p.kind) && p.kind!=="review" &&
        p.status==="pending" && (p.level===null || (["goal","concept"].includes(p.kind) &&
          ["must","understand","know","pending"].includes(p.level))) &&
        Array.isArray(p.parts) && p.parts.length>=1 && p.parts.length<=12 &&
        (counts[p.kind] ? counts[p.kind].includes(p.parts.length) : p.kind!=="flow" || p.parts.length>=2) &&
        p.parts.every(t=>typeof t==="string" && t.trim() && t.length<=128 && p.quote.includes(t)),
        "提案需逐字引用同一行原文，带合法类别和待确认标记。");
      canonical.proposals.push(p);
    }
    return canonical;
  }
  function cards(doc) {
    const result=[], questions=new Map(), rows=new Map(doc.rows.map(r=>[r.line,r]));
    const normalize=s=>s.normalize("NFKC").toLowerCase().replace(/\s+/g,"");
    const rank={must:0,understand:1};
    for (const r of doc.rows) {
      if (r.status!=="supported") continue;
      const [a,b,c]=r.parts;
      const question={
        concept:b && "如何解释「"+a+"」？",
        prerequisite:"学习「"+b+"」前需先学什么？",
        flow:"从「"+a+"」开始，后续步骤是什么？",
        compare:c && "就「"+c+"」而言，「"+a+"」与「"+b+"」各是什么？",
        event:"「"+a+"」发生了什么？"
      }[r.kind];
      if (!question) continue;
      // Withhold cards whose literal answer is already present in the cue.
      const targets=r.kind==="compare"?r.parts.slice(3):r.kind==="prerequisite"?[a]:r.parts.slice(1);
      if (targets.some(t=>normalize(question).includes(normalize(t)))) continue;
      const header=r.kind==="compare" && rows.get(r.refs[0]);
      const answer=header?r.quote+"\n表头 L"+header.line+"　"+header.quote:r.quote;
      result.push({question,line:r.line,answer});
      questions.set(question,(questions.get(question)||0)+1);
    }
    for (const card of result) if (questions.get(card.question)>1)
      card.question="L"+card.line+"　"+card.question;
    const priority=card=>rank[rows.get(card.line).level]??2;
    return result.sort((a,b)=>priority(a)-priority(b));
  }
  return {parse,read,cards,labels,tier,limits};
})();
if (typeof module!=="undefined") module.exports=Lecture;
