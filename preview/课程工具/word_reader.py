"""Conservative, read-only subset of transitional WordprocessingML."""
from io import BytesIO
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, BadZipFile, ZIP_DEFLATED, ZIP_STORED
import zlib

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
CT = "{http://schemas.openxmlformats.org/package/2006/content-types}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
DOC = "word/document.xml"
MIB = 1024 * 1024


class ImportProblem(Exception):
    def __init__(self, code, message, at="file"):
        super().__init__(message)
        self.code, self.at = code, at


def require(ok, message="DOCX 包结构不符或不在支持范围。"):
    if not ok:
        raise ImportProblem("docx_package", message)


def xml(package, name):
    info = package.getinfo(name)
    require(info.file_size <= 4*MIB, "单个 XML 超过 4 MiB。")
    raw = package.read(info)
    require(len(raw) == info.file_size and b"\x00" not in raw, "XML 长度或编码异常。")
    value = raw.decode("utf-8-sig")
    require(not re.search(r"<!\s*(?:DOCTYPE|ENTITY)", value, re.I), "拒绝 DTD 或实体声明。")
    root = ET.fromstring(value)
    pending = [(root, 1)]
    count = 0
    while pending:
        node, depth = pending.pop()
        count += 1
        require(depth <= 80 and count <= 100000, "XML 嵌套或节点数超限。")
        pending.extend((n, depth+1) for n in node)
    return root


def inspect_package(package, draft):
    infos = package.infolist()
    require(len(infos) <= 512 and sum(i.file_size for i in infos) <= 32*MIB, "DOCX 条目或解包大小超限。")
    seen = set()
    for info in infos:
        name = info.filename
        key = name.casefold()
        require(info.orig_filename == name and key not in seen and len(name) <= 240
                and not any(ord(c) < 32 or c in "\\:" for c in name) and not name.startswith("/")
                and not set(name.rstrip("/").split("/")) & {"", ".", ".."}, "DOCX 条目名称异常或重复。")
        seen.add(key)
        require(not info.flag_bits & 1 and info.compress_type in (ZIP_STORED, ZIP_DEFLATED)
                and info.file_size <= 250 * max(info.compress_size, 1), "压缩方式、压缩比或加密不支持。")
        require("vbaproject" not in key and "vbadata" not in key, "拒绝含宏的文档。")
        if key.startswith(("word/embeddings/", "word/activex/", "word/afchunk")):
            draft.note("attachment", name, "存在嵌入或外部对象，未打开内容。")
        if key.startswith(("word/header", "word/footer", "word/footnotes", "word/endnotes",
                           "word/comments", "word/glossary/", "word/media/", "word/charts/", "word/diagrams/")):
            draft.note("extra_part", name, "非正文或图片资源未转写，请对照原文件。")
    types = xml(package, "[Content_Types].xml")
    require(types.tag == CT+"Types")
    require(not any(re.search("macroenabled|vba", e.get("ContentType", ""), re.I) for e in types),
            "拒绝启用宏的文档。")
    require([e.get("ContentType") for e in types.findall(CT+"Override")
             if e.get("PartName") == "/"+DOC] == [MAIN])
    require("_rels/.rels" in package.namelist())
    for name in package.namelist():
        if not name.lower().endswith(".rels"):
            continue
        rels = xml(package, name)
        require(rels.tag == REL+"Relationships")
        if name == "_rels/.rels":
            roots = [e for e in rels.findall(REL+"Relationship") if e.get("Type") == OFFICE]
            require(len(roots) == 1 and roots[0].get("Target") in (DOC, "/"+DOC)
                    and roots[0].get("TargetMode", "Internal") == "Internal")
        for rel in rels:
            if rel.get("TargetMode", "Internal") != "Internal" or re.match(r"^(?:[a-z]+:|//|\\)", rel.get("Target", ""), re.I):
                draft.note("external", name, "存在外部引用，未访问目标。")
            require("vba" not in rel.get("Type", "").lower(), "拒绝含宏关系的文档。")
    doc = xml(package, DOC)
    require(doc.tag == W+"document" and len(doc.findall(W+"body")) == 1)
    return doc.find(W+"body")


def val(node, path):
    if node is not None:
        part = node.find("/".join(W + name for name in path.split("/")))
        if part is not None:
            return part.get(W+"val", "")
    return ""


def read_styles(package):
    if "word/styles.xml" not in package.namelist():
        return {}
    root = xml(package, "word/styles.xml")
    require(root.tag == W+"styles")
    return {s.get(W+"styleId"): s for s in root.findall(W+"style")
            if s.get(W+"type") == "paragraph"}


def classification(p, styles, draft, at):
    style = val(p, "pPr/pStyle")
    outline = val(p, "pPr/outlineLvl")
    numbered = val(p, "pPr/numPr/numId")
    level = val(p, "pPr/numPr/ilvl")
    labels = [style]
    current = style
    visited = set()
    while current in styles and current not in visited and len(visited) < 20:
        visited.add(current)
        s = styles[current]
        labels.append(val(s, "name"))
        outline = outline or val(s, "pPr/outlineLvl")
        numbered = numbered or val(s, "pPr/numPr/numId")
        level = level or val(s, "pPr/numPr/ilvl")
        current = val(s, "basedOn")
    heading = 0
    for label in labels:
        match = re.fullmatch(r"(?:Heading|标题)\s*([1-9])", label, re.I)
        if match:
            heading = int(match[1])
            break
    if outline:
        heading = int(outline)+1 if outline in tuple("012345678") else 0
    if heading > 6:
        draft.note("deep_heading", at, "标题超过六级，映射到第六级。")
    if style and style not in styles and not heading:
        draft.note("style", at, "段落样式无法解析，按可见文字核对。")
    listed = (numbered != "0" and (bool(numbered or level)
              or any(re.match(r"^(?:List\s*(?:Bullet|Number)|项目符号|编号列表)", x, re.I) for x in labels)))
    if listed:
        draft.note("list", at, "编号和层级未还原，普通列表统一加短横线，标题和表内仅保留文字。")
    return min(heading, 6), listed, dict(style=style, numId=numbered, level=level)


def paragraph(p, draft, at):
    pieces = []
    uncertain = False

    def mark(code, message, label):
        nonlocal uncertain
        draft.note(code, at, message)
        uncertain = True
        pieces.append("〔待核·"+label+"〕")

    def visit(e):
        tag = e.tag
        if tag == W+"t":
            pieces.append(e.text or "")
        elif tag == W+"tab":
            pieces.append("\t")
        elif tag in (W+"br", W+"cr"):
            pieces.append("\n")
        elif tag == W+"noBreakHyphen":
            pieces.append("\u2011")
        elif tag == W+"softHyphen":
            pieces.append("\u00ad")
        elif tag.startswith(M):
            mark("formula", "未转写 Office 数学公式。", "公式")
        elif tag in {W+"drawing", W+"pict", W+"object", W+"control", W+"contentPart"}:
            mark("object", "图片、文本框、图表或嵌入对象未展开。", "图或对象")
        elif tag in {W+"del", W+"moveFrom", W+"delText"}:
            mark("revision", "未纳入删除或移出内容，请核对修订。", "修订")
        elif tag in {W+"instrText", W+"fldChar", W+"delInstrText"}:
            mark("field", "未读取或更新域指令，仅保留缓存的可见结果。", "域")
        elif tag in {W+"pPr", W+"rPr", W+"bookmarkStart", W+"bookmarkEnd", W+"proofErr",
                     W+"lastRenderedPageBreak", W+"permStart", W+"permEnd"}:
            return
        elif tag in {W+"r", W+"hyperlink", W+"ins", W+"moveTo", W+"fldSimple", W+"smartTag",
                     W+"sdt", W+"sdtContent", W+"customXml", W+"dir", W+"bdo"}:
            if tag == W+"hyperlink":
                draft.note("hyperlink", at, "仅保留链接文字，未访问目标。")
            elif tag != W+"r":
                draft.note("wrapped", at, "有修订、域或特殊结构，仅尝试读取可见文本。")
            props = e.find(W+"rPr")
            if props is not None:
                draft.note("rich", at, "字体、强调、上下标等格式未还原。")
                if any(c.tag in (W+"vanish", W+"webHidden", W+"specVanish") for c in props):
                    mark("hidden", "有隐藏样式，保守略去此片段。", "隐藏文字")
                    return
                if any(c.tag in (W+"vertAlign", W+"strike", W+"dstrike", W+"position") for c in props):
                    mark("semantic_format", "上下标、位置或删除线可能改变含义。", "格式")
            for child in e:
                visit(child)
        elif tag in {W+"sdtPr", W+"sdtEndPr", W+"customXmlPr", W+"smartTagPr"}:
            return
        else:
            mark("inline", "脚注、符号或不支持的行内元素未转写。", "特殊内容")

    for child in p:
        visit(child)
    text = "".join(pieces).replace("\r\n", "\n").replace("\r", "\n")
    return text, uncertain


def visible(text):
    return re.sub("〔待核·[^〕]{1,12}〕", "", text)


def blocks(parent, draft, prefix):
    counts = {}
    for node in parent:
        tag = node.tag
        if tag in (W+"tcPr", W+"sectPr", W+"bookmarkStart", W+"bookmarkEnd",
                   W+"sdtPr", W+"sdtEndPr", W+"customXmlPr"):
            continue
        name = {W+"p":"p", W+"tbl":"tbl", W+"sdt":"sdt", W+"sdtContent":"sdtContent",
                W+"customXml":"customXml", W+"ins":"ins"}.get(tag, "other")
        counts[name] = counts.get(name, 0) + 1
        at = f"{prefix}/{name}[{counts[name]}]"
        if name in ("p", "tbl"):
            yield node, at
        elif name == "other":
            draft.note("block", at, "非标准段落、替代块或修订未提取，请核对原件。")
        else:
            draft.note("container", at, "特殊容器按内部正文顺序展开。")
            yield from blocks(node, draft, at)


def table(tbl, draft, at, styles):
    draft.note("table", at, "按物理行列转写，核对表头、空格和版式。只有明确的三列对比表可能生成对比记录。")
    rows = []
    safe = True
    if any(c.tag not in (W+"tblPr", W+"tblGrid", W+"tr") for c in tbl):
        draft.note("table_wrap", at, "表格中存在未展开的行容器或修订。")
        safe = False
    for i, row in enumerate(tbl.findall(W+"tr"), 1):
        where = f"{at}/tr[{i}]"
        cells = []
        if any(c.tag not in (W+"trPr", W+"tblPrEx", W+"tc") for c in row) or any(
                row.find(W+"trPr/"+W+k) is not None for k in ("gridBefore","gridAfter")):
            draft.note("row_layout", where, "行含特殊列布局或未展开的单元格容器。")
            safe = False
        for j, cell in enumerate(row.findall(W+"tc"), 1):
            loc = f"{where}/tc[{j}]"
            if any(cell.find(W+"tcPr/"+W+k) is not None for k in ("gridSpan","vMerge","hMerge")):
                draft.note("merged", loc, "含跨列或合并格，不推算逻辑列。")
                safe = False
            parts = []
            before = len(draft.issues)
            for block, pos in blocks(cell, draft, loc):
                if block.tag == W+"tbl":
                    draft.note("nested", pos, "嵌套表未展开，请查阅原件。")
                    parts.append(dict(at=pos, text="〔待核·嵌套表〕"))
                    safe = False
                    continue
                text, uncertain = paragraph(block, draft, pos)
                _, _, meta = classification(block, styles, draft, pos)
                parts.append(dict(at=pos, text=text, **meta))
                safe &= not uncertain
            if len(draft.issues) != before:
                safe &= all(issue["code"] == "rich" for issue in draft.report["issues"][before:])
            value = " / ".join(part["text"] for part in parts)
            if len(parts) != 1 or "|" in value or "\n" in value:
                draft.note("cell", loc, "多段或换行以斜杠隔开，竖线改为全角，原段落见定位表。")
                safe = False
            cells.append(dict(at=loc, paragraphs=parts, value=value.replace("|","｜").replace("\n"," / ")))
        safe &= len(cells) == 3
        rows.append((where, cells))
    if not rows:
        draft.note("empty_table", at, "表格无可处理的物理行。")
        return
    # Avoid connecting independent tables, including a preceding Markdown fragment.
    if draft.lines and draft.lines[-1]:
        draft.add("", at, "table_boundary", synthetic=True)
    comparison = safe and len(rows) >= 2 and rows[0][1][0]["value"].strip().lower() in ("维度","对比项","属性","aspect")
    for i, (where, cells) in enumerate(rows):
        values = [c["value"] for c in cells]
        line = "| " + " | ".join(values) + " |"
        if not comparison:
            line = "    " + line  # parser skips indented text; no invented header or relations
        draft.add(line, where, "table_row", evidence=visible("".join(values)), cells=cells)
        if i == 0 and comparison:
            draft.add("| --- | --- | --- |", where, "table_separator", synthetic=True)
    draft.add("", at, "table_boundary", synthetic=True)


def extract_docx(data, draft):
    require(data.startswith(b"PK\x03\x04") and data.count(b"PK\x01\x02") <= 512)
    try:
        with ZipFile(BytesIO(data)) as package:
            body = inspect_package(package, draft)
            styles = read_styles(package)
            draft.note("word_layout", DOC, "仅提取正文，样式、分页、自动编号、公式和图形无法保真。请核对原件，尤其是强调与隐藏格式。")
            for node, at in blocks(body, draft, DOC+"/body"):
                if node.tag == W+"tbl":
                    table(node, draft, at, styles)
                    continue
                text, _ = paragraph(node, draft, at)
                heading, listed, meta = classification(node, styles, draft, at)
                if "\n" in text:
                    draft.note("break", at, "段内硬换行按多行映射，仅首行加结构标记。")
                for i, part in enumerate(text.split("\n"), 1):
                    kind, marker = "paragraph", ""
                    if i == 1 and part.strip():
                        if heading:
                            kind, marker = "heading", "#"*heading+" "
                        elif listed:
                            kind, marker = "list", "- "
                    draft.add(marker + part, at, kind, evidence=visible(part), subline=i, **meta)
    except (BadZipFile, KeyError, ValueError, OSError, ET.ParseError, RuntimeError, NotImplementedError,
            OverflowError, EOFError, zlib.error) as exc:
        raise ImportProblem("docx_invalid", "DOCX 缺失必要部件，或 ZIP、XML 内容损坏。") from exc
