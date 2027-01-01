"""生成一张"学生手写作业"样例图，用来试图片批改。

用法：
    backend\\.venv\\Scripts\\python.exe tools\\make_sample_homework.py --out backend/data/uploads/sample_homework.jpg

说明：
- 纯本地生成（Pillow），不发网络；
- 题目是二次函数顶点，故意让学生把"最小值 1"算错（正确是 -1），
  用来验证图片批改能不能既判对分、又能指出错在哪一步。
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
]


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def build() -> Image.Image:
    img = Image.new("RGB", (1100, 720), (250, 248, 242))
    draw = ImageDraw.Draw(img)

    title = _font(32)
    body = _font(29)
    small = _font(24)

    draw.text((44, 28), "九年级数学 · 课堂练习（3）", fill=(28, 32, 44), font=title)
    draw.text((760, 32), "姓名：同学    得分：____", fill=(90, 95, 110), font=small)
    draw.line((40, 82, 1060, 82), fill=(150, 152, 160), width=2)

    lines = [
        ("1. 已知二次函数 y = x^2 - 4x + 3，求它的对称轴与最小值。（满分 6 分）", body, (26, 34, 74)),
        ("解：配方得 y = x^2 - 4x + 3 = (x-2)^2 - 1，对称轴是 x = 2。", body, (26, 34, 74)),
        ("    代入 x = 2 得 y = (2-2)^2 - 1 = 1，", body, (26, 34, 74)),
        ("    所以最小值是 1。", body, (26, 34, 74)),
        ("", body, (0, 0, 0)),
        ("2. 若 a + b = 5，ab = 6，则 a^2 + b^2 = ______。（满分 4 分）", body, (26, 34, 74)),
        ("解：a^2 + b^2 = (a+b)^2 - 2ab = 25 - 12 = 13。", body, (26, 34, 74)),
    ]

    y = 118
    for text, font, color in lines:
        if text:
            draw.text((52, y), text, fill=color, font=font)
        y += 52

    draw.text((52, y + 18), "3. 一个三角形两边长为 3 与 5，第三边长为 x，则 x 的取值范围是 ______。（满分 4 分）", fill=(26, 34, 74), font=body)
    draw.text((52, y + 74), "解：|5-3| < x < 5+3，所以 2 < x < 8。", fill=(26, 34, 74), font=body)

    return img


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out",
        default="backend/data/uploads/sample_homework.jpg",
        help="输出图片路径",
    )
    args = parser.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    build().save(out, format="JPEG", quality=88)
    print(f"已生成：{out.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
