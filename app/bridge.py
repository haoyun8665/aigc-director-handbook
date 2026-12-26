"""Connect a single local form submission to the host conversation that opened it."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from book import validate

def store(path,data):
    with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=path.parent,delete=False) as f:
        json.dump(data,f,ensure_ascii=False)
    Path(f.name).replace(path)

def await_file(path,seconds):
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        if path.is_file():return True
        time.sleep(.4)
    return path.is_file()

def host_generate(folder,topic,draft,campaign=None):
    request=folder/"brief.json"
    if request.exists():raise ValueError("此创作窗口已接收一份初稿。需要继续编排时在对话中再打开工作台。")
    brief = dict(topic=topic, draft=draft)
    if campaign: brief["campaign"] = campaign
    store(request,brief)
    if not await_file(folder/"reply.json",900):raise ValueError("原对话尚未交回手册。请在原对话继续，原稿已保存在该项目。")
    reply=json.loads((folder/"reply.json").read_text(encoding="utf-8"))
    if "error" in reply:raise ValueError(reply["error"])
    validate(reply["plan"])
    return reply["plan"]

def command():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["open","wait","finish","fail"])
    parser.add_argument("session",type=Path);parser.add_argument("argument",nargs="?")
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--host",choices=["doubao","workbuddy"],default="doubao")
    args=parser.parse_args();folder=args.session.resolve()
    if args.command=="open":
        folder.mkdir(parents=True,exist_ok=True)
        marker=folder/"session.lock"
        with marker.open("x"): pass
        with (folder/"服务日志.txt").open("w",encoding="utf-8") as log:
            cmd=[sys.executable,"-B",str(Path(__file__).with_name("server.py")),"--workbuddy-session" if args.host=="workbuddy" else "--doubao-session",str(folder)]
            if not args.no_browser:cmd+=["--open"]
            subprocess.Popen(cmd,cwd=folder,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
        if not await_file(folder/"ready.json",10): raise SystemExit("窗口未启动，查看项目中的服务日志。")
        print(json.loads((folder/"ready.json").read_text())["url"])
    elif args.command=="wait":
        if not await_file(folder/"brief.json",55):print("等待用户在窗口提交，可再次 wait。")
        else:print((folder/"brief.json").read_text(encoding="utf-8"))
    elif args.command=="finish":
        if not args.argument:raise SystemExit("请提供本次项目 JSON")
        data=json.loads(Path(args.argument).read_text(encoding="utf-8-sig"))
        brief=json.loads((folder/"brief.json").read_text(encoding="utf-8"))
        if any(data.get(k)!=v for k,v in brief.items()): raise SystemExit("品牌简报、选题或初稿与窗口提交不一致")
        validate(data["plan"])
        from export import deliver
        files=deliver(Path(args.argument),folder/"正式交付")
        store(folder/"reply.json",{"plan":data["plan"]})
        for f in files:print(f)
    else:store(folder/"reply.json",{"error":args.argument or "请回到原对话继续本次编排。"})
if __name__=="__main__":command()
