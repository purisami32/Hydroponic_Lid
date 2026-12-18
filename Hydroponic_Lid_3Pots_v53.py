import FreeCAD as App
import Part
import math

# ==========================================
# パラメータ設定（v53：ポッド上部内径72mm・深さ70mm変更版）
# ==========================================
# 1. 上蓋の外寸・カーブ設定 (mm)
TIP_X = 192.5            # 中心から右端(y=0)までのX距離
LID_LENGTH = TIP_X * 2.0 # 385.0mm
LID_WIDTH = 180.0        # 短辺（Y方向：上下 ±90.0mm）
STRAIGHT_END_X = 146.5   # 上辺・下辺の直線が終わるX位置
SIDE_ARC_R = 285.0       # 右端側カーブの半径（実測 直径570mm ÷ 2 = 285.0mm）
CORNER_ARC_R = 24.0      # 上辺直線と右端円弧をつなぐ肩の角丸半径
LID_THICKNESS = 2.0      # 天板の厚み（2.0mm）
SURFACE_MOUNT_CLEARANCE = 2.0  # 2mm下側オフセット基準（2.0mm）

# 2. 水槽に引っ掛ける外周リブ（1.0mm厚）＆ 内側1.5cmの補強リブ（1.0mm厚）
RIM_OFFSET = 0.5         # 外周からケース引っ掛けリブ外側までの距離
RIM_THICKNESS = 1.0      # 外周引っ掛けリブの厚み（1.0mm）
RIM_HEIGHT = 5.5         # リブの高さ

INNER_RIB_GAP = 15.0     # 外周リブから内側へ設ける補強リブまでの間隔（1.5cm = 15.0mm）
INNER_RIB_THICK = 1.0    # 内側1.5cmリブの厚み（1.0mm）
INNER_RIB_HEIGHT = RIM_HEIGHT  # 内側1.5cmリブの高さ

# 3. 補強リブ（対角筋交い・ポッド穴リング連結）設定
STIFFENER_THICK = 1.0    # 補強リブの厚み（1.0mm）
STIFFENER_HEIGHT = RIM_HEIGHT  # リブ高さ
ENABLE_DIAGONAL_RIBS = True    # 対角筋交いリブの有効化
ENABLE_POT_LINKS = True        # ポッド穴リングとの連結リブの有効化

# 4. 背面中央の支柱用切り欠き＆ケーブル逃がし（Y+側を背面とする）
NOTCH_WIDTH = 49.0       # 支柱切り欠きの幅（49.0mm）
NOTCH_DEPTH = 35.0       # 支柱切り欠きの奥行き
NOTCH_OFFSET_X = 0.0     # 蓋のちょうど中央に配置
NOTCH_FILLET_R = 11.5    # 切り欠き角の丸み半径（直径23mm ÷ 2 = 11.5mm）

CABLE_GAP_WIDTH = 5.0    # ケーブル逃がし幅（5.0mm）
CABLE_GAP_DEPTH = 12.0   # 追加切り込み深さ

# 5. 3つの苗用穴＆ポッド設定（5〜7mmハイドロボール対応）
POT_INNER_DIA = 72.0     # ポッド上部内径（72.0mm）
POT_OUTER_TAPER = 7.0    # 外側を底面へ向けて絞る量（7.0mm）
POT_WALL = 2.0           # ポッドの壁厚
POT_HEIGHT = 70.0        # ポッドの深さ（70.0mm）
POT_FLANGE_WIDTH = 5.0   # ポッド上部のツバの幅
POT_FLANGE_THICK = 2.5   # ツバの厚み
CLEARANCE = 0.4          # 嵌め合いクリアランス（片側）

SLIT_WIDTH = 3.0         # スリット幅
NUM_SLITS = 16           # 側面のスリット本数

# 3つの穴の中心座標 (X, Y) ※中央(0,0)基準
HOLE_POSITIONS = [
    (-115.0, -35.0),
    (0.0, -5.0),
    (115.0, -35.0)
]

# 6. 分割設定（225x225mmベッド対応：X=0で左右2分割）

# ==========================================
# ヘルパー関数
# ==========================================
def make_rib_between_points(p1, p2, thick, height, z_bottom):
    """XY平面上の2点 p1, p2 を結ぶ厚み thick、高さ height のリブソリッドを作成"""
    dx = p2.x - p1.x
    dy = p2.y - p1.y
    length = math.hypot(dx, dy)
    if length < 1e-3 or height <= 1e-3:
        return None

    angle_deg = math.degrees(math.atan2(dy, dx))
    box = Part.makeBox(length, thick, height, App.Vector(0.0, -thick / 2.0, 0.0))
    box.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), angle_deg)
    box.translate(App.Vector(p1.x, p1.y, z_bottom))
    return box

def safe_fuse(base_shape, add_shape):
    """ブール和を安全に実行し、破綻時は元の形状を維持する"""
    if add_shape is None or add_shape.isNull() or not add_shape.isValid():
        return base_shape
    try:
        res = base_shape.fuse(add_shape)
        if res is not None and not res.isNull() and res.isValid():
            return res
    except Exception:
        pass
    return base_shape

def safe_cut(base_shape, cut_shape):
    """ブール差を安全に実行し、破綻時は元の形状を維持する"""
    if cut_shape is None or cut_shape.isNull() or not cut_shape.isValid():
        return base_shape
    try:
        res = base_shape.cut(cut_shape)
        if res is not None and not res.isNull() and res.isValid():
            return res
    except Exception:
        pass
    return base_shape

def make_rounded_rect_face(x0, y0, x1, y1, r):
    """[x0, x1] x [y0, y1] の矩形で、4隅に半径 r の角丸をつけたFaceを生成"""
    r_max = min((x1 - x0) * 0.45, (y1 - y0) * 0.45)
    r_eff = max(0.0, min(r, r_max))
    if r_eff <= 1e-4:
        w = Part.Wire([
            Part.makeLine(App.Vector(x0, y0, 0), App.Vector(x1, y0, 0)),
            Part.makeLine(App.Vector(x1, y0, 0), App.Vector(x1, y1, 0)),
            Part.makeLine(App.Vector(x1, y1, 0), App.Vector(x0, y1, 0)),
            Part.makeLine(App.Vector(x0, y1, 0), App.Vector(x0, y0, 0)),
        ])
        return Part.Face(w)

    p_bl_x = App.Vector(x0 + r_eff, y0, 0)
    p_bl_m = App.Vector(x0 + r_eff * (1.0 - math.cos(math.pi / 4.0)), y0 + r_eff * (1.0 - math.sin(math.pi / 4.0)), 0)
    p_bl_y = App.Vector(x0, y0 + r_eff, 0)

    p_tl_y = App.Vector(x0, y1 - r_eff, 0)
    p_tl_m = App.Vector(x0 + r_eff * (1.0 - math.cos(math.pi / 4.0)), y1 - r_eff * (1.0 - math.sin(math.pi / 4.0)), 0)
    p_tl_x = App.Vector(x0 + r_eff, y1, 0)

    p_tr_x = App.Vector(x1 - r_eff, y1, 0)
    p_tr_m = App.Vector(x1 - r_eff * (1.0 - math.cos(math.pi / 4.0)), y1 - r_eff * (1.0 - math.sin(math.pi / 4.0)), 0)
    p_tr_y = App.Vector(x1, y1 - r_eff, 0)

    p_br_y = App.Vector(x1, y0 + r_eff, 0)
    p_br_m = App.Vector(x1 - r_eff * (1.0 - math.cos(math.pi / 4.0)), y0 + r_eff * (1.0 - math.sin(math.pi / 4.0)), 0)
    p_br_x = App.Vector(x1 - r_eff, y0, 0)

    edges = [
        Part.makeLine(p_bl_x, p_br_x),
        Part.Arc(p_br_x, p_br_m, p_br_y).toShape(),
        Part.makeLine(p_br_y, p_tr_y),
        Part.Arc(p_tr_y, p_tr_m, p_tr_x).toShape(),
        Part.makeLine(p_tr_x, p_tl_x),
        Part.Arc(p_tl_x, p_tl_m, p_tl_y).toShape(),
        Part.makeLine(p_tl_y, p_bl_y),
        Part.Arc(p_bl_y, p_bl_m, p_bl_x).toShape(),
    ]
    return Part.Face(Part.Wire(edges))

def make_clean_arc_lid_face(length, width, x_str, tip_x, r_side, r_corner, inset=0.0):
    """上下の水平直線 + 肩の丸み + 右端の単一円弧(r_side)で外周Faceを生成"""
    hy = max(10.0, width / 2.0 - inset)
    x_s = max(10.0, min(x_str - inset * 0.5, tip_x - inset - 10.0))
    x_tip = max(x_s + 10.0, tip_x - inset)
    r_s = max(50.0, r_side - inset)
    r_c = max(4.0, min(r_corner - inset * 0.5, hy * 0.4, (x_tip - x_s) * 0.5))

    cx_s = x_tip - r_s

    y_conn = min(hy - r_c, r_s * 0.85)
    dx_conn = math.sqrt(max(0.0, r_s * r_s - y_conn * y_conn))
    x_conn = min(x_tip - 0.5, cx_s + dx_conn)

    p_tr = App.Vector(x_s, hy, 0.0)
    p_conn = App.Vector(x_conn, y_conn, 0.0)
    p_sh = App.Vector(
        (p_tr.x + p_conn.x) * 0.5 + r_c * 0.18,
        (p_tr.y + p_conn.y) * 0.5 + r_c * 0.18,
        0.0
    )

    ang_conn = math.atan2(p_conn.y - 0.0, p_conn.x - cx_s)
    ang_mid = ang_conn * 0.5
    p_mid_s = App.Vector(cx_s + r_s * math.cos(ang_mid), r_s * math.sin(ang_mid), 0.0)
    p_tip = App.Vector(x_tip, 0.0, 0.0)

    # 右下象限（Y反転）
    p_mid_s_br = App.Vector(p_mid_s.x, -p_mid_s.y, 0.0)
    p_conn_br = App.Vector(p_conn.x, -p_conn.y, 0.0)
    p_sh_br = App.Vector(p_sh.x, -p_sh.y, 0.0)
    p_br = App.Vector(x_s, -hy, 0.0)

    # 左下・左上象限（X反転）
    p_bl = App.Vector(-x_s, -hy, 0.0)
    p_sh_bl = App.Vector(-p_sh.x, -p_sh.y, 0.0)
    p_conn_bl = App.Vector(-p_conn.x, -p_conn.y, 0.0)
    p_mid_s_bl = App.Vector(-p_mid_s.x, -p_mid_s.y, 0.0)
    p_tip_l = App.Vector(-x_tip, 0.0, 0.0)
    p_mid_s_tl = App.Vector(-p_mid_s.x, p_mid_s.y, 0.0)
    p_conn_tl = App.Vector(-p_conn.x, p_conn.y, 0.0)
    p_sh_tl = App.Vector(-p_sh.x, p_sh.y, 0.0)
    p_tl = App.Vector(-x_s, hy, 0.0)

    edges = [
        Part.makeLine(p_tl, p_tr),
        Part.Arc(p_tr, p_sh, p_conn).toShape(),
        Part.Arc(p_conn, p_mid_s, p_tip).toShape(),
        Part.Arc(p_tip, p_mid_s_br, p_conn_br).toShape(),
        Part.Arc(p_conn_br, p_sh_br, p_br).toShape(),
        Part.makeLine(p_br, p_bl),
        Part.Arc(p_bl, p_sh_bl, p_conn_bl).toShape(),
        Part.Arc(p_conn_bl, p_mid_s_bl, p_tip_l).toShape(),
        Part.Arc(p_tip_l, p_mid_s_tl, p_conn_tl).toShape(),
        Part.Arc(p_conn_tl, p_sh_tl, p_tl).toShape(),
    ]

    wire = Part.Wire(edges)
    face = Part.Face(wire)
    if not face.isValid():
        face.fix(1e-5, 1e-5, 1e-5)
    return face

# ==========================================
# モデル生成ロジック
# ==========================================
doc = App.newDocument("Hydroponic_Lid_3Pots_v53")

# --- 1. 上蓋ベースの作成 ---
top_face = make_clean_arc_lid_face(
    LID_LENGTH, LID_WIDTH, STRAIGHT_END_X, TIP_X, SIDE_ARC_R, CORNER_ARC_R, inset=0.0
)
lid_plate = top_face.extrude(App.Vector(0, 0, LID_THICKNESS))

# --- 2. ケース引っ掛け用「外周リブ（1.0mm厚）」の作成 ---
rim_outer_face = make_clean_arc_lid_face(
    LID_LENGTH, LID_WIDTH, STRAIGHT_END_X, TIP_X, SIDE_ARC_R, CORNER_ARC_R, inset=RIM_OFFSET
)
rim_inner_face = make_clean_arc_lid_face(
    LID_LENGTH, LID_WIDTH, STRAIGHT_END_X, TIP_X, SIDE_ARC_R, CORNER_ARC_R, inset=RIM_OFFSET + RIM_THICKNESS
)
rim_ring = rim_outer_face.cut(rim_inner_face)
rim_solid = rim_ring.extrude(App.Vector(0, 0, -RIM_HEIGHT))

lid_full = safe_fuse(lid_plate, rim_solid)

# --- 3. 外周リブの内側15mm（1.5cm）に設ける「内側補強リブ（1.0mm厚）」 ---
inner_rib_inset_outer = RIM_OFFSET + RIM_THICKNESS + INNER_RIB_GAP
inner_rib_inset_inner = inner_rib_inset_outer + INNER_RIB_THICK

inner_rib_outer_face = make_clean_arc_lid_face(
    LID_LENGTH, LID_WIDTH, STRAIGHT_END_X, TIP_X, SIDE_ARC_R, CORNER_ARC_R, inset=inner_rib_inset_outer
)
inner_rib_inner_face = make_clean_arc_lid_face(
    LID_LENGTH, LID_WIDTH, STRAIGHT_END_X, TIP_X, SIDE_ARC_R, CORNER_ARC_R, inset=inner_rib_inset_inner
)
inner_rib_ring = inner_rib_outer_face.cut(inner_rib_inner_face)
inner_rib_solid = inner_rib_ring.extrude(App.Vector(0, 0, -INNER_RIB_HEIGHT))

lid_full = safe_fuse(lid_full, inner_rib_solid)

# --- 4. 対角リブ・筋交い＆ポッドリング連結リブ ---
hy_full = LID_WIDTH / 2.0
hole_dia = POT_INNER_DIA + POT_WALL * 2 + CLEARANCE * 2
pot_ring_r = hole_dia / 2.0 + 3.0

inner_rib_center_inset = inner_rib_inset_outer + INNER_RIB_THICK * 0.5
y_inner_top = hy_full - inner_rib_center_inset
y_inner_bot = -hy_full + inner_rib_center_inset
x_inner_side = TIP_X - inner_rib_center_inset + 2.0

for side_sign in [1.0, -1.0]:
    p_diag_a1 = App.Vector(0.0, y_inner_top + 1.0, 0.0)
    p_diag_a2 = App.Vector(side_sign * x_inner_side, -hy_full * 0.25, 0.0)

    p_diag_b1 = App.Vector(side_sign * x_inner_side, hy_full * 0.25, 0.0)
    p_diag_b2 = App.Vector(side_sign * 105.0, y_inner_bot - 1.0, 0.0)

    if ENABLE_DIAGONAL_RIBS:
        rib_da = make_rib_between_points(p_diag_a1, p_diag_a2, STIFFENER_THICK, STIFFENER_HEIGHT, -STIFFENER_HEIGHT)
        rib_db = make_rib_between_points(p_diag_b1, p_diag_b2, STIFFENER_THICK, STIFFENER_HEIGHT, -STIFFENER_HEIGHT)
        lid_full = safe_fuse(lid_full, rib_da)
        lid_full = safe_fuse(lid_full, rib_db)

    if ENABLE_POT_LINKS:
        px = side_sign * 115.0
        py = -35.0

        p_from_top = App.Vector(px, py + pot_ring_r - 1.5, 0.0)
        p_to_top = App.Vector(px, y_inner_top + 1.0, 0.0)
        lid_full = safe_fuse(lid_full, make_rib_between_points(p_from_top, p_to_top, STIFFENER_THICK, STIFFENER_HEIGHT, -STIFFENER_HEIGHT))

        p_from_bot = App.Vector(px, py - pot_ring_r + 1.5, 0.0)
        p_to_bot = App.Vector(px, y_inner_bot - 1.0, 0.0)
        lid_full = safe_fuse(lid_full, make_rib_between_points(p_from_bot, p_to_bot, STIFFENER_THICK, STIFFENER_HEIGHT, -STIFFENER_HEIGHT))

        p_to_out = App.Vector(side_sign * x_inner_side, py + 10.0, 0.0)
        ang_out = math.atan2(p_to_out.y - py, p_to_out.x - px)
        p_from_out = App.Vector(px + (pot_ring_r - 1.5) * math.cos(ang_out), py + (pot_ring_r - 1.5) * math.sin(ang_out), 0.0)
        lid_full = safe_fuse(lid_full, make_rib_between_points(p_from_out, p_to_out, STIFFENER_THICK, STIFFENER_HEIGHT, -STIFFENER_HEIGHT))

        c_px, c_py = 0.0, -5.0
        dx_c = c_px - px
        dy_c = c_py - py
        dist_c = max(1e-3, math.hypot(dx_c, dy_c))
        ux, uy = dx_c / dist_c, dy_c / dist_c
        p_link_s = App.Vector(px + ux * (pot_ring_r - 1.5), py + uy * (pot_ring_r - 1.5), 0.0)
        p_link_e = App.Vector(c_px - ux * (pot_ring_r - 1.5), c_py - uy * (pot_ring_r - 1.5), 0.0)
        lid_full = safe_fuse(lid_full, make_rib_between_points(p_link_s, p_link_e, STIFFENER_THICK, STIFFENER_HEIGHT, -STIFFENER_HEIGHT))

lid_full = safe_fuse(
    lid_full,
    make_rib_between_points(
        App.Vector(0.0, -5.0 - pot_ring_r + 1.5, 0.0),
        App.Vector(0.0, y_inner_bot - 1.0, 0.0),
        STIFFENER_THICK,
        STIFFENER_HEIGHT,
        -STIFFENER_HEIGHT
    )
)

outer_rib_mask = top_face.extrude(App.Vector(0, 0, -max(RIM_HEIGHT, INNER_RIB_HEIGHT, STIFFENER_HEIGHT) - 1.0))
try:
    trimmed = lid_full.common(outer_rib_mask.fuse(lid_plate))
    if trimmed is not None and not trimmed.isNull() and trimmed.isValid():
        lid_full = trimmed
except Exception:
    pass

# --- 5. 背面中央の支柱用切り欠き（幅49mm・角丸R11.5mm）＆ ケーブル逃がし（幅5mm） ---
notch_x0 = NOTCH_OFFSET_X - NOTCH_WIDTH / 2.0
notch_x1 = NOTCH_OFFSET_X + NOTCH_WIDTH / 2.0
notch_y0 = LID_WIDTH / 2.0 - NOTCH_DEPTH
notch_y1 = LID_WIDTH / 2.0 + 10.0

r_fillet = min(NOTCH_FILLET_R, NOTCH_WIDTH * 0.45, NOTCH_DEPTH * 0.8)
p_n_bl = App.Vector(notch_x0, notch_y0 + r_fillet, 0)
p_n_bl_m = App.Vector(
    notch_x0 + r_fillet * (1.0 - math.cos(math.pi / 4.0)),
    notch_y0 + r_fillet * (1.0 - math.sin(math.pi / 4.0)),
    0
)
p_n_bl_x = App.Vector(notch_x0 + r_fillet, notch_y0, 0)

p_n_br_x = App.Vector(notch_x1 - r_fillet, notch_y0, 0)
p_n_br_m = App.Vector(
    notch_x1 - r_fillet * (1.0 - math.cos(math.pi / 4.0)),
    notch_y0 + r_fillet * (1.0 - math.sin(math.pi / 4.0)),
    0
)
p_n_br = App.Vector(notch_x1, notch_y0 + r_fillet, 0)

p_n_tr = App.Vector(notch_x1, notch_y1, 0)
p_n_tl = App.Vector(notch_x0, notch_y1, 0)

notch_wire = Part.Wire([
    Part.makeLine(p_n_bl, p_n_tl),
    Part.makeLine(p_n_tl, p_n_tr),
    Part.makeLine(p_n_tr, p_n_br),
    Part.Arc(p_n_br, p_n_br_m, p_n_br_x).toShape(),
    Part.makeLine(p_n_br_x, p_n_bl_x),
    Part.Arc(p_n_bl_x, p_n_bl_m, p_n_bl).toShape(),
])
main_notch = Part.Face(notch_wire).extrude(App.Vector(0, 0, LID_THICKNESS + RIM_HEIGHT + 4.0))
main_notch.translate(App.Vector(0, 0, -RIM_HEIGHT - 2.0))

cable_notch = Part.makeBox(
    CABLE_GAP_WIDTH,
    CABLE_GAP_DEPTH + 10.0,
    LID_THICKNESS + RIM_HEIGHT + 4.0,
    App.Vector(notch_x0 - CABLE_GAP_WIDTH, LID_WIDTH / 2.0 - CABLE_GAP_DEPTH, -RIM_HEIGHT - 2.0)
)
total_cutout = main_notch.fuse(cable_notch)
lid_full = lid_full.cut(total_cutout)

m_rim_face = make_rounded_rect_face(
    notch_x0 - RIM_THICKNESS,
    LID_WIDTH / 2.0 - NOTCH_DEPTH - RIM_THICKNESS,
    notch_x1 + RIM_THICKNESS,
    LID_WIDTH / 2.0 + 10.0,
    r_fillet + RIM_THICKNESS
)
m_rim_out = m_rim_face.extrude(App.Vector(0, 0, -RIM_HEIGHT))

c_rim_out = Part.makeBox(
    CABLE_GAP_WIDTH + RIM_THICKNESS * 2,
    CABLE_GAP_DEPTH + RIM_THICKNESS,
    RIM_HEIGHT,
    App.Vector(notch_x0 - CABLE_GAP_WIDTH - RIM_THICKNESS, LID_WIDTH / 2.0 - CABLE_GAP_DEPTH - RIM_THICKNESS, -RIM_HEIGHT)
)
combined_rim_out = m_rim_out.fuse(c_rim_out)
combined_rim = combined_rim_out.cut(total_cutout)

standard_rib_z_box = Part.makeBox(
    LID_LENGTH + 40.0,
    LID_WIDTH + 40.0,
    RIM_HEIGHT,
    App.Vector(-LID_LENGTH / 2.0 - 20.0, -LID_WIDTH / 2.0 - 20.0, -RIM_HEIGHT)
)
outer_mask = top_face.extrude(App.Vector(0, 0, -RIM_HEIGHT)).common(standard_rib_z_box)
combined_rim = combined_rim.common(outer_mask)
lid_full = safe_fuse(lid_full, combined_rim)

outer_rim_keep_y = LID_WIDTH / 2.0 - (RIM_OFFSET + RIM_THICKNESS + 0.2)
band_width = RIM_OFFSET + RIM_THICKNESS + INNER_RIB_GAP
selected_face_cut_y0 = y_inner_top
selected_face_cut_y1 = outer_rim_keep_y
rib_only_z_bottom = -RIM_HEIGHT - 5.0
rib_only_z_top = -0.05

if selected_face_cut_y1 > selected_face_cut_y0:
    left_band_rib_cutter = Part.makeBox(
        band_width,
        selected_face_cut_y1 - selected_face_cut_y0,
        rib_only_z_top - rib_only_z_bottom,
        App.Vector(notch_x0 - band_width, selected_face_cut_y0, rib_only_z_bottom)
    )
    right_band_rib_cutter = Part.makeBox(
        band_width,
        selected_face_cut_y1 - selected_face_cut_y0,
        rib_only_z_top - rib_only_z_bottom,
        App.Vector(notch_x1, selected_face_cut_y0, rib_only_z_bottom)
    )
    lid_full = safe_cut(lid_full, left_band_rib_cutter.fuse(right_band_rib_cutter))

# --- 6. ポッド穴周囲の裏側補強リング（たわみ防止リブ）を追加 ---
for (hx, hy) in HOLE_POSITIONS:
    boss_out = Part.makeCylinder(
        pot_ring_r,
        RIM_HEIGHT,
        App.Vector(hx, hy, -RIM_HEIGHT)
    )
    lid_full = safe_fuse(lid_full, boss_out)

# --- 7. 左右2分割処理（ダボ・ダボ穴なし） ---
split_box_left = Part.makeBox(LID_LENGTH, LID_WIDTH + 20, 50, App.Vector(-LID_LENGTH, -LID_WIDTH/2.0 - 10, -25))
split_box_right = Part.makeBox(LID_LENGTH, LID_WIDTH + 20, 50, App.Vector(0, -LID_WIDTH/2.0 - 10, -25))

lid_left = lid_full.common(split_box_left)
lid_right = lid_full.common(split_box_right)

seam_y_start = -LID_WIDTH/2.0 + RIM_OFFSET + RIM_THICKNESS
seam_y_end = LID_WIDTH/2.0 - NOTCH_DEPTH - RIM_THICKNESS
seam_len = max(0.0, seam_y_end - seam_y_start)

if seam_len > 0.0:
    seam_rib_l = Part.makeBox(RIM_THICKNESS, seam_len, RIM_HEIGHT, App.Vector(-RIM_THICKNESS, seam_y_start, -RIM_HEIGHT))
    lid_left = safe_fuse(lid_left, seam_rib_l)

    seam_rib_r = Part.makeBox(RIM_THICKNESS, seam_len, RIM_HEIGHT, App.Vector(0.0, seam_y_start, -RIM_HEIGHT))
    lid_right = safe_fuse(lid_right, seam_rib_r)

seam_band_span_x = RIM_OFFSET + RIM_THICKNESS + INNER_RIB_GAP + 1.0
seam_band_y0 = -LID_WIDTH / 2.0 + (RIM_OFFSET + RIM_THICKNESS + 0.1)
seam_band_y1 = -LID_WIDTH / 2.0 + (RIM_OFFSET + RIM_THICKNESS + INNER_RIB_GAP + 0.5)

if seam_band_y1 > seam_band_y0:
    seam_band_cutter_l = Part.makeBox(
        seam_band_span_x + 0.1,
        seam_band_y1 - seam_band_y0,
        rib_only_z_top - rib_only_z_bottom,
        App.Vector(-seam_band_span_x, seam_band_y0, rib_only_z_bottom)
    )
    seam_band_cutter_r = Part.makeBox(
        seam_band_span_x + 0.1,
        seam_band_y1 - seam_band_y0,
        rib_only_z_top - rib_only_z_bottom,
        App.Vector(-0.05, seam_band_y0, rib_only_z_bottom)
    )
    lid_left = safe_cut(lid_left, seam_band_cutter_l)
    lid_right = safe_cut(lid_right, seam_band_cutter_r)

# --- 8. 3つの苗用穴を開ける ---
for (hx, hy) in HOLE_POSITIONS:
    hole_cyl = Part.makeCylinder(
        hole_dia / 2.0,
        LID_THICKNESS + RIM_HEIGHT + 20.0,
        App.Vector(hx, hy, -RIM_HEIGHT - 10.0)
    )
    lid_left = lid_left.cut(hole_cyl)
    lid_right = lid_right.cut(hole_cyl)

# --- 9. ハイドロボール用ポッド（上部内径72mm・深さ70mm・外側7mmテーパー＆側面/底面つながり保持） ---
pot_outer_top_r = POT_INNER_DIA / 2.0 + POT_WALL
pot_outer_bot_r = max(10.0, pot_outer_top_r - POT_OUTER_TAPER)
pot_inner_top_r = POT_INNER_DIA / 2.0
pot_inner_bot_r = max(6.0, pot_outer_bot_r - POT_WALL)
flange_r = pot_outer_top_r + POT_FLANGE_WIDTH

pot_body = Part.makeCone(pot_outer_bot_r, pot_outer_top_r, POT_HEIGHT, App.Vector(0, 0, -POT_HEIGHT))
hollow_h = POT_HEIGHT - 2.5
pot_hollow = Part.makeCone(pot_inner_bot_r, pot_inner_top_r, hollow_h, App.Vector(0, 0, -POT_HEIGHT + 2.5))
pot = pot_body.cut(pot_hollow)

flange = Part.makeCylinder(flange_r, POT_FLANGE_THICK, App.Vector(0, 0, 0))
flange_hole = Part.makeCylinder(pot_inner_top_r, POT_FLANGE_THICK + 2.0, App.Vector(0, 0, -1.0))
flange = flange.cut(flange_hole)
pot = pot.fuse(flange)

slit_z_start = -POT_HEIGHT + 6.0
slit_height = max(5.0, POT_HEIGHT - 11.0)
for i in range(NUM_SLITS):
    angle = (360.0 / NUM_SLITS) * i
    slit = Part.makeBox(
        pot_outer_top_r + 5.0,
        SLIT_WIDTH,
        slit_height,
        App.Vector(0, -SLIT_WIDTH / 2.0, slit_z_start)
    )
    slit.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), angle)
    pot = pot.cut(slit)

center_drain = Part.makeCylinder(3.0, 5.0, App.Vector(0, 0, -POT_HEIGHT - 1.0))
pot = pot.cut(center_drain)

for i in range(8):
    angle = (360.0 / 8) * i
    b_slit = Part.makeBox(
        max(2.0, pot_inner_bot_r - 6.0),
        SLIT_WIDTH,
        5.0,
        App.Vector(5.0, -SLIT_WIDTH / 2.0, -POT_HEIGHT - 1.0)
    )
    b_slit.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), angle)
    pot = pot.cut(b_slit)

# ==========================================
# 3Dプリント用に上下反転＆Z=0接地処理
# ==========================================
lid_left.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), 180)
lid_left.translate(App.Vector(0, 0, LID_THICKNESS))

lid_right.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), 180)
lid_right.translate(App.Vector(0, 0, LID_THICKNESS))

pot.translate(App.Vector(0, -140.0, POT_HEIGHT))

# ==========================================
# FreeCADドキュメントへの登録
# ==========================================
obj_left = doc.addObject("Part::Feature", "Lid_Left")
obj_left.Shape = lid_left

obj_right = doc.addObject("Part::Feature", "Lid_Right")
obj_right.Shape = lid_right

obj_pot = doc.addObject("Part::Feature", "Hydroball_Pot")
obj_pot.Shape = pot

doc.recompute()
if App.GuiUp:
    import FreeCADGui
    FreeCADGui.ActiveDocument.ActiveView.fitAll()

print("生成完了：Lid_Left, Lid_Right（v53）, Hydroball_Pot (v53)")
