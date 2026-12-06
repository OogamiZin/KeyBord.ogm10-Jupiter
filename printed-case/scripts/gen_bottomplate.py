# ogm10-Jupiter 3D プリント用ボトムケース（プレート + 差し込み式の足）
#   ・外形は plate/ogm10-Jupiter-bottom-plate.json（= 基板の外形 + USB-C 下の切り欠き）。足も外形の内側に収める
#   ・足は別パーツ（2 個、左右共通）。バンパーケースの足と同じ形のフィン（約 19° の傾き、アーチ、ストラップ穴、後端の斜めカット）。
#     プレートの下面の左右の端に彫ったあり溝に、キーボードの横（左右の端）から差し込む。
#     どちらのパーツも、サポートなしで刷れる向きで書き出す（プレート: 底面（机側）を下、足: 横に寝かせる）
#   ・SEPARATE_FEET = False にすると、足をプレートと一体にした以前の形になる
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
CB_D, CB_H = 4.4, 1.0      # 下からの座ぐり（M2x4 の頭を沈める）: 直径, まっすぐな部分の深さ
CB_CHAMFER = True          # 座ぐりの天井を 45° の斜面にする（底面を下にして刷るとき、天井が水平の張り出しにならないように）。
                           # 斜面は深さ 1.0〜2.0mm。ネジの頭は斜面の途中（直径 3.8mm の所、深さ 1.3mm）で止まり、スペーサーに約 2.3mm 掛かる

# ---- 足（フィン）: 断面は Y-Z、左右の端に X 方向へ FIN_T の厚さ ----
SLOPE = math.tan(math.radians(19.2))   # 机面の傾き（バンパーケースの足と同じ）
FIN_T = 5.25               # フィンの厚さ（X）
TOP_BAND = 2.0             # 一体型のとき: プレートの下に付ける梁の厚さ（フィンの上の梁）
SEPARATE_FEET = True       # 足を別パーツにする
ATTACH = 'dovetail'        # 足の取り付け方: 'dovetail' = あり溝（横から差し込む） / 'snap' = ダボ + スナップ（下から押し込む。試作。固定が弱い）
# ---- ATTACH = 'snap' ----
FOOT_X0 = 1.2              # 足の外側の面と、プレートの端とのすき間（プレートの穴を外側から閉じておくため）
TAB_Y = [40.0, 64.0]       # ダボ（足の上の四角い出っぱり。位置決め）の位置（Y）
TAB_W, TAB_H = 4.0, 2.0    # ダボの幅（Y）/ 高さ。X は足の厚さいっぱい
TAB_CLR, TAB_DEPTH = 0.2, 2.3   # ダボ穴のすき間（片側）/ 深さ（プレート 3mm のうち）
SNAP_Y = 18.0              # スナップ（ツメ）の位置（Y）。基板の裏の部品（ソケット・ダイオード）を避けた所
SNAP_T = 1.0               # ツメの腕の厚さ（Y）
SNAP_ROOT = 4.5            # ツメの腕の付け根の深さ（足の上面から下へ）。長いほどしなりやすい
SNAP_HOOK = 0.5            # ツメのかかり（プレートの上面に掛かる量）
SNAP_GAP = 0.8             # ツメがしなるためのすき間（足の中と穴の中）
SNAP_CLR = 0.2             # ツメの穴のすき間
RAIL_H = 0.0               # プレートの下のレール（足を差し込む所）の高さ。0 のときはレールなしで、あり溝をプレートの下面に直接彫る
                           # （下面がほぼ平らになり、底面を下にして刷れる）
RAIL_STOP = 1.6            # レールの奥の止め壁の厚さ（足はここで止まる）
FIN_STRUT = 2.0            # 足の上の梁の厚さ
DT_W0 = 2.5                # ありの根元の幅（Y）
DT_SPANS = [(c - DT_W0 / 2, c + DT_W0 / 2) for c in (16.0, 30.67, 45.33, 60.0)]  # あり（足の上の出っぱり）の根元の範囲（Y）。4 本
                           # 以前の形: DT_W0 = 5.0、中心 16 / 38 / 60 の 3 本、DT_ANGLE = 45
DT_H = 1.4                 # ありの高さ
DT_ANGLE = 60.0            # ありの斜面の角度（水平から）。60° だと、底面を下にして刷るときの溝の斜面の張り出しが 30° で済み、
                           # 溝の天井のブリッジも約 4.6mm と短い（サポートなしで刷れる）
FIT = 0.10                 # あり溝とありのすき間（片側）
DETENT = False             # 抜け止めの小さな突起（足）とくぼみ（溝）。True で付ける
DET_R, DET_H = 0.8, 0.25   # 突起の球の半径 / 出っぱり
SOLE_W = 5.0               # 底の梁の厚さ（垂直方向）
ARCH_W = 3.4               # アーチの太さ
ARCH_Y_TOP, ARCH_Y_BOT, ARCH_SAG = 41.1, 64.1, 8.0   # アーチが上の梁に合流する位置 / 足元 / 膨らみ
TAIL_CUT_Y = 70.1          # 後端の斜めカットが底の梁の上面から始まる位置
TAIL_Y = 73.8              # 斜めカットの延長線が机面に届く位置
TIP_FLAT = 1.2             # 先端を机面に垂直に切り落とす高さ
REAR_POST = True           # 後ろの支え: 机に当たる後端から、足の上面（基板側）の後端まで
POST_W = 3.0               # 後ろの支えの太さ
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
USB_DIVIDER = True         # 並んだ USB-C の切り欠きの間に仕切り壁を立てる
USB_DIVIDER_LEN = 4.75     # 仕切り壁の長さ（奥の端から。切り欠きの深さ 9.5mm の半分。それより奥はキースイッチに当たる）
USB_FLOOR_T = 1.5          # USB-C の切り欠きの底をふさぐ板の厚さ（プレートの半分。0 で切り欠きのまま）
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
MID_FINS = []              # 一体型（SEPARATE_FEET = False）のとき、真ん中にもフィンを足す X 位置（中心）。例: [114.6]
# ---- 底面の彫り込み（ボトムプレートの裏のシルクを踏襲）: 文字とロゴを下面から彫る ----
# 底面から見て正しく読めるよう、上から見た座標では左右反転して彫る
ENGRAVE = True
ENGRAVE_DEPTH = 0.6        # 彫りの深さ（3 層ぶん）
TEXT_H = 3.0               # 文字の高さ（大文字の高さ。元のシルクは約 1.5mm）
TEXT_Y = 73.4              # 文字の中心の Y（奥の端から 1.2mm。USB-C の切り欠きの底をふさぐ板（厚さ 1.5mm）に掛かる）
TEXTS = [('From PC', 33.9), ('USB2.0', 148.2), ('USB2.0', 167.3), ('USB2.0', 186.3)]   # 文字と中心の X（各切り欠きの中心）
LOGO_PNG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ogm10-Jupiter-logo.png')   # 黒い部分を彫る
LOGO_W = 74.0              # ロゴの幅（元のシルクは約 38mm）
LOGO_C = (52.75, 32.6)     # ロゴの中心（底面から見て右寄り・下寄り）。座ぐりとは約 1.8mm 離れる（ネジ穴 2 つが文字の間に入る）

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

TOP0 = -RAIL_H if SEPARATE_FEET else 0.0        # 足の上面（レールなし・一体型ではプレートの下面）
STRUT = FIN_STRUT if SEPARATE_FEET else TOP_BAND  # 足の上の梁の厚さ

def arch_line():
    a1 = np.array([ARCH_Y_BOT, sole_top(ARCH_Y_BOT) - 2.5]); a2 = np.array([ARCH_Y_TOP, TOP0 - STRUT / 2])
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
    region = sg.Polygon([(0, 0), (DEPTH, 0), (DEPTH, desk(DEPTH)), (0, 0)]).intersection(sg.box(-1, -100, DEPTH + 1, TOP0))   # 足の上面と机面の間
    top = sg.box(-1, TOP0 - STRUT, DEPTH + 1, TOP0 + 0.01)
    sole = sg.Polygon([(-1, sole_top(-1)), (DEPTH + 5, sole_top(DEPTH + 5)), (DEPTH + 5, -100), (-1, -100)])
    arch = arch_line().buffer(ARCH_W / 2, cap_style=2).difference(sg.box(-50, -100, ARCH_Y_TOP + 4.0, TOP0 - STRUT))
    mat = so.unary_union([top, sole, arch]).intersection(region)
    mat = mat.buffer(0.3, join_style=1).buffer(-0.3, join_style=1).intersection(region)
    # 後端: 底の梁の上面から机面の先端へ斜めにカットし、先端は机面に垂直に TIP_FLAT だけ切り落とす
    p1, p2 = np.array([TAIL_CUT_Y, sole_top(TAIL_CUT_Y)]), np.array([TAIL_Y, desk(TAIL_Y)])
    mat = mat.difference(sg.Polygon([tuple(p1), tuple(p2), (TAIL_Y + 30, desk(TAIL_Y)), (TAIL_Y + 30, TOP0 - STRUT - 0.01), (TAIL_CUT_Y, TOP0 - STRUT - 0.01)]))
    u = np.array([1.0, -SLOPE]) / math.hypot(1.0, SLOPE); n = np.array([-u[1], u[0]])
    cut_dir = p1 - p2; tip = p2 + cut_dir * (TIP_FLAT / (cut_dir @ n))
    t0, t1 = tip - n * 5, tip + n * 20
    mat = mat.difference(sg.Polygon([tuple(t0), tuple(t1), tuple(t1 + u * 30), tuple(t0 + u * 30)]))
    if REAR_POST:   # 机に当たる後端（先端の切り口の下）から、足の上面の後端まで、後ろ面が一直線になる支え
        b0 = tip - n * TIP_FLAT; ptop = np.array([DEPTH, TOP0])
        d = (ptop - b0) / np.linalg.norm(ptop - b0); nf = np.array([-d[1], d[0]])   # 手前向き
        post = sg.Polygon([tuple(b0 - d * 2), tuple(ptop + d * 2), tuple(ptop + d * 2 + nf * POST_W), tuple(b0 - d * 2 + nf * POST_W)])
        mat = mat.union(post.intersection(region))
        # 後ろ面をこの直線にそろえる（それより後ろに出る部分を切る）
        mat = mat.difference(sg.Polygon([tuple(b0 - d * 5), tuple(ptop + d * 5), tuple(ptop + d * 5 - nf * 20), tuple(b0 - d * 5 - nf * 20)]))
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
        if USB_DIVIDER:   # 並んだ切り欠きの間には、奥の端から切り欠きの奥（USB の差し込み口の奥）までの仕切り壁を立てる
            nb = sorted(g.bounds for g in notches)
            for a, b in zip(nb, nb[1:]):
                x0, x1 = a[2] + WALL_T + USB_WALL_CLR, b[0] - WALL_T - USB_WALL_CLR
                if 0.6 < x1 - x0 < 10:
                    ring = ring.union(sg.box(x0, DEPTH - USB_DIVIDER_LEN, x1, DEPTH).intersection(outline))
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

def dovetail(span, grow=0.0):
    """あり（足の上の出っぱり）の断面（Y-Z）。span は根元の範囲 (y0, y1)。grow はすき間ぶん太らせる量（溝を作るとき）"""
    y0, y1 = span
    e = DT_H / math.tan(math.radians(DT_ANGLE))   # 上へ広がる量（片側）
    p = sg.Polygon([(y0, TOP0 - 0.5), (y1, TOP0 - 0.5), (y1, TOP0), (y1 + e, TOP0 + DT_H),
                    (y0 - e, TOP0 + DT_H), (y0, TOP0)])
    return p.buffer(grow, join_style=2) if grow else p

def detent_y():
    """抜け止めの突起の位置（Y）: 真ん中のありの中央"""
    y0, y1 = DT_SPANS[len(DT_SPANS) // 2]
    return (y0 + y1) / 2

def rail_section():
    """プレートの下のレールの断面（Y-Z）。机面より上だけ"""
    region = sg.Polygon([(0, 0), (DEPTH, 0), (DEPTH, desk(DEPTH)), (0, 0)])
    return sg.box(0, TOP0, DEPTH, 0.01).intersection(region)

def foot():
    """足 1 個（左の端に取り付けた位置。右は同じものを右の端に付ける）"""
    if ATTACH == 'snap':
        return prism_yz(foot_snap_section(), FOOT_X0, FOOT_X0 + FIN_T)
    sec = fin_section().union(so.unary_union([dovetail(sp) for sp in DT_SPANS]).difference(sg.box(-50, -100, 200, TOP0 - 0.4)))
    f = prism_yz(sec.buffer(0), 0, FIN_T)
    if DETENT:   # 真ん中のありの上面、厚さの中央に小さな突起
        yc = detent_y()
        f = f + (M.Manifold.sphere(DET_R, 32).translate((FIN_T / 2, yc, TOP0 + DT_H + DET_H - DET_R)) ^
                 M.Manifold.cube((4, 4, DET_R)).translate((FIN_T / 2 - 2, yc - 2, TOP0 + DT_H - 0.01)))
    return f

def rails(L):
    """左右の端のレール（あり溝つき）。足は外側の端から差し込み、奥の止め壁で止まる"""
    sec = rail_section(); groove = so.unary_union([dovetail(sp, FIT) for sp in DT_SPANS])
    out = None
    for side in (0, 1):
        x0, x1 = (0.0, FIN_T + FIT + RAIL_STOP) if side == 0 else (L - FIN_T - FIT - RAIL_STOP, L)
        r = prism_yz(sec, x0, x1)
        g0, g1 = (-1.0, FIN_T + FIT) if side == 0 else (L - FIN_T - FIT, L + 1)
        r = r - prism_yz(groove, g0, g1)
        if DETENT:
            yc = detent_y(); xc = FIN_T / 2 if side == 0 else L - FIN_T / 2
            r = r - M.Manifold.sphere(DET_R + 0.1, 32).translate((xc, yc, TOP0 + DT_H + FIT + DET_H - DET_R))
        out = r if out is None else out + r
    return out

def foot_snap_section():
    """スナップ式の足の断面（Y-Z）: フィン + ダボ + ツメ（腕とフック）"""
    sec = fin_section()
    for y in TAB_Y:                                    # ダボ
        sec = sec.union(sg.box(y - TAB_W / 2, TOP0 - 0.5, y + TAB_W / 2, TOP0 + TAB_H))
    ya = SNAP_Y; zc = TOP0 + T + 0.15; zt = zc + 1.3
    sec = sec.difference(sg.box(ya - SNAP_GAP, TOP0 - SNAP_ROOT, ya, TOP0 + 0.01))          # 腕の手前のすき間（しなる側）
    sec = sec.difference(sg.box(ya + SNAP_T, TOP0 - SNAP_ROOT, ya + SNAP_T + 0.4, TOP0 + 0.01))   # 腕の奥のすき間
    arm = sg.box(ya, TOP0 - SNAP_ROOT - 0.5, ya + SNAP_T, zt)
    # フック: 下側（掛かる面）は 30°。強く引けば外れる。上側は差し込むときのガイドの斜面
    hook = sg.Polygon([(ya + SNAP_T - 0.01, zc), (ya + SNAP_T + SNAP_HOOK, zc + SNAP_HOOK * math.tan(math.radians(30))),
                       (ya + SNAP_T + SNAP_HOOK, zc + 0.5), (ya + SNAP_T - 0.01, zt)])
    return sec.union(arm).union(hook).buffer(0)

def snap_cuts(L):
    """スナップ式: プレートのダボ穴（下から、止まり穴）とツメの穴（貫通）"""
    out = None
    for side in (0, 1):
        fx0 = FOOT_X0 if side == 0 else L - FOOT_X0 - FIN_T
        x0, x1 = fx0 - SNAP_CLR, fx0 + FIN_T + SNAP_CLR
        for y in TAB_Y:
            c = M.Manifold.cube((x1 - x0, TAB_W + 2 * TAB_CLR, TAB_DEPTH + 1)).translate((x0, y - TAB_W / 2 - TAB_CLR, -1))
            out = c if out is None else out + c
        ys0, ys1 = SNAP_Y - SNAP_GAP - SNAP_CLR, SNAP_Y + SNAP_T + SNAP_CLR
        out = out + M.Manifold.cube((x1 - x0, ys1 - ys0, T + 2)).translate((x0, ys0, -1))
    return out

def grooves(L):
    """レールなしのとき: プレートの下面に直接彫る、左右の端のあり溝（外側の端から開き、FIN_T の奥で止まる）"""
    groove = so.unary_union([dovetail(sp, FIT) for sp in DT_SPANS])
    out = prism_yz(groove, -1.0, FIN_T + FIT) + prism_yz(groove, L - FIN_T - FIT, L + 1)
    if DETENT:
        yc = detent_y()
        for xc in (FIN_T / 2, L - FIN_T / 2):
            out = out + M.Manifold.sphere(DET_R + 0.1, 32).translate((xc, yc, TOP0 + DT_H + FIT + DET_H - DET_R))
    return out

def _xor_polys(rings):
    """輪郭の集まりを偶奇規則で 1 つの形にする（文字の穴などを抜く）"""
    out = sg.Polygon()
    for r in rings:
        if len(r) >= 3:
            p = sg.Polygon(r).buffer(0)
            if not p.is_empty: out = out.symmetric_difference(p)
    return out

def text_shape(text, cx, cy, h):
    """文字の形（底面から見て読める向き = 上から見て左右反転）。中心 (cx, cy)、大文字の高さ h"""
    from matplotlib.textpath import TextPath
    from matplotlib.font_manager import FontProperties
    fp = FontProperties(family='DejaVu Sans', weight='bold')
    cap = TextPath((0, 0), 'H', size=100, prop=fp).get_extents().height
    tp = TextPath((0, 0), text, size=100 * h / cap, prop=fp)
    shp = _xor_polys([np.asarray(r) for r in tp.to_polygons()])
    x0, y0, x1, y1 = shp.bounds
    import shapely.affinity as sa
    shp = sa.translate(shp, cx - (x0 + x1) / 2, cy - (y0 + y1) / 2)
    return sa.scale(shp, -1, 1, origin=(cx, cy))

def logo_shape():
    """ロゴの黒い部分の形（底面から見て正しい向き = 上から見て左右反転）"""
    from PIL import Image
    from skimage import measure
    import shapely.affinity as sa
    a = np.array(Image.open(LOGO_PNG).convert('L')) < 128
    a = np.pad(a, 2)
    rings = [np.c_[c[:, 1], -c[:, 0]] for c in measure.find_contours(a.astype(float), 0.5)]
    shp = _xor_polys(rings).simplify(0.4)
    x0, y0, x1, y1 = shp.bounds
    k = LOGO_W / (x1 - x0)
    shp = sa.scale(sa.translate(shp, -(x0 + x1) / 2, -(y0 + y1) / 2), -k, k, origin=(0, 0))
    return sa.translate(shp, *LOGO_C)

def engrave_shapes():
    parts = [text_shape(t, x, TEXT_Y, TEXT_H) for t, x in TEXTS]
    if LOGO_PNG and os.path.exists(LOGO_PNG):
        parts.append(logo_shape())
    return so.unary_union(parts)

def build():
    outline, holes = plate_data()
    m = ext(outline, 0, T)
    if USB_FLOOR_T > 0:   # USB-C の切り欠きの底を薄い板でふさぐ（下面は平らのまま。コネクタの下は 1.3mm ほど空く）
        notch = sg.box(*outline.bounds).difference(outline)
        notch = so.unary_union([g for g in getattr(notch, 'geoms', [notch]) if g.area > 50])
        m = m + ext(notch.buffer(0.01, join_style=2).intersection(sg.box(*outline.bounds)), 0, USB_FLOOR_T)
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
        if CB_CHAMFER:   # 天井: 直径 CB_D からネジ穴の直径まで 45° で絞る
            hc = (CB_D - SCREW_D) / 2
            m = m - M.Manifold.cylinder(hc + 0.01, CB_D / 2, SCREW_D / 2 - 0.01, 48).translate((h[0], h[1], CB_H - 0.005))
    if ENGRAVE:
        m = m - ext(engrave_shapes(), -1.0, ENGRAVE_DEPTH)
    L = outline.bounds[2]
    if SEPARATE_FEET and RAIL_H > 0:
        m = m + rails(L)
    elif SEPARATE_FEET and ATTACH == 'snap':
        m = m - snap_cuts(L)
    elif SEPARATE_FEET:
        m = m - grooves(L)
    else:
        sec = fin_section()
        spans = [(0.0, FIN_T), (L - FIN_T, L)] + [(x - FIN_T / 2, x + FIN_T / 2) for x in MID_FINS]
        for x0, x1 in spans:
            m = m + prism_yz(sec, x0, x1)
    # 足を外形の内側に収める（角の丸めなど）
    clip = outline
    if USB_FLOOR_T > 0:   # 切り欠きの底の板も残す
        nt = sg.box(*outline.bounds).difference(outline)
        clip = outline.union(so.unary_union([g for g in getattr(nt, 'geoms', [nt]) if g.area > 50]).buffer(0.01, join_style=2)).intersection(sg.box(*outline.bounds))
    m = m ^ ext(clip, -60, T + SPACER + 1)
    return m, dict(holes=len(holes), length=round(L, 2), wall_lowered=low, collar_heights=col)

def save(m, path, rot):
    me = m.to_mesh()
    t = trimesh.Trimesh(np.array(me.vert_properties)[:, :3].astype(float), np.array(me.tri_verts), process=True)
    t.apply_transform(rot); t.apply_translation(-t.bounds[0]); t.export(path)
    r = trimesh.load(path)
    if not r.is_watertight:
        r.merge_vertices(digits_vertex=5); r.update_faces(r.nondegenerate_faces(height=1e-7)); r.remove_unreferenced_vertices()
        if not r.is_watertight: r.fill_holes()
        r.export(path); r = trimesh.load(path)
    return dict(size=np.round(r.extents, 2).tolist(), watertight=bool(r.is_watertight), bodies=int(r.body_count), volume_cm3=round(r.volume / 1000, 2))

def export(out):
    m, info = build()
    # プレート: レールなしのときは底面（机側）をベッドに置く。レールありのときは上面（基板側）を下にする（180° 回すだけ。鏡像にはしない）
    rot = np.eye(4) if (SEPARATE_FEET and RAIL_H <= 0) else trimesh.transformations.rotation_matrix(math.pi, [0, 1, 0])
    info['plate'] = save(m, f'{out}/ogm10-Jupiter-bottom-plate-3dp.stl', rot)
    if SEPARATE_FEET:
        # 足: 横に寝かせる（X を上に。断面がそのままベッドに載る）
        info['foot'] = save(foot(), f'{out}/ogm10-Jupiter-bottom-foot-3dp.stl', trimesh.transformations.rotation_matrix(-math.pi / 2, [0, 1, 0]))
    return info

if __name__ == '__main__':
    print(json.dumps(export(sys.argv[1] if len(sys.argv) > 1 else '.'), indent=1, ensure_ascii=False))
