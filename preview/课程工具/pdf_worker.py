"""Optional PDF reader. Run as an isolated child, never imported into the host."""
from io import BytesIO
import json
import logging
import sys

MAX_PAGES = 100
MAX_TEXT = 120000
MIB = 1024 * 1024


def fail(code, message):
    return dict(error=code, message=message)


def no_actions(event, args):
    # Guard against external decoders and network calls during parsing.
    if event.startswith(("subprocess.", "socket.", "os.exec", "os.spawn", "os.startfile",
                         "os.system", "os.posix_spawn", "_winapi.CreateProcess")):
        raise PermissionError("external operation disabled")


def extract():
    try:
        import pypdf
        from pypdf import filters
    except ImportError:
        return fail("pdf_unavailable", "PDF 待支持。当前 Python 无可用的本地 pypdf，不联网安装。")
    if pypdf.__version__ != "6.21.4":
        return fail("pdf_unavailable", "PDF 待支持。当前 pypdf 版本尚未在此候选中验证。")
    for name in ("ZLIB_MAX_OUTPUT_LENGTH", "RUN_LENGTH_MAX_OUTPUT_LENGTH", "LZW_MAX_OUTPUT_LENGTH",
                 "MAX_ARRAY_BASED_STREAM_OUTPUT_LENGTH", "MAX_DECLARED_STREAM_LENGTH"):
        setattr(filters, name, 12*MIB)
    logging.disable(logging.CRITICAL)
    sys.addaudithook(no_actions)
    data = sys.stdin.buffer.read(8*MIB+1)
    if len(data) > 8*MIB:
        return fail("size", "PDF 超过 8 MiB。")
    reader = pypdf.PdfReader(BytesIO(data), strict=True, xref_stream_maximum_entries=100000)
    if reader.is_encrypted:
        return fail("encrypted", "不处理加密 PDF。")
    if not 1 <= len(reader.pages) <= MAX_PAGES:
        return fail("pages", "PDF 没有页面或超过 100 页。")
    extra = any(k in reader.root_object for k in ("/Names", "/OpenAction", "/AA", "/AcroForm", "/AF"))
    pages = []
    total = 0
    for index, page in enumerate(reader.pages, 1):
        if index > MAX_PAGES:
            return fail("pages", "PDF 超过 100 页。")
        extra |= any(k in page for k in ("/Annots", "/AA", "/AF"))
        resources = page.get("/Resources")
        objects = resources is not None and "/XObject" in resources.get_object()
        text = page.extract_text()
        total += len(text)
        if total > MAX_TEXT:
            return fail("text_limit", "PDF 提取文字过长，请拆分。")
        pages.append(dict(text=text, objects=objects))
    if len(pages) != len(reader.pages):
        return fail("pages", "PDF 页数不一致，请人工核对。")
    return dict(library="pypdf "+pypdf.__version__, pages=pages, extra=extra)


if __name__ == "__main__":
    try:
        result = extract()
    except Exception:
        result = fail("pdf_invalid", "PDF 格式异常、加密或提取失败，未返回不完整正文。")
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=True).encode("ascii"))
