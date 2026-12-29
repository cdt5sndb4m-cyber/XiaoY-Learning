"""Personal recommendations from the reviewed path and the learner's own database.

The prerequisite walk and the one-step ranking follow the offline planner. The
runtime never imports its demonstration accounts, fixtures or sample clock.
"""
import hashlib
import json

import 学习反馈 as learning
import 课程离线 as content
import 课程制作 as studio

SCHEMA = """
CREATE TABLE IF NOT EXISTS learning_goal(
    singleton INTEGER PRIMARY KEY CHECK(singleton=1), goal TEXT NOT NULL
);
"""
LEVELS = {"must": "必须掌握", "understand": "需要理解"}
FREE = "free"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def unique(rows):
    table = {row["id"]: row for row in rows}
    require(len(table) == len(rows), "路径标识重复")
    return table


def read():
    return json.loads(content.read_local("学习路径.json", ".json", 200_000))


def select(c, request):
    goal = request.get("goal")
    require(set(request) == {"goal"} and isinstance(goal, str), "请选择一个学习目标")
    if goal.startswith(studio.PREFIX):
        require(goal in studio.revisions(c),"课程尚未发布")
    elif goal != FREE:
        require(goal in unique(read()["goals"]), "学习目标不存在")
    c.execute("INSERT INTO learning_goal VALUES(1,?) ON CONFLICT(singleton) DO UPDATE SET goal=excluded.goal", (goal,))
    return {"goal": goal}


def order(skills, targets):
    found, active = {}, set()

    def visit(sid):
        require(sid in skills and sid not in active, "先修缺失或成环")
        if sid in found:
            return
        active.add(sid)
        item = skills[sid]
        require(item["level"] in LEVELS and len(item["questions"]) == 2, "知识点未配齐两道题")
        for parent in item["prerequisites"]:
            visit(parent)
        active.remove(sid)
        found[sid] = item

    require(targets, "学习目标为空")
    for sid in targets:
        visit(sid)
    return found


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def materials(config, route, current, validate):
    """Check the selected route only. An updated bank needs an explicit mapping."""
    catalog = unique(json.loads(content.read_local("课程目录.json", ".json"))["courses"])
    loaded, used, qs, sources = {}, set(), [], {}
    for sid, s in route.items():
        cid = s["course"]
        source = config["sources"][cid]
        filename = source["lecture"]
        if cid not in loaded:
            require(all(source[k] == catalog[cid][k] for k in ("title", "lecture", "question_bank")), "课程目录已更新")
            text = content.read_local(filename, ".txt" if filename.endswith(".txt") else ".md", 100_000)
            bank = content.read_local(source["question_bank"], ".json")
            require(digest(text) == source["sha256"] and digest(bank) == source["bankSha256"], "讲义或题库已更新")
            loaded[cid] = (text.split("\n"), unique(json.loads(bank)["records"]))
        lines, prepared = loaded[cid]
        section, goal, line, end = s["section"], s["goal_line"], s["line"], s["end"]
        require(1 <= section < goal < line <= end <= len(lines) and
                lines[line-1].startswith("定义："+s["name"]+"：") and
                lines[goal-1].startswith("学习目标：") and s["name"] in lines[goal-1],
                "讲义行号与学习目标不符")
        sources[sid] = dict(course=cid, title=source["title"], file=filename,
                            revision=source["revision"], section=section, goal_line=goal,
                            line=line, end=end, quote=lines[line-1])
        gates = [route[p]["questions"][-1]["id"] for p in s["prerequisites"]]
        for ref in s["questions"]:
            qid = ref["id"]
            q = current.get(qid)
            require(q and qid not in used and q["version"] == ref["version"] and
                    q == validate(prepared[qid]), "题目版本或内容已更新")
            anchor = f"{filename} v{source['revision']} L{line} "
            require(q["course"] == source["title"] and q["skill"] == s["name"] and
                    q["prerequisites"] == gates and anchor in q["source"], "题目与讲义的关联不符")
            qs.append(q)
            used.add(qid)
    return qs, sources


def plan(c, route, sources, qs, results, snapshot):
    seen, cards, rated, now = (snapshot[k] for k in ("seen", "cards", "rated", "now"))
    queue = learning.review_queue(c, qs, adaptive=True, **snapshot)
    ranks = {learning.key(q): i for i, q in enumerate(queue)}
    tries = {learning.key(q): [] for q in qs}
    for result in results:
        for item in result["items"]:
            k = learning.key(item)
            if k in tries and learning.actual(item):
                tries[k].append((learning.stamp(result), item))

    def evidence(ref):
        k = learning.key(ref)
        ob = seen.get(k)
        card = learning.active_card(cards, rated, k, learning.current_grade(ob))
        due_at = card["due_at"] if card else None
        state, misses = "未测", 0
        if ob:
            if ob["tied"]:
                state = "顺序待核"
            elif not learning.current_grade(ob):
                state = "待批改"
            elif ob["last_grade"]["correct"]:
                state = "答对"
            else:
                state = "需纠错"
                for _, x in sorted(tries[k], key=lambda entry: entry[0], reverse=True):
                    if x["status"] != "graded" or x["score"] in (None, x["points"]):
                        break
                    misses += 1
        return dict(id=ref["id"], version=ref["version"], state=state, misses=misses,
                    attempt_id=ob["last_attempt"] if ob and not ob["tied"] else None,
                    recovered=bool(ob and ob["recovered"] and state == "答对"), due_at=due_at,
                    due=bool(k in ranks and due_at is not None and due_at <= now))

    steps, choices = {}, []
    for sid, skill in route.items():
        blocked = [p for p in skill["prerequisites"] if not steps[p]["ready"]]
        rows = [evidence(ref) for ref in skill["questions"]]
        correct = sum(x["state"] == "答对" for x in rows)
        wrong = [x for x in rows if x["state"] == "需纠错"]
        pending = [x for x in rows if x["state"] in ("待批改", "顺序待核")]
        fresh = [x for x in rows if x["state"] == "未测"]
        due = [x for x in rows if x["due"]]
        if due or wrong:
            state = "待回顾"
        elif pending:
            state = pending[0]["state"]
        elif len(fresh) == len(rows):
            state = "未测"
        elif correct < len(rows):
            state = "还需练习"
        else:
            state = "先修待补" if blocked else "可继续"
        steps[sid] = dict(id=sid, name=skill["name"], level=LEVELS[skill["level"]],
                          state=state, ready=state == "可继续", correct=correct, evidence=rows,
                          blocked=blocked, source=sources[sid])
        if blocked:
            continue

        def offer(priority, rank, action, item, reason, minutes, due_at=None):
            choices.append(((priority, rank, len(steps)), dict(
                action=action, skill=sid, reason=reason, minutes=minutes, due_at=due_at,
                question_id=item["id"] if item else None, version=item["version"] if item else None)))

        for x in due:
            offer(0, ranks[learning.key(x)], "到期回忆", x,
                  "这道题到了上次安排的复习时间。先凭记忆重做，交卷后再核对。", 3, x["due_at"])
        if due:
            continue
        for x in wrong:
            k = learning.key(x)
            if k not in ranks:
                offer(4, x["due_at"] or 0, "等待复习", None, "这道错题已安排复习。可以先回看讲义，等到期再试。", 0, x["due_at"])
            elif x["misses"] >= 2:
                offer(1, ranks[k], "换种方法", x, f"这道题连续错了 {x['misses']} 次。"+skill["hint"], 4)
            else:
                offer(1, ranks[k], "错题回忆", x, "上一次没有拿到满分。先想想哪里拿不准，再试一次。", 3)
        if wrong:
            continue
        if fresh and not pending:
            first = fresh[0] is rows[0]
            reason = ("先试一道诊断题，看看从哪里开始。也可以先读例子，再合上讲义回答。"
                      if first else "诊断题已答对。换一个情境试一试，重复答同一题只算一次。")
            offer(2, (skill["day"], correct), "起点诊断" if first else "换例应用",
                  fresh[0], reason, 3 if first else 5)
        elif pending:
            tied = any(x["state"] == "顺序待核" for x in pending)
            offer(3, 0, "等待核对" if tied else "等待批改", None,
                  "多次作答的先后无法确认。可以在练习区重新作答，再刷新进度。" if tied else
                  "简答已交卷。请在「数据与备份」确认已授权教师批改，评分后刷新进度。", 0)
    if choices:
        next_step = min(choices, key=lambda x: x[0])[1]
    else:
        last = next(reversed(route))
        next_step = dict(action="迁移自查", skill=last, minutes=3, question_id=None, version=None,
                         reason="本目标的诊断和应用题都答对了。再独立试一遍。"+route[last]["task"])
    return {"steps": list(steps.values()), "next": next_step}


def published(c, goal, current):
    book = studio.edition(c, goal)
    lines = book["lecture"].split("\n")
    skills = unique(book["skills"])
    route = order(skills, list(skills))
    qs, sources = [], {}
    for sid, s in skills.items():
        line = s["line"]
        require(1 <= s["section"] <= line <= s["end"] <= len(lines) and lines[line-1] == s["quote"],
                "讲义位置不匹配")
        sources[sid] = dict(course=goal, title=book["title"], file=book["file"], revision=book["revision"],
                            section=s["section"], goal_line=s["goal_line"], line=line, end=s["end"], quote=s["quote"])
        for ref in s["questions"]:
            q = current[ref["id"]]
            require(q["version"] == book["revision"] == ref["version"] and q["skill"] == s["name"],
                    "题目版本不匹配")
            qs.append(q)
    require(studio.sha(studio.pack(qs)) == book["bankSha256"], "题库摘要不匹配")
    return route, qs, sources


def project(c, questions, results, validate, snapshot=None):
    saved = c.execute("SELECT goal FROM learning_goal WHERE singleton=1").fetchone()
    goal = saved[0] if saved else FREE
    out = dict(goal=goal, goals=[], steps=[], next=None)
    try:
        config = read()
        goals = unique(config["goals"])
        # Upgraded stores retain their own bank. Don't offer a path whose
        # prerequisite or target questions have never been imported.
        skills = unique(config["skills"])
        present = {learning.key(q) for q in questions}
        for k,g in goals.items():
            try:
                needed = order(skills,g["targets"]).values()
                if all(learning.key(ref) in present for s in needed for ref in s["questions"]):
                    out["goals"].append(dict(id=k,title=g["title"]))
            except (ValueError,KeyError,TypeError):
                continue
        out["goals"].extend(studio.goals(c))
        if goal != FREE:
            if goal.startswith(studio.PREFIX):
                route, qs, sources = published(c, goal, unique(questions))
            else:
                route = order(skills, goals[goal]["targets"])
                qs, sources = materials(config, route, unique(questions), validate)
            if snapshot is None:
                snapshot = learning.review_snapshot(c, results)
            out.update(plan(c, route, sources, qs, results, snapshot))
    except (ValueError, OSError, KeyError, IndexError, TypeError, AttributeError, RecursionError):
        out["error"] = "学习路径与当前资料不匹配，已暂停推荐。请复核讲义、题库和版本，或选择自由学习。"
    return out
