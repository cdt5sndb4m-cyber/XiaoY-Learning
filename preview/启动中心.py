"""One local entry point. Listing the choices opens no database or network port."""
from pathlib import Path
import subprocess
import sys
import webbrowser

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
  5   自学资料库      打开离线读本、短课和图解，无需账号
  0   退出

  按 1 登录超级管理员后可创建备份。
  按 2 前请先停止其他开发版服务。副本的修改单独保存。
  按 4 不会读取个人记录或切换正式版。
  按 5 的记录只留在当前页面。想保存进度请按 1。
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
            if choice=="5":
                file=ROOT/"小小Y自学资料库.html"
                if file.is_file():
                    try:
                        if webbrowser.open(file.as_uri(),new=2):return 0
                    except (OSError,webbrowser.Error):
                        pass
                    print("请用浏览器手动打开",file)
                else:
                    print("没有找到小小Y自学资料库.html，请确认已完整解压预览版。")
                continue
            print("请输入 0 至 5。")
        except (EOFError,KeyboardInterrupt):
            return 0


if __name__=="__main__":
    raise SystemExit(main())
