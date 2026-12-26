# AIGC 内容营销导演操作手册

**把品牌短片的初稿，变成制作人可以照着拍的逐镜手册。** 写下品牌、受众和拍摄目的，贴入选题和初稿，就能拿到每一镜的参考图上传顺序、可复制的生成提示词，以及判断这一镜能不能用的验收要点。

比如《小泰课堂》初稿里的一句“批文呢？”，到制作时还有三个决定要做。镜头先给谁？对方什么时候接话？切回来时，阿姨是否还坐在原来的位子上？手册把这场八秒的问答拆成四拍，列出传图顺序和整段视频提示词。下方教程保留了实际生成的片段和四张对照截图，可以逐拍看结果。

[打开工作台，填写创作简报 →](https://haoyun8665.github.io/aigc-director-handbook/)　·　[直接看小泰课堂制作教程 →](https://haoyun8665.github.io/aigc-director-handbook/#example)

## 什么时候用

| 你要做的片子 | 手册具体帮你做什么 |
| --- | --- |
| 品牌团队拍产品演示或服务场景 | 把一句卖点落到人物、道具和使用动作上，明确哪个镜头要让观众看见什么。 |
| 内容运营做科普、消保或操作教学 | 把知识点放进一次判断或操作，安排动作、对白与字幕的先后，让观众跟得上。 |
| 学员独立制作，或多人接力做同一条片 | 按镜查看要传的图，复制首帧词和视频词。剪辑拿到同一份镜头顺序、配音和验收清单。 |

工作台公开页可以填简报、看教程。把填好的简报交给豆包工作中的 Skill，它会生成带复制键的网页手册、Markdown 和制作工程；接下来按手册在即梦等工具中生图、生成视频并剪辑。

## 第一次用

**在电脑上打开豆包工作，把下面这段话连同网址一起发过去。** 弹出安装确认时，按提示确认即可。

```text
请打开这个仓库，按 START.md 安装或更新到当前版本，再启动「AIGC 内容营销导演操作手册」。已经装好就直接打开工作台，让我填品牌、目标人群、核心目的、选题和初步脚本。
https://github.com/haoyun8665/aigc-director-handbook
```

下次直接说「打开 AIGC 内容营销导演操作手册」。填完简报后，它会把初稿编排成带复制按钮的网页手册，并附 Markdown 和制作工程。

**用普通豆包？** 复制[普通豆包开场指令](START.md#在普通豆包中开始)，即可在对话里拿到逐镜文字和提示词。

如果豆包工作提示下载失败，可以[下载完整安装包](https://raw.githubusercontent.com/haoyun8665/aigc-director-handbook/main/aigc-director-handbook.zip)，把 ZIP 作为附件连同[安装提示](START.md#在豆包工作中开始)发给它。

## 小泰课堂消保篇制作流程

讲师拿免费鸡蛋吸引听众，在会场推销床垫。阿姨先问批文，再问合同。下面从这场戏出发，把选题、定妆、首帧、图生视频和最终剪辑串起来。

**[▶ 播放 43.6 秒终版，跟着分镜做](https://haoyun8665.github.io/aigc-director-handbook/#example)**　[下载整片](app/example/final.mp4?raw=true) · [下载第 3 段原素材的播放版](app/example/reverse-shot.mp4?raw=true) · [下载终版字幕](app/example/final.srt?raw=true)

| ① 引人入场 | ② 掀布卖货 | ③ 追问凭据 | ④ 拨号核实 | ⑤ 门口回望 | ⑥ 旁白收尾 |
| --- | --- | --- | --- | --- | --- |
| ![鸡蛋吸引听众](app/example/stage-one.jpg) | ![讲师推销床垫](app/example/stage-two.jpg) | ![阿姨追问](app/example/stage-three.jpg) | ![拨号核实](app/example/stage-four.jpg) | ![门口回望](app/example/stage-five.jpg) | ![收尾定格](app/example/stage-six.jpg) |

1. **把初稿交给豆包工作。** 填品牌、目标人群和拍摄目的。本例选「风险识别」，初稿里保留三句原话——“批文呢？”“在、在总部！”“合同盖谁的章？” [看填写示例](app/example/brief-window.jpg)
2. **先生人物和座位。** 单独生阿姨的全身定妆图，用它生成面部特写，再生成会场第一排空镜。三张分别锁定穿搭、五官和空间。[看全身](app/example/aunt-sheet.jpg) · [看脸部](app/example/aunt-face.jpg) · [看空镜](app/example/front-row.jpg)
3. **合成首帧。** 在即梦「图片生成」按全身、脸部、空镜的顺序上传，粘贴首帧提示词。阿姨还坐在红椅上，手刚要抬起，桌边是保温杯。[看实际首帧](app/example/first-frame.jpg)
4. **生成第 3 段，再逐镜核对。** 上传首帧和阿姨、讲师的定妆参考，复制完整八秒提示词。对照段内 1.6、3.0、5.6、7.4 秒的截图，看阿姨发问、讲师搪塞、阿姨追问、讲师沉默是否接得上。[看四拍截图和完整提示词](https://haoyun8665.github.io/aigc-director-handbook/#shot-lesson)
5. **合片并验收。** 按终版顺序接六段，保留第 3 段内部的硬切，用含封面的时间线对齐 16 条字幕。最后听清旁白“别让几个鸡蛋，换走你的养老钱。”的尾字，再导出。[看成片和分步操作](https://haoyun8665.github.io/aigc-director-handbook/#example)

| 第 1.6 秒 · 阿姨发问 | 第 3.0 秒 · 讲师回答 | 第 5.6 秒 · 阿姨追问 | 第 7.4 秒 · 讲师反应 |
| --- | --- | --- | --- |
| ![阿姨发问](app/example/shot-a.jpg) | ![讲师回答](app/example/shot-b.jpg) | ![阿姨追问](app/example/shot-c.jpg) | ![讲师反应](app/example/shot-d.jpg) |
