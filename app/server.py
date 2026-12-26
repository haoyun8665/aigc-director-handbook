#!/usr/bin/env python3
import argparse
import hmac
import json
import re
import secrets
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
from book import build, html
from campaign import read_campaign
from export import bundle
from model import executable, generate
from pathlib import Path
from bridge import host_generate, store

class Studio(ThreadingHTTPServer):
    def __init__(self,port,host_folder=None,host_name="豆包工作"):
        super().__init__(("127.0.0.1",port),Handler)
        self.host_folder=host_folder
        self.host_name=host_name if host_folder else ""
        self.seen=time.monotonic()
        self.claimed=False
        self.token=secrets.token_urlsafe(32)
        self.lock=threading.Lock();self.jobs={};self.pool=ThreadPoolExecutor(max_workers=2)
        self.origin="http://127.0.0.1:"+str(self.server_port)

    def service_actions(self):
        if self.host_folder and time.monotonic()-self.seen>3600:
            threading.Thread(target=self.shutdown,daemon=True).start()

    def create(self,topic,draft,campaign=None):
        with self.lock:
            now=time.monotonic()
            self.jobs={k:j for k,j in self.jobs.items() if not j.get("finished") or now-j["finished"]<86400}
            if sum(not j.get("finished") for j in self.jobs.values())>=2: raise ValueError("已有两份手册正在编排，请稍后再试。")
            if len(self.jobs)>=35:
                completed=[k for k,j in self.jobs.items() if "finished" in j]
                if completed: self.jobs.pop(completed[0])
            if self.host_folder and self.claimed: raise ValueError("当前对话已接收一份脚本。如要另做一片，请在对话里再开一个窗口。")
            self.claimed=True
            key=secrets.token_urlsafe(24);self.jobs[key]={}
        def work():
            try:
                p=host_generate(self.host_folder,topic,draft,campaign) if self.host_folder else generate(topic,draft,campaign)
                data=dict(book=build(topic,draft,p,campaign),plan=p)
            except (ValueError,TypeError,KeyError,OSError) as e: data=dict(error=str(e))
            except Exception: data=dict(error="本次编排意外中止，请保留原稿重试。")
            with self.lock:self.jobs[key]=dict(data,finished=time.monotonic())
        self.pool.submit(work)
        return key

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def response(self,status,body,kind="application/json; charset=utf-8"):
        if not isinstance(body,bytes): body=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(status);self.send_header("Content-Type",kind);self.send_header("Content-Length",str(len(body)))
        for k,v in [("Cache-Control","no-store"),("X-Content-Type-Options","nosniff"),("Referrer-Policy","no-referrer"),("X-Frame-Options","DENY")]: self.send_header(k,v)
        self.end_headers()
        try: self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError): pass

    def allowed(self,secret=False):
        h=self.headers
        valid=h.get("Host")==self.server.origin[7:] and h.get("Origin",self.server.origin)==self.server.origin
        allowed=valid and (not secret or hmac.compare_digest(h.get("X-Studio-Token",""),self.server.token))
        if allowed: self.server.seen=time.monotonic()
        return allowed

    def example(self, name):
        folder = Path(__file__).parent / "example"
        if name in {"final.mp4", "reverse-shot.mp4"} or re.fullmatch(r"clip-0[1-6]\.mp4", name):
            return self.example_video(folder / name)
        downloads = {
            "final.srt": "application/x-subrip; charset=utf-8",
            "handbook.md": "text/markdown; charset=utf-8",
            "post-production.zip": "application/zip",
        }
        media_type = downloads.get(name)
        if not media_type and re.fullmatch(r"[a-z]+(?:-[a-z0-9]+)*\.jpg", name):
            media_type = "image/jpeg"
        if not media_type or not (folder / name).is_file():
            return self.response(404, {})
        return self.response(200, (folder / name).read_bytes(), media_type)

    def example_video(self, video):
        if not video.is_file():
            return self.response(404, {})
        size = video.stat().st_size
        start, end = 0, size - 1
        requested = self.headers.get("Range")
        if requested:
            match = re.fullmatch(r"bytes=([0-9]{0,18})-([0-9]{0,18})", requested)
            if match and any(match.groups()):
                left, right = match.groups()
                if left:
                    start = int(left)
                    end = min(end, int(right)) if right else end
                else:
                    start = max(0, size - int(right))
            else:
                start = size
            if start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        self.send_response(206 if requested else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if requested:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        try:
            with video.open("rb") as stream:
                stream.seek(start)
                remaining = end - start + 1
                while remaining:
                    chunk = stream.read(min(remaining, 64 * 1024))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if not self.allowed(): return self.response(403,{"error":"请求来源无效"})
        path=urlsplit(self.path).path
        if path.startswith("/example/"):return self.example(path[len("/example/"):])
        if path=="/":return self.response(200,html().encode(),"text/html; charset=utf-8")
        if path=="/api/status":return self.response(200,dict(studio="aigc-content-marketing",codex=bool(executable()),host=self.server.host_name,workbuddy=self.server.host_name=="WorkBuddy",token=self.server.token))
        if not self.allowed(True): return self.response(403,{"error":"请刷新工作台"})
        parts=path.strip("/").split("/")
        if len(parts) not in (3,4) or parts[:2]!=["api","jobs"]:return self.response(404,{})
        with self.server.lock: j=self.server.jobs.get(parts[2])
        if j is None: return self.response(404,{"error":"当前服务中没有这次编排"})
        if len(parts)==3:return self.response(200,{k:v for k,v in j.items() if k in ("book","error")})
        if parts[-1]!="project" or "book" not in j:return self.response(404,{})
        b=j["book"]
        return self.response(200,bundle(b["topic"],b["draft"],j["plan"],b.get("campaign")),"application/zip")

    def do_POST(self):
        if not self.allowed(True):return self.response(403,{"error":"请重新打开本机创作台"})
        if self.path!="/api/jobs":return self.response(404,{})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=150000: raise ValueError("输入过长或为空")
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict) or not all(isinstance(data.get(k),str) for k in ("topic","draft")): raise ValueError("请填写选题和初稿")
            t,d=data["topic"].strip(),data["draft"].strip()
            if not 0<len(t)<=300 or not 0<len(d)<=24000: raise ValueError("选题可输入 1–300 字，初稿可输入 1–24000 字")
            return self.response(202,{"id":self.server.create(t,d,read_campaign(data))})
        except (ValueError,UnicodeError) as e: return self.response(400,{"error":str(e)})

def main():
    a=argparse.ArgumentParser();a.add_argument("--port",type=int,default=0);a.add_argument("--open",action="store_true");group=a.add_mutually_exclusive_group();group.add_argument("--workbuddy-session",type=Path);group.add_argument("--doubao-session",type=Path);args=a.parse_args()
    folder=args.doubao_session or args.workbuddy_session
    with Studio(args.port,folder,"WorkBuddy" if args.workbuddy_session else "豆包工作") as server:
        if folder: store(folder/"ready.json",{"url":server.origin})
        print("AIGC 内容营销导演操作手册　"+server.origin,flush=True)
        if args.open:webbrowser.open(server.origin)
        try:server.serve_forever()
        except KeyboardInterrupt:pass

if __name__=="__main__":main()
