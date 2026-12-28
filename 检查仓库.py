"""Check the staged Git snapshot, without opening untracked learner files."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parent
ASSET_LIST = "docs/示例校验.sha256"
BINARY_TYPES = {".png", ".docx", ".pdf"}
TEXT_TYPES = {".py", ".cmd", ".js", ".cjs", ".css", ".html", ".md", ".txt", ".json"}
SPECIAL = {"LICENSE", ".gitattributes", ".gitignore", "preview/.gitignore", ASSET_LIST}
PRIVATE_DIRS = {"数据", "数据交换", "依赖", "参考", "候选数据", "恢复副本", "便携版",
                "node_modules", "__pycache__", ".venv", ".git", ".ssh", ".codex", ".agents"}
PRIVATE_NAME = re.compile(
    r"^(?:\.env(?:\.|$)|id_(?:rsa|ed25519)|credentials?\.|secrets?\.|"
    r"学习记录-|离线练习-|小小Y核对单-|小小Y学习指导单|旧题-|空白模板-|答案-)|"
    r"\.(?:sqlite3?|db|pem|key|p12|pfx|bak|zip)(?:$|[.-])|-讲义\.txt$", re.I,
)
MARKERS = {
    "私钥或访问令牌": re.compile(
        r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----|github_pat_[A-Za-z0-9_]{20,}|"
        r"gh[pousr]_[A-Za-z0-9]{25,}|sk-[A-Za-z0-9_-]{30,}|(?:AKIA|ASIA)[A-Z0-9]{16}"
    ),
    "凭据字面量": re.compile(
        r"""(?i)\b(?:api_?key|password|access_token|passphrase|secret_token|passwd)["']?\s*"""
        r"""[:=]\s*["'][^"'\n]{8,}["']|https?://[^/\s:@]+:[^/\s@]+@"""
    ),
    "用户主目录": re.compile(r"(?i)\b[a-z]:[\\/](?:users|documents and settings)[\\/]|/(?:home|Users)/[^/\s]+/"),
    "疑似手机号": re.compile(r"(?<![a-fA-F0-9])1[3-9]\d{9}(?![a-fA-F0-9])"),
    "邮箱地址": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
}
LINK = re.compile(r"""\]\(([^)\n]+)\)|<img\b[^>]*\bsrc=["']([^"']+)["']""", re.I)


def git(*args, data=None):
    return subprocess.run(["git", *args], cwd=ROOT, input=data, stdout=subprocess.PIPE, check=True).stdout


def index():
    entries = []
    for record in git("ls-files", "--stage", "-z").split(b"\0"):
        if not record:
            continue
        info, name = record.split(b"\t", 1)
        mode, oid, stage = info.split()
        if stage != b"0" or mode not in {b"100644", b"100755"}:
            raise SystemExit("请先解决合并冲突或移除链接、子模块。")
        entries.append((name.decode("utf-8"), oid))
    raw = BytesIO(git("cat-file", "--batch", data=b"".join(oid + b"\n" for _, oid in entries)))
    result = {}
    for name, oid in entries:
        actual, kind, size = raw.readline().split()
        if actual != oid or kind != b"blob":
            raise SystemExit("无法读取暂存文件。")
        result[name] = raw.read(int(size))
        if raw.read(1) != b"\n":
            raise SystemExit("Git 文件长度不符。")
    return result


def private_path(name):
    path = PurePosixPath(name)
    return (any(p.lower() in PRIVATE_DIRS or "备份" in p or p.endswith("-private")
                or p.startswith((".migration-", ".ui-")) for p in path.parts[:-1])
            or bool(PRIVATE_NAME.search(path.name)) or "\\" in name or not name.isprintable())


def local_links(name, body):
    for match in LINK.finditer(body):
        raw = match[1] or match[2]
        url = urlsplit(raw)
        if url.scheme or url.netloc or not url.path:
            continue
        yield posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(url.path)))


def inspect(files):
    errors = []
    assets = {}
    for line in files[ASSET_LIST].decode("utf8").splitlines():
        digest, name = line.split("  ", 1)
        if not re.fullmatch(r"[a-f0-9]{64}", digest) or name in assets:
            errors.append("示例校验清单格式错误或路径重复")
        assets[name] = digest
    for name in assets:
        if name not in files or PurePosixPath(name).suffix.lower() not in BINARY_TYPES:
            errors.append(f"示例清单有多余项　{name}")

    # Keep runtime exports separate even if someone force-adds an ignored file.
    approved = set()
    for prefix in ("", "preview/"):
        rules = files[prefix + ".gitignore"].decode("utf8").splitlines()
        approved.update(prefix + r[2:] for r in rules if r.startswith("!/"))
    for name in sorted(approved - files.keys()):
        errors.append(f"缺少已列明的公开文件　{name}")
    for name, data in files.items():
        suffix = PurePosixPath(name).suffix.lower()
        if private_path(name):
            errors.append(f"疑似私有文件　{name}")
            continue
        if (name.startswith(("内容/", "preview/内容/")) or suffix in {".json", ".txt", ".html"}) and name not in approved:
            errors.append(f"数据或讲义未经确认　{name}")
        if suffix in BINARY_TYPES:
            if not name.startswith(("docs/images/", "preview/测试样例/")) or assets.get(name) != sha256(data).hexdigest():
                errors.append(f"二进制示例未经核对　{name}")
            continue
        if (name not in SPECIAL and suffix not in TEXT_TYPES) or b"\0" in data:
            errors.append(f"不支持的文件类型　{name}")
            continue
        try:
            body = data.decode("utf-8-sig")
            if suffix == ".json":
                json.loads(body)
            elif suffix == ".py":
                compile(body, name, "exec")
        except (UnicodeError, json.JSONDecodeError, SyntaxError):
            errors.append(f"编码或语法异常　{name}")
            continue
        for label, regex in MARKERS.items():
            found = regex.search(body)
            if found:
                line = 1 + body.count("\n", 0, found.start())
                errors.append(f"{label}　{name} 第 {line} 行")
        if suffix == ".md":
            for target in local_links(name, body):
                if target not in files and not any(p.startswith(target + "/") for p in files):
                    errors.append(f"文档链接目标缺失　{name} → {target}")
    return errors


def main():
    files = index()
    errors = inspect(files)
    if errors:
        raise SystemExit("\n".join(errors))
    subprocess.run(["git", "diff", "--cached", "--check"], cwd=ROOT, check=True)
    print(f"通过　{len(files)} 个 Git 暂存文件，含 {sum(1 for p in files if PurePosixPath(p).suffix in BINARY_TYPES)} 个核准样例。")
    print("已检查文件范围、常见敏感标记、Python 语法、JSON 格式、文档相对链接和暂存差异。提交前仍需人工检查内容。")


if __name__ == "__main__":
    main()
