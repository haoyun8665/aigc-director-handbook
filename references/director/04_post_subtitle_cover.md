# 按帧合成、字幕、封面

本页取自终极导演 v5.2 的通用技术说明，收录可跨项目复用的部分。项目的具体参数以随片手册为准。

## 1. 帧精确时间轴

- 按项目统一帧率，默认 **24fps**；每段帧数 = `round(时长×本片帧率)`，音频按该时长 `apad+atrim`，避免累积漂移。
- 过渡用帧数选：硬切=0；快速叠化 4 帧(0.167s)；常规 7–8 帧(0.29–0.33s)。
- xfade offset 递推：

```
running = 段0时长
对每个过渡 k（时长 t_k）：
    offset_k = running - t_k
    running += 段k+1时长 - t_k
正片总帧数 = 各段帧数之和 - 各过渡帧数之和
```

- 音频用与视频同长的 `acrossfade`（`c1=qsin:c2=qsin` 等功率）。
- 不要用 `-c copy` 直接 concat（时间戳损坏、帧率可能掉到个位数）；统一重编码。

3. 输出 SRT 备份 + ASS 烧录版。竖屏 720×1280 推荐样式（PlayRes 与成片一致）：

```text
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Hiragino Sans GB,44,&H00FFFFFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,1,0,1,3.2,1.2,2,34,34,240,1
```

   长句用 `\N` 折两行；可加 `{\fad(100,120)}` 短淡入淡出；MarginV 约 240 避开底部 UI。
   字体按机器调整（macOS：`/System/Library/Fonts/Hiragino Sans GB.ttc`，index 2=W6、0=W3）。
4. **插入片头封面/任何前置时长后，全部字幕时间码整体平移**该偏移（如 +0.833s）；
   SRT 改毫秒、ASS 改 `H:MM:SS.cc`。旁白在结尾段内的偏移也要一并核算。
5. 烧录由 compose 脚本的 `subtitles=` 完成；在项目根执行以保证相对路径与中文字幕路径可解析。

封面选择、叠字配置和嵌首帧按当前项目画幅、所选镜头、实际取帧与字稿重新编排。
