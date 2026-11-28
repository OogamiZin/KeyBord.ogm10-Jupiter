# ogm10-Jupiter 3D プリント用トッププレート（トッププレート 1.6mm + ワッシャー 1mm を一体にしたもの）
#   形とスイッチ穴・エンコーダー穴・ネジ穴は plate/ogm10-Jupiter-top-plate.json から読む。
#   下側 1mm（ワッシャーの代わりの層）は、スイッチの爪・USB-C の固定脚・JP1 を逃がすようにくり抜く。外周は全周フルの厚さの枠にする
#   （EDGE_STEP = True にすると、バンパーケースのリップ用の段を付ける）。
#   座標: X = 基板の左端から右へ, Y = 手前から奥へ, Z = 上（0 = 基板の上面に当たる面）
import sys, json, math, os
import numpy as np, trimesh, shapely.geometry as sg, shapely.ops as so, manifold3d as M

PLATE_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'plate', 'ogm10-Jupiter-top-plate.json')  # リポジトリの中のデータを使う
PCB_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'pcb', 'ogm10-Jupiter-pcb.json')  # リポジトリの中のデータを使う
U = 0.254                      # EasyEDA の座標単位 → mm
X0, Y_REAR = 4049.5, 3515.75   # 基板の左端・奥の端（EasyEDA 座標）
DEPTH = 76.2

TOP_T = 1.6        # 上の層（元のトッププレートと同じ厚さ。スイッチの爪はこの層に掛かる）
SPACER_T = 1.0     # 下の層（ワッシャーの代わり）
T = TOP_T + SPACER_T
SW_HOLE = 14.1     # スイッチ穴（Choc V2 の規格は 14.0。プリントで穴が小さくなる分を見込む）
SW_POCKET = 15.0   # 下の層のスイッチまわりのくり抜き（爪が上の層の下面に掛かるように）
ENC_POCKET = 1.0   # エンコーダー穴のまわりを下の層だけ広げる量
SCREW_D = 2.4      # ネジ穴（M2）
EDGE_STEP = False           # True: 外周の下側に段を付ける（バンパーケースのガードと足のリップ 1.0mm が入る）
EDGE_W, EDGE_D = 1.6, 1.1   # その段の幅, 深さ
RIM_W = 1.2                 # 段なしのとき、下の層の外周に必ず残す枠の幅（外周を全周フルの厚さにする）
USB_LEG_MARGIN = 1.0        # USB-C の固定脚のはんだの逃げ（パッドのまわり）
JP1_HOLE = (3.6, 6.2)       # JP1（BOOT 用ピンヘッダ）のピンの逃げ（下の層だけ）: 幅, 高さ
MIN_W = 1.2                 # 下の層に残す部分の最小の幅
BOSS_D = 5.0                # ネジ穴まわりに必ず残す範囲（元のワッシャーの外径）

def mm(x, y):
    return ((x - X0) * U, DEPTH - (y - Y_REAR) * U)

def loops():
    d = json.load(open(PLATE_JSON))
    out = []
    for s in d['shape']:
        p = s.split('~')
        if p[0] != 'TRACK': continue
        v = list(map(float, p[4].split()))
        out.append(sg.Polygon([mm(x, y) for x, y in zip(v[::2], v[1::2])]))
    holes = []
    for s in d['shape']:
        p = s.split('~')
        if p[0] == 'HOLE': holes.append(mm(float(p[1]), float(p[2])))
    outline = max(out, key=lambda g: g.area)
    cut = [g for g in out if g is not outline]
    return outline, cut, holes

def pcb_pads():
    """基板の上面に出るスルーホールのパッド（USB-C の固定脚、JP1）"""
    d = json.load(open(PCB_JSON)); res = {}
    for s in d['shape']:
        if not s.startswith('LIB'): continue
        parts = s.split('#@$')
        ref = [q.split('~')[10] for q in parts if q.startswith('TEXT~P')]
        ref = ref[0] if ref else '?'
        if not (ref.startswith('USBC') or ref == 'JP1'): continue
        for q in parts:
            f = q.split('~')
            if f[0] == 'PAD' and f[6] == '11':
                res.setdefault(ref, []).append((mm(float(f[2]), float(f[3])), float(f[4]) * U, float(f[5]) * U, float(f[11]) if len(f) > 11 and f[11] else 0))
    return res

def ext(poly, z0, z1):
    out = None
    for g in getattr(poly, 'geoms', [poly]):
        if g.area < 1e-6: continue
        t = trimesh.creation.extrude_polygon(g, z1 - z0); t.apply_translation([0, 0, z0])
        m = M.Manifold(M.Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))
        out = m if out is None else out + m
    return out

def square(c, s):
    return sg.box(c[0] - s/2, c[1] - s/2, c[0] + s/2, c[1] + s/2)

def build():
    outline, cut, holes = loops()
    sw = [g for g in cut if abs(g.bounds[2] - g.bounds[0] - 14.0) < 0.05]
    enc = [g for g in cut if g not in sw]
    through = so.unary_union([square(g.centroid.coords[0], SW_HOLE) for g in sw] + enc +
                             [sg.Point(h).buffer(SCREW_D / 2, resolution=48) for h in holes])
    pocket = [square(g.centroid.coords[0], SW_POCKET) for g in sw] + [g.buffer(ENC_POCKET, join_style=2) for g in enc]
    pads = pcb_pads()
    for ref, lst in pads.items():
        if ref.startswith('USBC'):
            for (c, w, h, rot) in lst:
                a, b = (h, w) if int(rot) % 180 == 90 else (w, h)
                pocket.append(sg.box(c[0] - a/2 - USB_LEG_MARGIN, c[1] - b/2 - USB_LEG_MARGIN, c[0] + a/2 + USB_LEG_MARGIN, c[1] + b/2 + USB_LEG_MARGIN))
    jp = pads.get('JP1', [])
    if jp:   # BOOT 用 JP1: 上の層は埋め、下の層だけピンの逃げをくり抜く
        cx = np.mean([c[0] for c, *_ in jp]); cy = np.mean([c[1] for c, *_ in jp])
        pocket.append(sg.box(cx - JP1_HOLE[0]/2, cy - JP1_HOLE[1]/2, cx + JP1_HOLE[0]/2, cy + JP1_HOLE[1]/2))
    pocket = so.unary_union(pocket)
    # 下の層（ワッシャーの代わり）: 外周の段・くり抜き・貫通穴を除き、1.2mm より細く残る部分は捨てる（印刷できない細片を作らない）
    inner = outline.buffer(-EDGE_W, join_style=2) if EDGE_STEP else outline
    bottom = inner.difference(pocket).difference(through.buffer(0.01))
    bottom = bottom.buffer(-MIN_W / 2, join_style=2).buffer(MIN_W / 2, join_style=2).intersection(inner)
    if not EDGE_STEP:   # 外周は全周、枠としてつなげる
        bottom = bottom.union(outline.difference(outline.buffer(-RIM_W, join_style=2))).difference(through.buffer(0.01))
    # ネジ穴のまわりは、元のワッシャー（外径 5mm）と同じ範囲を必ず残す（ネジで締めたときの受け）
    bottom = bottom.union(so.unary_union([sg.Point(h).buffer(BOSS_D / 2, resolution=48) for h in holes])).difference(through.buffer(0.01))
    m = ext(outline.difference(through), SPACER_T, T)                 # 上の層
    m = m + ext(bottom, 0, SPACER_T + 0.01)                            # 下の層
    if EDGE_STEP:
        m = m - ext(outline.difference(inner).buffer(0.3, join_style=2), SPACER_T - 0.5, EDGE_D)   # 外周の段を上の層まで少し深く
    bottom_area = bottom.area
    return m, dict(outline=outline, bottom_contact_cm2=round(bottom_area / 100, 1), sw=len(sw), enc=len(enc), holes=len(holes), pads={k: len(v) for k, v in pads.items()})

def export(out):
    m, info = build()
    t = trimesh.Trimesh(*(lambda me: (np.array(me.vert_properties)[:, :3].astype(float), np.array(me.tri_verts)))(m.to_mesh()), process=True)
    # 印刷の向き: 上面（キー側）をベッドに置く。手前-奥の軸まわりに 180° 回す（裏返すだけで鏡像にはしない）
    t.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [0, 1, 0]))
    t.apply_translation(-t.bounds[0])
    path = f'{out}/ogm10-Jupiter-top-plate-3dp.stl'; t.export(path)
    r = trimesh.load(path)
    info.pop('outline')
    info.update(size=np.round(r.extents, 2).tolist(), watertight=bool(r.is_watertight), bodies=int(r.body_count), volume_cm3=round(r.volume / 1000, 2))
    return info

if __name__ == '__main__':
    print(json.dumps(export(sys.argv[1] if len(sys.argv) > 1 else '.'), indent=1, ensure_ascii=False))
