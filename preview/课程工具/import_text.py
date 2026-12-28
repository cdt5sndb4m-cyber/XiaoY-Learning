"""Offline lecture import. Only a successful, verified parse produces lecture.json."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
from .word_reader import extract_docx, ImportProblem

MIB = 1024 * 1024
LIMITS = {".txt": MIB, ".md": MIB, ".markdown": MIB, ".docx": 12*MIB, ".pdf": 8*MIB}
VERSION = "xiaoy.text-import/1"


def units(value):
    return len(value.encode("utf-16-le")) // 2


def readable(value):
    return any(c.isalnum() for c in value)


def lf(value):
    return value.replace("\r\n", "\n").replace("\r", "\n")


class Draft:
    def __init__(self, report):
        self.report = report
        self.lines = []
        self.origins = []
        self.length = 0
        self.has_text = False
        self.issues = set()

    def note(self, code, at, message):
        key = (code, at)
        if key in self.issues:
            return
        if len(self.issues) >= 5000:
            raise ImportProblem("issue_limit", "核对项超过 5000，请拆分后复核。")
        self.issues.add(key)
        self.report["issues"].append(dict(code=code, at=at, message=message))

    def add(self, text, at, kind, *, evidence=None, **extra):
        if any(c in text for c in "\r\n") or any(
                unicodedata.category(c) in ("Cc", "Cs") and c != "\t" for c in text):
            raise ImportProblem("control", "存在二进制或异常控制字符。", at)
        width = units(text)
        self.length += width + bool(self.lines)
        if width > 512 or self.length > 120000 or len(self.lines) >= 5000:
            raise ImportProblem("text_limit", "超过 512 单位/行、120000 单位或 5000 行，请拆分。", at)
        if "\ufffd" in text or any(unicodedata.category(c) in ("Co", "Cf", "Zl", "Zp") for c in text):
            self.note("encoding", at, "含替换符、私用字或不可见字符，请核对编码、顺序与断行。")
        self.has_text |= readable(text if evidence is None else evidence)
        self.lines.append(text)
        self.origins.append(dict(line=len(self.lines), at=at, kind=kind, **extra))


def plain(data, draft, markdown):
    try:
        value = lf(data.decode("utf-8-sig", "strict"))
    except UnicodeError:
        raise ImportProblem("utf8", "仅接受 UTF-8 文本，可带 BOM。") from None
    if value.lstrip().startswith(("%PDF-", "PK\x03\x04", "{\\rtf", "%!PS-Adobe", "GIF87a", "GIF89a")):
        raise ImportProblem("signature", "内容为其他格式，请核对扩展名。")
    if len(value) > 120000 or value.count("\n") >= 5000:
        raise ImportProblem("text_limit", "文本过长，请拆分。")
    for i, line in enumerate(value.split("\n"), 1):
        at = f"L{i}"
        draft.add(line, at, "markdown" if markdown else "text")
        if re.search(r"!\[|<[/!a-zA-Z]|(?:\]\(|https?://)|\$\$?|\\(?:begin|frac|sqrt|\[|\()", line):
            draft.note("markup", at, "可能含图片、链接、公式或内嵌标记，仅保留原文，不加载或渲染。")


def child(command, data, seconds=12):
    try:
        result = subprocess.run(command, input=data, capture_output=True, timeout=seconds,
                                cwd=HERE, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        raise ImportProblem("timeout", "处理超时，请拆分文件或人工核对。") from None
    except (OSError, ValueError, subprocess.CalledProcessError):
        raise ImportProblem("worker", "本地处理进程失败或达到资源上限，未交付部分结果。") from None


def pdf(data, draft):
    if not re.match(rb"%PDF-(?:1\.[0-7]|2\.0)[\r\n \t]", data) or b"%%EOF" not in data[-1024:]:
        raise ImportProblem("signature", "PDF 标识或结束标记错误。")
    worker = ["-I", "-B", str(HERE / "pdf_worker.py")]
    result = child([sys.executable, *worker], data)
    if "error" in result:
        raise ImportProblem(result["error"], result["message"])
    draft.report["pdfLibrary"] = result["library"]
    draft.report["pages"] = []
    draft.note("pdf_layout", "PDF", "仅逐页提取文本。请逐页核对分栏、顺序、表格、公式、图示、字体映射与隐藏文字，未运行 OCR。")
    if result["extra"]:
        draft.note("pdf_extra", "PDF", "含批注、交互项、附件入口或表单等，未跟随或执行。")
    for page, item in enumerate(result["pages"], 1):
        at = f"page[{page}]"
        value = lf(item["text"])
        # Ignore recognized replacement glyphs and CID placeholders in the quality count.
        probe = re.sub(r"\(cid:\d+\)", "", value, flags=re.I)
        count = sum(c.isalnum() for c in probe)
        quality = "text" if count else "no_readable_text"
        if not count:
            draft.note("no_layer", at, "无可读文字，可能是扫描页、空白页或字体映射异常，请对照原页。")
        elif count < 12 or "\ufffd" in value or probe != value or not any(c.isalpha() for c in probe):
            quality = "uncertain"
            draft.note("sparse", at, "文字很少或疑似乱码，可能只提取了页码。")
        if item["objects"]:
            draft.note("pdf_objects", at, "有图片、绘图对象或表单资源，请检查是否漏字或漏图。")
        draft.report["pages"].append(dict(page=page, quality=quality, alphanumeric=count))
        if page > 1:
            draft.add("", at, "page_break", synthetic=True)
        if not count and not value.strip():
            continue
        for i, line in enumerate(value.split("\n"), 1):
            draft.add(line, f"{at}/L{i}", "pdf", evidence=line if count else "", page=page, pageLine=i)


def parse_lecture(source):
    node = shutil.which("node")
    if not node:
        raise ImportProblem("node_missing", "需要本机 Node.js 来验证讲义结构。")
    response = child([node, str(HERE / "bridge.cjs")], source.encode("utf-8"))
    if not response["ok"]:
        raise ImportProblem("parser", response["message"])
    return response["result"]


def convert(name, data):
    """Input is an explicit filename plus bytes. No paths embedded in data are opened."""
    suffix = Path(name).suffix.lower()
    report = dict(version=VERSION, file=Path(name).name, format=suffix[1:], size=len(data),
                  status="rejected", issues=[])
    draft = Draft(report)
    try:
        if suffix not in LIMITS:
            raise ImportProblem("format", "仅接受 TXT、MD、Markdown、DOCX 和可选的 PDF。")
        if len(data) > LIMITS[suffix]:
            raise ImportProblem("size", "文件过大，请分章导入。")
        report["sha256"] = hashlib.sha256(data).hexdigest()
        if not data:
            raise ImportProblem("empty", "空文件。")
        if suffix == ".docx":
            extract_docx(data, draft)
        elif suffix == ".pdf":
            pdf(data, draft)
        else:
            plain(data, draft, suffix != ".txt")
        if not draft.has_text:
            raise ImportProblem("no_text", "没有提取到可读文字或数字，请人工核对原件。")
        source = "\n".join(draft.lines)
        lecture = parse_lecture(source)
        pending = [r["line"] for r in lecture["rows"] if r["status"] == "pending"]
        if pending or lecture["ignored"] or lecture["skipped"]:
            draft.note("coverage", "lecture", "有待核、跳过或未匹配行，请对照规范化全文及结构记录。")
        report.update(status="review" if report["issues"] else "ready",
                      sourceSha256=hashlib.sha256(source.encode("utf-8")).hexdigest(),
                      lines=len(draft.lines), utf16=draft.length,
                      records=len(lecture["rows"]), ignored=lecture["ignored"],
                      skipped=lecture["skipped"], pendingLines=pending)
        return dict(report=report, origins=draft.origins, lecture=lecture)
    except ImportProblem as error:
        if error.code == "pdf_unavailable":
            report["status"] = "unsupported"
        report["failure"] = dict(code=error.code, at=error.at, message=str(error))
        return dict(report=report)
