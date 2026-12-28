"""One local entry point. Listing the choices opens no database or network port."""
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent


def run_script(name,*args):
    return subprocess.run([sys.executable,"-B","-X","utf8",str(ROOT/name),*args],cwd=ROOT).returncode


def main():
    while True:
        print("""
  小小Y学习系统   ·   开发版
  ───────────────────────────────────
  1   本机学习        打开开发版，日常学习选这里
  2   备份恢复        选择备份或打开已有恢复副本
  3   手机续学        仅限可信的私人 Wi-Fi
  4   升级演练        用临时合成账号测试迁移和回滚
  0   退出

  按 1 登录超级管理员后可创建备份。
  按 2 前请先停止其他开发版服务。副本的修改单独保存。
  按 4 不会读取个人记录或切换正式版。
""")
        try:
            choice=input("请输入编号并按回车  ").strip()
            if choice in ("","0"):return 0
            if choice=="1":return run_script("launch.py")
            if choice=="2":return run_script("launch.py","--recovery")
            if choice=="3":
                print("手机服务用明文 HTTP 传输账号密码和作答，请勿在公共网络中使用。")
                if input("仅在可信的私人 Wi-Fi 下输入 Y 开启  ").strip().upper()=="Y":
                    return run_script("launch.py","--lan-auto","--port","8878")
                continue
            if choice=="4":
                if run_script("升级演练.py"):
                    print("演练没有通过。请保留原程序和原数据，排查上面的提示。")
                input("按回车返回启动中心  ")
                continue
            print("请输入 0 至 4。")
        except (EOFError,KeyboardInterrupt):
            return 0


if __name__=="__main__":
    raise SystemExit(main())
