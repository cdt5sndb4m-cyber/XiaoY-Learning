"""只构造合成输入。按指定文件加载正式版源码，不调用旧版 init_db、服务或课程目录。"""
from importlib.util import module_from_spec, spec_from_file_location
from unittest.mock import patch
from pathlib import Path
import secrets
import sys

import 离线迁移 as mig
import 局域网

ROOT = mig.ROOT
j = mig.j


def old_source(name):
    spec = spec_from_file_location("legacy_"+name, ROOT.parent.parent / (name+".py"))
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mods = {name: old_source(name) for name in ("账号", "课程离线", "学习反馈")}
with patch.dict(sys.modules, mods):
    old = old_source("学习系统")

ADMIN, STUDENT, SECOND = (c*32 for c in "123")
NEW, OTHER, THIRD, SUPER = (c*32 for c in "abcd")
USERS = [(ADMIN, "demo_owner", "admin", NEW),
         (STUDENT, "demo_two", "learner", OTHER),
         (SECOND, "demo_three", "learner", THIRD)]
DB = "legacy.demo.sqlite3"
ACCOUNTS = "legacy.demo-accounts"
Q = dict(id="alpha", version=1, course="合成课程", chapter="第一章", skill="合成",
         prompt="合成旧版问题", source="合成来源", explanation="合成解释",
         difficulty="基础", type="boolean", answer=True, points=10)
SHORT = Q | dict(id="beta", type="short", answer=None, prompt="合成简答", rubric="说明依据")
STABLE = Q | dict(id="gamma", prompt="复习题")
ORIGINAL = "  合成回答：e\u0301 / 汉字 🪐\r\n下一行\t  "


def batch(name, *records, kind="questions"):
    return dict(schema_version=1, type=kind, batch_id=name, records=list(records))


def save(folder, name, data):
    (folder/name).write_text(j(data), encoding="utf-8")


def dbfile(folder, aid):
    return folder/DB if aid == ADMIN else folder/ACCOUNTS/(aid+".sqlite3")


def create(folder):
    folder.mkdir()
    master = folder / DB
    proofs, facts = [], {}
    assert old.learning.available() and mig.app.learning.available()
    assert old.SCHEMA+old.learning.SCHEMA+old.offline.SCHEMA+old.auth.SCHEMA == mig.legacy.MASTER

    def imported(c, owner, b):
        old.import_batch(c, b)
        proofs.append(dict(old_id=owner, batch=b))

    with old.db_open(master) as c:
        c.executescript(old.SCHEMA+old.learning.SCHEMA+old.offline.SCHEMA+old.auth.SCHEMA)
        for aid, username, role, _ in USERS:
            c.execute("INSERT INTO account VALUES (?,?,?,?,?,?,?)",
                      (aid, username, secrets.token_bytes(32), secrets.token_bytes(32),
                       old.auth.ITERATIONS, role, old.now()))
        c.execute("INSERT INTO invitation VALUES(?,?,?,NULL)", (secrets.token_bytes(32), old.now()+99, ADMIN))
        imported(c, ADMIN, batch("same-seed", Q, SHORT, STABLE))
    for aid, username, role, _ in USERS:
        with old.account_db(master, dict(id=aid, role=role)) as c:
            a = old.start(c, dict(mode="practice", count=3))
            c.commit()
            attempt = a["attempt_id"]
            answers = dict(alpha=False, beta=ORIGINAL+username, gamma=True)
            old.submit(c, dict(attempt_id=attempt, answers=answers))
            review = batch("grade-"+username, dict(attempt_id=attempt, question_id="beta",
                           question_version=1, score=9, feedback="合成批改"), kind="reviews")
            imported(c, aid, review)
            rating = dict(attempt_id=attempt, question_id="gamma", version=1, rating=3)
            for qid in ("alpha", "gamma"):
                if role != "admin":
                    c.execute("INSERT INTO main.question SELECT * FROM question WHERE id=?", (qid,))
                old.learning.rate(c, rating if qid == "gamma" else rating | dict(question_id=qid, rating=1))
            with patch.object(old.offline, "course_lecture", return_value=""):
                pack = old.create_offline(c, dict(count=2))["template"]
                pending = old.create_offline(c, dict(count=1))["template"]
            pack["answers"].update(alpha=True, beta=ORIGINAL+username)
            pending["answers"]["alpha"] = True
            old.import_offline(c, pack)
            old.start(c, dict(mode="exam", minutes=10, count=1))
            facts[aid] = dict(attempt=attempt, rating=rating, pack=pack, pending=pending, grade=review)
    with old.db_open(master) as c:
        imported(c, ADMIN, batch("next", Q | dict(version=2, prompt="合成旧版第二版")))
    mappings = []
    for aid, name, role, new in USERS:
        mappings.append(dict(old_id=aid, old_username=name, old_role=role,
                             source_sha256=mig.file_hash(dbfile(folder, aid)),
                             learner=dict(id=new, username=name, role="learner"), owner_confirmed=True))
    claims = dict(format=1, master=DB, master_sha256=mappings[0]["source_sha256"],
                  superadmin=dict(id=SUPER, username="demo_super", role="super"), mappings=mappings)
    save(folder, "claims.json", claims)
    save(folder, "proofs.json", proofs)
    return facts
