"""ヘルコプターの形(Blender)。前 = +Y・上 = +Z・1 = 1 m。原点 = 頭の中心。
build() は {部品名: (object, 材質名の一覧)} を返す。rotor の原点は羽根の軸。"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

A, B = 0.143, 0.166            # 半分の幅・半分の長さ
CT, CL = 0.162, 0.215          # 頭頂の高さ・下がわの丸み
Z_BROW, Z_SIDE, Z_BACK = 0.050, -0.122, -0.132
ROTOR_Z, ROTOR_R = 0.232, 0.112
COLORS = {"shell": (0.93, 0.58, 0.035), "stripe": (0.87, 0.20, 0.015), "eye": (0.008, 0.008, 0.01), "white": (0.95, 0.95, 0.95), "rubber": (0.02, 0.02, 0.022), "lining": (0.035, 0.037, 0.042),
          "metal": (0.62, 0.64, 0.66), "dark": (0.06, 0.065, 0.075), "tip": (0.87, 0.20, 0.015), "glass": (0.75, 0.86, 0.90), "tail": (0.75, 0.01, 0.01), "edge": (0.70, 0.78, 0.82), "blade": (0.86, 0.82, 0.72)}
MATS = {}


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


def radius(z):
    return math.sqrt(max(0, 1 - (z / CT) ** 2)) if z >= 0 else (1 - (-z / CL) ** 2.6) ** (1 / 2.6)


def point(th, z, off=0.0):
    """th = 正面からの角度(右回り)。off だけ外へ浮かせる。"""
    r = radius(z)
    p = Vector((A * r * math.sin(th), B * r * math.cos(th), z))
    if off:
        dz = z / CT ** 2 if z >= 0 else z / CL ** 2
        p += Vector((p.x / A ** 2, p.y / B ** 2, dz)).normalized() * off
    return p


def edge_z(th):
    d = abs((math.degrees(th) + 180) % 360 - 180)
    z = Z_BROW + (Z_SIDE - Z_BROW) * smooth(46, 80, d)
    return z + (Z_BACK - Z_SIDE) * smooth(95, 150, d)


def meridian(th, z1, n, off=0.0):
    pts = [point(th, CT * math.cos(math.pi / 2 * i / 80), off) for i in range(81)]
    if z1 < 0:
        pts += [point(th, z1 * i / 40, off) for i in range(1, 41)]
    else:
        pts = [p for i, p in enumerate(pts) if CT * math.cos(math.pi / 2 * i / 80) > z1] + [point(th, z1, off)]
    acc = [0]
    for a, b in zip(pts, pts[1:]):
        acc.append(acc[-1] + (b - a).length)
    out, k = [], 0
    for i in range(n + 1):
        s = acc[-1] * i / n
        while k < len(pts) - 2 and acc[k + 1] < s:
            k += 1
        t = (s - acc[k]) / max(acc[k + 1] - acc[k], 1e-9)
        out.append(pts[k].lerp(pts[k + 1], t))
    return out


def material(name):
    if name not in MATS:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = (*COLORS[name], 1)
        b.inputs["Roughness"].default_value = {"eye": 0.06, "shell": 0.22, "stripe": 0.22, "metal": 0.25, "glass": 0.05, "rubber": 0.7, "lining": 0.9}.get(name, 0.4)
        b.inputs["Metallic"].default_value = 1.0 if name == "metal" else 0.0
        if name in ("shell", "stripe"):
            b.inputs["Coat Weight"].default_value = 0.8
        if name == "glass":
            b.inputs["Alpha"].default_value = 0.16
        MATS[name] = m
    return MATS[name]


class Part:
    def __init__(self, name):
        self.name, self.bm, self.mats = name, bmesh.new(), []

    def _add(self, faces, mat, smooth_=True):
        if mat not in self.mats:
            self.mats.append(mat)
        for f in faces:
            f.material_index = self.mats.index(mat)
            f.smooth = smooth_

    def grid(self, rows, mat, close_u=False, close_v=False, flip=False):
        vs = [[self.bm.verts.new(p) for p in r] for r in rows]
        nr, nc, fs = len(vs), len(vs[0]), []
        for i in range(nr if close_u else nr - 1):
            for j in range(nc if close_v else nc - 1):
                q = [vs[i][j], vs[(i + 1) % nr][j], vs[(i + 1) % nr][(j + 1) % nc], vs[i][(j + 1) % nc]]
                fs.append(self.bm.faces.new(q[::-1] if flip else q))
        self._add(fs, mat)

    def tube(self, pts, rad, mat, n=12, closed=True):
        N, rows = len(pts), []
        for i, p in enumerate(pts):
            t = (pts[(i + 1) % N] - pts[i - 1]).normalized() if closed or 0 < i < N - 1 else (pts[min(i + 1, N - 1)] - pts[max(i - 1, 0)]).normalized()
            u = (p - t * p.dot(t)).normalized()
            w = t.cross(u)
            rows.append([p + (u * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n)) * rad for k in range(n)])
        self.grid(rows, mat, close_u=closed, close_v=True, flip=True)

    def lathe(self, prof, mat, M=Matrix(), n=40):
        """prof = (半径, 高さ)。M で置く。両端は半径 0 で閉じる。"""
        self.grid([[M @ Vector((r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), h)) for k in range(n)] for r, h in prof], mat, close_v=True, flip=True)

    def done(self, keep_dir=False):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-5)
        bmesh.ops.dissolve_degenerate(self.bm, dist=1e-6, edges=self.bm.edges)
        if not keep_dir:
            bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        for e in self.bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(38):
                e.smooth = False
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(material(m))
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob, self.mats


def rounded(r, h0, h1, bev, n=4):
    """角の丸い円柱の断面。"""
    out = [(0, h0), (r - bev, h0)]
    out += [(r - bev + bev * math.sin(math.pi / 2 * i / n), h0 + bev - bev * math.cos(math.pi / 2 * i / n)) for i in range(1, n + 1)]
    out += [(r - bev + bev * math.cos(math.pi / 2 * i / n), h1 - bev + bev * math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]
    return out + [(0, h1)]


def logo_strokes(h=0.047, gap=0.0165):
    """N56 の線(u = 右・v = 上。中心が 0)。"""
    w, out = 0.031, []
    arc = lambda cx, cy, rx, ry, a0, a1, n=22: [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]  # noqa: E731
    line = lambda a, b, n=10: [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]  # noqa: E731
    r = 0.0150
    glyphs = [
        [line((0, 0), (0, h)), line((0, h), (w, 0)), line((w, 0), (w, h))],
        [line((w * 0.94, h), (0.003, h)), line((0.003, h), (0.001, h * 0.55)), arc(w / 2 - 0.0005, r, w / 2, r + 0.0005, 122, -148)],
        [arc(w / 2, r, w / 2, r, 0, 360, 34), arc(w * 1.02, r, w * 1.02, h - r, 180, 97, 16)],
    ]
    total = 3 * w + 2 * gap
    for k, g in enumerate(glyphs):
        for st in g:
            out.append([(u + k * (w + gap) - total / 2 + 0.14 * (v - h / 2), v - h / 2) for u, v in st])      # 少し斜体
    return out


def ribbon(path, half, to3d, cap=6):
    """平面の線 → 太さのある帯(両端は丸い)。"""
    P, rows = [Vector(q) for q in path], []
    closed = (P[0] - P[-1]).length < 1e-6
    d0, d1 = (P[1] - P[0]).normalized(), (P[-1] - P[-2]).normalized()
    side = lambda d, k: Vector((-d.y, d.x)) * k  # noqa: E731
    row = lambda c, d, k: [to3d(*(c + side(d, k * f))) for f in (-1, 0, 1)]  # noqa: E731
    if not closed:
        rows += [row(P[0] - d0 * half * math.cos(a), d0, half * math.sin(a)) for a in [math.pi / 2 * (k + 0.05) / cap for k in range(cap)]]
    for i, c in enumerate(P):
        a, b = (P[i - 1] if i else (P[-2] if closed else P[0])), (P[i + 1] if i < len(P) - 1 else (P[1] if closed else P[-1]))
        rows.append(row(c, (b - a).normalized(), half))
    if not closed:
        rows += [row(P[-1] + d1 * half * math.sin(a), d1, half * math.cos(a)) for a in [math.pi / 2 * (k + 0.95) / cap for k in range(cap)]]
    return rows


def build(seg=112, rows=26):
    TH = [2 * math.pi * i / seg for i in range(seg)]
    parts = {}
    # 殻(外・内)+ ふちのゴム。内がわは、ほおの所だけ厚いパッド
    p = Part("shell")
    p.grid([meridian(t, edge_z(t), rows) for t in TH], "shell", close_u=True)
    rim_o = [point(t, edge_z(t)) for t in TH]
    inner = []
    for t in TH:
        d = abs((math.degrees(t) + 180) % 360 - 180)
        row = []
        for q in meridian(t, edge_z(t), 18):
            k = 0.865 - 0.11 * smooth(66, 84, d) * (1 - smooth(112, 135, d)) * (1 - smooth(-0.045, 0.015, q.z)) - 0.05 * (1 - smooth(50, 72, d)) * (1 - smooth(0.055, 0.085, q.z))
            row.append(Vector((q.x * k, q.y * k, q.z * (0.89 if q.z > 0 else 1.0))))
        inner.append(row)
    p.grid(inner, "lining", close_u=True, flip=True)
    p.grid([[o, o.lerp(i[-1], 0.5) + Vector((0, 0, -0.004)), i[-1]] for o, i in zip(rim_o, inner)], "lining", close_u=True)
    p.tube([o.lerp(i[-1], 0.12) for o, i in zip(rim_o, inner)], 0.0092, "rubber", n=12)
    # くちばし型のひさし(シールドの上)
    ns, na, rows_ = 22, 28, []
    for i in range(ns + 1):
        f = min(i / ns, 0.999)
        w = 0.063 * (1 + 0.10 * math.sin(math.pi * f)) * (1 - f ** 3.2) ** (1 / 2.3)
        h = 0.0085 * (1 - f ** 5) ** 0.5 * (1 - 0.35 * f) + 0.0004
        zc = 0.103 - 0.016 * f + 0.022 * f ** 2.6
        ring = []
        for k in range(na):
            a = 2 * math.pi * k / na
            c, d = math.cos(a), math.sin(a)
            x = w * math.copysign(abs(c) ** 0.8, c)
            ring.append(Vector((x, 0.088 + 0.122 * f, zc + h * math.copysign(abs(d) ** 0.8, d) * (1.25 if d > 0 else 0.8) - 0.013 * (x / 0.063) ** 2 * (1 - 0.5 * f))))
        rows_.append(ring)
    p.grid(rows_, "stripe", close_v=True)
    for sx in (-1, 1):
        p.lathe(rounded(0.0042, -0.004, 0.0006, 0.0004, 2), "dark", Matrix.Translation((sx * 0.017, 0.152, 0.1072)) @ Matrix.Rotation(-0.02, 4, "X") @ Matrix.Diagonal((0.75, 1.5, 1, 1)), n=18)
        # 目(黒い玉 + 白い光)
        t, z = math.radians(sx * 47), 0.112
        nrm = (point(t, z, 0.01) - point(t, z)).normalized()
        M = Matrix.Translation(point(t, z)) @ nrm.to_track_quat("Z", "Y").to_matrix().to_4x4()
        dome = [(0.0155 * math.sin(math.pi / 2 * k / 9), 0.0085 * math.cos(math.pi / 2 * k / 9)) for k in range(10)]
        p.lathe(dome + [(0.0150, -0.006), (0, -0.006)], "eye", M, n=32)
        up = (M.to_3x3().inverted() @ Vector((0, 0.25, 1))).normalized()
        hl = Vector((up.x, up.y, 0)).normalized() * 0.0062
        p.lathe([(0, 0.0022), (0.0026, 0.0014), (0.0034, 0), (0, -0.002)], "white", M @ Matrix.Translation((hl.x, hl.y, 0.0077)), n=16)
    # 尾(後ろに、ちょこんと上向き)
    rows_ = []
    for i in range(17):
        f = i / 16
        r = 0.026 * (1 - f) ** 0.65 + 0.0006
        c = Vector((0, -B * radius(-0.03) + 0.012 - 0.050 * f, -0.034 + 0.030 * f ** 1.6))
        rows_.append([c + Vector((r * 1.25 * math.cos(2 * math.pi * k / 24), 0.35 * r * math.sin(2 * math.pi * k / 24), r * 0.72 * math.sin(2 * math.pi * k / 24))) for k in range(24)])
    p.grid(rows_, "shell", close_v=True)
    # 横の丸い金具(シールドを留める)・下の小さな鋲
    for s in (-1, 1):
        def on(deg, z, off=0.0):
            q = point(math.radians(s * deg), z, off)
            nrm = (point(math.radians(s * deg), z, 0.01) - point(math.radians(s * deg), z)).normalized()
            return Matrix.Translation(q) @ nrm.to_track_quat("Z", "Y").to_matrix().to_4x4()
        p.lathe(rounded(0.0205, -0.006, 0.0105, 0.004), "rubber", on(86, 0.036), n=36)
        p.lathe(rounded(0.0125, 0.009, 0.0145, 0.002), "metal", on(86, 0.036), n=32)
        for z in (-0.066, -0.092):
            p.lathe(rounded(0.0055, -0.002, 0.0025, 0.0015, 3), "metal", on(88, z), n=16)
        # 横のロゴ「N56」(自作の字形。太い線を、殻に沿って貼る)
        for stroke in logo_strokes():
            p.grid(ribbon(stroke, 0.0062, lambda u, v: point(math.radians(s * 121) - u / 0.152, -0.028 + v, 0.0012)), "stripe")
    # あごひも(ヘルメットの底より下に出さない)+ 留め具
    path = [Vector((0.100 * math.cos(math.pi * k / 24), 0.018 + 0.010 * math.sin(math.pi * k / 24), -0.085 - 0.052 * math.sin(math.pi * k / 24) ** 0.7)) for k in range(25)]
    p.grid([[q + Vector((0, w * 0.0095, 0)) + Vector((0, 0, h)) for w, h in ((-1, 0), (-1, 0.0022), (1, 0.0022), (1, 0))] for q in path], "rubber", close_v=True)
    M = Matrix.Translation(path[8] + Vector((0, 0, 0.001))) @ Matrix.Rotation(0.18, 4, "Y") @ Matrix.Diagonal((1.3, 1.0, 1, 1)) @ Matrix.Rotation(math.pi / 4, 4, "Z")
    p.lathe([(0, -0.003), (0.0150, -0.003), (0.0150, 0.004), (0.013, 0.0058), (0, 0.0058)], "tip", M, n=4)
    # 後ろの小さな赤いランプ
    q = point(math.pi, -0.085, 0.002)
    M = Matrix.Translation(q) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Diagonal((1.7, 0.75, 1, 1))
    p.lathe(rounded(0.0155, -0.006, 0.006, 0.003), "dark", M, n=28)
    parts["shell"] = p.done()
    p = Part("tail")
    p.lathe(rounded(0.0125, 0.004, 0.0095, 0.004), "tail", M, n=28)
    parts["tail"] = p.done()
    # ふくらんだ透明シールド: 上はひたいの 3 つのボタンで留め、前へ丸く張り出し、下のふちは少し外へ返す
    p = Part("visor")
    ns, nj, vis = 56, 26, []
    for i in range(ns + 1):
        d = -84 + 168 * i / ns
        t, e = math.radians(d), abs(d) / 84
        hi = 0.088 - 0.040 * smooth(0.45, 1, e)
        lo = 0.022 - 0.170 * math.sqrt(max(0, 1 - e ** 2.6))
        row = []
        for j in range(nj + 1):
            v = j / nj
            g = math.sin(math.pi * (0.08 + 0.80 * max(0, v - 0.10) / 0.90)) ** 0.9 * smooth(0.08, 0.34, v) + 0.14 * smooth(0.95, 1.0, v)
            q = point(t, hi + (lo - hi) * v, 0.0045)
            row.append(q + Vector((q.x / A ** 2, q.y / B ** 2, 0)).normalized() * (0.066 * max(0, 1 - e ** 2.6) * g))
        vis.append(row)
    p.grid(vis, "glass")
    p.grid([[q - Vector((q.x, q.y, 0)).normalized() * 0.002 for q in r] for r in vis], "glass", flip=True)
    parts["visor"] = p.done(keep_dir=True)
    p = Part("visor_trim")
    loop = [r[0] for r in vis] + vis[-1][1:-1] + [r[-1] for r in reversed(vis)] + list(reversed(vis[0][1:-1]))
    p.tube(loop, 0.0013, "edge", n=6)
    for d in (-40, 0, 40):
        q = point(math.radians(d), 0.071, 0.005)
        nrm = (point(math.radians(d), 0.071, 0.01) - point(math.radians(d), 0.071)).normalized()
        M = Matrix.Translation(q) @ nrm.to_track_quat("Z", "Y").to_matrix().to_4x4()
        p.lathe(rounded(0.0085, -0.004, 0.0025, 0.0015, 3), "metal", M, n=24)
        p.lathe(rounded(0.0052, 0.002, 0.0055, 0.002, 3), "metal", M, n=20)
    parts["visor_trim"] = p.done()
    # 羽根の土台と軸(動かない)
    p = Part("mast")
    p.lathe([(0, CT - 0.012), (0.046, CT - 0.012), (0.047, CT + 0.002), (0.044, CT + 0.007), (0.030, CT + 0.011), (0.020, CT + 0.020), (0.016, CT + 0.030), (0, CT + 0.030)], "dark")
    p.lathe([(0, CT + 0.026), (0.0075, CT + 0.026), (0.0075, ROTOR_Z - 0.006), (0, ROTOR_Z - 0.006)], "metal", n=20)
    for k in range(6):
        a = 2 * math.pi * (k + 0.5) / 6
        p.lathe(rounded(0.0036, 0, 0.0035, 0.001, 2), "metal", Matrix.Translation((0.037 * math.cos(a), 0.037 * math.sin(a), CT + 0.0075)), n=6)
    parts["mast"] = p.done()
    # 回る羽根(ヘルメットより小さい)
    p = Part("rotor")
    p.lathe([(0, -0.010), (0.010, -0.010), (0.0135, -0.006), (0.0135, 0.004), (0.010, 0.011), (0.005, 0.0145), (0, 0.0155)], "metal", n=28)
    for s in (0, math.pi):
        R = Matrix.Rotation(s, 4, "Z")
        ns, na, body, tip = 26, 20, [], []
        for i in range(ns + 1):
            f = i / ns
            x = 0.009 + (ROTOR_R - 0.009) * f
            ch = 0.0085 + 0.0115 * smooth(0.0, 0.35, f) - 0.002 * f
            if f > 0.86:
                ch *= math.sqrt(max(0.0004, 1 - ((f - 0.86) / 0.14) ** 2))
            th = 0.0030 * (1 - 0.55 * f)
            tw = math.radians(20 - 12 * f)
            ring = []
            for k in range(na):
                a = 2 * math.pi * k / na
                y, z = ch * math.cos(a), th * math.sin(a) * (1.15 if math.sin(a) > 0 else 0.7)
                ring.append(R @ Vector((x, y * math.cos(tw) - z * math.sin(tw), y * math.sin(tw) + z * math.cos(tw))))
            if f <= 0.7701:
                body.append(ring)
            if f >= 0.7690:
                tip.append(ring)
        p.grid(body, "blade", close_v=True)
        p.grid(tip, "tip", close_v=True)
    ob, m = p.done()
    ob.location = (0, 0, ROTOR_Z)
    parts["rotor"] = (ob, m)
    return parts
