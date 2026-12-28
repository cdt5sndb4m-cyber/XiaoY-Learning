"""Offline, conservative GIFT/Aiken to XiaoY-Learning questions v1 (Python 3.12)."""
import re
import unicodedata
FALLBACK = "原题未提供解析，请结合原题来源复核。"
ID = re.compile(r"[A-Za-z0-9._-]{1,80}")
MEDIA = re.compile(
    r"<|!\s*\[|@@PLUGINFILE@@|\b(?:data|javascript|vbscript|file)\s*:|"
    r"://|&(?:lt|#0*60|#x0*3c);|\[(?:html|markdown|moodle|img|audio|video|embed)\b",
    re.I,
)


class Invalid(ValueError):
    pass


def check(ok, reason):
    if not ok:
        raise Invalid(reason)


def clean(value, label, limit=5000):
    value = value.strip()
    check(0 < len(value) <= limit, f"{label}需为 1–{limit} 字符")
    check(not MEDIA.search(value), f"{label}含富文本、链接、媒体或保留符号，需人工整理")
    return value


def printable(value):
    return all(ch in "\n\t" or unicodedata.category(ch) not in
               {"Cc", "Cf", "Cs", "Zl", "Zp"} for ch in value)


def key(value):
    return " ".join(unicodedata.normalize("NFC", value).split())


def blocks(text):
    group = []
    for number, raw in enumerate(text.split("\n"), 1):
        line = raw.strip()
        if line:
            group.append((number, line))
        elif group:
            yield group
            group = []
    if group:
        yield group


def aiken(group):
    lines = [s for _, s in group]
    check(not any(s.startswith(("//", "#", "$CATEGORY", "::")) for s in lines),
          "Aiken 不支持注释、标题或类别指令")
    check(4 <= len(lines) <= 12, "Aiken 每块需单行题干、2–10 项及单行答案，题间留空行")
    check(not re.match(r"(?i)(?:answer\s*[:：]|[a-z][.)]\s)", lines[0]),
          "Aiken 缺题干或题干开头与选项或答案混淆")
    opts = []
    for n, line in group[1:-1]:
        m = re.fullmatch(r"([A-J])[.)] +(.+)", line)
        check(m and ord(m[1]) == 65 + len(opts),
              f"第 {n} 行选项须从 A 连续大写，后接句点或右括号及空格")
        check(not m[2].lstrip().startswith("%"), f"第 {n} 行疑似权重，Aiken 只支持单选")
        opts.append(m[2])
    ans = re.fullmatch(r"ANSWER: +([A-J])", lines[-1])
    check(ans and ord(ans[1]) - 65 < len(opts), "末行须为 ANSWER: 大写单字母，且在选项内")
    return lines[0], "single", opts, ord(ans[1]) - 65, FALLBACK, {}


# Temporary placeholders cannot appear in validated input. They protect escaped
# literals during tokenization and are restored exactly once, never re-parsed.
ESC = {ch: chr(i) for i, ch in enumerate("~=#{}:n", 1)}
RESTORE = str.maketrans({v: ("\n" if k == "n" else k) for k, v in ESC.items()})


def mask(match):
    c = match[1]
    check(c in ESC, r"未知或残缺转义，仅接受 \~ \= \# \{ \} \: \n")
    return ESC[c]


def literal(s):
    check(not re.search(r"[~=#{}:]", s), r"文本含 GIFT 控制符，字面符号需用反斜杠转义")
    s = s.translate(RESTORE).strip()
    check(not s.startswith("["), "未知或位置不正确的格式标记，限题干前单个 [plain]")
    return s


def gift_comments(group):
    meta, body = {}, []
    for n, line in group:
        if not line.startswith("//"):
            body.append(line)
            continue
        rest = line[2:].strip()
        if not rest.startswith("["):
            meta["comments"] = meta.get("comments", 0) + 1
            continue
        check(not body, f"第 {n} 行元数据须在题干前，且与题干同块")
        check(len(rest) <= 1000, "单行元数据过长")
        for token in re.findall(r"\[[^\[\]]*\]|[^\s]+", rest):
            m = re.fullmatch(r"\[(id|tag|xy):([^\[\]]+)\]", token)
            check(m, f"第 {n} 行元数据无效，仅支持 [id:…] [tag:…] [xy:exact]")
            k, v = m[1], m[2]
            if k == "tag":
                meta.setdefault("tags", []).append(clean(v, "标签", 80))
            elif k == "id":
                check("id" not in meta and ID.fullmatch(v), "原题 ID 重复或格式无效")
                meta["id"] = v
            else:
                check("exact" not in meta and v == "exact", "多选声明无效或重复")
                meta["exact"] = True
    check(body or not (meta.keys() - {"comments"}), "孤立的元数据，请与题干放在同块")
    return meta, "\n".join(body)


def gift(group):
    meta, raw = gift_comments(group)
    if not raw:
        return None
    check("$CATEGORY" not in raw.upper(), "不自动映射 $CATEGORY，请按章节拆分")
    check("//" not in raw, "不支持行内 // 注释或链接")
    text = re.sub(r"\\([^\n]?)", mask, raw)
    if text.startswith("::"):
        part, end, text = text[2:].partition("::")
        check(end, "GIFT 标题缺少结束 ::")
        meta["title"] = clean(literal(part), "标题", 500)
        text = text.strip()
    text = text.removeprefix("[plain]").strip()
    check(text.count("{") == text.count("}") == 1 and text.endswith("}"),
          "只接受题末一组 {...}，拒绝填空、嵌套、尾随文字或缺少题间空行")
    prompt, body = text[:-1].split("{")
    prompt = literal(prompt)
    body = body.strip()
    check(not body.startswith("#"), "不转换数值、区间或容差题")
    check("->" not in body, "不转换配对题")
    check(not re.search(r"\[(?:plain|html|markdown|moodle)\]", body, re.I),
          "答案和反馈中不接受格式标记")
    body, sep, feedback = body.partition("####")
    check("#" not in body + feedback, "不支持逐项反馈或多个总反馈，限末尾一次 #### 总反馈")
    explanation = clean(literal(feedback), "总反馈") if sep else FALLBACK
    body = body.strip()
    if body in ("T", "F", "TRUE", "FALSE"):
        check("exact" not in meta, "判断题不接受多选声明")
        return prompt, "boolean", [], body in ("T", "TRUE"), explanation, meta

    check(body.startswith(("=", "~")), "仅接受单选、明确声明的全对多选及大写判断题")
    check(not re.search(r"[=~]\s*%|%[^%=~\n]*%", body), "不转换加权、部分分或负分选项")
    check("~" in body, "全为等号可能是简答题，不能推断为选择题")
    check(body.count("=") + body.count("~") <= 10, "最多 10 个选项，请检查未转义符号")
    opts, correct = [], []
    for mark, item in re.findall(r"([=~])([^=~]*)", body):
        if mark == "=":
            correct.append(len(opts))
        opts.append(literal(item))
    check(correct, "没有正确选项")
    if len(correct) == 1:
        check("exact" not in meta, "全对多选声明至少需要两个正确项")
        return prompt, "single", opts, correct[0], explanation, meta
    check(meta.get("exact"), "多个等号有歧义，须逐题确认全对才得分并在题前加 // [xy:exact]")
    return prompt, "multiple", opts, correct, explanation, meta
