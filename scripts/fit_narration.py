#!/usr/bin/env python3
"""
fit_narration.py — 结尾旁白安全提速/收尾工具

原则（踩坑总结）：
- 先确认真实语音结束点（用 --end，可先跑 --detect 看静音段），不能按估算时长截断尾字。
- atempo 整体变速（不变调），只在最后留极短淡出（默认 0.07s），再做响度归一。
- 贴进视频时再留 80~100ms 起音余量（adelay），本脚本只产出干净的旁白 wav。

用法：
  python3 fit_narration.py in.wav out.wav --end 5.68 --tempo 1.165
  python3 fit_narration.py in.wav out.wav --start 0 --end 5.68 --fade-d 0.07 \
      --loudnorm I=-16:TP=-1.5:LRA=11
  python3 fit_narration.py in.wav --detect     # 只打印静音检测，辅助找尾字
"""
import argparse, os, shutil, subprocess, sys


def get_ffmpeg():
    if os.environ.get("FFMPEG"):
        return os.environ["FFMPEG"]
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("找不到 ffmpeg：pip install imageio-ffmpeg 或设置 FFMPEG")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output", nargs="?")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=None, help="真实语音结束点（秒），建议=尾字结束+0.03")
    ap.add_argument("--tempo", type=float, default=None, help="变速倍率，如 1.165；不传则按 end/目标时长")
    ap.add_argument("--target", type=float, default=None, help="目标时长（秒），与 --end 一起自动算 tempo")
    ap.add_argument("--fade-d", type=float, default=0.07, help="末尾淡出时长，默认 0.07s")
    ap.add_argument("--loudnorm", default="I=-16:TP=-1.5:LRA=11")
    ap.add_argument("--detect", action="store_true", help="只做 silencedetect")
    args = ap.parse_args()

    ff = get_ffmpeg()
    if args.detect:
        cmd = [ff, "-hide_banner", "-i", args.input,
               "-af", "silencedetect=noise=-35dB:d=0.25", "-f", "null", "-"]
        subprocess.run(cmd, check=False)
        return

    if not args.output or args.end is None:
        sys.exit("输出文件与 --end 必填（或用 --detect 先分析）")

    tempo = args.tempo
    if tempo is None:
        if not args.target:
            sys.exit("需要 --tempo 或 --target")
        src_len = args.end - args.start
        tempo = src_len / args.target
    out_len = (args.end - args.start) / tempo
    fade_st = max(0.0, out_len - args.fade_d)

    chain = [
        f"atrim=start={args.start}:end={args.end}",
        "asetpts=PTS-STARTPTS",
        f"atempo={tempo:.5f}",
        f"afade=t=out:st={fade_st:.3f}:d={args.fade_d:.3f}",
        f"loudnorm={args.loudnorm}",
    ]
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-y",
           "-i", args.input, "-af", ",".join(chain),
           "-ar", "44100", "-ac", "2", args.output]
    subprocess.run(cmd, check=True)
    print(f"[narration] {args.output} 时长约 {out_len:.3f}s "
          f"(tempo={tempo:.3f}, 淡出 {args.fade_d}s)")
    print("[narration] 贴入视频时建议 adelay=80|80 ~ 100|100，并复查最后 0.3s 仍有语音能量。")


if __name__ == "__main__":
    main()
