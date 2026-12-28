"""One optional coaching cue. Freeze the current draft before returning any cue."""
import json
import time

import 学习反馈 as learning
from 学习周报 import state

SCHEMA="""
CREATE TABLE IF NOT EXISTS guide_hint(
 attempt_id TEXT PRIMARY KEY REFERENCES guidance(attempt_id) ON DELETE CASCADE,
 draft_revision INTEGER NOT NULL, requested_ns INTEGER NOT NULL,
 response TEXT NOT NULL, reasoning TEXT NOT NULL, level TEXT NOT NULL, cue TEXT NOT NULL
);
"""

# Process questions only. Do not build a hint from an answer, rubric or explanation.
STRATEGIES={
 ("方格实验","整格数"):"画出纸片的边缘，逐格标上“露出一角”和“没有露出”。再看题目要数的是什么。",
 ("基础英语","大小写"):"想象字母表中上下两行的字母。找到题目给出的字母，看看同一列的另一行。",
 ("基础英语","字母顺序"):"从你熟悉的位置开始念一小段字母表，停在题目提到的字母，留意它的邻居。",
 ("基础英语","常用词"):"想象刚见到同学的那一刻。把每个词放进对话，听听它适不适合用来开场。",
 ("基础数学","加法"):"用两组小圆点表示题里的数量。给每个点一个记号，看看有没有漏数或重复。",
 ("基础数学","减法"):"用小圆点画出最初的数量，给发生变化的那一部分做记号。题目问的是哪一部分？",
 ("基础数学","比较大小"):"在一条从小到大排列的数线上找到两个数，再核对题目陈述的方向。",
 ("逻辑与表达","解释思路"):"回想一次亲身经历。先说你做了什么，再说你怎样知道这一步有用。",
 ("逻辑与表达","找不同"):"先给题目中的类别定一条判断规则，再逐个用同一条规则检查。",
 ("学习方法","主动回忆"):"逐个想象自己在做这个动作。需要自己从记忆里找出什么内容？",
 ("学习方法","学习复盘"):"把学习开始时的目标和结束时能做出来的事并排写下，再找一个差距。",
 ("数据分析入门","数据质量"):"把自己当成记录员。对每一类记录，你能确定发生了什么，还有什么不能确定？",
 ("数据分析入门","平均值"):"把几天的量想成几堆积木。总数不变，要让每一堆一样高，先想怎么重新分配。",
 ("英语起步 · 读懂两个人的自我介绍","I 和 you 的指代"):"画两个对话框，给正在说话的人画一支箭头，再找听话的人。",
 ("英语起步 · 读懂两个人的自我介绍","I am 与 You are 的搭配"):"先遮住名字，读一遍句子开头。换一个说话人，再检查搭配。",
 ("英语起步 · 读懂两个人的自我介绍","换人后的短句含义"):"给每句话标上说话人，换人时重新检查每个代词指向谁。",
 ("数学起步 · 从十个一到跨过十","十个一和一个十"):"把成捆的小棒和单独的小棒分开记，再想想各自表示多少。",
 ("数学起步 · 从十个一到跨过十","补到十"):"画一排十个空格，先填上已有的数量，再检查留下的空位。",
 ("数学起步 · 从十个一到跨过十","凑十加法"):"把第二堆分成移走和留下的两部分，看看第一堆怎样能凑成整十。",
 ("专业通用 · 做一次可核对的交接","交接动作与验收条件"):"站在接手人的位置，找出要做的事、截止时间和可以核对的交付物。",
 ("AI 素养 · 核对一段自动摘要","摘要与原文的对应"):"把摘要里的数量、动作和语气词标出来，逐个在原文里找依据。"
}
GENERAL="用自己的话说出题目要求，找出一个能改变判断的条件。你会把它用在哪一步？"
LIGHT="先别回看上次的解法。用一句话说出你需要检查的关键条件，再自己试一遍。"


def snapshot(c,aid):
    row=c.execute("SELECT * FROM guide_hint WHERE attempt_id=?",(aid,)).fetchone()
    if not row:return None
    return dict(response=json.loads(row["response"]),reasoning=row["reasoning"],level=row["level"],
                cue=row["cue"],revision=row["draft_revision"],requested=row["requested_ns"]//10**9)


def requested(c,aid):
    return bool(c.execute("SELECT 1 FROM guide_hint WHERE attempt_id=?",(aid,)).fetchone())


def lighten(c,g):
    """Only fade after a successful, assisted answer in the explicit source paper."""
    if not g["source_id"]:return False
    source=c.execute("""SELECT a.result,h.attempt_id,f.support FROM attempt a
        LEFT JOIN guide_hint h ON h.attempt_id=a.id LEFT JOIN guide_reflection f ON f.attempt_id=a.id
        WHERE a.id=?""",(g["source_id"],)).fetchone()
    if not source or not source[0] or not (source[1] or source[2] in ("看过提示","对照示范")):return False
    key=(g["source_question"],g["source_version"])
    return any(learning.key(q)==key and learning.actual(q) and state(q)=="correct"
               for q in json.loads(source[0])["items"])


def reveal(c,p,conflict):
    if (set(p)!={"attempt_id","revision"} or not isinstance(p["attempt_id"],str)
        or type(p["revision"]) is not int or p["revision"]<0):
        raise ValueError("请从当前指导练习请求提示。")
    aid=p["attempt_id"]
    draft=c.execute("""SELECT g.*,d.answers,d.revision,a.snapshot FROM guidance g
        JOIN practice_draft d ON d.attempt_id=g.attempt_id JOIN attempt a ON a.id=g.attempt_id
        WHERE a.id=? AND a.result IS NULL AND a.mode!='exam' AND a.deadline IS NULL AND d.total=1""",(aid,)).fetchone()
    if not draft:raise ValueError("只能在未交卷的单题指导练习中请求提示。")
    rev=draft["revision"]
    old=snapshot(c,aid)
    # A lost response can be retried only while no subsequent edit has occurred.
    if p["revision"]!=rev and not (old and old["revision"]==p["revision"]==rev-1):
        raise conflict("练习已在另一页更新。请保留文字并重新载入，再查看提示。")
    if old:return {"revision":rev,"hint":old}
    q=json.loads(draft["snapshot"])[0]
    answer=json.loads(draft["answers"]).get(q["id"])
    if not learning.actual({"response":answer}) and not draft["reasoning"].strip():
        raise ValueError("先试着作答，或在判断依据里写下你已经想到的一步。")
    light=lighten(c,draft)
    cue=LIGHT if light else STRATEGIES.get((q["course"],q["skill"]),GENERAL)
    level="light" if light else "step"
    if draft["step"]=="method":
        row=c.execute("SELECT method FROM method_round WHERE attempt_id=?",(aid,)).fetchone()
        if not row:raise ValueError("请重新打开本轮练习。")
        level,cue="method",row[0]
    now=time.time_ns()
    c.execute("INSERT INTO guide_hint VALUES(?,?,?,?,?,?,?)",
        (aid,rev,now,json.dumps(answer,ensure_ascii=False),draft["reasoning"],level,cue))
    c.execute("UPDATE practice_draft SET revision=revision+1,updated_ns=? WHERE attempt_id=?",(now,aid))
    return {"revision":rev+1,"hint":snapshot(c,aid)}
