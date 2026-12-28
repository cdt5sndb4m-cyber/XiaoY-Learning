"""Double-click startup: validate listener, then open browser only after readiness."""
import argparse
import http.client
import json
import socket
import sqlite3
import sys
import threading
import time
import webbrowser
from pathlib import Path
import 学习系统 as app
from 局域网 import detect_wifi

def listener_exists(host,port):
    try:
        with socket.create_connection((host,port),timeout=0.5):return True
    except OSError:return False
def health(port,recovery=False):
    c=http.client.HTTPConnection("127.0.0.1",port,timeout=0.75)
    try:
        c.request("GET","/api/health")
        r=c.getresponse()
        if r.status!=200:return False
        data=json.loads(r.read(1024))
        return (isinstance(data,dict) and data.get("app")=="xiaoy-development" and data.get("status")=="ready"
                and data.get("version")==app.VERSION and data.get("recovery",False) is recovery)
    except (OSError,ValueError,http.client.HTTPException):return False
    finally:c.close()
def open_when_ready(port,open_browser=True,timeout=5,recovery=False):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if health(port,recovery):
            url=f"http://127.0.0.1:{port}/"
            print("学习界面已就绪："+url,flush=True)
            if open_browser:
                try:
                    if not webbrowser.open(url,new=2):print("若浏览器未自动打开，请手动访问上述地址。",flush=True)
                except (OSError,webbrowser.Error):print("若浏览器未自动打开，请手动访问上述地址。",flush=True)
            return True
        time.sleep(0.15)
    print("暂未确认学习界面已就绪，请查看本窗口错误信息。",flush=True)
    return False
def main(argv=None):
    parser=argparse.ArgumentParser(description="小小Y学习系统开发版 "+app.VERSION+" 启动器")
    parser.add_argument("--port",type=int,default=8877)
    parser.add_argument("--db",type=Path,default=app.ROOT/"数据"/"xiaoy.sqlite3")
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--recovery",action="store_true",help="打开已验证的本机恢复副本")
    parser.add_argument("--lan-auto",action="store_true",help="只读识别唯一可信私有物理 Wi-Fi")
    parser.add_argument("--lan-interface")
    parser.add_argument("--lan-ip")
    args=parser.parse_args(argv)
    if not 1024<=args.port<=65535:parser.error("端口必须为 1024–65535")
    if args.lan_auto and (args.lan_interface or args.lan_ip):parser.error("自动与显式 LAN 配置不可并用")
    if bool(args.lan_interface)!=bool(args.lan_ip):parser.error("LAN 模式必须同时提供网卡和 IP")
    lan=None; bind="127.0.0.1"
    if args.recovery:
        if args.lan_auto or args.lan_ip:parser.error("恢复副本只在本机打开。")
        if listener_exists(bind,args.port):parser.error("请先停止正在运行的开发版，再打开恢复副本。")
        try:
            args.db=app.backup.choose_copy(args.db.resolve().parent)
            if args.db is None:return 0
        except (ValueError,OSError,sqlite3.Error,EOFError) as exc:parser.error("未打开恢复副本。"+str(exc))
    if args.lan_ip or args.lan_auto:
        try:
            with app.backup.readonly(args.db) as db:
                if not app.auth.configured(db) or not db.execute("SELECT 1 FROM xiaoy_development").fetchone():
                    parser.error("请先在本机启动开发版并完成账号注册。")
        except (OSError,ValueError,sqlite3.Error):parser.error("未找到已配置的开发版，请先在本机注册。")
        try:lan=app.LanAccess(detect_wifi() if args.lan_auto else app.verify_wifi(args.lan_interface,args.lan_ip));bind=lan.binding.address
        except ValueError as e:parser.error(str(e))
    if listener_exists(bind,args.port):
        if not lan and not args.recovery and open_when_ready(args.port,not args.no_browser,2):
            print("已有学习系统在运行，不会重复启动。",flush=True);return 0
        print(f"地址 {bind}:{args.port} 已被占用。请确认原启动窗口，不会停止其他程序。",flush=True);return 2
    try:
        server=app.make_server(args.db,args.port,lan)
    except (OSError,sqlite3.Error,ValueError) as e:
        # A concurrent launcher may have started the same app between probe and bind.
        if not lan and not args.recovery and listener_exists(bind,args.port) and open_when_ready(args.port,not args.no_browser,2):return 0
        print("学习系统启动失败："+str(e),file=sys.stderr,flush=True);return 1
    if lan:
        print(f"仅同一可信私有 Wi-Fi：http://{bind}:{args.port}/（HTTP 未加密）",flush=True)
        print("仅限普通学员，首次初始化和管理须在本机进行。",flush=True)
        print("会话最长 8 小时，Ctrl+C 停止。",flush=True)
    else:
        print("正在启动学习系统。Ctrl+C 停止。",flush=True)
        threading.Thread(target=open_when_ready,args=(args.port,not args.no_browser,5,args.recovery),daemon=True).start()
    code=server.activation.take_display_code()
    if code:print("首次注册激活码（10分钟有效，仅本窗口显示）：",code,flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
    return 0
if __name__=="__main__":raise SystemExit(main())
