"""Open the generated reader and a temporary, synthetic app with headless Chrome."""
import argparse
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from 测试图解回忆 import actors, app, run, stop, DAY
from 构建资料库 import ROOT, OUTPUT


CHROME = Path(os.environ.get("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe"
PROBE = (ROOT / "资料库浏览器检查.js").read_text(encoding="utf-8")


def frame(source, width):
    if width >= 520:
        return source
    # Test narrow CSS viewports even in browser builds that enforce a minimum top-level width.
    return ('<!doctype html><meta charset="utf-8"><body>'
            f'<iframe width="{width}" height="860" srcdoc="{html.escape(source, quote=True)}"></iframe></body>')


def verify(browser, folder, width, stage, url):
    result = subprocess.run([
        str(browser), "--headless", "--no-first-run", "--no-default-browser-check",
        "--disable-sync", "--disable-extensions", "--disable-default-apps",
        "--disable-background-networking", "--disable-component-update", "--disable-gpu",
        "--disable-crash-reporter", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
        "--user-data-dir=" + str(folder / stage), "--force-device-scale-factor=1",
        f"--window-size={max(width, 520)},960", "--virtual-time-budget=30000", "--dump-dom", url,
    ], cwd=folder, capture_output=True, timeout=90,
        env={**os.environ, "TEMP": str(folder), "TMP": str(folder)},
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    mark = re.search(rb'data-audit="([^"]+)"', result.stdout)
    audit = mark[1].decode("utf-8", "replace") if mark else "no probe marker"
    if result.returncode or audit != "PASS":
        raise AssertionError((width, stage, result.returncode, audit))
    print("PASS", width, stage, flush=True)


def public(browser, width):
    with tempfile.TemporaryDirectory(prefix="xy-library-") as tmp:
        folder = Path(tmp)
        page = folder / "offline.html"
        probe = f'const probeWidth={width},probeStage="public";\n' + PROBE
        source = OUTPUT.read_text(encoding="utf-8").replace("</body>", "<script>" + probe + "</script></body>")
        page.write_text(frame(source, width), encoding="utf-8")
        verify(browser, folder, width, "public", page.as_uri())


def signed_in(browser, width):
    root, clock = app.ROOT, app.now
    with tempfile.TemporaryDirectory(prefix="xy-account-shelf-") as tmp:
        folder = Path(tmp)
        shutil.copytree(ROOT / "界面", folder / "界面")
        shutil.copytree(ROOT / "内容", folder / "内容")
        db = folder / "synthetic.sqlite3"
        app.ROOT = folder
        server, thread, base = run(db)
        try:
            creds = actors.creds[str(db), "learner"]
            index = folder / "界面" / "index.html"
            index.write_text(frame(index.read_text(encoding="utf-8"), width), encoding="utf-8")
            script = folder / "界面" / "shelf-host.js"
            original = script.read_text(encoding="utf-8")
            moment = app.now()
            for i, stage in enumerate(("start", "resume")):
                app.now = lambda: moment + i*DAY
                probe = f'const probeCredentials={json.dumps(creds)},probeWidth={width},probeStage="{stage}";\n'
                script.write_text(original + "\n" + probe + PROBE, encoding="utf-8")
                verify(browser, folder, width, stage, base + "/")
        finally:
            stop(server, thread)
            app.ROOT, app.now = root, clock


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--chrome", type=Path, default=CHROME)
    parser.add_argument("--width", type=int, action="append")
    parser.add_argument("--only", choices=["public", "account"])
    args = parser.parse_args()
    if not args.chrome.is_file():
        parser.error("请通过 --chrome 指定本机 Chrome 浏览器的路径。")
    for width in args.width or (360, 1280):
        if args.only != "account":
            public(args.chrome, width)
        if args.only != "public":
            signed_in(args.chrome, width)


if __name__ == "__main__":
    main()
