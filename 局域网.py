"""Optional, explicitly selected private-Wi-Fi access; no network setting changes."""
import ipaddress, json, os, subprocess
from dataclasses import dataclass


PRIVATE = tuple(ipaddress.IPv4Network(x) for x in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
@dataclass(frozen=True)
class WifiBinding:
    address: str
    prefix: int
    def __post_init__(self):
        a=ipaddress.IPv4Address(self.address)
        n=ipaddress.IPv4Network(f"{a}/{self.prefix}",strict=False)
        if not any(n.subnet_of(p) for p in PRIVATE) or not 8<=self.prefix<=30 or a in (n.network_address,n.broadcast_address):
            raise ValueError("必须选择 RFC1918 私有 Wi-Fi IPv4 与有效子网，不能绑定公网、VPN 或全接口")
    @property
    def network(self):return ipaddress.IPv4Network(f"{self.address}/{self.prefix}",strict=False)

def verify_wifi(alias,address):
    """Read the current Windows connection/physical adapter; reject stale or unverified selections."""
    if os.name!="nt":raise ValueError("局域网模式仅支持本机 Windows Wi-Fi 核验")
    if not isinstance(alias,str) or not alias or len(alias)>128:raise ValueError("请明确指定物理 WLAN 网卡名")
    try:address=str(ipaddress.IPv4Address(address))
    except ValueError:raise ValueError("请提供明确的私有 IPv4 地址") from None
    ps=r'''
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
$p=@(Get-NetConnectionProfile -InterfaceAlias $env:Y_LEARNING_WIFI_ALIAS)
if($p.Count -ne 1){throw 'Profile unavailable'}
$a=@(Get-NetAdapter -Physical | Where-Object InterfaceIndex -eq $p[0].InterfaceIndex)
if($a.Count -ne 1){throw 'Physical adapter unavailable'}
$ips=@(Get-NetIPAddress -InterfaceIndex $p[0].InterfaceIndex -AddressFamily IPv4 | Where-Object AddressState -eq Preferred | Select-Object IPAddress,PrefixLength)
[pscustomobject]@{Profile=$p[0].NetworkCategory.ToString(); Status=$a[0].Status.ToString(); Media=$a[0].PhysicalMediaType.ToString(); IPs=$ips}|ConvertTo-Json -Depth 4 -Compress
'''
    env=dict(os.environ,Y_LEARNING_WIFI_ALIAS=alias)
    try:
        r=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",ps],env=env,capture_output=True,timeout=15,check=True)
        d=json.loads(r.stdout.decode("utf-8-sig"))
    except (subprocess.SubprocessError,UnicodeError,ValueError,OSError):
        raise ValueError("无法只读核验 Windows 私有物理 Wi-Fi 网卡；未开启局域网服务") from None
    if d.get("Profile")!="Private" or d.get("Status")!="Up" or d.get("Media") not in ("Native 802.11","Wireless LAN"):
        raise ValueError("仅允许 Private 网络配置下的已连接物理 Wi-Fi 网卡，禁止 VPN、有线、公用网络")
    for ip in d.get("IPs",[]):
        if ip.get("IPAddress")==address:return WifiBinding(address,int(ip["PrefixLength"]))
    raise ValueError("指定 IP 不再属于已选物理 Wi-Fi 网卡；请重新查询地址")



def detect_wifi():
    """Read only: pick exactly one preferred RFC1918 IPv4 on a physical private Wi-Fi."""
    if os.name!="nt":raise ValueError("自动局域网识别仅支持 Windows；默认使用本机模式")
    ps = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
$result=@()
$profiles=@(Get-NetConnectionProfile | Where-Object NetworkCategory -eq Private)
foreach($p in $profiles){
  $a=@(Get-NetAdapter -Physical | Where-Object InterfaceIndex -eq $p.InterfaceIndex)
  if($a.Count -ne 1 -or $a[0].Status -ne 'Up' -or $a[0].PhysicalMediaType.ToString() -notin @('Native 802.11','Wireless LAN')){continue}
  $ips=@(Get-NetIPAddress -InterfaceIndex $p.InterfaceIndex -AddressFamily IPv4 | Where-Object AddressState -eq Preferred)
  foreach($ip in $ips){$result += [pscustomobject]@{Alias=$p.InterfaceAlias;IPAddress=$ip.IPAddress;PrefixLength=$ip.PrefixLength}}
}
ConvertTo-Json -InputObject @($result) -Compress
"""
    try:
        r=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",ps],capture_output=True,timeout=15,check=True)
        rows=json.loads(r.stdout.decode("utf-8-sig"))
    except (subprocess.SubprocessError,UnicodeError,ValueError,OSError):
        raise ValueError("无法只读识别可信物理 Wi-Fi；未开启 LAN") from None
    candidates=[]
    for row in rows:
        try:WifiBinding(row["IPAddress"],int(row["PrefixLength"]))
        except (ValueError,TypeError,KeyError):continue
        candidates.append((row["Alias"],row["IPAddress"]))
    if len(candidates)!=1:raise ValueError("未找到唯一可信物理 Wi-Fi；请通过 --lan-interface 和 --lan-ip 显式指定")
    return verify_wifi(*candidates[0])

class LanAccess:
    def __init__(self,binding):
        self.binding=binding
    def permits_peer(self,address):
        try:return ipaddress.IPv4Address(address) in self.binding.network
        except ValueError:return False
