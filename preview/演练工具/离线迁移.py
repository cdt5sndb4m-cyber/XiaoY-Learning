"""Helpers for the synthetic v0.5 upgrade rehearsal. No command-line import of user data."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import stat
import tempfile
from contextlib import closing

import 学习系统 as app
import 旧版表结构 as legacy

ROOT = Path(__file__).resolve().parent
MASTER = app.COMMON_SCHEMA + app.auth.SCHEMA
PRIVATE = app.SCHEMA + app.learning.SCHEMA + app.offline.SCHEMA
HISTORY = ("attempt", "offline_pack", "review_card", "review_event")
TABLES = ("question", "batch", *HISTORY)
OUT = "isolated.sqlite3"
j = app.j


class Blocked(ValueError):
    pass


def check(ok, message):
    if not ok:
        raise Blocked(message)


def fields(obj, keys):
    check(type(obj) is dict and set(obj) == set(keys.split()), "字段缺失、意外字段或对象类型错误")


def unique(pairs):
    data = {}
    for k, v in pairs:
        check(k not in data, "JSON 重复键")
        data[k] = v
    return data


def finite(raw):
    n = float(raw)
    check(math.isfinite(n), "JSON 非有限数")
    return n


def parse(s):
    check(type(s) is str, "需要 UTF-8 文本")
    return json.loads(s, object_pairs_hook=unique, parse_float=finite,
                      parse_constant=lambda _: check(False, "JSON 非有限数"))


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def int_ok(n):
    return type(n) is int and n >= 0


def child(name):
    check(type(name) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,60}", name)
          and not Path(name).is_reserved(), "输入与目标必须为候选目录下的简单目录名")
    return ROOT / name


def safe(p, folder=False):
    info = p.lstat()
    check(not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
          and p.resolve(strict=True) == p and (stat.S_ISDIR(info.st_mode) if folder
          else stat.S_ISREG(info.st_mode) and info.st_nlink == 1), "拒绝链接、重解析点或异常路径")


def inventory(folder, names):
    safe(folder, True)
    check({p.name for p in folder.iterdir()} == set(names),
          "文件集合不符，检查缺失、孤儿、私库目录命名、日志及 WAL")


def fresh(dest):
    check(not os.path.lexists(dest), "目标已存在，禁止覆盖")


def roster(claims):
    fields(claims, "format master master_sha256 superadmin mappings")
    check(type(claims["format"]) is int and claims["format"] == 1, "名单版本错误")
    name = claims["master"]
    check(type(name) is str and re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,59}\.sqlite3", name)
          and not Path(name).is_reserved(), "主库名称不安全")
    people = claims["mappings"]
    check(type(people) is list and people, "名单为空")
    sup = claims["superadmin"]
    fields(sup, "id username role")
    check(sup["role"] == "super", "需要唯一独立 super")
    ids, names, old_ids, hashes = set(), set(), set(), set()
    accounts = [sup]
    for p in people:
        fields(p, "old_id old_username old_role source_sha256 learner owner_confirmed")
        old = app.auth.check_id(p["old_id"])
        check(old not in old_ids and p["old_role"] in ("admin", "learner"), "旧账号重复或角色错误")
        old_ids.add(old)
        check(p["owner_confirmed"] is True, "需要人工核实本人认领")
        a = p["learner"]
        fields(a, "id username role")
        check(a["role"] == "learner" and p["old_username"] == a["username"],
              "只允许本人同名独立 learner，拒绝改名及跨账号")
        digest = p["source_sha256"]
        check(type(digest) is str and re.fullmatch("[0-9a-f]{64}", digest)
              and digest not in hashes, "库摘要重复或无效，须核实归属")
        hashes.add(digest)
        accounts.append(a)
    for a in accounts:
        key = app.auth.check_id(a["id"])
        user = a["username"]
        check(type(user) is str and re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", user)
              and user.lower() not in names and key not in ids | old_ids, "新账号冲突或复用旧 ID")
        ids.add(key)
        names.add(user.lower())
    admins = [p for p in people if p["old_role"] == "admin"]
    check(len(admins) == 1 and admins[0]["source_sha256"] == claims["master_sha256"],
          "旧首管理员须唯一绑定主库")
    return people, accounts


def schema(db):
    return db.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name").fetchall()


def verify(db, ddl):
    with closing(sqlite3.connect(":memory:")) as template:
        template.executescript(ddl)
        check(schema(db) == schema(template), "表结构不符或含未知对象")
    check(db.execute("PRAGMA encoding").fetchone() == ("UTF-8",), "旧库非 UTF-8")
    check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "库完整性检查失败")
    check(not db.execute("PRAGMA foreign_key_check").fetchone(), "外键不完整")


def rows(db, table):
    # Only internal table constants. Preserve rowid, including gaps and same-second ordering.
    return db.execute(f"SELECT rowid,* FROM {table} ORDER BY rowid").fetchall()


def source(path, person, people):
    admin = person["old_role"] == "admin"
    with path.open("rb") as f:
        header = f.read(20)
    check(header[:16] == b"SQLite format 3\0" and header[18:20] == b"\x01\x01",
          "仅支持已正常关闭的非 WAL SQLite 库")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
        db.executescript("PRAGMA trusted_schema=OFF; PRAGMA query_only=ON; PRAGMA temp_store=MEMORY;")
        check(db.execute("PRAGMA application_id").fetchone() == (0,)
              and db.execute("PRAGMA user_version").fetchone() == (0,), "源库标记不符")
        verify(db, legacy.MASTER if admin else legacy.PRIVATE)
        if admin:
            actual = db.execute("SELECT id,username,role FROM account ORDER BY id").fetchall()
            expected = sorted((p["old_id"], p["old_username"], p["old_role"]) for p in people)
            check(actual == expected, "账号全集或首管理员不匹配")
            local = db.execute("SELECT username FROM local_account").fetchall()
            check(not local or local == [(person["old_username"],)], "历史单账号归属不清")
        return {t: rows(db, t) for t in TABLES}


def bank_index(qrows):
    bank = {}
    for _, qid, v, data in qrows:
        q = app.validate_question(parse(data))
        check(type(v) is int and (qid, v) == (q["id"], q["version"]) and data == j(q),
              "公共题目内容、版本或规范格式错误")
        bank[qid, v] = data
    check(bank, "缺少旧库权威题库")
    return bank


def snapshot(raw, bank, course):
    qs = parse(raw)
    check(type(qs) is list and 1 <= len(qs) <= 30, "发题快照无效")
    seen = set()
    for q in qs:
        k = q["id"], q["version"]
        check(q["id"] not in seen and j(q) == bank.get(k)
              and course in ("全部", q["course"]), "快照与权威题版本不符或重复")
        seen.add(q["id"])
    return qs


def result_items(a, qs):
    _, aid, mode, course, started, deadline, _, submission, result = a
    check(app.ident(aid) and mode in ("practice", "exam", "daily", "review", "adaptive", "offline")
          and int_ok(started) and ((mode == "exam" and int_ok(deadline) and deadline > started)
          or (mode != "exam" and deadline is None)), "作答元信息无效")
    if submission is None or result is None:
        check(submission is result is None and mode != "offline", "交卷记录不完整")
        return []
    answers, r = parse(submission), parse(result)
    check(type(answers) is dict and set(answers) == {q["id"] for q in qs}
          and (r["attempt_id"], r["mode"], r["course"]) == (aid, mode, course)
          and int_ok(r["submitted"]) and int_ok(r.get("submitted_at_ns", 0))
          and type(r["items"]) is list and len(r["items"]) == len(qs), "试卷与成绩不匹配")
    for q, x in zip(qs, r["items"]):
        raw = answers[q["id"]]
        expected = app.public_question(q) | {"response": raw, "expected": q["answer"], "source": q["source"]}
        check(j(raw) == j(app.safe_answer(q, raw)) and j({k: x[k] for k in expected}) == j(expected),
              "原答案或结果题目与快照不符")
        if q["type"] == "short":
            check((x["status"] == "pending" and x["score"] is None) or
                  (x["status"] == "graded" and int_ok(x["score"]) and x["score"] <= q["points"]),
                  "简答成绩状态异常")
        else:
            answer = sorted(q["answer"]) if q["type"] == "multiple" else q["answer"]
            score = q["points"] if j(raw) == j(answer) else 0
            check(x["status"] == "graded" and int_ok(x["score"]) and x["score"] == score
                  and x["feedback"] == q["explanation"], "客观成绩与原答案不符")
    check(j(app.summarize(dict(r))) == j(r), "成绩汇总不一致")
    return r["items"]


def receipt(bid, count):
    return dict(schema_version=1, batch_id=bid, status="ok", count=count, duplicate=False, errors=[])


def validate_history(data, bank, claimed):
    attempts, items, packs = {}, {}, set()
    for row in data["attempt"]:
        _, aid, mode, course, _, _, raw, *_ = row
        qs = snapshot(raw, bank, course)
        attempts[aid] = row
        for x in result_items(row, qs):
            items[aid, x["id"], x["version"]] = x
    for _, pid, created, course, chapter, raw, digest, rec in data["offline_pack"]:
        qs = snapshot(raw, bank, course)
        check(app.ident(pid) and int_ok(created) and (not chapter or all(q["chapter"] == chapter for q in qs)),
              "离线包信息错误")
        packs.add(pid)
        if rec is None:
            check(digest is None and pid not in attempts, "未回传离线包存在冲突")
            continue
        a = attempts.get(pid)
        check(a and a[2:7] == ("offline", course, created, None, raw)
              and sha(j(parse(a[7]))) == digest and any(app.learning.actual(x) for x in parse(a[8])["items"]),
              "离线包、答案摘要或试卷不匹配")
        # pending is the value at import, before any later grading.
        expected = receipt(pid, len(qs)) | dict(attempt_id=pid, pending=sum(q["type"] == "short" for q in qs))
        check(j(parse(rec)) == j(expected), "离线回执不匹配")
    check(all(a[2] != "offline" or aid in packs for aid, a in attempts.items()), "离线作答缺包")
    keys = set(attempts) | packs
    check(not claimed.intersection(keys), "跨账号重复作答或离线包 ID")
    claimed.update(keys)
    validate_fsrs(data, items)
    return {k: (x["score"], x["feedback"]) for k, x in items.items()
            if x["type"] == "short" and x["status"] == "graded"}


def validate_fsrs(data, items):
    from fsrs import ReviewLog, Card
    last = {}
    for _, aid, qid, v, rating, at, due, raw in data["review_event"]:
        item = items.get((aid, qid, v))
        log = ReviewLog.from_dict(parse(raw))
        key = qid, v
        cid = (int(sha(f"{qid}:{v}")[:16], 16) & ((1 << 63)-1)) or 1
        check(j(log.to_dict()) == j(parse(raw)) and log.review_datetime.tzinfo is not None
              and item and app.learning.actual(item) and item["status"] == "graded"
              and (rating == 1 or item["score"] == item["points"])
              and int_ok(at) and int_ok(due) and due >= at and type(rating) is int
              and (log.card_id, int(log.rating), int(log.review_datetime.timestamp())) == (cid, rating, at)
              and (key not in last or last[key][1] <= log.review_datetime), "FSRS 事件与作答不匹配")
        last[key] = cid, log.review_datetime, due, at
    for _, qid, v, raw, due, at in data["review_card"]:
        card = Card.from_json(j(parse(raw)))
        check(j(card.to_dict()) == j(parse(raw)) and card.due.tzinfo is not None
              and card.stability is not None and card.stability > 0
              and card.difficulty is not None and 1 <= card.difficulty <= 10
              and last.pop((qid, v), None) == (card.card_id, card.last_review, due, at)
              and math.ceil(card.due.timestamp()) == due, "FSRS 卡片与事件不匹配")
    check(not last, "FSRS 事件缺卡片")


def proof_index(proofs):
    check(type(proofs) is list, "需要逐批原始凭据")
    indexed = {}
    for entry in proofs:
        fields(entry, "old_id batch")
        b = entry["batch"]
        owner = app.auth.check_id(entry["old_id"])
        check(type(b) is dict and app.ident(b.get("batch_id")) and b["batch_id"] not in indexed,
              "重复或无效批次 ID")
        indexed[b["batch_id"]] = (owner, b)
    return indexed


def split_batches(data, person, proofs, grades, bank, public):
    private = []
    replay = {}
    newest = {}
    for row in data["batch"]:
        _, bid, digest, rec = row
        check(bid in proofs, "回执类型或归属不明，缺原批次、重复 ID 或摘要待核实")
        owner, b = proofs.pop(bid)
        check(owner == person["old_id"] and sha(j(b)) == digest
              and type(b["schema_version"]) is int and b["schema_version"] == 1
              and type(b["records"]) is list and 1 <= len(b["records"]) <= 1000,
              "批次归属、格式或原文摘要不符")
        count = 0
        if b["type"] == "questions":
            check(person["old_role"] == "admin", "私库出现公共题批次")
            for raw in b["records"]:
                q = app.validate_question(raw)
                qid, v = q["id"], q["version"]
                check(bank.get((qid, v)) == j(q), "题批次与权威版本内容冲突")
                if (qid, v) not in replay:
                    check(v > newest.get(qid, 0), "题批次顺序与版本不符")
                    replay[qid, v] = j(q)
                    newest[qid] = v
                    count += 1
            public.append(row)
        elif b["type"] == "reviews":
            for x in b["records"]:
                k = x["attempt_id"], x["question_id"], x["question_version"]
                check(type(k[2]) is int and int_ok(x["score"]) and app.text(x["feedback"])
                      and grades.pop(k, None) == (x["score"], x["feedback"]),
                      "批改凭据与本人简答成绩不符或重复")
                count += 1
            private.append(row)
        else:
            raise Blocked("批次类型不明，禁止归入公共库")
        check(j(parse(rec)) == j(receipt(bid, count)), "批次回执字段或数量不一致")
    check(not grades, "已批改简答缺少批次证据")
    if person["old_role"] == "admin":
        check(replay == bank, "缺失权威题版本的原批次证据")
    return private


def inspect_package(folder):
    safe(folder, True)
    for name in ("claims.json", "proofs.json"):
        safe(folder/name)
    claims = parse((folder/"claims.json").read_text(encoding="utf-8-sig"))
    people, accounts = roster(claims)
    master = folder / claims["master"]
    directory = folder / (master.stem+"-accounts")
    required = [master.name, "claims.json", "proofs.json"]
    learners = [p["old_id"]+".sqlite3" for p in people if p["old_role"] == "learner"]
    if learners or os.path.lexists(directory):
        required.append(directory.name)
        inventory(directory, learners)
    inventory(folder, required)
    paths = {}
    for p in people:
        aid = p["old_id"]
        path = master if p["old_role"] == "admin" else directory/(aid+".sqlite3")
        safe(path)
        check(file_hash(path) == p["source_sha256"], "源库摘要不符")
        paths[aid] = path
    proofs = parse((folder/"proofs.json").read_text(encoding="utf-8-sig"))
    return people, accounts, paths, proof_index(proofs), {
        "claims": sha(j(claims)), "proofs": sha(j(proofs))}


def table_summary(tables):
    return {t: {"rows": len(rs), "sha256": sha(j(rs))} for t, rs in tables.items()}


def prepare(folder_name, target_name):
    check(app.learning.available(), "缺少锁定 FSRS 依赖")
    folder, target = child(folder_name), child(target_name)
    fresh(target)
    people, accounts, paths, proofs, stamps = inspect_package(folder)
    people = sorted(people, key=lambda p: (p["old_role"], p["old_id"]))
    public = {"batch": []}
    outputs = {OUT: public}
    claimed = set()
    report = {
        "format": 1, "source": str(folder), "destination": str(target), "inputs": stamps,
        "tool": {n: file_hash(ROOT/n) for n in (
            "离线迁移.py", "旧版表结构.py", "学习系统.py", "学习反馈.py", "账号.py", "课程离线.py")},
        "dependencies": app.learning.PINNED, "super": accounts[0]["id"], "mappings": [],
        "credentials": "fresh only", "sessions": 0, "invitations": 0, "teaching": 0, "seed": False,
    }
    for p in people:
        aid, new = p["old_id"], p["learner"]["id"]
        data = source(paths[aid], p, people)
        if p["old_role"] == "admin":
            public["question"] = data["question"]
            bank = bank_index(public["question"])
            report["versions"] = [{"id": k[0], "version": k[1], "sha256": sha(raw)}
                                  for k, raw in sorted(bank.items())]
            # Only the exact historical rows needed by local FSRS foreign keys.
            needed = {(r[1], r[2]) for r in data["review_card"]}
            data["question"] = [r for r in public["question"] if (r[1], r[2]) in needed]
        else:
            for _, qid, v, raw in data["question"]:
                check(type(v) is int and bank.get((qid, v)) == raw, "私库题缓存与权威题不一致")
        grades = validate_history(data, bank, claimed)
        data["batch"] = split_batches(data, p, proofs, grades, bank, public["batch"])
        rel = app.private_path(target/OUT, new).relative_to(target).as_posix()
        outputs[rel] = data
        report["mappings"].append(dict(old_id=aid, old_role=p["old_role"],
            old_path=paths[aid].relative_to(folder).as_posix(), source_sha256=p["source_sha256"],
            new_id=new, role="learner", new_path=rel))
    check(not proofs, "存在无对应回执的额外批次")
    check(inspect_package(folder)[-1] == stamps, "源在预检期间发生变化")
    report["tables"] = {rel: table_summary(t) for rel, t in outputs.items()}
    report["batch_routes"] = [
        {"id_sha256": sha(bid), "digest": digest, "type": "questions" if rel == OUT else "reviews",
         "destination": rel}
        for rel, tables in outputs.items() for _, bid, digest, _ in tables["batch"]]
    return report, outputs, accounts


def dry_run(source_name, target_name):
    report, _, _ = prepare(source_name, target_name)
    return {"status": "DRY-RUN", "plan_sha256": sha(j(report)), "plan": report}


def provision(accounts, get_password):
    used, records = set(), []
    key = secrets.token_bytes(32)
    for a in accounts:
        pw = get_password(dict(a))
        app.auth.fields({"username": a["username"], "password": pw})
        tag = hashlib.blake2b(pw.encode(), key=key).digest()
        check(tag not in used, "新账号不得共用密码")
        used.add(tag)
        salt = secrets.token_bytes(32)
        verifier = app.auth.derive(pw, salt)
        records.append((a["id"], a["username"], salt, verifier, app.auth.ITERATIONS,
                        a["role"], app.now(), 1, 1))
    return records


def write_db(path, tables, records=None):
    ddl = MASTER if records is not None else PRIVATE
    path.touch(exist_ok=False)
    with closing(sqlite3.connect(path)) as db:
        db.executescript("PRAGMA foreign_keys=ON; PRAGMA synchronous=FULL; BEGIN IMMEDIATE;\n"+ddl)
        if records is not None:
            db.execute(f"PRAGMA application_id={app.MIGRATED}")
            db.executemany("INSERT INTO account VALUES(?,?,?,?,?,?,?,?,?)", records)
        for table in TABLES:
            values = tables.get(table)
            if values:
                marks = ",".join("?" for x in values[0])
                columns = ",".join(r[1] for r in db.execute(f"PRAGMA table_info({table})"))
                db.executemany(f"INSERT INTO {table}(rowid,{columns}) VALUES({marks})", values)
        verify(db, ddl)
        db.commit()


def check_output(stage, outputs, records):
    inventory(stage, [OUT, OUT+"-private"])
    inventory(stage/(OUT+"-private"), [Path(p).name for p in outputs if p != OUT])
    for rel, tables in outputs.items():
        path = stage/rel
        safe(path)
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
            verify(db, MASTER if rel == OUT else PRIVATE)
            for t, rs in tables.items():
                check(j(rows(db, t)) == j(rs), "新库回读值、字节或顺序不一致")
            if rel == OUT:
                check(db.execute("SELECT * FROM account ORDER BY rowid").fetchall() == records
                      and db.execute("SELECT * FROM isolation_v1").fetchall() == [(1,)]
                      and not rows(db, "invitation") and not rows(db, "teaching"), "目标账号或授权异常")
    app.init_db(stage/OUT)


def publish(stage, target):
    # Windows rename on the same volume fails if destination exists, even if empty.
    check(os.name == "nt", "仅支持 Windows 同卷无覆盖发布")
    fresh(target)
    os.rename(stage, target)


def apply(source_name, target_name, approved, get_password=None):
    report, outputs, accounts = prepare(source_name, target_name)
    check(approved == sha(j(report)), "请先审阅 dry-run，计划、输入或目标已变化")
    target = child(target_name)
    check(callable(get_password), "此模块仅供合成演练调用")
    records = provision(accounts, get_password)
    stage = Path(tempfile.mkdtemp(prefix=".migration-", dir=ROOT))
    try:
        (stage/(OUT+"-private")).mkdir()
        for rel, tables in outputs.items():
            write_db(stage/rel, tables, records if rel == OUT else None)
        check_output(stage, outputs, records)
        check(inspect_package(child(source_name))[-1] == report["inputs"], "源在写入期间变化")
        hashes = {rel: file_hash(stage/rel) for rel in outputs}
        publish(stage, target)
    except BaseException:
        if os.path.lexists(stage):
            safe(stage, True)
            check(stage.resolve().parent == ROOT and stage.name.startswith(".migration-"), "临时目录异常")
            shutil.rmtree(stage)
        raise
    return {"status": "STAGED", "plan_sha256": approved, "destination": str(target), "files_sha256": hashes}
