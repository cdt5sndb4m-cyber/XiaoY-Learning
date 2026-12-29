"""Exercise the preview with temporary synthetic accounts and databases."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SUITES = (
    "测试资料库", "测试动手实验", "测试图解指导", "测试图解情境", "测试图解回忆", "测试今日学习",
    "测试自主检查", "测试把握核对", "测试迁移验证", "测试周报重点", "测试再讲验证",
    "测试隔天再讲", "测试追问", "测试分步提示", "测试指导对照", "测试复习效果",
    "测试换题", "测试知识点", "测试订正", "升级演练", "测试日常", "测试制作",
    "测试路径", "测试续学", "测试局域网", "测试学习系统", "测试学习反馈",
    "测试课程离线", "测试桌面界面",
)


def main():
    parser = argparse.ArgumentParser(description="仅在临时目录中运行合成测试")
    parser.add_argument("--require-fsrs", action="store_true",
                        help="要求本地锁定版本的 FSRS，并在 Windows 完成合成升级演练")
    args = parser.parse_args()
    if not __debug__:
        parser.error("测试需要启用断言，请关闭 -O 和 PYTHONOPTIMIZE。")
    import 学习反馈 as learning
    can_rehearse = os.name == "nt" and learning.available()
    if args.require_fsrs and not can_rehearse:
        parser.error("升级演练需要 Windows 和仓库根目录的可选 FSRS 依赖，详见 preview/README.md。")
    skipped = []
    for name in SUITES:
        if name == "升级演练" and not can_rehearse:
            print("SKIP 升级演练需要 Windows 和仓库根目录的可选 FSRS 依赖。", flush=True)
            skipped.append(name)
            continue
        print(name, flush=True)
        subprocess.run([sys.executable, "-X", "utf8", "-B", name + ".py"], cwd=ROOT, check=True)
    print(f"{len(SUITES) - len(skipped)}/{len(SUITES)} suites completed. "
          f"{len(skipped)} skipped. See individual output for optional checks.")


if __name__ == "__main__":
    main()
