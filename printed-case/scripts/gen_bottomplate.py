# ogm10-Jupiter 3D プリント用ボトムプレート（足一体型）
#   ・外形は plate/ogm10-Jupiter-bottom-plate.json（= 基板の外形 + USB-C 下の切り欠き）。足も外形の内側に収める
#   ・左右の端に、バンパーケースの足と同じ形のフィン（約 19° の傾き、アーチ、ストラップ穴、後端の斜めカット）を付ける
#   ・ネジ（M2x4mm、下から）は今までと同じ。プレートを厚くしたぶん、ネジの頭は座ぐりで沈める
#   ・外周に壁を立て、プレートと基板の間（スペーサーのすき間）を側面からふさぐ。基板の裏の部品が端に寄っている所だけ、
#     その部品の下で壁を低くする（部品の位置は pcb/ogm10-Jupiter-pcb.json のパッドから読む）
# 座標: X = 基板の左端から右へ, Y = 手前の端から奥へ, Z = 上（0 = プレートの下面）
import sys, json, math, os
import numpy as np, trimesh, shapely.geometry as sg, shapely.ops as so, manifold3d as M

PLATE_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'plate', 'ogm10-Jupiter-bottom-plate.json')  # リポジトリの中のデータを使う
U = 0.254
X0, Y_REAR = 4049.5, 3515.75
DEPTH = 76.2

# ---- プレート ----
T = 3.0                    # 厚さ（上面 = スペーサーの座面。元の FR-4 は 1.6mm）
SCREW_D = 2.4              # M2 ネジ穴
CB_D, CB_H = 4.4, 1.6      # 下からの座ぐり（M2x4 の頭を沈める）: 直径, 深さ。残り 1.4mm + スペーサー 3mm にネジが 2.6mm 掛かる

# ---- 足（フィン）: 断面は Y-Z、左右の端に X 方向へ FIN_T の厚さ ----
SLOPE = math.tan(math.radians(19.2))   # 机面の傾き（バンパーケースの足と同じ）
FIN_T = 5.25               # フィンの厚さ（X）
TOP_BAND = 2.0             # プレートの下に付ける梁の厚さ（フィンの上の梁。プレートと合わせて 5mm）
SOLE_W = 5.0               # 底の梁の厚さ（垂直方向）
ARCH_W = 3.4               # アーチの太さ
ARCH_Y_TOP, ARCH_Y_BOT, ARCH_SAG = 41.1, 64.1, 8.0   # アーチが上の梁に合流する位置 / 足元 / 膨らみ
TAIL_CUT_Y = 70.1          # 後端の斜めカットが底の梁の上面から始まる位置
TAIL_Y = 73.8              # 斜めカットの延長線が机面に届く位置
TIP_FLAT = 1.2             # 先端を机面に垂直に切り落とす高さ
STRAP = True               # ストラップ穴（左右とも）
STRAP_Y, STRAP_R, STRAP_HOLE_D, STRAP_LIFT = 67.1, 3.2, 3.0, -0.8
# ---- 側面の壁: プレートと基板の間（スペーサー 3mm のすき間）を外周でふさぐ ----
SPACER = 3.0               # スペーサーの高さ（= 基板の下面はプレートの上面から 3mm 上）
WALL = True
WALL_T = 0.8               # 壁の厚さ（外形の内側）
WALL_GAP = 0.15            # 壁の上端と基板の下面のすき間
OBS_CLR = 0.3              # 基板の裏の部品と壁のすき間（横方向）
USB_WALL = False           # USB-C の切り欠きのまわりの壁（コネクタをレジンで補強しているときは False。側面に当たるため）
USB_WALL_CLR = 1.0         # 切り欠きのまわりで壁を消す範囲（切り欠きの縁から）
OBS_CLR_Z = 0.25           # 部品の下で壁を低くするときの、部品とのすき間（高さ方向）
# 基板の裏に出る部品のパッド（はんだ付けの部分）の高さ（基板の下面から）。名前の先頭で決める。
# 壁がこのパッドの下に掛かるところだけ、壁を低くする。ソケットと SOIC は、端に来るのは金属の足（パッド）だけなので低め
OBS_H = [('USBC', 3.4), ('ENC', 2.5), ('JP', 2.5), ('SW', 0.9), ('U3', 0.8), ('U', 1.0), ('F', 1.0), ('D', 1.2), ('C', 1.3), ('R', 0.7), ('X', 1.0)]
PCB_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'pcb', 'ogm10-Jupiter-pcb.json')  # リポジトリの中のデータを使う
# ---- スペーサー（M2x3mm）の囲い: ネジ穴のまわりにスペーサーをはめる筒を立てる ----
COLLAR = True
COLLAR_ID = 3.8            # 内径（六角 3.0mm 対辺（対角 3.46mm）や丸 3.5mm のスペーサーが入る）
COLLAR_WALL = 1.0          # 筒の厚さ
COLLAR_H = 2.0             # 筒の高さ（まわりに部品がないとき）。スペーサーは 3mm
COLLAR_OBS_H = [('SW', 1.9)]   # 筒の高さを決めるときの部品の高さ（ソケットは本体ごと 1.9mm）。ほかは OBS_H と同じ
MID_FINS = []              # 真ん中にもフィンを足すときは、その X 位置（中心）を並べる。例: [114.6]

def mm(x, y):
    return ((x - X0) * U, DEPTH - (y - Y_REAR) * U)

def plate_data():
    d = json.load(open(PLATE_JSON)); outline = None; holes = []
    for s in d['shape']:
        p = s.split('~')
        if p[0] == 'TRACK' and p[2] == '10':
            v = list(map(float, p[4].split())); outline = sg.Polygon([mm(x, y) for x, y in zip(v[::2], v[1::2])])
        elif p[0] == 'HOLE':
            holes.append(mm(float(p[1]), float(p[2])))
    return outline.buffer(0), holes

def ext(poly, z0, z1):
    out = None
    for g in getattr(poly, 'geoms', [poly]):
        if g.area < 1e-6: continue
        t = trimesh.creation.extrude_polygon(g, z1 - z0); t.apply_translation([0, 0, z0])
        m = M.Manifold(M.Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))
        out = m if out is None else out + m
    return out

def prism_yz(poly, x0, x1):
    """(Y,Z) の断面を X 方向に x0..x1 で押し出し"""
    out = None
    for g in getattr(poly, 'geoms', [poly]):
        if g.area < 1e-6: continue
        t = trimesh.creation.extrude_polygon(g, x1 - x0)
        t.apply_transform(np.array([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float))
        m = M.Manifold(M.Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))
        out = m if out is None else out + m
    return out

desk = lambda y: -SLOPE * y                     # 机面（プレートの下面の手前の角を通る）
sole_top = lambda y: desk(y) + SOLE_W           # 底の梁の上面

def arch_line():
    a1 = np.array([ARCH_Y_BOT, sole_top(ARCH_Y_BOT) - 2.5]); a2 = np.array([ARCH_Y_TOP, -TOP_BAND / 2])
    mid = (a1 + a2) / 2; ch = a2 - a1; nrm = np.array([ch[1], -ch[0]]) / np.linalg.norm(ch)
    if nrm[1] < 0: nrm = -nrm
    apex = mid + ARCH_SAG * nrm
    A = np.array([2 * (apex - a1), 2 * (a2 - a1)]); b = np.array([apex @ apex - a1 @ a1, a2 @ a2 - a1 @ a1])
    c = np.linalg.solve(A, b); r = np.linalg.norm(a1 - c)
    ts = np.unwrap([math.atan2(*(p - c)[::-1]) for p in (a1, apex, a2)])
    tt = np.linspace(ts[0], ts[2], 96)
    return sg.LineString(np.c_[c[0] + r * np.cos(tt), c[1] + r * np.sin(tt)])

def fin_section():
    """フィンの断面（Y-Z）。プレートより下の部分だけ"""
    region = sg.Polygon([(0, 0), (DEPTH, 0), (DEPTH, desk(DEPTH)), (0, 0)])     # プレートの下面と机面の間
    top = sg.box(-1, -TOP_BAND, DEPTH + 1, 0.01)
    sole = sg.Polygon([(-1, sole_top(-1)), (DEPTH + 5, sole_top(DEPTH + 5)), (DEPTH + 5, -100), (-1, -100)])
    arch = arch_line().buffer(ARCH_W / 2, cap_style=2).difference(sg.box(-50, -100, ARCH_Y_TOP + 2.5, -TOP_BAND))
    mat = so.unary_union([top, sole, arch]).intersection(region)
    mat = mat.buffer(0.3, join_style=1).buffer(-0.3, join_style=1).intersection(region)
    # 後端: 底の梁の上面から机面の先端へ斜めにカットし、先端は机面に垂直に TIP_FLAT だけ切り落とす
    p1, p2 = np.array([TAIL_CUT_Y, sole_top(TAIL_CUT_Y)]), np.array([TAIL_Y, desk(TAIL_Y)])
    mat = mat.difference(sg.Polygon([tuple(p1), tuple(p2), (TAIL_Y + 30, desk(TAIL_Y)), (TAIL_Y + 30, -TOP_BAND - 0.01), (TAIL_CUT_Y, -TOP_BAND - 0.01)]))
    u = np.array([1.0, -SLOPE]) / math.hypot(1.0, SLOPE); n = np.array([-u[1], u[0]])
    cut_dir = p1 - p2; tip = p2 + cut_dir * (TIP_FLAT / (cut_dir @ n))
    t0, t1 = tip - n * 5, tip + n * 20
    mat = mat.difference(sg.Polygon([tuple(t0), tuple(t1), tuple(t1 + u * 30), tuple(t0 + u * 30)]))
    if STRAP:
        b = np.array([STRAP_Y, sole_top(STRAP_Y)]); c = b + n * STRAP_LIFT
        lug = sg.Point(*c).buffer(STRAP_R, resolution=48).union(
              sg.Polygon([tuple(b - u * STRAP_R - n), tuple(b + u * STRAP_R - n), tuple(c + u * STRAP_R), tuple(c - u * STRAP_R)]))
        mat = mat.union(lug.intersection(region)).difference(sg.Point(*c).buffer(STRAP_HOLE_D / 2, resolution=48))
    return mat

def obstacles():
    """基板の裏に出る部品（基板の裏の面のパッドと、スルーホールのパッド）の範囲（このモデルの座標）と高さ"""
    d = json.load(open(PCB_JSON)); out = []
    for s in d['shape']:
        if not s.startswith('LIB'): continue
        parts = s.split('#@$')
        ref = [q.split('~')[10] for q in parts if q.startswith('TEXT~P')]
        ref = ref[0] if ref else '?'
        h = next((v for k, v in OBS_H if ref.startswith(k)), None)
        if h is None: continue
        bb = None
        for q in parts:
            f = q.split('~')
            if f[0] != 'PAD' or f[6] not in ('2', '11'): continue
            x, y, w, hh = float(f[2]), float(f[3]), float(f[4]), float(f[5])
            if f[11] and int(float(f[11])) % 180 == 90: w, hh = hh, w
            (ax, ay), (bx_, by_) = mm(x - w / 2, y + hh / 2), mm(x + w / 2, y - hh / 2)
            b = sg.box(min(ax, bx_), min(ay, by_), max(ax, bx_), max(ay, by_))
            bb = b if bb is None else bb.union(b)
        if bb is not None: out.append((ref, bb.envelope, h))
    return out

def wall(outline):
    """外周の壁と、部品の下で低くした部分の一覧"""
    ring = outline.difference(outline.buffer(-WALL_T, join_style=2))
    if not USB_WALL:   # USB-C の切り欠き（外形の四角いへこみ）のまわりは壁を立てない
        notches = sg.box(*outline.bounds).difference(outline)
        notches = [g for g in getattr(notches, 'geoms', [notches]) if g.area > 50]
        for g in notches: ring = ring.difference(g.buffer(WALL_T + USB_WALL_CLR, join_style=2))
    top = T + SPACER - WALL_GAP
    m = ext(ring, T - 0.01, top)
    low = []
    for name, box, h in obstacles():
        b = box.buffer(OBS_CLR, join_style=2)
        if not b.intersects(ring): continue
        z = max(T, T + SPACER - h - OBS_CLR_Z)
        m = m - ext(b.intersection(ring.buffer(0.2, join_style=2)), z, top + 1)
        low.append((name, round(z - T, 2)))
    return m, low

def collars(holes):
    """スペーサーの囲い。近くに基板の裏の部品があるものは、その部品に当たらない高さに下げる"""
    obs = obstacles(); m = None; info = []
    for h in holes:
        p = sg.Point(h); ro = COLLAR_ID / 2 + COLLAR_WALL
        top = COLLAR_H
        for name, box, oh in obs:
            if p.distance(box) < ro + OBS_CLR:
                oh = next((v for k, v in COLLAR_OBS_H if name.startswith(k)), oh)
                top = min(top, SPACER - oh - OBS_CLR_Z)
        if top < 0.4: info.append(0); continue
        c = M.Manifold.cylinder(top + 0.01, ro, ro, 64).translate((h[0], h[1], T - 0.01)) - \
            M.Manifold.cylinder(top + 2, COLLAR_ID / 2, COLLAR_ID / 2, 64).translate((h[0], h[1], T - 1))
        m = c if m is None else m + c
        info.append(round(top, 2))
    return m, info

def build():
    outline, holes = plate_data()
    m = ext(outline, 0, T)
    low = []
    if WALL:
        w, low = wall(outline); m = m + w
    col = []
    if COLLAR:
        c, col = collars(holes)
        if c is not None: m = m + c
    for h in holes:
        m = m - M.Manifold.cylinder(T + 2, SCREW_D / 2, SCREW_D / 2, 48).translate((h[0], h[1], -1))
        m = m - M.Manifold.cylinder(CB_H + 1, CB_D / 2, CB_D / 2, 48).translate((h[0], h[1], -1))
    sec = fin_section()
    L = outline.bounds[2]
    spans = [(0.0, FIN_T), (L - FIN_T, L)] + [(x - FIN_T / 2, x + FIN_T / 2) for x in MID_FINS]
    for x0, x1 in spans:
        m = m + prism_yz(sec, x0, x1)
    # 足を外形の内側に収める（角の丸めなど）
    m = m ^ ext(outline, -60, T + SPACER + 1)
    return m, dict(holes=len(holes), length=round(L, 2), wall_lowered=low, collar_heights=col)

def export(out):
    m, info = build()
    me = m.to_mesh()
    t = trimesh.Trimesh(np.array(me.vert_properties)[:, :3].astype(float), np.array(me.tri_verts), process=True)
    # 印刷の向き: 上面（基板側）をベッドに置く（手前-奥の軸まわりに 180° 回すだけ。鏡像にはしない）
    t.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [0, 1, 0]))
    t.apply_translation(-t.bounds[0])
    path = f'{out}/ogm10-Jupiter-bottom-plate-3dp.stl'; t.export(path)
    r = trimesh.load(path)
    if not r.is_watertight:
        r.merge_vertices(digits_vertex=5); r.update_faces(r.nondegenerate_faces(height=1e-7)); r.remove_unreferenced_vertices()
        if not r.is_watertight: r.fill_holes()
        r.export(path); r = trimesh.load(path)
    info.update(size=np.round(r.extents, 2).tolist(), watertight=bool(r.is_watertight), bodies=int(r.body_count), volume_cm3=round(r.volume / 1000, 2))
    return info

if __name__ == '__main__':
    print(json.dumps(export(sys.argv[1] if len(sys.argv) > 1 else '.'), indent=1, ensure_ascii=False))
