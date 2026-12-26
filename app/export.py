"""Render a host-generated director plan into portable, offline deliverables."""
import argparse
import io
import json
import zipfile
from pathlib import Path
from book import ROOT, build, dims, html, markdown, subtitles

from campaign import read_campaign

def bundle(topic,draft,plan,campaign=None):
    book=build(topic,draft,plan,campaign)
    fps=plan["fps"]; w,h=dims(plan["ratio"]); segments=[]; files=[]
    for i,shot in enumerate(plan["shots"],1):
        sid=f"V{i:02}"
        cues=[]
        for j,line in enumerate(shot["lines"],1):
            cues.append(dict(wav=f"{sid}_D{j:02}.wav",start_frame=line["start_frame"],window_frames=line["end_frame"]-line["start_frame"],gain_db=0))
        segments.append(dict(source=sid+".mp4",output="prepared/"+sid+".mp4",frames=shot["seconds"]*fps,cues=cues))
        files.append("file 'prepared/"+sid+".mp4'")
    srt,ass=subtitles(plan)
    root=io.BytesIO()
    encode=lambda v:json.dumps(v,ensure_ascii=False,indent=2)
    with zipfile.ZipFile(root,"w",zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("导演操作手册.html",html(book));archive.writestr("导演操作手册.md",markdown(book))
        project = dict(topic=topic, draft=draft, plan=plan)
        if campaign: project["campaign"] = campaign
        archive.writestr("项目.json",encode(project))
        archive.writestr("config/audio.json",encode(dict(workdir="..",fps=fps,width=w,height=h,segments=segments)))
        archive.writestr("镜头顺序.txt","\n".join(files)+"\n")
        if srt:
            archive.writestr("final.srt",srt+"\n");archive.writestr("final.ass",ass)
        for name in ["prepare_segments.py","fit_narration.py"]:
            archive.write(ROOT/"scripts"/name,"scripts/"+name)
        guide=f"""# 制作工程

先打开《导演操作手册.html》。跟着「人物与场景」「逐镜制作」逐项生成文件。手册和提示词可离线阅读。此工程等待放入你的真实素材。

## 在剪辑软件制作

1. 按手册把生成片段保存为 V01.mp4、V02.mp4 等。启动项目，设为 {w} × {h}、{fps} fps。打开「导演总表」的全片时间表依次排片。
2. 按「配音与字幕」逐句配音并存成卡片下方指定的 WAV 文件。按给定入点放入人声轨。环境底和动作音放在独立轨道，逐镜设置音量。
3. 有台词时工程提供 final.srt 和 final.ass。按计划时码校字、对口型，所有素材就位后再检查真实尾字。封面文字取自「封面与验收」。查看「剪点与尾帧」落实本片特定转场或片头要求。

## 使用命令行准备粗剪

需要 Python 3、ffmpeg 和 ffprobe。把所有 V 开头的视频和 WAV 放到本目录，在此处运行。完成时才产生真实的音画文件。

```sh
python3 scripts/prepare_segments.py config/audio.json
ffmpeg -f concat -safe 1 -i 镜头顺序.txt -c copy 粗剪.mp4
```

prepare_segments 默认替换生成片自带声音，按台词窗口对齐配音。对于明确要保留同期声音的项目，直接用剪辑软件导入原片。上面的粗剪只按硬切串接，具体接缝、音效、调色、封面和字幕按本片手册完成。真实对白超窗时，先听尾字，调整录速或时间窗。

核对成片时可将导出的文件命名为 成片.mp4，检查画面帧数和实际帧率。当前计划总帧数 {book['total']*fps}。

```sh
ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=width,height,r_frame_rate,nb_read_frames -of default=nw=1 成片.mp4
```
"""
        archive.writestr("工程使用.md",guide)
    return root.getvalue()

def deliver(source,output):
    data=json.loads(source.read_text(encoding="utf-8-sig"))
    campaign=read_campaign(data)
    b=build(data["topic"],data["draft"],data["plan"],campaign)
    payload=bundle(data["topic"],data["draft"],data["plan"],campaign)
    output.mkdir(parents=True,exist_ok=True)
    names=[output/"导演操作手册.html",output/"导演操作手册.md",output/"制作工程.zip"]
    if any(p.exists() for p in names): raise ValueError("输出目录已有手册。请使用新项目目录或新修订目录。")
    names[0].write_text(html(b),encoding="utf-8");names[1].write_text(markdown(b),encoding="utf-8");names[2].write_bytes(payload)
    return names

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("project",type=Path);a.add_argument("output",type=Path)
    args=a.parse_args()
    for path in deliver(args.project,args.output): print(path)
