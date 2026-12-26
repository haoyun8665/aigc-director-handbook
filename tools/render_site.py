"""Build the public workspace from the same form and tutorial as the installed Skill."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from book import html


def public_workspace():
    page = html()
    page = page.replace('<html lang="zh-CN">', '<html lang="zh-CN" data-public-workspace>', 1)
    page = page.replace(
        '</nav></div></header>',
        '<a class="tab" href="https://github.com/haoyun8665/aigc-director-handbook#第一次用">安装 Skill ↗</a></nav></div></header>',
        1,
    )
    for attribute in ('src', 'href', 'poster'):
        page = page.replace(f'{attribute}="example/', f'{attribute}="./app/example/')
    return page


if __name__ == "__main__":
    (ROOT / "index.html").write_text(public_workspace(), encoding="utf-8")
