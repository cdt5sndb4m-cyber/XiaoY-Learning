"""Snapshot a development database set, verify it, and restore only to new directories."""
import hashlib
import json
import re
import secrets
import shutil
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

BASE = "xiaoy.sqlite3"
PRIVATE = BASE+"-private"
FORMAT = "xiaoy.local/1"
ID = re.compile(r"\d{8}-\d{6}-[a-f0-9]{10}")
PRIVATE_FILE = re.compile(r"[a-f0-9]{32}\.sqlite3")
MASTER_TABLES = {"xiaoy_development","isolation_v1","account","teaching","invitation","question",
                 "course_release","studio_draft","batch"}
LEARNER_TABLES = {"xiaoy_development","question","attempt","review_card","review_event",
                  "practice_draft","offline_pack","learning_goal"}


def require(ok,message="备份校验未通过，未写入恢复副本。"):
    if not ok:
        raise ValueError(message)


def new_id():
    return datetime.now().strftime("%Y%m%d-%H%M%S-")+secrets.token_hex(5)


def child(parent,name):
    path=parent/name
    require(path.parent==parent and not path.is_symlink() and not path.is_junction() and
            path.resolve()==parent.resolve()/name,"目录或文件异常，不能继续。")
    return path


def root_for(master):
    folder=master.resolve().parent
    if folder.parent.name=="恢复副本" and ID.fullmatch(folder.name):
        return folder.parent.parent
    return folder


def store(root,name):
    folder=child(root,name)
    folder.mkdir(exist_ok=True)
    return folder


def readonly(path):
    require(path.is_file(),"未找到需要核对的数据文件。")
    return closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=6))


def inspect_db(path,private):
    with readonly(path) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        require(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)])
        require(db.execute("PRAGMA foreign_key_check").fetchone() is None)
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        needed=LEARNER_TABLES if private else MASTER_TABLES
        # An unused 0.6 learner store may not yet have a goal table.
        if private:needed=needed-{"learning_goal"}
        require(needed<=tables and (("account" not in tables) if private else ("attempt" not in tables)))
        if not private:require(db.execute("SELECT count(*) FROM account WHERE role='super' AND enabled=1").fetchone()[0]==1)
        tracked=LEARNER_TABLES|{"offline_lecture","offline_source","retry_origin","application_origin","guidance","guide_reflection","guidance_check","guidance_followup","guide_hint","guide_inquiry","guide_recall","recall_trial","discarded_prompt","weekly_focus","delayed_transfer","answer_prediction","method_round","day_reflection","day_practice","picture_recall","picture_support","picture_case","picture_coach","picture_lab","picture_lab_variant","shelf_item","shelf_event"} if private else MASTER_TABLES
        return {t:db.execute('SELECT count(*) FROM "'+t+'"').fetchone()[0] for t in sorted(tables & tracked)}


def verify_owner(db,aid,marked):
    tables={r[0] for r in db.execute("SELECT name FROM main.sqlite_master WHERE type='table'")}
    require({"xiaoy_development","attempt","practice_draft"}<=tables and "account" not in tables,
            "个人学习库结构不符，请保留原文件并核对备份。")
    if "store_owner" in tables:
        require([r[0] for r in db.execute("SELECT learner FROM main.store_owner")]==[aid],
                "学员库与账号不匹配，请保留原文件并核对备份。")
    else:
        require(not marked,"个人学习库缺少归属标记，请核对备份。")


def files(master):
    parent=master.parent
    child(parent,master.name)
    with readonly(master) as db:
        ids={r[0] for r in db.execute("SELECT id FROM account WHERE role='learner'")}
        tracked=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='known_store'").fetchone()
        expected=dict(db.execute("SELECT learner,marked FROM known_store")) if tracked else {}
    yield BASE,master
    private=child(parent,master.name+"-private")
    require(all(child(private,aid+".sqlite3").is_file() for aid in expected if aid in ids)
            and expected.keys()<=ids,"缺少学员库或账号，不能继续。请保留原文件并核对备份。")
    if not private.exists():return
    require(private.is_dir())
    for path in sorted(private.iterdir()):
        if path.name.endswith(("-wal","-shm","-journal")):continue
        require(PRIVATE_FILE.fullmatch(path.name) and path.stem in ids and path.is_file(),
                "学员库归属或文件名异常，未生成不完整的备份。")
        path=child(private,path.name)
        with readonly(path) as db:verify_owner(db,path.stem,expected.get(path.stem,False))
        yield PRIVATE+"/"+path.name,path


def file_digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def metadata(path,private):
    return dict(tables=inspect_db(path,private),size=path.stat().st_size,sha256=file_digest(path))


def summary(manifest):
    records=manifest["files"]
    return dict(id=manifest["id"],created=manifest["created"],version=manifest["version"],
                databases=len(records),size=sum(r["size"] for r in records.values()))


def load(folder,source_id=None):
    path=child(folder,"清单.json")
    require(path.is_file() and path.stat().st_size<=8_000_000)
    m=json.loads(path.read_text(encoding="utf8"))
    require(isinstance(m,dict) and m.get("format")==FORMAT and m.get("id")== (source_id or folder.name) and
            isinstance(m.get("files"),dict) and BASE in m["files"] and type(m.get("created")) is int and
            isinstance(m.get("version"),str))
    for name,record in m["files"].items():
        require(name==BASE or (name.startswith(PRIVATE+"/") and PRIVATE_FILE.fullmatch(name[len(PRIVATE)+1:])))
        require(isinstance(record,dict) and type(record.get("size")) is int and record["size"]>0)
    return m


def verify(folder):
    m=load(folder)
    # Check the bytes of every file before opening any of the backups as SQLite.
    actual={p.relative_to(folder).as_posix() for p in folder.iterdir() if p.name not in ("清单.json",PRIVATE)}
    priv=child(folder,PRIVATE)
    require(priv.is_dir())
    actual.update(PRIVATE+"/"+p.name for p in priv.iterdir())
    require(actual==set(m["files"]))
    for name,record in m["files"].items():
        path=child(folder,BASE) if name==BASE else child(priv,Path(name).name)
        require(path.is_file() and path.stat().st_size==record["size"] and file_digest(path)==record.get("sha256"))
    sources=dict(files(folder/BASE))
    require(set(sources)==set(m["files"]))
    for name,path in sources.items():
        require(inspect_db(path,name!=BASE)==m["files"][name].get("tables"))
    return m


def create(master,version):
    """The caller holds BEGIN IMMEDIATE on the shared store for the entire snapshot."""
    root=root_for(master)
    dest=store(root,"备份")
    bid=new_id()
    with tempfile.TemporaryDirectory(dir=dest,prefix=".building-") as tmp:
        folder=Path(tmp)/bid
        (folder/PRIVATE).mkdir(parents=True)
        records={}
        for name,source in files(master):
            out=folder/name
            with readonly(source) as db, closing(sqlite3.connect(out)) as copied:
                db.backup(copied)
                copied.execute("PRAGMA journal_mode=DELETE")
            records[name]=metadata(out,name!=BASE)
        manifest=dict(format=FORMAT,id=bid,created=int(datetime.now().timestamp()),version=version,files=records)
        (folder/"清单.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf8")
        verify(folder)
        target=child(dest,bid)
        require(not target.exists())
        folder.rename(target)
    return summary(manifest)


def listing(root):
    folder=child(root,"备份")
    if not folder.exists():return []
    rows=[]
    for path in sorted(folder.iterdir(),reverse=True):
        if not ID.fullmatch(path.name):continue
        try:rows.append(summary(load(child(folder,path.name))))
        except (OSError,ValueError,TypeError,KeyError):rows.append(dict(id=path.name,error="清单异常"))
    return rows


def select(root,bid):
    require(isinstance(bid,str) and ID.fullmatch(bid),"请从本机列表选择一个备份。")
    return child(child(root,"备份"),bid)


def recover(root,bid):
    """Restore to an unused directory. A live store and the backup remain unchanged."""
    src=select(root,bid)
    manifest=verify(src)
    dest=store(root,"恢复副本")
    rid=new_id()
    with tempfile.TemporaryDirectory(dir=dest,prefix=".restoring-") as tmp:
        folder=Path(tmp)/bid
        (folder/PRIVATE).mkdir(parents=True)
        for name in manifest["files"]:
            shutil.copyfile(src/name,folder/name)
        shutil.copyfile(src/"清单.json",folder/"清单.json")
        require(verify(folder)==manifest)
        (folder/"来源.txt").write_text(bid,encoding="utf8")
        target=child(dest,rid)
        require(not target.exists())
        folder.rename(target)
    return dict(id=bid,copy=rid,databases=len(manifest["files"]))


def copies(root):
    folder=child(root,"恢复副本")
    if not folder.is_dir():return []
    rows=[]
    for path in sorted(folder.iterdir(),reverse=True):
        if not ID.fullmatch(path.name):continue
        path=child(folder,path.name)
        marker=child(path,"来源.txt")
        if marker.is_file() and marker.stat().st_size<100 and child(path,BASE).is_file():
            source=marker.read_text(encoding="utf8")
            if ID.fullmatch(source):rows.append((path.name,source))
    return rows


def choose_copy(root):
    # Local recovery also works if the live master can no longer start.
    while True:
        existing=copies(root)
        archives=listing(root)
        for i,(rid,bid) in enumerate(existing,1):print(f"{i}  打开副本 {rid}，来自 {bid}")
        for i,entry in enumerate(archives,1):
            print(f"B{i}  从备份 {entry['id']} 新建恢复副本",entry.get("error",""))
        if not existing and not archives:raise ValueError("当前没有备份或恢复副本。")
        choice=input("输入编号选择，直接回车退出。 ").strip().upper()
        if not choice:return None
        if re.fullmatch(r"B[1-9][0-9]{0,5}",choice) and int(choice[1:])<=len(archives):
            rid=recover(root,archives[int(choice[1:])-1]["id"])["copy"]
        elif re.fullmatch("[1-9][0-9]{0,5}",choice) and int(choice)<=len(existing):
            rid=existing[int(choice)-1][0]
        else:continue
        folder=child(child(root,"恢复副本"),rid)
        master=child(folder,BASE)
        # A used copy can legitimately have new answers and new learners. Check
        # the original inventory without requiring the old byte hashes.
        source=child(folder,"来源.txt").read_text(encoding="utf8")
        require(ID.fullmatch(source))
        expected=load(folder,source)["files"]
        current=dict(files(master))
        require(expected.keys()<=current.keys(),"恢复副本缺少学员库。请用原备份新建副本。")
        for name,path in current.items():
            inspect_db(path,name!=BASE)
        print("将使用恢复副本 "+rid+"，不会替换原库。")
        return master


def operation(master,op,p,version):
    root=root_for(master)
    try:
        if op=="list":return dict(archives=listing(root),copies=[r[0] for r in copies(root)])
        if op=="create":
            require(p=={"confirm":True} and p["confirm"] is True,"请确认备份本机开发版全部数据。")
            return create(master,version)
        if op=="verify" and set(p)=={"id"}:return summary(verify(select(root,p["id"])))
        if op=="restore" and set(p)=={"id","confirm"} and p["confirm"] is True:return recover(root,p["id"])
        raise ValueError("请选择备份操作并核对确认项。")
    except (OSError,sqlite3.Error,KeyError,TypeError,json.JSONDecodeError):
        raise ValueError("备份文件不可用。请检查文件完整性、目录权限和可用空间。") from None
