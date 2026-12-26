#!/usr/bin/env python3
"""
compose_timeline.py — AI 分段短片帧精确合成器（xfade 视频叠化 + acrossfade 音频交叉淡化）

解决的问题：
- 不用 -c copy 拼 mp4（时间戳损坏、帧率漂移）；统一 fps/分辨率/SAR/像素格式后重编码。
- 每段音频按整数帧时长 apad+atrim，避免累积音画漂移。
- 可选片头封面：静停 hold_frames 帧 + transition_frames 帧叠化进正片，
  片头静音用 anullsrc+concat（不要用 adelay 后直接 atrim=duration，前置静音会被裁掉）。
- 可选烧录 ASS 字幕（字幕时间码必须已是最终时间轴；插封面后要整体平移）。

用法：
  python3 compose_timeline.py timeline.json [--dry-run] [--ffmpeg /path/to/ffmpeg]

timeline.json 见 assets/timeline.example.json。
仅依赖标准库；ffmpeg 优先用 --ffmpeg / 环境变量 FFMPEG，否则尝试 imageio_ffmpeg 自带二进制。
"""
import argparse, json, os, shutil, subprocess, sys


def get_ffmpeg(cli_path):
    if cli_path:
        return cli_path
    if os.environ.get("FFMPEG"):
        return os.environ["FFMPEG"]
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    try:
        import imageio_ffmpeg  # type: ignore
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("找不到 ffmpeg：请用 --ffmpeg 指定，或 pip install imageio-ffmpeg")


def frame_dur(frames, fps):
    return frames / fps


def build_graph(cfg):
    fps = cfg.get("fps", 24)
    w, h = cfg.get("width", 720), cfg.get("height", 1280)
    segments = cfg["segments"]
    trans = cfg.get("transitions", [])
    if len(trans) != len(segments) - 1:
        raise ValueError(f"transitions 帧数数量应为 {len(segments)-1}（段数-1）")

    fc = []
    # ---- 视频归一化 ----
    for i, seg in enumerate(segments):
        d = frame_dur(seg["frames"], fps)
        fc.append(
            f"[{i}:v]setpts=PTS-STARTPTS,fps={fps},scale={w}:{h},"
            f"setsar=1,format=yuv420p[v{i}]"
        )
        fc.append(
            f"[{i}:a]asetpts=PTS-STARTPTS,aresample=44100,"
            f"aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"apad,atrim=duration={d:.9f}[a{i}]"
        )

    # ---- 视频 xfade 链 ----
    prev = "v0"
    running = frame_dur(segments[0]["frames"], fps)
    for k in range(1, len(segments)):
        tf = trans[k - 1]
        td = frame_dur(tf, fps)
        offset = running - td
        out = f"x{k}"
        curve = cfg.get("video_curve", "fade")
        fc.append(
            f"[{prev}][v{k}]xfade=transition={curve}:duration={td:.9f}:"
            f"offset={offset:.9f}[{out}]"
        )
        running += frame_dur(segments[k]["frames"], fps) - td
        prev = out
    film_video = prev
    film_dur = running

    # ---- 音频 acrossfade 链 ----
    aprev = "a0"
    for k in range(1, len(segments)):
        td = frame_dur(trans[k - 1], fps)
        out = f"ax{k}"
        fc.append(
            f"[{aprev}][a{k}]acrossfade=d={td:.9f}:c1=qsin:c2=qsin[{out}]"
        )
        aprev = out
    film_audio = aprev

    total_dur = film_dur
    cover = cfg.get("cover")
    if cover:
        hold = frame_dur(cover["hold_frames"], fps)
        cf = frame_dur(cover["transition_frames"], fps)
        cover_total = hold + cf
        # 封面输入索引 = 段数
        ci = len(segments)
        fc.append(
            f"[{ci}:v]fps={fps},scale={w}:{h},setsar=1,format=yuv420p,"
            f"setpts=PTS-STARTPTS,trim=end_frame={cover['hold_frames']+cover['transition_frames']}[vc]"
        )
        fc.append(
            f"[vc][{film_video}]xfade=transition=fade:duration={cf:.9f}:"
            f"offset={hold:.9f}[vcover]"
        )
        # 前置静音 concat（不能用 adelay+atrim=duration）
        fc.append(
            f"anullsrc=r=44100:cl=stereo,atrim=duration={hold:.9f},"
            f"asetpts=PTS-STARTPTS[sil]"
        )
        fc.append(
            f"[sil][{film_audio}]concat=n=2:v=0:a=1,apad,"
            f"atrim=duration={hold + film_dur:.9f}[aout]"
        )
        video_out = "vcover"
        total_dur = hold + film_dur
    else:
        video_out = film_video
        fc.append(f"[{film_audio}]apad,atrim=duration={film_dur:.9f}[aout]")

    ass = cfg.get("subtitles")
    if ass:
        # 路径中的特殊字符由调用方保证；相对路径在 workdir 下解析
        fc.append(f"[{video_out}]subtitles={ass}[vout]")
    else:
        fc.append(f"[{video_out}]null[vout]")

    return ";".join(fc), total_dur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--dry-run", action="store_true", help="只打印 ffmpeg 命令不执行")
    ap.add_argument("--ffmpeg", default=None)
    args = ap.parse_args()

    with open(args.manifest, encoding="utf-8") as f:
        cfg = json.load(f)

    manifest_dir = os.path.dirname(os.path.abspath(args.manifest))
    workdir = cfg.get("workdir") or manifest_dir
    if not os.path.isabs(workdir):
        workdir = os.path.abspath(os.path.join(manifest_dir, workdir))
    ff = get_ffmpeg(args.ffmpeg)
    graph, total = build_graph(cfg)

    cmd = [ff, "-hide_banner", "-loglevel", "error", "-y"]
    for seg in cfg["segments"]:
        cmd += ["-i", os.path.join(workdir, seg["video"])]
    if cfg.get("cover"):
        c = cfg["cover"]
        ct = (c["hold_frames"] + c["transition_frames"]) / cfg.get("fps", 24) + 0.1
        cmd += ["-loop", "1", "-framerate", str(cfg.get("fps", 24)),
                "-t", f"{ct:.3f}", "-i", os.path.join(workdir, c["image"])]

    out = cfg["output"]
    if not os.path.isabs(out):
        out = os.path.join(workdir, out)
    os.makedirs(os.path.dirname(out), exist_ok=True)

    cmd += [
        "-filter_complex", graph,
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", cfg.get("preset", "medium"),
        "-crf", str(cfg.get("crf", 18)), "-pix_fmt", "yuv420p",
        "-r", str(cfg.get("fps", 24)),
        "-c:a", "aac", "-b:a", cfg.get("audio_bitrate", "192k"),
        "-movflags", "+faststart", out,
    ]

    print(f"[compose] 预计总时长 {total:.3f}s -> {out}")
    if args.dry_run:
        print(" ".join(f"'{x}'" if ";" in x or " " in x else x for x in cmd))
        return
    subprocess.run(cmd, cwd=workdir, check=True)
    print("[compose] DONE")


if __name__ == "__main__":
    main()
