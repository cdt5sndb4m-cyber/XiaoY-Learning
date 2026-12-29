"""Chrome launch settings shared by the offline and loopback tests."""
import os
from pathlib import Path
import shutil
import subprocess

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def find_chrome():
    if override := os.environ.get("CHROME_BIN"):
        executable = Path(override)
        if executable.is_file() and os.access(executable, os.X_OK):
            return executable.absolute()
        raise SystemExit("CHROME_BIN 必须指向可执行的 Chrome 或 Chromium 文件。")
    if os.name == "nt":
        return Path(os.environ["ProgramFiles"]) / "Google/Chrome/Application/chrome.exe"
    for name in ("chrome-headless-shell", "chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        executable = shutil.which(name)
        if executable:
            return Path(executable).absolute()
    raise SystemExit("浏览器测试需要 Chromium 或 Google Chrome，请检查 PATH 或设置 CHROME_BIN。")
