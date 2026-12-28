"""Separate an original correction from the first attempt on a different prompt."""
from collections import defaultdict
from itertools import groupby
import json
import unicodedata

import 学习反馈 as learning
from 学习周报 import state


SCHEMA="""
CREATE TABLE IF NOT EXISTS application_origin(
 attempt_id TEXT PRIMARY KEY REFERENCES attempt(id) ON DELETE CASCADE,
 source_id TEXT NOT NULL REFERENCES attempt(id), source_question TEXT NOT NULL, source_version INTEGER NOT NULL
);
"""


def group(q):
    return q["course"],q["chapter"],q["skill"]


def stem(q):
    return "".join(unicodedata.normalize("NFKC",q["prompt"]).casefold().split())


def ref(aid,key):
    return dict(attempt_id=aid,question_id=key[0],version=key[1])


def choices(c,questions,results):
    """One recommendation per skill. A later repeat never becomes a new first attempt."""
    current={learning.key(q):q for q in questions}
    by_group=defaultdict(list)
    for q in questions:by_group[group(q)].append(q)
    history=defaultdict(list)
    seen_ids=set()
    seen_stems=set()
    first_id={}
    first_stem={}
    def first(index,key,stamp,aid):
        when,seen=index.setdefault(key,(stamp,aid))
        if stamp==when and seen!=aid:
            # Second-resolution legacy results can have no reliable first paper.
            index[key]=(when,None)
    submitted={r["attempt_id"]:r for r in results}
    for r in sorted(results,key=learning.stamp):
        stamp=learning.stamp(r)
        for q in r["items"]:
            # A blank submission can already have disclosed the solution.
            seen_ids.add(q["id"])
            seen_stems.add(stem(q))
            first(first_id,q["id"],stamp,r["attempt_id"])
            first(first_stem,stem(q),stamp,r["attempt_id"])
            if learning.key(q) in current and learning.actual(q):
                history[learning.key(q)].append((stamp,r["attempt_id"],state(q)))

    anchors={}
    blocked=set()
    valid=set()
    for key,events in history.items():
        g=group(current[key])
        missed=False
        anchor=None
        for when,rows in groupby(events,lambda e:e[0]):
            batch=list(rows)
            if len(batch)>1:
                missed=False
                anchor=None
                last="tied"
                continue
            _,aid,last=batch[0]
            if last=="wrong":
                missed=True
                anchor=None
            elif last=="correct" and missed:
                missed=False
                anchor=(when,key,aid)
                valid.add((aid,key))
        if last!="correct":blocked.add(g)
        elif anchor and (g not in anchors or anchors[g]<anchor):anchors[g]=anchor

    opened={}
    for aid,snapshot in c.execute("SELECT id,snapshot FROM attempt WHERE result IS NULL"):
        qs=json.loads(snapshot)
        if len(qs)==1:opened[aid]=qs[0]
        for q in qs:
            seen_ids.add(q["id"])
            seen_stems.add(stem(q))
    for snapshot, in c.execute("SELECT snapshot FROM offline_pack"):
        for q in json.loads(snapshot):
            seen_ids.add(q["id"])
            seen_stems.add(stem(q))

    checks={}
    linked={}
    prompted={aid for aid, in c.execute("""SELECT h.attempt_id FROM guide_hint h
              JOIN application_origin a ON h.attempt_id=a.attempt_id""")}
    for aid,source,qid,version in c.execute("""SELECT attempt_id,source_id,source_question,source_version
            FROM application_origin ORDER BY rowid"""):
        key=(qid,version)
        result=submitted.get(aid)
        item=result["items"][0] if result else opened.get(aid)
        if not item:continue
        target=learning.key(item)
        info=dict(source=ref(source,key),target=ref(aid,target))
        if key not in current or target not in current:
            status="archived"
        elif (source,key) not in valid:
            status="changed"
        elif not result:
            status="draft" if item["id"] not in first_id and stem(item) not in first_stem else "changed"
        elif not learning.actual(item):
            status="blank"
        else:
            stamp=learning.stamp(result)
            if (stamp<=learning.stamp(submitted[source]) or first_id[item["id"]][1]!=aid
                    or first_stem[stem(item)][1]!=aid):
                status="changed"
            else:
                status={"correct":"passed","wrong":"failed","pending":"pending"}[state(item)]
        info["state"]=status
        if aid in prompted:info["hinted"]=True
        if result:
            info["target"].update(score=item["score"],points=item["points"])
            checks[aid]=info
        if status!="archived":linked[source,key]=info

    cards={}
    for g,(_,key,source) in anchors.items():
        prior=linked.get((source,key))
        if prior and prior["state"]!="draft":
            cards[g]=prior
            continue
        if g in blocked:
            cards[g]=dict(state="blocked",source=ref(source,key))
            continue
        if prior:
            cards[g]=prior
            continue
        original=current[key]
        alternatives=[q for q in by_group[g] if q["id"]!=key[0] and stem(q)!=stem(original)]
        fresh=[q for q in alternatives if q["id"] not in seen_ids and stem(q) not in seen_stems]
        if fresh:
            q=min(fresh,key=lambda x:x["id"])
            cards[g]=dict(state="ready",source=ref(source,key),
                          target=dict(question_id=q["id"],version=q["version"]))
        else:
            cards[g]=dict(state="used" if alternatives else "missing",source=ref(source,key))
    return cards,checks


def command(card):
    src,other=card["source"],card["target"]
    return dict(attempt_id=src["attempt_id"],question_id=src["question_id"],version=src["version"],
                target_id=other["question_id"],target_version=other["version"])
