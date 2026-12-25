"""絵 → Blender → stream/ahiru_n56_helcopter.yft / .ytd。python -I -X utf8 tools/build_all.py
要るもの: Blender 4.2 + Sollumz 2.9.x・Pillow・CodeWalker.Core で作った xml2bin 変換ツール(同梱していない)。
環境変数: HELCOPTER_BLENDER / HELCOPTER_XML2BIN"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import make_texture as mt  # noqa: E402

BLENDER, EXE = os.environ.get("HELCOPTER_BLENDER", "blender"), os.environ.get("HELCOPTER_XML2BIN")
WORK, STREAM, NAME = ROOT / "work" / "build", ROOT / "stream", "ahiru_n56_helcopter"
if not EXE:
    sys.exit("HELCOPTER_XML2BIN を設定してください / set HELCOPTER_XML2BIN")


def run(*cmd):
    if subprocess.run([str(c) for c in cmd]).returncode:
        sys.exit(f"失敗: {cmd[0]}")


run(sys.executable, "-I", "-X", "utf8", ROOT / "tools" / "make_texture.py", WORK / "tex")
run(BLENDER, "-b", "--python-exit-code", "1", "-P", ROOT / "tools" / "build_heli.py", "--", WORK)
folder = WORK / "ytd" / NAME
folder.mkdir(parents=True, exist_ok=True)
STREAM.mkdir(exist_ok=True)
items = ""
for t in mt.NAMES:
    dds = (WORK / "tex" / f"{t}.dds").read_bytes()
    size, mips = int.from_bytes(dds[12:16], "little"), int.from_bytes(dds[28:32], "little")
    shutil.copyfile(WORK / "tex" / f"{t}.dds", folder / f"{t}.dds")
    items += f''' <Item>
  <Name>{t}</Name>
  <Unk32 value="128" />
  <Usage>DIFFUSE</Usage>
  <UsageFlags>X32, X64, X128, UNK24</UsageFlags>
  <ExtraFlags value="0" />
  <Width value="{size}" />
  <Height value="{size}" />
  <MipLevels value="{mips}" />
  <Format>D3DFMT_A8R8G8B8</Format>
  <FileName>{t}.dds</FileName>
 </Item>
'''
(WORK / "ytd" / f"{NAME}.ytd.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<TextureDictionary>\n{items}</TextureDictionary>\n', encoding="utf-8")
run(EXE, "xml2bin", WORK / f"{NAME}.yft.xml", STREAM / f"{NAME}.yft")
run(EXE, "xml2bin", WORK / "ytd" / f"{NAME}.ytd.xml", STREAM / f"{NAME}.ytd")
print("できた:", {p.name: p.stat().st_size for p in STREAM.iterdir()})
