#!/usr/bin/env python3
"""Prepare silent-generated shots with their own timed WAV cues for compose_timeline."""
import argparse
import json
import os
import subprocess
import tempfile
import wave
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path)
    args = parser.parse_args()
    recipe = json.loads(args.recipe.read_text(encoding="utf-8"))
    root = (args.recipe.resolve().parent / recipe["workdir"]).resolve()
    ff = os.environ.get("FFMPEG", "ffmpeg")
    probe = os.environ.get("FFPROBE", "ffprobe")
    encoders = subprocess.check_output([ff, "-hide_banner", "-encoders"], text=True)
    video_codec = ["-c:v", "libx264", "-crf", "18"] if "libx264 " in encoders else ["-c:v", "mpeg4", "-q:v", "2"]
    fps = recipe["fps"]
    for shot in recipe["segments"]:
        target = root / shot["output"]
        target.parent.mkdir(parents=True, exist_ok=True)
        duration = shot["frames"] / fps
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(root / shot["source"]),
               "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
        audio_nodes = ["[1:a]"]
        filters = []
        for index, cue in enumerate(shot["cues"], 2):
            source = root / cue["wav"]
            with wave.open(str(source)) as handle:
                length = handle.getnframes() / handle.getframerate()
            start = cue["start_frame"] / fps
            if start < 0 or length > min(cue["window_frames"]/fps, duration-start) + 0.001:
                raise SystemExit(f"{source.name} 超出预留窗口，请核对真实尾字并调整语速或镜头。")
            cmd += ["-i", str(source)]
            delay = round(start * 1000)
            filters.append(f"[{index}:a]aresample=44100,volume={cue['gain_db']}dB,adelay={delay}:all=1[c{index}]")
            audio_nodes.append(f"[c{index}]")
        mix = "".join(audio_nodes)
        filters.append(f"{mix}amix=inputs={len(audio_nodes)}:normalize=0:duration=first,atrim=duration={duration:.9f}[a]")
        filters.append(f"[0:v]setpts=PTS-STARTPTS,fps={fps},scale={recipe['width']}:{recipe['height']},setsar=1,trim=end_frame={shot['frames']}[v]")
        with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
            part = Path(scratch) / "prepared.mp4"
            cmd += ["-filter_complex", ";".join(filters), "-map", "[v]", "-map", "[a]",
                    "-t", f"{duration:.9f}", *video_codec, "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-ar", "44100", "-ac", "2", "-b:a", "192k", str(part)]
            subprocess.run(cmd, check=True)
            frames = subprocess.check_output([probe, "-v", "error", "-select_streams", "v:0",
                "-count_frames", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(part)], text=True)
            if int(frames.strip()) != shot["frames"]:
                raise SystemExit(f"{shot['source']} 可用画面不足 {shot['frames']} 帧；请改取舍并重算时间轴。")
            part.replace(target)
        print(f"{target.name} · {shot['frames']} 帧")


if __name__ == "__main__":
    main()
