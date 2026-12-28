"""Delayed explanations of the learner's own question, separate from scored reviews."""
import json

DAY=86400
SCHEMA="""
CREATE TABLE IF NOT EXISTS guide_recall(
 attempt_id TEXT NOT NULL REFERENCES guide_inquiry(attempt_id) ON DELETE CASCADE,
 round INTEGER NOT NULL, revision INTEGER NOT NULL, anchor INTEGER NOT NULL, due_at INTEGER NOT NULL,
 basis TEXT NOT NULL, peeked INTEGER, answer TEXT NOT NULL DEFAULT '', support TEXT,
 submitted INTEGER, reviewer TEXT, outcome TEXT, detail TEXT, correction TEXT,
 checked INTEGER, days INTEGER,
 PRIMARY KEY(attempt_id,round)
);
"""
SUPPORT=("独立解释","得到帮助","暂时想不起","看过上次记录")
OUTCOMES=("条件和理由都讲清了","漏了关键条件","理由还不清楚","还需要示范")
REVIEWERS=("自己","Dot","指导老师")


def latest(c,aid):
    r=c.execute("SELECT * FROM guide_recall WHERE attempt_id=? ORDER BY round DESC LIMIT 1",(aid,)).fetchone()
    return dict(r) if r else None


def state(r,now):
    if not r or not r["round"]:return "unplanned"
    if r["checked"] is not None:return "done"
    if r["submitted"] is not None:return "check"
    return "due" if now>=r["due_at"] else "waiting"


def dashboard(c,now):
    return dict(c.execute("""SELECT count(*) AS total,
      count(*) FILTER(WHERE r.round IS NULL) AS unplanned,
      count(*) FILTER(WHERE r.submitted IS NULL AND r.due_at<=?) AS due,
      count(*) FILTER(WHERE r.submitted IS NOT NULL AND r.checked IS NULL) AS checks,
      min(r.due_at) FILTER(WHERE r.submitted IS NULL AND r.due_at>?) AS upcoming
      FROM guide_inquiry i LEFT JOIN guide_recall r ON r.attempt_id=i.attempt_id AND
      r.round=(SELECT max(round) FROM guide_recall WHERE attempt_id=i.attempt_id)
      WHERE i.stage='reviewed'""",(now,now)).fetchone())


def menu(c,now):
    rows=c.execute("""SELECT i.attempt_id, substr(i.question,1,48) AS label,
      json_extract(a.snapshot,'$[0].skill') AS skill, r.round,r.due_at,r.submitted,r.checked
      FROM guide_inquiry i JOIN attempt a ON a.id=i.attempt_id
      LEFT JOIN guide_recall r ON r.attempt_id=i.attempt_id AND
      r.round=(SELECT max(round) FROM guide_recall WHERE attempt_id=i.attempt_id)
      WHERE i.stage='reviewed' ORDER BY i.rowid DESC""")
    order={"due":0,"check":1,"unplanned":2,"waiting":3,"done":4}
    items=[dict(row)|{"state":state(row,now)} for row in rows]
    return sorted(items,key=lambda x:(order[x["state"]],x["due_at"] or 0))


def insert(c,aid,n,now,days,basis):
    c.execute("""INSERT INTO guide_recall(attempt_id,round,revision,anchor,due_at,basis)
                 VALUES(?,?,1,?,?,?)""",(aid,n,now,now+days*DAY,json.dumps(basis,ensure_ascii=False)))


def schedule_review(c,row,now,origin="复盘"):
    """Before the first response an actual change to the review restarts its clock."""
    aid=row["attempt_id"]
    old=latest(c,aid)
    if old and (old["round"]>1 or old["submitted"] is not None):return
    if old and old["answer"]:
        raise ValueError("这条追问有再讲草稿，请先提交解释，再修改原复盘。")
    basis=dict(statement=row["takeaway"],feedback=row["feedback"],reviewer=row["reviewer"],
               criterion=row["criterion"],origin=origin)
    if old:
        c.execute("""UPDATE guide_recall SET anchor=?,due_at=?,revision=revision+1,peeked=NULL,basis=?
                     WHERE attempt_id=? AND round=1""",(now,now+DAY,json.dumps(basis,ensure_ascii=False),aid))
    else:insert(c,aid,1,now,1,basis)


def protect(c,row,now):
    """The ordinary inquiry view also keeps the previous explanation folded until a choice is made."""
    if not row or row["stage"]!="reviewed":return row
    r=latest(c,row["attempt_id"])
    if state(r,now)=="due" and r["peeked"] is None:
        return dict(stage="recall",attempt_id=row["attempt_id"],question=row["question"])
    return row


def proof(row):
    data=dict(row)
    data["basis"]=json.loads(data["basis"])
    data["gap"]=data["submitted"]-data["anchor"]
    return data


def view(c,aid,now):
    items=menu(c,now)
    if aid is None and items:aid=items[0]["attempt_id"]
    selected=next((x for x in items if x["attempt_id"]==aid),None)
    if not selected:raise ValueError("请先完成本人的追问复盘。")
    q=c.execute("SELECT question,revision FROM guide_inquiry WHERE attempt_id=?",(aid,)).fetchone()
    r=latest(c,aid)
    out=dict(attempt_id=aid,question=q["question"],skill=selected["skill"],now=now,menu=items,
             state=selected["state"],round=0,revision=q["revision"])
    if not r:return out
    out.update({k:r[k] for k in ("round","revision","anchor","due_at","peeked")})
    if out["state"]=="due":
        out["draft"]=r["answer"]
        out["draft_support"]=r["support"]
        if r["peeked"] is not None:out["basis"]=json.loads(r["basis"])
        return out
    # No earlier response, criterion, model text or feedback is sent in a blind retell.
    out["history"]=[proof(x) for x in c.execute("""SELECT * FROM guide_recall
        WHERE attempt_id=? AND submitted IS NOT NULL ORDER BY round DESC""",(aid,))]
    links={n:("submitted" if submitted else "draft") for n,submitted in c.execute("""
       SELECT t.round,a.result IS NOT NULL FROM recall_trial t JOIN attempt a ON a.id=t.attempt_id
       WHERE t.source_id=?""",(aid,))}
    for entry in out["history"]:
        if entry["round"] in links:entry["trial"]=links[entry["round"]]
    return out


def expect(ok,message="请按当前步骤填写再讲记录。"):
    if not ok:raise ValueError(message)


def valid(v,limit):
    return isinstance(v,str) and bool(v.strip()) and "\0" not in v and len(v)<=limit


def fields(p):
    action=p.get("action")
    required={"plan":(),"resume":("days",),"peek":(),"draft":("answer",),"submit":("answer","support"),
              "check":("reviewer","outcome","detail","correction","days")}
    expect(isinstance(action,str) and action in required)
    keys=required[action]
    if action=="draft" and "support" in p:
        expect(p["support"] in SUPPORT or p["support"] is None,"请选择本次使用的帮助。")
        keys=("answer","support")
    expect(set(p)=={"attempt_id","action","round","revision",*keys})
    expect(valid(p["attempt_id"],80) and type(p["revision"]) is int and p["revision"]>0
           and type(p["round"]) is int and p["round"]>=0)
    if action=="submit":
        expect(p["support"] in SUPPORT,"请选择本次使用的帮助。")
    if "answer" in keys:
        expect(valid(p["answer"],1600) or (action=="submit" and p["support"]=="暂时想不起" and p["answer"]==""),
               "请用自己的话写出依据，最多 1600 字。完全想不起时，可选「暂时想不起」。")
    if action=="resume":
        expect(type(p["days"]) is int and p["days"] in (1,3,7))
    if action=="check":
        expect(p["reviewer"] in REVIEWERS and p["outcome"] in OUTCOMES
               and type(p["days"]) is int and p["days"] in (0,1,3,7)
               and valid(p["detail"],800) and valid(p["correction"],1600),
               "请记录核对来源、结论、具体依据、补充后的说法和下次安排。")
    return keys


def save(c,p,now,conflict):
    keys=fields(p)
    aid,n,rev,action=p["attempt_id"],p["round"],p["revision"],p["action"]
    q=c.execute("SELECT * FROM guide_inquiry WHERE attempt_id=? AND stage='reviewed'",(aid,)).fetchone()
    expect(q,"请先完成本人的追问复盘。")
    r=latest(c,aid)
    stale="另一页面已更新记录，请先复制未保存的文字，再重新打开。"
    if action=="plan":
        expect(n==0)
        if rev!=q["revision"]:raise conflict(stale)
        if not r:
            # Older inquiries have no trustworthy date. Start at the explicit request.
            schedule_review(c,q,now,"开始计时")
        return view(c,aid,now)
    expect(r is not None and n>0)
    prior=r if r["round"]==n else c.execute(
        "SELECT * FROM guide_recall WHERE attempt_id=? AND round=?",(aid,n)).fetchone()
    if action=="resume":
        if r["round"]==n+1 and prior and rev==prior["revision"] and prior["days"]==0:
            if r["due_at"]-r["anchor"]==p["days"]*DAY:return view(c,aid,now)
        if n!=r["round"] or rev!=r["revision"]:raise conflict(stale)
        expect(state(r,now)=="done" and now>=r["checked"],"请先核对本轮解释。")
        basis=dict(statement=r["correction"],feedback=r["detail"],reviewer=r["reviewer"],
                   criterion=json.loads(r["basis"])["criterion"],origin="重新计时")
        insert(c,aid,n+1,now,p["days"],basis)
        return view(c,aid,now)
    if prior and rev+1==prior["revision"] and all(prior[k]==p[k] for k in keys):
        repeated=(action=="check" and prior["checked"] is not None or
                  action=="submit" and prior["submitted"] is not None or
                  action=="draft" and prior["submitted"] is None or
                  action=="peek" and prior["peeked"] is not None)
        if repeated:return view(c,aid,now)
    if n!=r["round"] or rev!=r["revision"]:raise conflict(stale)
    where=(aid,n)
    if action=="check":
        expect(state(r,now)=="check" and now>=r["submitted"],"请先提交本次解释，并核对电脑时间。")
        if r["support"]=="暂时想不起":
            expect(p["outcome"]!=OUTCOMES[0],"想不起时请先找出需要补充的一步。")
        c.execute("""UPDATE guide_recall SET revision=revision+1,reviewer=:reviewer,outcome=:outcome,
          detail=:detail,correction=:correction,days=:days,checked=:now
          WHERE attempt_id=:attempt_id AND round=:round""",p|{"now":now})
        if p["days"]:
            basis=dict(statement=p["correction"],feedback=p["detail"],reviewer=p["reviewer"],
                       criterion=json.loads(r["basis"])["criterion"],origin="上次核对")
            insert(c,aid,n+1,now,p["days"],basis)
    else:
        expect(state(r,now)=="due","尚未到时间，或本次解释已经提交。")
        if action=="peek":
            if r["peeked"] is None:
                c.execute("UPDATE guide_recall SET revision=revision+1,support='看过上次记录',peeked=? WHERE attempt_id=? AND round=?",(now,*where))
        elif action=="draft":
            support=p.get("support",r["support"])
            if r["peeked"] is not None:
                expect(support in ("看过上次记录","暂时想不起"),"请保留上次回看的记录。")
            c.execute("UPDATE guide_recall SET revision=revision+1,answer=?,support=? WHERE attempt_id=? AND round=?",
                      (p["answer"],support,*where))
        else:
            if r["peeked"] is not None:
                expect(now>=r["peeked"] and p["support"] in ("看过上次记录","暂时想不起"),
                       "这次打开过上次记录，不能再记为独立解释。")
            c.execute("""UPDATE guide_recall SET revision=revision+1,submitted=?,answer=?,support=?
                         WHERE attempt_id=? AND round=?""",(now,p["answer"],p["support"],*where))
    return view(c,aid,now)
