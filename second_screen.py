# -*- coding: utf-8 -*-
"""副屏连接服务（参考 MERIDIAN 的扫码配对第二屏模式）。

本机起一个小型 HTTP 服务（默认 127.0.0.1 与局域网可访问），把当前遥测帧
以 JSON 提供给同局域网的手机 / 平板 / 第二台显示器浏览器。二维码只编码
「http://<局域网IP>:<端口>/?t=<临时令牌>」，绝不包含遥测口令；
/ api 接口校验令牌，无令牌返回 403。数据只读，不接受任何控制指令。

网页端仪表跟随岗位换岗：坐进炮塔（operator_mode=4 / 炮手）时火控区置顶，
回到驾驶员时恢复飞行概览——与桌面端火控页同一状态机。
"""
from __future__ import annotations

import json
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_PORT_CANDIDATES = (18791, 18792, 18793, 18794, 18795)


def find_lan_ip() -> str:
    """探测本机局域网 IP（不实际发包）。失败回退 127.0.0.1。"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        try:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
        finally:
            s.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return "127.0.0.1"


_PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>星巡者·星枢 · 副屏</title>
<style>
:root{--bg:#07131D;--bg2:#0B1C29;--card:#0E2434;--line:#1C3A4A;--text:#DCEBF2;--mut:#7C99A8;--dim:#4D6B7A;--cy:#59DFFF;--gold:#F0C24B;--green:#33D69F;--red:#E83828;--pink:#F0507F}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(900px 420px at 70% -10%,#12384d 0%,var(--bg) 55%);color:var(--text);font:14px/1.5 "Segoe UI","Microsoft YaHei UI",system-ui,sans-serif;padding:14px 14px 40px}
h1{font-size:19px;margin:0 0 2px;letter-spacing:.5px}h1 span{color:var(--cy)}
.sub{color:var(--mut);font-size:12px;margin-bottom:12px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.dot{width:8px;height:8px;border-radius:50%;display:inline-block;margin-right:5px}
.station{background:linear-gradient(180deg,#102838,#0D2231);border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin-bottom:12px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}
.station .role{font-size:17px;font-weight:700}
.station .seat{color:var(--mut);font-size:12px;word-break:break-all}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px}
.card{background:linear-gradient(180deg,#102838,#0D2231);border:1px solid var(--line);border-radius:12px;padding:10px 14px}
.card.hot{border-color:var(--gold);box-shadow:0 0 14px rgba(240,194,75,.12)}
.card.cy{border-color:rgba(89,223,255,.55)}
.card h2{font-size:13px;margin:0 0 8px;color:var(--cy);letter-spacing:1px;font-weight:650}
.card.hot h2{color:var(--gold)}
.row{display:flex;justify-content:space-between;gap:8px;padding:4px 0;border-bottom:1px dashed rgba(28,58,74,.55);font-size:13px}
.row:last-child{border-bottom:none}
.row .k{color:var(--mut)} .row .v{font-weight:600;text-align:right;word-break:break-all}
.row .v.g{color:var(--green)} .row .v.gold{color:var(--gold)} .row .v.cy{color:var(--cy)} .row .v.r{color:var(--red)}
.led{display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:6px;vertical-align:1px}
.note{color:var(--dim);font-size:11.5px;margin-top:10px}
.off{color:var(--dim);padding:20px 0;text-align:center}
</style></head><body>
<h1>星巡者·星枢 <span>副屏</span></h1>
<div class="sub"><span><span id="conn-dot" class="dot" style="background:var(--red)"></span><span id="conn-t">等待连接…</span></span><span id="fps" style="color:var(--dim)"></span><span style="color:var(--dim)">数据只读 · 官方遥测 · 不含任何控制</span></div>
<div class="station"><div><div class="role" id="role">—</div><div class="seat" id="seat"></div></div><div style="color:var(--dim);font-size:11.5px" id="follow">仪表跟随岗位自动换岗</div></div>
<div class="grid">
 <div class="card" id="c-fire"><h2>火控 · 当前武器组</h2><div id="fire"><div class="off">等待数据</div></div></div>
 <div class="card" id="c-qt"><h2>量子跃迁</h2><div id="qt"><div class="off">等待数据</div></div></div>
 <div class="card" id="c-ship"><h2>飞船状态</h2><div id="ship"><div class="off">等待数据</div></div></div>
 <div class="card" id="c-loc"><h2>位置</h2><div id="loc"><div class="off">等待数据</div></div></div>
</div>
<div class="note">弹药计数与射击模式为官方遥测未提供的字段，此处不显示臆造数值。数据来自本机星巡者·星枢，与桌面端一致。</div>
<script>
const T=new URLSearchParams(location.search).get('t')||'';
const $=id=>document.getElementById(id);
let lastSeq=null,lastOk=0;
function led(on,cy){return `<span class="led" style="background:${on?'var(--green)':(cy?'var(--cy)':'#234457')}"></span>`}
function row(k,v,cls){return `<div class="row"><span class="k">${k}</span><span class="v ${cls||''}">${v}</span></div>`}
function render(d){
 const st=d.status||{},f=d.frame||{};
 $('conn-dot').style.background=st.connected?'var(--green)':'var(--red)';
 $('conn-t').textContent=st.connected?'遥测已连接':'未连接';
 const a=(f.actor||{}).state||{},v=f.vehicle||{},w=f.weapons||{},ins=((v.flight||{}).instruments)||{};
 $('fps').textContent=d.fps?('遥测 '+d.fps+' 帧/秒 · 序号 '+((f.header||{}).seq??'—')):'';
 const role=a.crew_role||'—';
 $('role').textContent=role;
 $('seat').textContent=a.seat||'';
 const turret=role==='炮手'||a.operator_mode_code===4;
 $('c-fire').className='card hot';
 $('c-ship').className='card'+(turret?'':' cy');
 // 火控
 let fh='';
 if(v){ 
  const ws=w.weapons||[];
  if(ws.length){
   fh+=row('武器组',(w.preset_name||'—')+' · #'+(w.preset_index??'—'));
   for(const x of ws){
    const nm=(x.display||x.name||'—').replace(/\\n/g,' ');
    fh+=row(nm, led(x.ready)+ (x.ready?'就绪':(x.powered?'通电':'离线')), x.ready?'g':'');
   }
   fh+=row('云台锁定', w.gimbals_locked?'是':'否');
   fh+=row('交错射击', w.staggered_fire?'是':'否');
   const cms=w.countermeasures||[];
   for(const c of cms) fh+=row(c.type||'干扰', String(c.amount??'—'), 'gold');
  } else fh='<div class="off">当前座位未上报武器</div>';
 } else fh='<div class="off">未上船</div>';
 $('fire').innerHTML=fh;
 // 量子
 const qt=v?(v.quantum_travel||{}):{};
 let qh='';
 if(v){ qh+=row('量子引擎', qt.state||'—', qt.state_code===4?'cy':'');
  if(qt.destination) qh+=row('目的地', qt.destination);
  if(qt.eta!=null) qh+=row('预计到达', qt.eta+' s');
  if(qt.distance!=null) qh+=row('剩余距离', fmtDist(qt.distance));
 } else qh='<div class="off">未上船</div>';
 $('qt').innerHTML=qh;
 // 飞船
 let sh='';
 if(v){ 
  const sd=v.shields||{};
  const faces=(sd.faces||[]);
  sh+=row('总护盾', sd.level!=null?sd.level+'%':'—', sd.level>=80?'g':(sd.level>0?'gold':'r'));
  ['前','后','左','右'].forEach((n,i)=>{ if(faces[i]!=null) sh+=row(n+'面', faces[i]+'%'); });
  sh+=row('船体', v.health!=null?v.health+'%':'—', v.health!=null&&v.health>=80?'g':'');
  sh+=row('航速', ins.speed!=null?ins.speed+' m/s':'—');
  sh+=row('氢燃料', ins.hydrogen_fuel!=null?ins.hydrogen_fuel+'%':'—');
  sh+=row('量子燃料', ins.quantum_fuel!=null?ins.quantum_fuel+'%':'—');
  const g=ins.g_meter||{};
  sh+=row('过载', g.current!=null?g.current+' G':'—');
 } else sh='<div class="off">未上船</div>';
 $('ship').innerHTML=sh;
 // 位置
 const loc=a.location||{};
 let lh='';
 if(loc.path&&loc.path.length) lh+=row('当前位置', loc.path.join(' / '));
 lh+=row('司法管辖', loc.jurisdiction||'—');
 lh+=row('停火区', loc.armistice==null?'—':(loc.armistice?'是':'否'));
 $('loc').innerHTML=lh||'<div class="off">等待数据</div>';
 // 换岗提示
 $('follow').textContent=turret?'当前在炮塔位 · 火控面板已置顶':'驾驶位 · 飞船概览';
}
function fmtDist(m){ if(m==null)return'—'; if(m<1000)return m.toFixed(0)+' m'; const km=m/1000;
 if(km>=1e6)return (km/1e6).toFixed(2)+' Gm'; if(km>=1e5)return km.toFixed(0)+' km'; return km.toFixed(1)+' km';}
async function poll(){
 try{
  const r=await fetch('/api/frame?t='+encodeURIComponent(T),{cache:'no-store'});
  if(r.status===403){ $('conn-t').textContent='令牌无效：请重新扫码'; return; }
  const d=await r.json(); lastOk=Date.now(); render(d);
 }catch(e){ if(Date.now()-lastOk>4000){ $('conn-dot').style.background='var(--red)'; $('conn-t').textContent='连接中断，重试中…'; } }
}
poll(); setInterval(poll,600);
</script></body></html>"""


class SecondScreenServer:
    """只读遥测副屏 HTTP 服务。线程安全：update_frame() 由 Qt 主线程推送。"""

    def __init__(self):
        self._lock = threading.Lock()
        self._frame = None
        self._status = {"connected": False, "error": "", "passphrase_source": ""}
        self._fps = 0.0
        self.token = secrets.token_hex(3)           # 6 位十六进制临时令牌
        self.port = None
        self.lan_ip = find_lan_ip()
        self._httpd = None
        self._thread = None
        for port in _PORT_CANDIDATES:
            try:
                self._httpd = ThreadingHTTPServer(("0.0.0.0", port), self._make_handler())
                self.port = port
                break
            except OSError:
                continue
        if self._httpd is not None:
            self._thread = threading.Thread(target=self._httpd.serve_forever,
                                            name="starhelm-second-screen", daemon=True)
            self._thread.start()

    # ---------------------------------------------------------------- API
    @property
    def running(self) -> bool:
        return self._httpd is not None

    def url(self) -> str:
        if not self.running:
            return ""
        return f"http://{self.lan_ip}:{self.port}/?t={self.token}"

    def update_frame(self, frame: dict | None, status: dict | None = None, fps: float = 0.0):
        with self._lock:
            self._frame = frame
            if status is not None:
                self._status = dict(status)
            self._fps = float(fps)

    def stop(self):
        if self._httpd is not None:
            threading.Thread(target=self._httpd.shutdown, daemon=True).start()

    # ------------------------------------------------------------- handler
    def _make_handler(self):
        srv = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):  # 静默访问日志
                pass

            def _send(self, code: int, body: bytes, ctype: str):
                try:
                    self.send_response(code)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def _authed(self) -> bool:
                q = self.path.split("?", 1)
                if len(q) < 2:
                    return False
                for kv in q[1].split("&"):
                    if kv.startswith("t=") and kv[2:] == srv.token:
                        return True
                return False

            def do_GET(self):
                path = self.path.split("?", 1)[0]
                if path == "/":
                    body = _PAGE.encode("utf-8")
                    self._send(200, body, "text/html; charset=utf-8")
                elif path == "/api/ping":
                    self._send(200, b'{"ok":true}', "application/json")
                elif path == "/api/frame":
                    if not self._authed():
                        self._send(403, b'{"error":"bad token"}', "application/json")
                        return
                    with srv._lock:
                        payload = json.dumps({
                            "frame": srv._frame, "status": srv._status,
                            "fps": round(srv._fps, 1), "now": time.time(),
                        }, ensure_ascii=False, default=str).encode("utf-8")
                    self._send(200, payload, "application/json; charset=utf-8")
                else:
                    self._send(404, b"not found", "text/plain")

        return Handler
