import io
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT/"app/schema.json").read_text(encoding="utf-8"))
CHAPTERS = ["导演总表", "人物与场景", "逐镜制作", "配音与字幕", "声音与剪辑", "封面与验收"]

def shape(value, spec, path):
    typ = {"object":dict,"array":list,"integer":int,"string":str}[spec["type"]]
    if type(value) is not typ or ("enum" in spec and value not in spec["enum"]):
        raise ValueError(path + " 格式或取值有误")
    if typ is str and not value.strip(): raise ValueError(path + " 为空")
    if typ is list:
        if len(value)>300: raise ValueError(path + " 条目过多")
        for i,item in enumerate(value): shape(item,spec["items"],f"{path}[{i+1}]")
    if typ is dict:
        for key, child in spec["properties"].items():
            if key not in value: raise ValueError(path + " 缺少 " + key)
            shape(value[key],child,path+"."+key)

def validate(p):
    if isinstance(p,dict) and isinstance(p.get("shots"),list):
        for shot in p["shots"]:
            if isinstance(shot,dict): shot.setdefault("start_source","生成首帧")
    shape(p,SCHEMA,"手册")
    fps=p["fps"]
    if fps not in (24,25,30,50,60): raise ValueError("帧率应为 24、25、30、50 或 60")
    if not p["assets"] or not p["shots"] or len(p["checks"])<3: raise ValueError("缺少母版、镜头或三项验收")
    ids=set()
    for a in p["assets"]:
        if a["id"] in ids or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,49}",a["id"]): raise ValueError("素材编号重复或格式无效："+a["id"])
        if not set(a["refs"])<=ids: raise ValueError("母版引用未在前面定义："+a["id"])
        ids.add(a["id"])
    speakers={v["speaker"] for v in p["voices"]}
    for n,shot in enumerate(p["shots"],1):
        if shot["start_source"]=="沿用上镜尾帧" and (n==1 or shot["refs"]): raise ValueError(f"第{n}镜尾帧来源有误")
        if not set(shot["refs"])<=ids or not 1<=shot["seconds"]<=120: raise ValueError(f"第{n}镜参考图或时长有误")
        last=0
        for line in shot["lines"]:
            if line["speaker"] not in speakers: raise ValueError("缺少声线卡："+line["speaker"])
            if not last<=line["start_frame"]<line["end_frame"]<=fps*shot["seconds"]: raise ValueError(f"第{n}镜对白时码越界或相交")
            last=line["end_frame"]
    if not 1<=p["cover"]["shot"]<=len(p["shots"]): raise ValueError("封面镜号越界")

def validate_brief(topic,draft,plan):
    """Check only unambiguous constraints that can be read literally from a draft."""
    validate(plan)
    combined=topic+"，"+draft
    explicit=re.findall(r"(?:全片|片长|总时长|成片时长)\s*(?:为|约|要求|控制在|[：:])?\s*(\d{1,3})\s*秒",combined)
    opening=re.match(r"^\s*(\d{1,3})\s*秒(?:钟)?(?:[，,。\s]|横屏|竖屏|短片)",draft)
    if not explicit and opening: explicit=[opening.group(1)]
    if len(set(explicit))==1 and sum(s["seconds"] for s in plan["shots"])!=int(explicit[0]):
        raise ValueError("正片镜头时长之和与初稿明确片长不一致")
    all_lines="".join(line["text"] for shot in plan["shots"] for line in shot["lines"])
    if re.search(r"(?:全片|全程|^|[，,。；;])\s*(?:均)?(?:无对白|无台词|纯默片)(?:[，,。；;]|$)",draft) and all_lines:
        raise ValueError("原稿要求无对白，配音表中却出现了台词")
    # Dialogue cues followed by quotes are stronger evidence than ordinary quoted titles.
    quotes=re.findall(r"(?:说|回答|问|喊|旁白|台词|对白|口播)\s*[：:]?\s*[“「]([^”」]+)[”」]",draft)
    if any(q not in all_lines for q in quotes):
        raise ValueError("配音表没有逐字保留稿中明确说出的原话")

def stamp(frame,fps,ass=False):
    scale=100 if ass else 1000
    t=round(frame*scale/fps)
    sec,part=divmod(t,scale)
    h,sec=divmod(sec,3600)
    m,sec=divmod(sec,60)
    return f"{h}:{m:02}:{sec:02}.{part:02}" if ass else f"{h:02}:{m:02}:{sec:02},{part:03}"

def dims(ratio):
    return {"9:16":(1080,1920),"16:9":(1920,1080),"1:1":(1080,1080),"4:5":(1080,1350),"2.39:1":(1920,804)}[ratio]

def subtitles(p):
    fps=p["fps"]; offset=0; srt=[]; events=[]
    w,h=dims(p["ratio"])
    header=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Default,Noto Sans CJK SC,{round(h*0.042)},&H00FFFFFF,&H00FFFFFF,&H00101520,&H80000000,0,0,0,0,100,100,0,0,1,2,0,2,50,50,{round(h*0.09)},1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"""
    for shot in p["shots"]:
        for line in shot["lines"]:
            a,b=offset+line["start_frame"],offset+line["end_frame"]
            words=line["text"]
            srt.append(f"{len(srt)+1}\n{stamp(a,fps)} --> {stamp(b,fps)}\n{words}")
            clean=words.replace("\\","＼").replace("{","｛").replace("}","｝").replace("\n",r"\N")
            events.append(f"Dialogue: 0,{stamp(a,fps,True)},{stamp(b,fps,True)},Default,,0,0,0,,{clean}")
        offset+=shot["seconds"]*fps
    return "\n\n".join(srt), "\n".join([header]+events)+"\n"

def build(topic,draft,p,campaign=None):
    validate_brief(topic,draft,p)
    fps=p["fps"]; total=sum(s["seconds"] for s in p["shots"])
    sections=[dict(title=t,cards=[]) for t in CHAPTERS]
    def add(ch,title,to,body,setup="",save="",check=""):
        sections[ch]["cards"].append(dict(title=title,to=to,body=body,setup=setup,save=save,check=check))
    def refs(names):
        return "依次上传 "+"、".join(f"@图{i} = {name}.png" for i,name in enumerate(names,1)) if names else "从空白画布开始，无需参考图"
    if campaign:
        summary = "\n".join((f"品牌　{campaign['brand']}", f"目标人群　{campaign['audience']}", f"核心目的　{campaign['objective']}", f"初步选题　{topic}"))
        add(0,"本片品牌简报","制作简报",summary)
    add(0,"本片导演意图","项目简报",p["interpretation"],f'{total} 秒 · {p["ratio"]} · {fps} fps · {len(p["shots"])} 镜',check="对照下方原稿，核对动作顺序、产品信息和对白。")
    if p["assumptions"]: add(0,"本次采用的制作设定","制作备忘","\n".join(p["assumptions"]))
    add(0,"锁定的初稿","项目底稿",draft,topic)
    add(0,"制作顺序","制作备忘","先依序生成人物、场景与道具参考图。每一镜先出首帧，再用首帧生成视频。逐句配音，按时间线放入剪辑软件，再排字幕、定封面并逐项验收。")
    for a in p["assets"]:
        add(1,a["kind"]+" · "+a["title"],"即梦 → 图片生成 → 提示词",a["prompt"],refs(a["refs"])+"。"+a["setup"],a["id"]+".png",a["check"])
    offset=0; timeline=[]; ledger=[]; voice_cards=[]
    for i,s in enumerate(p["shots"],1):
        shot=f"V{i:02}"; frame=f"F{i:02}.png"; video=shot+".mp4"; sec=s["seconds"]; frames=sec*fps
        region=f"{offset/fps:g}–{offset/fps+sec:g} 秒"; prefix=f"{i:02}  {s['title']}"
        timeline.append(f"{region}  |  {video}  |  {frames} 帧  |  {s['title']}")
        ledger.append(f"{video}  |  输入 {frame}  |  计划 {frames} 帧  |  实际帧数、审核与修订待登记")
        if s["start_source"]=="沿用上镜尾帧":
            add(2,prefix+" · 接上镜尾帧","剪辑软件 → 导出静帧",s["first"],f"打开 V{i-1:02}.mp4，在已验收的真实素材取帧。",frame,s["continuity"])
        else: add(2,prefix+" · 首帧","即梦 → 图片生成 → 提示词",s["first"],region+" · "+p["ratio"]+"。"+refs(s["refs"]),frame,s["continuity"])
        add(2,prefix+" · 视频","即梦 → 图生视频 → 提示词",s["video"],f"上传 @图1 = {frame}。成片取 {sec} 秒；生成档位较长时按时间表裁切。",video,s["check"])
        add(4,shot+" · 环境与动作音","剪辑软件 → 环境轨 / 音效轨",s["sound"],region,check="单独听一次接缝，再打开对白听一次。")
        for j,line in enumerate(s["lines"],1):
            start,end=offset+line["start_frame"],offset+line["end_frame"]
            voice_cards.append((f"{shot} · {line['speaker']}","配音工具 → 文本输入",line["text"],f"{stamp(start,fps)} – {stamp(end,fps)} · {line['delivery']}",f"{shot}_D{j:02}.wav","确认尾字完整，再将音频放进预留窗口。"))
        offset+=frames
    add(0,"全片时间表","剪辑软件 → 镜头标记","\n".join(timeline),f"从第 0 帧起排，共 {offset} 帧。")
    for v in p["voices"]: add(3,v["speaker"]+" · 声线卡","配音工具 → 声音设置",v["profile"],"同一角色沿用同一个音色与基础语速。")
    for args in voice_cards: add(3,*args)
    sr,ass=subtitles(p)
    if sr: add(3,"整片字幕 · SRT","字幕文件 → 保存为 UTF-8",sr,save="final.srt",check="导入后逐句对照末字与人物口型。")
    else: add(3,"本片无对白","剪辑轨道备忘","保留原稿的无对白设计，无需建立对白字幕轨。")
    add(4,"人声与环境混音","剪辑软件 → 音频混合器",p["mix"])
    add(4,"剪点与尾帧","剪辑软件 → 主时间线",p["edit"],f"时间表按 {fps} fps 编制。")
    c=p["cover"]
    add(5,"封面底图与文字位置","剪辑软件 → 导出静帧 / 标题面板",c["direction"],f"从 V{c['shot']:02}.mp4 取底图，后期排字。", "cover.png")
    add(5,"封面定稿文字","封面 → 文字图层",c["title"])
    for check in p["checks"]: add(5,"验收 · "+check["test"],"审片记录",check["repair"],"逐项观看或试听后记录实际结果。")
    add(5,"素材与修订台账","项目记录","\n".join(ledger))
    return dict(title=p["title"],topic=topic,draft=draft,campaign=campaign,ratio=p["ratio"],fps=fps,total=total,shots=len(p["shots"]),sections=sections)

def markdown(book):
    lines=["# "+book["title"],"",f'{book["total"]} 秒 · {book["ratio"]} · {book["fps"]} fps',""]
    for section in book["sections"]:
        lines+=["## "+section["title"],""]
        for c in section["cards"]:
            fence="`"*(max([2]+[len(m) for m in re.findall(r"`+",c["body"])])+1)
            lines+=["### "+c["title"],"",c["to"],"",c["setup"],"",fence+"text",c["body"],fence,""]
            if c["save"]: lines+=["保存为 "+c["save"],""]
            if c["check"]: lines+=["验收　"+c["check"],""]
    return "\n".join(lines)

def html(book=None):
    template=(ROOT/"app/studio.html").read_text(encoding="utf-8")
    payload=json.dumps(book,ensure_ascii=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    example = "" if book else (ROOT/"app/example/section.html").read_text(encoding="utf-8")
    if book:
        template=re.sub(r'<a id="sampleJump"[^>]*>.*?</a>','',template)
    return template.replace("<!--__EXAMPLE__-->",example).replace("/*__BOOK__*/null",payload)
