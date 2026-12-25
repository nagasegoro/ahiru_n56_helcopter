"""飛んでいる間の姿勢(自作の動き 2 つ)を計算して、stream/ahiru_n56_helcopter@fit.ycd を書き出す。
stand = まっすぐ立つ(静止)・dangle = 足をぶらぶらさせる(くり返し)。頭と背骨は、どちらも同じ位置で動かない。
人によって頭の高さが違うので、体を −10〜+10 cm 上げ下げしたものを 1 cm きざみで作る(名前 = stand0〜stand20・dangle0〜dangle20。10 が基準)。
python -X utf8 tools/build_anim.py
環境変数: HELCOPTER_SKELETON = 人の骨組みの XML(mp_m_freemode_01.yft.xml。同梱していない)・HELCOPTER_XML2BIN"""
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
WORK, NAME = ROOT / "work" / "anim", "ahiru_n56_helcopter@fit"
FPS, FRAMES = 30, 97
HEAD = np.array([0.02, 0.0, 0.632])          # 頭の骨の位置(人の原点から。席の骨は、この値に合わせてある)
SKIP = re.compile(r"^(FB_|FACIAL|MH_|RB_|SM_|SPR_|EO_|PH_)")


def quat_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz])


def conj(q):
    return np.array([-q[0], -q[1], -q[2], q[3]])


def rotate(q, v):
    return quat_mul(quat_mul(q, np.array([*v, 0.0])), conj(q))[:3]


def turn(axis, degrees):
    a = math.radians(degrees) / 2
    return np.array([*(np.array(axis, float) * math.sin(a)), math.cos(a)])


def swing(a, b):
    """向き a を向き b に重ねる、いちばん小さい回転。"""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    q = np.array([*np.cross(a, b), 1.0 + a @ b])
    return q / np.linalg.norm(q)


def load(path):
    text = Path(path).read_text(encoding="utf-8")
    text = text[text.index("<Bones"):text.index("</Bones>")]
    num = lambda s: np.array([float(v) for v in re.findall(r'"([^"]*)"', s)])  # noqa: E731
    return [(m[1], int(m[2]), int(m[3]), num(m[4]), num(m[5])) for m in re.finditer(
        r'<Item>\s*<Name>(.*?)</Name>\s*<Tag value="(\d+)" />.*?<ParentIndex value="(-?\d+)" />.*?<Translation (.*?) />\s*<Rotation (.*?) />', text, re.S)]


BONES = load(os.environ["HELCOPTER_SKELETON"])
INDEX = {b[0]: i for i, b in enumerate(BONES)}


def solve(local):
    pos, rot = [], []
    for i, (_, _, parent, t, _) in enumerate(BONES):
        if parent < 0:
            pos.append(t)
            rot.append(local[i])
        else:
            pos.append(pos[parent] + rotate(rot[parent], t))
            rot.append(quat_mul(rot[parent], local[i]))
    return pos, rot


def pose(legs, toe=0):
    """legs = {L/R: (もも, ひざ, 足首)} の角度。前に振る・後ろに曲げる・つま先を下げる、が正。toe = 足の指を反らす角度。"""
    local = [b[4].copy() for b in BONES]
    local[0] = np.array([0.0, 0.0, 0.0, 1.0])     # 骨組みの元の向きは後ろ前なので、前(+Y)に向ける

    def world_turn(name, q):
        _, rot = solve(local)
        i = INDEX[name]
        parent = rot[BONES[i][2]]
        local[i] = quat_mul(conj(parent), quat_mul(q, rot[i]))

    def aim(name, child, target):
        pos, _ = solve(local)
        world_turn(name, swing(pos[INDEX[child]] - pos[INDEX[name]], np.array(target, float)))

    for side, s in (("L", -1), ("R", 1)):
        aim(f"SKEL_{side}_UpperArm", f"SKEL_{side}_Forearm", (s * 0.20, -0.06, -1.0))
        aim(f"SKEL_{side}_Forearm", f"SKEL_{side}_Hand", (s * 0.06, 0.24, -1.0))
        thigh, knee, ankle = legs[side]
        aim(f"SKEL_{side}_Thigh", f"SKEL_{side}_Calf", (s * 0.07, math.tan(math.radians(thigh)), -1.0))
        world_turn(f"SKEL_{side}_Calf", turn((1, 0, 0), -knee))
        world_turn(f"SKEL_{side}_Foot", turn((1, 0, 0), -ankle))
        world_turn(f"SKEL_{side}_Toe0", turn((1, 0, 0), toe))
    return local


def wave(k, start, speed=1):
    return math.sin(2 * math.pi * (speed * k / (FRAMES - 1) - start))


def dangle(k):
    return pose({"L": (13 + 8 * wave(k, 0), 26 + 10 * wave(k, 0.17), 30 + 6 * wave(k, 0.3)),
                 "R": (8 + 8 * wave(k, 0.42), 30 + 10 * wave(k, 0.59), 32 + 6 * wave(k, 0.72))})


def toe_height(local):
    pos, _ = solve(local)
    return pos[INDEX["SKEL_L_Toe0"]][2] - pos[INDEX["SKEL_Head"]][2]


def stand(lift):
    """体を lift(m)上げても、つま先が同じ高さで地面に着く立ち方。上げる = つま先立ち・下げる = ひざを曲げる。"""
    def shape(a):
        if lift >= 0:
            return pose({"L": (2, 3, -1 + a), "R": (-1, 3, -4 + a)}, a)
        return pose({"L": (2 + a, 3 + 2 * a, -1 - a), "R": (-1 + a, 3 + 2 * a, -4 - a)})

    goal, low, high = toe_height(shape(0)) - lift, 0.0, 60.0
    for _ in range(24):
        mid = (low + high) / 2
        if (toe_height(shape(mid)) > goal) == (lift >= 0):
            low = mid
        else:
            high = mid
    return shape(low if lift else 0)


LIFTS = {n: (n - 10) / 100 for n in range(21)}
DANGLE = [dangle(k) for k in range(FRAMES)]
CLIPS = {**{f"stand{n}": ([stand(h)] * 2, h) for n, h in LIFTS.items()}, **{f"dangle{n}": (DANGLE, h) for n, h in LIFTS.items()}}
KEEP = [i for i, b in enumerate(BONES) if not SKIP.match(b[0]) and not b[0].startswith("IK_")]


def fmt(v):
    return f"{v:.7g}"


def item(kind, body):
    return f'<Item><Type value="{kind}" />{body}</Item>'


def animation(name, frames, lift, number):
    base, _ = solve(frames[0])
    root = BONES[0][3] + HEAD - base[INDEX["SKEL_Head"]] + np.array([0, 0, lift])
    ids = f'<Item><BoneId value="{BONES[0][1]}" /><Track value="0" /><Unk0 value="0" /></Item>'
    data = "<Item><Channels>" + item("StaticVector3", '<Value x="%s" y="%s" z="%s" />' % tuple(map(fmt, root))) + "</Channels></Item>"
    for i in sorted(KEEP, key=lambda n: BONES[n][1]):
        ids += f'<Item><BoneId value="{BONES[i][1]}" /><Track value="1" /><Unk0 value="1" /></Item>'
        q = np.array([f[i] / np.linalg.norm(f[i]) for f in frames])
        q *= 1 if q[0][3] >= 0 else -1
        for k in range(1, len(q)):
            q[k] *= 1 if q[k] @ q[k - 1] >= 0 else -1
        if np.ptp(q, axis=0).max() < 1e-6:
            body = item("StaticQuaternion", '<Value x="%s" y="%s" z="%s" w="%s" />' % tuple(map(fmt, q[0])))
        else:
            body = "".join(item("RawFloat", f'<Values>{" ".join(map(fmt, q[:, c]))}</Values>') for c in range(4))
        data += f"<Item><Channels>{body}</Channels></Item>"
    n, length = len(frames), (len(frames) - 1) / FPS
    clip = (f'<Item><Hash>{name}</Hash><Name>pack:/{name}.clip</Name><Type value="Animation" /><Unknown30 value="0" /><Tags /><Properties />'
            f'<AnimationHash>{name}</AnimationHash><StartTime value="0" /><EndTime value="{fmt(length)}" /><Rate value="1" /></Item>')
    anim = (f'<Item><Hash>{name}</Hash><Unknown10 value="1" /><FrameCount value="{n}" /><SequenceFrameLimit value="{n + 30}" /><Duration value="{fmt(length)}" />'
            f'<Unknown1C>hash_{0x4E353600 + number:08X}</Unknown1C><BoneIds>{ids}</BoneIds><Sequences><Item><Hash>hash_00000000</Hash>'
            f'<FrameCount value="{n}" /><SequenceData>{data}</SequenceData></Item></Sequences></Item>')
    return clip, anim


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    for name, (frames, lift) in CLIPS.items():
        if name not in ("stand2", "stand10", "stand16", "dangle10"):
            continue
        points = np.array([solve(f)[0] for f in frames])
        points += HEAD - points[0][INDEX["SKEL_Head"]] + np.array([0, 0, lift])
        for b in ("SKEL_Head", "SKEL_L_Hand", "SKEL_R_Hand", "SKEL_L_Foot", "SKEL_L_Toe0", "SKEL_R_Toe0"):
            p = points[:, INDEX[b]]
            print(name, b, " ".join(f"{a:.2f}~{z:.2f}" for a, z in zip(p.min(0), p.max(0))))
        np.save(WORK / f"{name}.npy", points)
    parts = [animation(n, f, h, i) for i, (n, (f, h)) in enumerate(CLIPS.items(), 1)]
    xml = WORK / f"{NAME}.ycd.xml"
    xml.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<ClipDictionary><Clips>' + "".join(p[0] for p in parts) + "</Clips><Animations>" + "".join(p[1] for p in parts) + "</Animations></ClipDictionary>\n", encoding="utf-8")
    sys.exit(subprocess.run([os.environ["HELCOPTER_XML2BIN"], "xml2bin", str(xml), str(ROOT / "stream" / f"{NAME}.ycd")]).returncode)


if __name__ == "__main__":
    main()
