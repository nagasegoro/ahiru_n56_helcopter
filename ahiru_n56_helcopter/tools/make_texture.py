"""helcopter の小さい絵を作る。python -I -X utf8 tools/make_texture.py <出力フォルダ>
parts = 色のマス 4x4 / lights = ライト / glass = 透明シールド / rotor = 速く回る羽根の円盤"""
import math
import struct
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

CELL = 16
PARTS = {"rubber": (0, 0, (24, 24, 26)), "lining": (1, 0, (38, 39, 43)), "metal": (2, 0, (190, 194, 198)), "dark": (3, 0, (44, 46, 50)),
         "tip": (0, 1, (232, 108, 24)), "blade": (1, 1, (236, 230, 214)), "eye": (2, 1, (8, 8, 10)), "white": (3, 1, (245, 245, 245)), "edge": (0, 2, (205, 216, 222))}
NAMES = ("helcopter_parts", "helcopter_lights", "helcopter_glass", "helcopter_rotor")


def mip_chain(im):
    out = [im]
    while out[-1].width > 4:
        w = out[-1].width // 2
        out.append(out[-1].resize((w, w), Image.BOX))
    return out


def write_dds(path, levels):
    """無圧縮(A8R8G8B8)の DDS。DXT1 は小さいミップで、となりのマスの色が混ざり、ゲームの中で色が違って見えたので使わない。"""
    w = levels[0].width
    payload = b""
    for lv in levels:
        r, g, b, a = lv.convert("RGBA").split()
        payload += Image.merge("RGBA", (b, g, r, a)).tobytes()          # メモリの並び = B G R A
    flags = 0x1 | 0x2 | 0x4 | 0x8 | 0x1000 | 0x20000
    pixelformat = struct.pack("<II4sIIIII", 32, 0x41, bytes(4), 32, 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)
    header = b"DDS " + struct.pack("<7I", 124, flags, w, w, w * 4, 0, len(levels)) + bytes(44) + pixelformat
    header += struct.pack("<5I", 0x1000 | 0x8 | 0x400000, 0, 0, 0, 0)
    assert len(header) == 128
    Path(path).write_bytes(header + payload)


def rotor(n=128):
    im = Image.new("RGBA", (n, n), (230, 224, 208, 0))
    for y in range(n):
        for x in range(n):
            r = math.hypot(x - n / 2 + 0.5, y - n / 2 + 0.5) / (n / 2)
            if r < 0.99:
                tip = r > 0.78
                im.putpixel((x, y), ((232, 108, 24) if tip else (236, 230, 214)) + (int(78 if tip else 34 + 26 * r),))
    return im


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    parts = Image.new("RGB", (64, 64), (44, 46, 50))
    for cx, cy, col in PARTS.values():
        parts.paste(Image.new("RGB", (CELL, CELL), col), (cx * CELL, cy * CELL))
    ims = (parts, Image.new("RGB", (64, 64), (205, 10, 10)), Image.new("RGBA", (64, 64), (205, 226, 236, 46)), rotor())
    for name, im in zip(NAMES, ims):
        im.save(out / f"{name}.png")
        write_dds(out / f"{name}.dds", mip_chain(im))
