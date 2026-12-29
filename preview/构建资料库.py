"""Build the single-file reader from the same public data and UI as the local app."""
import argparse
from pathlib import Path
import re

import 资料库 as shelf

ROOT = Path(__file__).resolve().parent
UI = ROOT / "界面"
OUTPUT = ROOT / "小小Y自学资料库.html"
READER = ROOT / "从小学到大学的自学读本.md"
INDEX = ROOT / "自学资料索引.md"


def render(catalog):
    def read(name):
        return (UI / name).read_text(encoding="utf-8")

    page = read("shelf.html")
    data = shelf.encode(catalog).replace("<", r"\u003c")
    css = read("shelf.css")
    if re.search(r"</style", css, re.I):
        raise ValueError("样式包含结束标签。")
    tags = {'<link rel="stylesheet" href="shelf.css">': "<style>\n" + css + "</style>"}
    for name in ("shelf-models.js", "shelf.js"):
        script = read(name)
        if re.search(r"</script", script, re.I):
            raise ValueError("脚本包含结束标签。")
        tags[f'<script src="{name}"></script>'] = "<script>\n" + script + "</script>"
    tags["</main>"] = '</main>\n<script type="application/json" id="shelf-data">' + data + "</script>"
    for tag, replacement in tags.items():
        if page.count(tag) != 1:
            raise ValueError(f"请核对模板中的 {tag}。")
        page = page.replace(tag, replacement)
    return page


def reading(data):
    """A plain-text, printable alternative to the interactive book tab."""
    lessons = {t["id"]: t for t in data["lessons"]}
    parts = [
        "# 从小学到大学的自学读本",
        "每个年级一篇。挑感兴趣的问题直接读，提示和完整解法都在文中。年级只是建议起点。"
        "文中的情境、研究和数据是练习示例。每篇末尾列出了可以继续学的短课。",
        "下载[自学资料库](小小Y自学资料库.html)后用浏览器打开，可以搜课名、操作图解、做自查题。"
        "还可以单独看[中文导读和外部来源索引](自学资料索引.md)。"
    ]
    for book in data["books"]:
        label = data["grades"][book["grade"]-1]
        parts.extend([f"## {label} · {book['title']}", book["lead"]])
        for i, (name, text) in enumerate(book["sections"]):
            parts.extend(["### " + name, text])
            if i == 1:
                rows = ["| " + " | ".join(cell.replace("|", "&#124;") for cell in row) + " |"
                        for row in book["table"]]
                rows.insert(1, "| --- | --- | --- |")
                parts.append("\n".join(rows))
        for k, title in [("prompt", "自己试试"), ("hint", "一个提示"), ("solution", "核对解法"), ("retell", "合上再讲")]:
            parts.append(f"**{title}**　{book[k]}")
        parts.append("**配套短课**　" + "、".join("《" + lessons[key]["title"] + "》" for key in book["lessons"]))
    return "\n\n".join(parts) + "\n"


def sources(data):
    parts = [
        "# 自学资料索引",
        f"这里收录 {len(data['sources'])} 份延伸资料。先读中文，再按自己的需要打开原页。"
        "英汉节译保留一小段原文，英文要点中译用中文转述所选知识点。英文材料附上关键词的英汉对照。"
        "每个阅读任务都有小小Y编写的参考解答，可以离线核对。来源网站保留各自的语言和使用条件。",
        "要找完整的例子、自查题或讲解，可以下载[自学资料库](小小Y自学资料库.html)后搜名称，"
        "也可以直接读[从小学到大学的自学读本](从小学到大学的自学读本.md)。"
    ]
    for kind in ("中文互动", "中文图解", "中文原页", "古文原页", "英汉节译", "英文要点中译"):
        parts.append("## " + kind)
        for s in data["sources"]:
            if s["kind"] != kind:
                continue
            parts.extend([f"### [{s['title']}]({s['url']})", s["author"], s["zh"]])
            if s.get("original"):
                parts.append("> " + s["original"])
            if s.get("terms"):
                parts.append("**英汉对照**　" + "　·　".join(f"{en}（{zh}）" for en, zh in s["terms"]))
            parts.append("**带着问题读**　" + s["guide"])
            parts.append("**参考解答**　" + s["example"])
            names = [t["title"] for t in data["lessons"] if s["id"] in t["sources"]]
            parts.append("**可以接着学**　" + "、".join(names))
    return "\n\n".join(parts) + "\n"


def main():
    parser = argparse.ArgumentParser(description="生成可直接双击打开的自学资料库")
    parser.add_argument("--check", action="store_true", help="只核对，不写文件")
    args = parser.parse_args()
    data = shelf.build()
    for name, text in [(OUTPUT, render(data)), (READER, reading(data)), (INDEX, sources(data))]:
        if args.check:
            if not name.exists() or text != name.read_text(encoding="utf-8"):
                raise SystemExit(f"{name.name} 与源文件不一致。请运行 构建资料库.py 重新生成。")
        else:
            name.write_text(text, encoding="utf-8", newline="\n")
    print("已核对" if args.check else "已生成", OUTPUT.name, "、读本与索引，",
          f"{len(data['lessons'])} 节短课，{len(data['books'])} 篇读本，"
          f"{len(data['routes'])} 条路线，{len(data['sources'])} 份延伸资料。")


if __name__ == "__main__":
    main()
