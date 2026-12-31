"""离线二维码生成器（零第三方依赖，QR Model 2 / Version 4-M）。

设计参考：星桥（xingqiao-star-citizen-panel）的离线短 URL 配对方案。
- 仅编码局域网配对 URL（<= 62 字节 ASCII），不含游戏遥测口令。
- 固定 Version 4-M（33x33 矩阵，byte mode，mask 0），2 个纠错块 x (32 数据 + 18 RS 校验)。
- 可导出矩阵、PNG、SVG 及 Ardot 矢量矩形列表。
"""
from __future__ import annotations

import argparse
import os
import sys

DEFAULT_URL = "http://192.168.1.108:8787/pair?code=SAVANNA-4821"

SIZE = 33            # Version 4
EC_PER_BLOCK = 18    # Level M
BLOCKS = 2
DATA_PER_BLOCK = 32
DATA_CODEWORDS = DATA_PER_BLOCK * BLOCKS  # 64
TOTAL_CODEWORDS = 100
MAX_BYTES = 62       # Version 4-M byte mode capacity

# ---- GF(256) with primitive polynomial 0x11D ----
EXP = [0] * 512
LOG = [0] * 256
_x = 1
for _i in range(255):
    EXP[_i] = _x
    LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    EXP[_i] = EXP[_i - 255]


def gf_mul(a: int, b: int) -> int:
    return 0 if a == 0 or b == 0 else EXP[LOG[a] + LOG[b]]


def rs_generator(n: int) -> list[int]:
    g = [1]
    for i in range(n):
        ng = [0] * (len(g) + 1)
        for j, c in enumerate(g):
            ng[j] ^= c
            ng[j + 1] ^= gf_mul(c, EXP[i])
        g = ng
    return g


GEN = rs_generator(EC_PER_BLOCK)


def rs_encode(data: list[int]) -> list[int]:
    rem = [0] * EC_PER_BLOCK
    for b in data:
        factor = b ^ rem[0]
        rem = rem[1:] + [0]
        for j in range(EC_PER_BLOCK):
            rem[j] ^= gf_mul(GEN[j + 1], factor)
    return rem


def make_codewords(text: str) -> list[int]:
    payload = text.encode("utf-8")
    if not payload or len(payload) > MAX_BYTES:
        raise ValueError(f"URL 需为 1~{MAX_BYTES} 字节 ASCII，当前 {len(payload)} 字节")
    if any(b > 127 for b in payload):
        raise ValueError("Version 4-M 离线编码器仅支持 ASCII URL")

    bits: list[int] = []
    def put(value: int, length: int) -> None:
        for i in range(length - 1, -1, -1):
            bits.append((value >> i) & 1)

    put(0b0100, 4)          # byte mode
    put(len(payload), 8)    # char count (versions 1-9)
    for b in payload:
        put(b, 8)
    put(0, 4)           # terminator
    while len(bits) % 8:
        bits.append(0)

    data = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pads = [0xEC, 0x11]
    p = 0
    while len(data) < DATA_CODEWORDS:
        data.append(pads[p % 2])
        p += 1

    blocks = [data[i * DATA_PER_BLOCK:(i + 1) * DATA_PER_BLOCK] for i in range(BLOCKS)]
    ecs = [rs_encode(b) for b in blocks]

    out: list[int] = []
    for i in range(DATA_PER_BLOCK):
        for b in range(BLOCKS):
            out.append(blocks[b][i])
    for i in range(EC_PER_BLOCK):
        for b in range(BLOCKS):
            out.append(ecs[b][i])
    assert len(out) == TOTAL_CODEWORDS
    return out


def make_matrix(text: str) -> list[list[int]]:
    """返回 33x33 矩阵，1=黑模块，0=白模块（不含静区）。"""
    cw = make_codewords(text)
    modules = [[0] * SIZE for _ in range(SIZE)]
    function = [[False] * SIZE for _ in range(SIZE)]

    def set_fn(x: int, y: int, dark: bool) -> None:
        if 0 <= x < SIZE and 0 <= y < SIZE:
            modules[y][x] = 1 if dark else 0
            function[y][x] = True

    # Finder patterns + separators
    for fx, fy in ((3, 3), (SIZE - 4, 3), (3, SIZE - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                dist = max(abs(dx), abs(dy))
                set_fn(fx + dx, fy + dy, dist != 2 and dist != 4)

    # Timing patterns
    for i in range(SIZE):
        if not function[6][i]:
            set_fn(i, 6, i % 2 == 0)
        if not function[i][6]:
            set_fn(6, i, i % 2 == 0)

    # Alignment pattern (Version 4: center 26,26)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            set_fn(26 + dx, 26 + dy, max(abs(dx), abs(dy)) != 1)

    # Reserve format info areas + dark module
    for i in range(9):
        if not function[8][i]:
            set_fn(i, 8, False)
        if not function[i][8]:
            set_fn(8, i, False)
    for i in range(8):
        if not function[8][SIZE - 1 - i]:
            set_fn(SIZE - 1 - i, 8, False)
        if not function[SIZE - 1 - i][8]:
            set_fn(8, SIZE - 1 - i, False)
    set_fn(8, SIZE - 8, True)

    # Data placement (zigzag, mask 0)
    bit_index = 0
    right = SIZE - 1
    while right >= 1:
        if right == 6:
            right -= 1
        for vert in range(SIZE):
            y = SIZE - 1 - vert if ((right + 1) & 2) == 0 else vert
            for j in range(2):
                x = right - j
                if not function[y][x]:
                    bit = (cw[bit_index >> 3] >> (7 - (bit_index & 7))) & 1 if bit_index < TOTAL_CODEWORDS * 8 else 0
                    if (x + y) % 2 == 0:  # mask 0
                        bit ^= 1
                    modules[y][x] = bit
                    bit_index += 1
        right -= 2

    # Format info: EC level M (00) + mask 0 (000) -> 0x5412
    fmt = 0x5412
    def bit(i: int) -> bool:
        return ((fmt >> i) & 1) == 1

    for i in range(6):
        set_fn(8, i, bit(i))
    set_fn(8, 7, bit(6))
    set_fn(8, 8, bit(7))
    set_fn(7, 8, bit(8))
    for i in range(9, 15):
        set_fn(14 - i, 8, bit(i))
    for i in range(8):
        set_fn(SIZE - 1 - i, 8, bit(i))
    for i in range(8, 15):
        set_fn(8, SIZE - 15 + i, bit(i))
    set_fn(8, SIZE - 8, True)
    return modules


def runs(text: str, quiet: int = 4) -> list[tuple[int, int, int]]:
    """带静区的水平连续黑块段：(x, y, width)，单位为模块。"""
    m = make_matrix(text)
    grid = [[0] * (SIZE + quiet * 2) for _ in range(SIZE + quiet * 2)]
    for y, row in enumerate(m):
        grid[y + quiet][quiet:quiet + SIZE] = row
    out = []
    for y, row in enumerate(grid):
        x = 0
        while x < len(row):
            if row[x]:
                start = x
                while x < len(row) and row[x]:
                    x += 1
                out.append((start, y, x - start))
            else:
                x += 1
    return out


def to_svg(text: str, module_px: float = 5.5, quiet: int = 4) -> str:
    w = (SIZE + quiet * 2) * module_px
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{w:g}" viewBox="0 0 {w:g} {w:g}">',
             f'<rect width="{w:g}" height="{w:g}" fill="#FFFFFF"/>']
    for x, y, rw in runs(text, quiet):
        parts.append(f'<rect x="{x*module_px:g}" y="{y*module_px:g}" width="{rw*module_px:g}" height="{module_px:g}" fill="#000000"/>')
    parts.append('</svg>')
    return "".join(parts)


def to_png(text: str, path: str, module_px: int = 8, quiet: int = 4) -> None:
    from PIL import Image, ImageDraw
    m = make_matrix(text)
    n = SIZE + quiet * 2
    im = Image.new("RGB", (n * module_px, n * module_px), "#FFFFFF")
    d = ImageDraw.Draw(im)
    for x, y, rw in runs(text, quiet):
        d.rectangle([x * module_px, y * module_px, (x + rw) * module_px - 1, (y + 1) * module_px - 1], fill="#000000")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    im.save(path)


def main() -> None:
    ap = argparse.ArgumentParser(description="离线生成配对二维码（Version 4-M，不含遥测口令）")
    ap.add_argument("url", nargs="?", default=DEFAULT_URL, help="要编码的局域网配对 URL（<=62 字节 ASCII）")
    ap.add_argument("--svg", help="输出 SVG 路径")
    ap.add_argument("--png", help="输出 PNG 路径")
    args = ap.parse_args()

    m = make_matrix(args.url)
    segs = runs(args.url)
    print(f"URL      : {args.url} ({len(args.url.encode())} bytes)")
    print(f"Matrix   : {SIZE}x{SIZE} (Version 4-M, mask 0, quiet 4)")
    print(f"Runs     : {len(segs)} horizontal segments")
    print("Preview  :")
    for row in m:
        print("".join("##" if v else "  " for v in row))
    if args.svg:
        with open(args.svg, "w", encoding="utf-8") as f:
            f.write(to_svg(args.url))
        print("SVG      :", args.svg)
    if args.png:
        to_png(args.url, args.png)
        print("PNG      :", args.png)


if __name__ == "__main__":
    main()
