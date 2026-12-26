#!/usr/bin/env python3
"""
make_cover.py — 竖屏短视频封面生成器（底图 + 顶部压暗 + 胶囊角标 + 字距标题，支持局部金色）

AI 不生成封面文字：用本脚本在已定稿的关键帧上叠字，保证字体/位置/颜色可复跑、可微调。

用法：
  python3 make_cover.py cover.json
cover.json 见 assets/cover.example.json。
仅依赖 Pillow（pip install Pillow）。
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter


def load_font(path, size, index):
    try:
        return ImageFont.truetype(path, size, index=index)
    except Exception:
        return ImageFont.truetype(path, size)


def tracked_width(draw, text, font, spacing):
    return sum(draw.textlength(c, font=font) for c in text) + spacing * max(0, len(text) - 1)


def draw_tracked(base, text, font, cx, y, fill, spacing=0, shadow=True,
                 shadow_blur=9, shadow_alpha=180, shadow_dy=5):
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    total = tracked_width(d, text, font, spacing)
    x = cx - total / 2
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill)
        x += d.textlength(ch, font=font) + spacing
    if shadow:
        sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
        sh.putalpha(layer.split()[3].point(lambda v: int(v * shadow_alpha / 255)))
        sh = sh.filter(ImageFilter.GaussianBlur(shadow_blur))
        base.alpha_composite(sh, (0, shadow_dy))
    base.alpha_composite(layer)


def draw_spans(base, spans, font, cx, y, spacing=0, shadow=True):
    """spans: [{"text":..., "color":[r,g,b,a]}]，整行居中、逐字加字距，可混色。"""
    dummy = ImageDraw.Draw(Image.new("RGBA", base.size))
    total = 0
    char_groups = []  # (ch,color)
    for sp in spans:
        col = tuple(sp["color"])
        for ch in sp["text"]:
            w = dummy.textlength(ch, font=font)
            char_groups.append((ch, col, w))
            total += w
    total += spacing * max(0, len(char_groups) - 1)

    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x = cx - total / 2
    for ch, col, w in char_groups:
        d.text((x, y), ch, font=font, fill=col)
        x += w + spacing
    if shadow:
        sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
        sh.putalpha(layer.split()[3].point(lambda v: int(v * 180 / 255)))
        sh = sh.filter(ImageFilter.GaussianBlur(9))
        base.alpha_composite(sh, (0, 5))
    base.alpha_composite(layer)


def top_gradient(img, stop_y, max_alpha, power=1.35, tint=(8, 4, 3)):
    w, h = img.size
    grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = grad.load()
    for y in range(min(stop_y, h)):
        a = int(max_alpha * ((1 - y / stop_y) ** power))
        for x in range(w):
            px[x, y] = (tint[0], tint[1], tint[2], a)
    return Image.alpha_composite(img, grad)


def main():
    if len(sys.argv) < 2:
        sys.exit("用法: python3 make_cover.py cover.json")
    with open(sys.argv[1], encoding="utf-8") as f:
        cfg = json.load(f)
    base_dir = os.path.dirname(os.path.abspath(sys.argv[1]))

    W, H = cfg.get("size", [1080, 1920])
    bg_path = cfg["bg"]
    if not os.path.isabs(bg_path):
        bg_path = os.path.join(base_dir, bg_path)
    img = Image.open(bg_path).convert("RGB").resize((W, H), Image.LANCZOS).convert("RGBA")

    g = cfg.get("gradient")
    if g:
        img = top_gradient(img, g.get("stop_y", 780), g.get("max_alpha", 170),
                           g.get("power", 1.35), tuple(g.get("tint", [8, 4, 3])))

    font_path = cfg.get("font", "/System/Library/Fonts/Hiragino Sans GB.ttc")
    bi = cfg.get("bold_index", 2)
    ri = cfg.get("regular_index", 0)
    cx = W / 2

    pill = cfg.get("pill")
    if pill:
        f = load_font(font_path, pill.get("size", 42), bi)
        text = pill["text"]
        pad_x, pad_y = pill.get("pad_x", 34), pill.get("pad_y", 16)
        d0 = ImageDraw.Draw(img)
        tw = d0.textlength(text, font=f)
        ww, hh = tw + pad_x * 2, f.size + pad_y * 2
        x0, y0 = cx - ww / 2, pill.get("y", 82)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle([x0, y0, x0 + ww, y0 + hh], radius=hh / 2,
                            fill=tuple(pill.get("fill", [205, 58, 42, 240])))
        d.text((cx - tw / 2, y0 + pad_y - f.size * 0.12), text, font=f,
               fill=tuple(pill.get("text_color", [255, 248, 236, 255])))
        img.alpha_composite(layer)

    eb = cfg.get("eyebrow")
    if eb:
        f = load_font(font_path, eb.get("size", 50), ri)
        draw_tracked(img, eb["text"], f, cx, eb.get("y", 192),
                     tuple(eb.get("color", [240, 205, 150, 255])),
                     eb.get("spacing", 6))

    for line in cfg.get("lines", []):
        f = load_font(font_path, line.get("size", 124), bi)
        y = line["y"]
        spacing = line.get("spacing", 4)
        if "spans" in line:
            draw_spans(img, line["spans"], f, cx, y, spacing)
        else:
            draw_tracked(img, line["text"], f, cx, y,
                         tuple(line.get("color", [255, 247, 235, 255])), spacing)

    out = cfg["output"]
    if not os.path.isabs(out):
        out = os.path.join(base_dir, out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.convert("RGB").save(out, quality=95)
    print(f"[cover] {out}")


if __name__ == "__main__":
    main()
