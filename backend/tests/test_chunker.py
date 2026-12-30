"""分块器测试：区间必须与块文本精确对齐（引用定位与检索出处都依赖这一点）。"""

from __future__ import annotations

from edagent.tools.chunker import split_blocks

TRICKY = """二次函数的图像与性质

抛物线 y = ax^2 + bx + c 开口向上，当 a > 0 时函数有最小值。
对称轴公式为 x = -b/(2a)，顶点坐标为 (-b/(2a), (4ac-b^2)/(4a))。


判别式 Δ = b^2 - 4ac 大于 0 时，方程有两个不等实根。   末尾有多余空格。


"""


def test_blocks_are_exact_slices_of_source():
    text = TRICKY.replace("\r\n", "\n")
    blocks = split_blocks(text)
    assert blocks
    for block in blocks:
        assert text[block.char_start : block.char_end] == block.text
        assert block.text == block.text.strip()
    assert [b.index for b in blocks] == list(range(len(blocks)))


def test_long_paragraph_is_split_by_sentence_with_exact_spans():
    text = "".join(f"第{i}句话在这里结束。" for i in range(1, 200))
    blocks = split_blocks(text, max_chars=120)
    assert len(blocks) > 1
    for block in blocks:
        assert text[block.char_start : block.char_end] == block.text
        assert len(block.text) <= 120
    # 覆盖全文，无空洞
    assert blocks[0].char_start == 0
    assert blocks[-1].char_end == len(text)


def test_short_paragraphs_are_merged():
    text = "第一段。\n\n第二段。\n\n第三段。"
    blocks = split_blocks(text, max_chars=800)
    assert len(blocks) == 1
    assert text[blocks[0].char_start : blocks[0].char_end] == blocks[0].text
    assert "第一段。" in blocks[0].text and "第三段。" in blocks[0].text
