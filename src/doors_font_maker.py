#!/usr/bin/env python3
"""
DOORS-Style Font Generator (DOORS 刚性切面定稿版 · V4)

同时兼顾「强烈 DOORS 手切风格」与「挺拔规范的汉字骨架」（零鸡爪、零粘连、口/日方正硬切角、撇画笔直均匀）：
1. 绝不在直线中段插点弯折：所有横、竖、撇、捺保持 100% 笔直挺拔，彻底杜绝「鸡爪」畸变与笔画前窄后宽。
2. 笔画端头刚性斜切 + 梯形张力：识别真正的笔画平口端头，施加 7.5°~14.5° 大胆平口斜切与轻微梯形外张，还原手切木刻力量感。
3. 外凸拐角大胆不对称切角（含口/日/白/百/昃/国/回/门四角）：外框切出 42~82 UPM 的醒目 DOORS 削角，内孔保持笔直规整并轻切呼应。
4. 整体 3.0° 清爽右上扬 + 单字 ±1.5° 微倾 + 0.005 UPM 极微钝角收口，视觉质感与官方 DOORS (Revamped).otf 严丝合缝。
5. 支持 --merge-latin 无损合并官方 DOORS (Revamped).otf 的全部英文、数字与标点字形。

依赖：
    pip install fonttools numpy
"""

import argparse
import hashlib
import math
import os
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, asdict
from typing import List, Optional, Sequence, Tuple

import numpy as np
try:
    from fontTools.pens.cu2quPen import Cu2QuPen
except ImportError:
    from fontTools.cu2qu.pens import Cu2QuPen
from fontTools.pens.basePen import BasePen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont


# ==============================================================================
# 参数配置（V4 刚性切面定稿参数）
# ==============================================================================

@dataclass
class DoorsStyleConfig:
    seed: int = 42

    # 曲线离散化与多边形简化容差（占 UPM 比例；把撇/钩等弧线削成干净的 1~2 段直边）
    curve_flatten_tol: float = 0.008
    poly_tol: float = 0.024

    # 外凸折角（含口/日/白/百/昃/国/回外框）大胆不对称切角参数
    elbow_chamfer_prob: float = 0.88
    chamfer_min: float = 0.044
    chamfer_max: float = 0.085
    # 笔画端头单侧轻削概率（还原官方 H/l 等端角微削）
    term_bevel_prob: float = 0.35

    # 笔画平口端头刚性斜切角度范围（度）与梯形外张幅度
    terminal_slant_min: float = 9.0
    terminal_slant_max: float = 16.0
    terminal_flare_max: float = 0.12

    # 整体横画右上扬斜切（度）与单字随机微倾上限（度）
    upward_slant_deg: float = 4.0
    glyph_tilt_deg: float = 1.5

    # 极微钝角收口半径（占 UPM 比例；0.005 与官方 DOORS (Revamped).otf 质感高度一致）
    corner_round: float = 0.0

    # 新字体名称
    family_name: str = "DOORS CN"
    style_name: str = "Regular"


# ==============================================================================
# 矢量轮廓提取与几何工具
# ==============================================================================

class PolylinePen(BasePen):
    """将字体轮廓（二次/三次贝塞尔曲线）离散化为闭合多边形点列。"""

    def __init__(self, glyphSet, flatten_step: float = 8.0):
        super().__init__(glyphSet)
        self.flatten_step = max(2.0, flatten_step)
        self.contours: List[List[Tuple[float, float]]] = []
        self._current: List[Tuple[float, float]] = []

    def _moveTo(self, p0):
        if self._current:
            self._finish_contour()
        self._current = [(float(p0[0]), float(p0[1]))]

    def _lineTo(self, p1):
        p = (float(p1[0]), float(p1[1]))
        if not self._current or _dist(self._current[-1], p) > 1e-3:
            self._current.append(p)

    def _curveToOne(self, p1, p2, p3):
        p0 = self._current[-1]
        chord = _dist(p0, p3)
        poly = _dist(p0, p1) + _dist(p1, p2) + _dist(p2, p3)
        approx_len = 0.5 * (chord + poly)
        steps = max(2, min(32, int(math.ceil(approx_len / self.flatten_step))))
        for i in range(1, steps + 1):
            t = i / steps
            mt = 1.0 - t
            x = (mt**3) * p0[0] + 3 * (mt**2) * t * p1[0] + 3 * mt * (t**2) * p2[0] + (t**3) * p3[0]
            y = (mt**3) * p0[1] + 3 * (mt**2) * t * p1[1] + 3 * mt * (t**2) * p2[1] + (t**3) * p3[1]
            self._lineTo((x, y))

    def _qCurveToOne(self, p1, p2):
        p0 = self._current[-1]
        chord = _dist(p0, p2)
        poly = _dist(p0, p1) + _dist(p1, p2)
        approx_len = 0.5 * (chord + poly)
        steps = max(2, min(32, int(math.ceil(approx_len / self.flatten_step))))
        for i in range(1, steps + 1):
            t = i / steps
            mt = 1.0 - t
            x = (mt**2) * p0[0] + 2 * mt * t * p1[0] + (t**2) * p2[0]
            y = (mt**2) * p0[1] + 2 * mt * t * p1[1] + (t**2) * p2[1]
            self._lineTo((x, y))

    def _closePath(self):
        self._finish_contour()

    def _endPath(self):
        self._finish_contour()

    def _finish_contour(self):
        if len(self._current) >= 2 and _dist(self._current[0], self._current[-1]) < 1e-2:
            self._current.pop()
        if len(self._current) >= 3:
            self.contours.append(self._current)
        self._current = []


def _dist(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def _signed_area(pts: Sequence[Tuple[float, float]]) -> float:
    area = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return 0.5 * area


def _turn_deg(a, b, c) -> float:
    v1 = (b[0] - a[0], b[1] - a[1])
    v2 = (c[0] - b[0], c[1] - b[1])
    l1, l2 = math.hypot(*v1), math.hypot(*v2)
    if l1 < 1e-3 or l2 < 1e-3:
        return 0.0
    dot = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
    return math.degrees(math.acos(dot))


def _point_line_dist(p, a, b) -> float:
    vx, vy = b[0] - a[0], b[1] - a[1]
    wx, wy = p[0] - a[0], p[1] - a[1]
    len_sq = vx * vx + vy * vy
    if len_sq < 1e-9:
        return math.hypot(wx, wy)
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / len_sq))
    proj_x = a[0] + t * vx
    proj_y = a[1] + t * vy
    return math.hypot(p[0] - proj_x, p[1] - proj_y)


def _rdp_open(pts: List[Tuple[float, float]], eps: float) -> List[Tuple[float, float]]:
    if len(pts) <= 2:
        return pts
    dmax = -1.0
    idx = 0
    for i in range(1, len(pts) - 1):
        d = _point_line_dist(pts[i], pts[0], pts[-1])
        if d > dmax:
            dmax = d
            idx = i
    if dmax > eps:
        left = _rdp_open(pts[: idx + 1], eps)
        right = _rdp_open(pts[idx:], eps)
        return left[:-1] + right
    return [pts[0], pts[-1]]


def simplify_closed_polygon(pts: List[Tuple[float, float]], eps: float) -> List[Tuple[float, float]]:
    """环状 Douglas-Peucker：将弧线削直为干净的 1~2 段几何折面。"""
    n = len(pts)
    if n <= 4:
        return list(pts)

    arr = np.array(pts, dtype=np.float64)
    d0 = np.sum((arr - arr[0]) ** 2, axis=1)
    i0 = int(np.argmax(d0))
    d1 = np.sum((arr - arr[i0]) ** 2, axis=1)
    i1 = int(np.argmax(d1))
    if i0 > i1:
        i0, i1 = i1, i0

    chain1 = pts[i0 : i1 + 1]
    chain2 = pts[i1:] + pts[: i0 + 1]

    s1 = _rdp_open(chain1, eps)
    s2 = _rdp_open(chain2, eps)
    merged = s1[:-1] + s2[:-1]

    cleaned: List[Tuple[float, float]] = []
    for p in merged:
        if not cleaned or _dist(cleaned[-1], p) > max(1.0, eps * 0.55):
            cleaned.append(p)
    if len(cleaned) >= 2 and _dist(cleaned[0], cleaned[-1]) <= max(1.0, eps * 0.55):
        cleaned.pop()

    final: List[Tuple[float, float]] = []
    m = len(cleaned)
    if m < 3:
        return pts
    for i in range(m):
        p_prev = cleaned[(i - 1) % m]
        p_curr = cleaned[i]
        p_next = cleaned[(i + 1) % m]
        if _point_line_dist(p_curr, p_prev, p_next) > eps * 0.25:
            final.append(p_curr)
    return final if len(final) >= 3 else cleaned


# ==============================================================================
# V4 刚性切面核心算法（笔直挺拔 + 端头斜切梯形 + 口/日外框大斜切 + 零鸡爪）
# ==============================================================================

def transform_glyph_contours_doors(
    raw_contours: List[List[Tuple[float, float]]],
    upm: float,
    cfg: DoorsStyleConfig,
    rng: random.Random,
    is_ttf: bool = True,
) -> List[List[Tuple[float, float, float]]]:
    poly_eps = max(1.0, cfg.poly_tol * upm)
    rad = cfg.corner_round * upm

    polys: List[List[Tuple[float, float]]] = []
    is_outers: List[bool] = []
    for c in raw_contours:
        area = _signed_area(c)
        is_out = (area < 0) if is_ttf else (area > 0)
        eps = poly_eps if is_out else poly_eps * 0.45
        p = simplify_closed_polygon(c, eps=eps)
        if len(p) >= 3:
            polys.append(p)
            is_outers.append(is_out)

    pts_np = [np.array(p, dtype=np.float64) for p in polys]

    def _min_gap_for_pt(c_idx: int, p_idx: int, pt: Tuple[float, float]) -> float:
        px, py = pt
        best_sq = 1e12
        for k, arr in enumerate(pts_np):
            mm = len(arr)
            if mm < 2:
                continue
            a = arr
            b = np.roll(arr, -1, axis=0)
            if k == c_idx:
                mask = np.ones(mm, dtype=bool)
                for off in (-2, -1, 0, 1):
                    mask[(p_idx + off) % mm] = False
                if not np.any(mask):
                    continue
                a = a[mask]
                b = b[mask]
            vx = b[:, 0] - a[:, 0]
            vy = b[:, 1] - a[:, 1]
            wx = px - a[:, 0]
            wy = py - a[:, 1]
            lsq = vx * vx + vy * vy
            t = np.where(lsq > 1e-9, np.clip((wx * vx + wy * vy) / np.maximum(lsq, 1e-9), 0.0, 1.0), 0.0)
            dx = px - (a[:, 0] + t * vx)
            dy = py - (a[:, 1] + t * vy)
            dsq = float(np.min(dx * dx + dy * dy))
            if dsq < best_sq:
                best_sq = dsq
        return math.sqrt(best_sq)

    out_contours: List[List[Tuple[float, float, float]]] = []
    for c_idx, (poly, is_out) in enumerate(zip(polys, is_outers)):
        n = len(poly)
        pts = [list(p) for p in poly]
        # 检测是否为紧凑小点画（如「国」「图」「玉」里的小点），小点画禁止外扩并收敛斜切
        xs_c = [p[0] for p in poly]
        ys_c = [p[1] for p in poly]
        diag_c = math.hypot(max(xs_c) - min(xs_c), max(ys_c) - min(ys_c))
        is_small_stroke = diag_c < upm * 0.24

        # Step A: 精准识别「真正的笔画平口端头」（两侧邻边近似反平行），施加带白缝防挤压保护的刚性斜切 + 梯形张力
        terminal_verts = set()
        if is_out and n >= 4:
            used_edge = set()
            for i in range(n):
                j = (i + 1) % n
                if i in used_edge or j in used_edge:
                    continue
                p_prev = pts[(i - 1) % n]
                p0, p1 = pts[i], pts[j]
                p_next = pts[(j + 1) % n]
                seg_len = _dist(p0, p1)
                if not (upm * 0.042 <= seg_len <= upm * 0.175):
                    continue
                a1 = _turn_deg(p_prev, p0, p1)
                a2 = _turn_deg(p0, p1, p_next)
                v_in = (p0[0] - p_prev[0], p0[1] - p_prev[1])
                v_out = (p_next[0] - p1[0], p_next[1] - p1[1])
                l_in, l_out = math.hypot(*v_in), math.hypot(*v_out)
                if l_in < seg_len * 0.65 or l_out < seg_len * 0.65:
                    continue
                side_dot = (v_in[0] * v_out[0] + v_in[1] * v_out[1]) / (l_in * l_out)
                if 60.0 <= a1 <= 120.0 and 60.0 <= a2 <= 120.0 and side_dot < -0.55:
                    terminal_verts.add(i)
                    terminal_verts.add(j)
                    used_edge.add(i)
                    used_edge.add(j)

                    # 计算端头两点到邻近笔画的最小白缝，防止斜切/外张把内部点画挤到相邻笔画上
                    gap_end = min(_min_gap_for_pt(c_idx, i, (p0[0], p0[1])), _min_gap_for_pt(c_idx, j, (p1[0], p1[1])))
                    safe_shift = min(upm * (0.012 if is_small_stroke else 0.032), gap_end * 0.24)

                    sgn = 1.0 if rng.random() < 0.5 else -1.0
                    s_min = cfg.terminal_slant_min * (0.5 if is_small_stroke else 1.0)
                    s_max = cfg.terminal_slant_max * (0.5 if is_small_stroke else 1.0)
                    ang = math.radians(sgn * rng.uniform(s_min, s_max))
                    shift = math.tan(ang) * (seg_len * 0.5)
                    s_c = max(-safe_shift, min(safe_shift, shift))
                    pts[i][0] += (v_in[0] / l_in) * s_c
                    pts[i][1] += (v_in[1] / l_in) * s_c
                    pts[j][0] -= (v_out[0] / l_out) * s_c
                    pts[j][1] -= (v_out[1] / l_out) * s_c

                    dx, dy = pts[j][0] - pts[i][0], pts[j][1] - pts[i][1]
                    cl = math.hypot(dx, dy)
                    if cl > 1e-3 and cfg.terminal_flare_max > 0 and (not is_small_stroke):
                        safe_flare = min(upm * 0.018, gap_end * 0.20)
                        flare = cl * rng.uniform(-cfg.terminal_flare_max * 0.45, cfg.terminal_flare_max)
                        flare = max(-min(upm * 0.012, safe_flare), min(safe_flare, flare))
                        pts[i][0] -= (dx / cl) * flare
                        pts[i][1] -= (dy / cl) * flare
                        pts[j][0] += (dx / cl) * flare
                        pts[j][1] += (dy / cl) * flare

        pts_t = [(p[0], p[1]) for p in pts]
        area_sign = 1.0 if _signed_area(pts_t) > 0 else -1.0

        # Step B: 外凸拐角大胆不对称切角（口/日/白/百/昃/国/回/门外框四角均能切出醒目 DOORS 切面）
        chamfered: List[Tuple[float, float, float]] = []
        m = len(pts_t)
        for i in range(m):
            p_prev = pts_t[(i - 1) % m]
            p_curr = pts_t[i]
            p_next = pts_t[(i + 1) % m]
            v_in = (p_curr[0] - p_prev[0], p_curr[1] - p_prev[1])
            v_out = (p_next[0] - p_curr[0], p_next[1] - p_curr[1])
            l_in, l_out = math.hypot(*v_in), math.hypot(*v_out)
            if l_in < 1e-3 or l_out < 1e-3:
                chamfered.append((p_curr[0], p_curr[1], rad))
                continue

            ang = _turn_deg(p_prev, p_curr, p_next)
            cross = v_in[0] * v_out[1] - v_in[1] * v_out[0]
            is_convex = (cross * area_sign) > 0

            if is_out:
                is_elbow = is_convex and (i not in terminal_verts) and 60.0 <= ang <= 130.0 and l_in >= upm * 0.11 and l_out >= upm * 0.11
                is_term_bevel = is_convex and (i in terminal_verts) and 65.0 <= ang <= 120.0 and l_in >= upm * 0.08 and l_out >= upm * 0.08
                if is_elbow and rng.random() < cfg.elbow_chamfer_prob:
                    d1 = min(l_in * 0.28, rng.uniform(cfg.chamfer_min * upm, cfg.chamfer_max * upm))
                    d2 = min(l_out * 0.28, rng.uniform(cfg.chamfer_min * upm, cfg.chamfer_max * upm))
                    chamfered.append((p_curr[0] - v_in[0] / l_in * d1, p_curr[1] - v_in[1] / l_in * d1, rad))
                    chamfered.append((p_curr[0] + v_out[0] / l_out * d2, p_curr[1] + v_out[1] / l_out * d2, rad))
                elif is_term_bevel and rng.random() < cfg.term_bevel_prob:
                    d1 = min(l_in * 0.22, rng.uniform(upm * 0.022, upm * 0.042))
                    d2 = min(l_out * 0.22, rng.uniform(upm * 0.022, upm * 0.042))
                    chamfered.append((p_curr[0] - v_in[0] / l_in * d1, p_curr[1] - v_in[1] / l_in * d1, rad))
                    chamfered.append((p_curr[0] + v_out[0] / l_out * d2, p_curr[1] + v_out[1] / l_out * d2, rad))
                else:
                    chamfered.append((p_curr[0], p_curr[1], rad))
            else:
                if 70.0 <= ang <= 115.0 and l_in >= upm * 0.14 and l_out >= upm * 0.14 and rng.random() < 0.55:
                    d1 = min(l_in * 0.18, rng.uniform(upm * 0.018, upm * 0.036))
                    d2 = min(l_out * 0.18, rng.uniform(upm * 0.018, upm * 0.036))
                    chamfered.append((p_curr[0] - v_in[0] / l_in * d1, p_curr[1] - v_in[1] / l_in * d1, rad))
                    chamfered.append((p_curr[0] + v_out[0] / l_out * d2, p_curr[1] + v_out[1] / l_out * d2, rad))
                else:
                    chamfered.append((p_curr[0], p_curr[1], rad))

        out_contours.append(chamfered)

    # Step C: 整体横画右上扬 + 单字极微倾，赋予整套字体统一的 DOORS 动感
    all_xy = [(x, y) for c in out_contours for x, y, _ in c]
    if all_xy and (abs(cfg.upward_slant_deg) > 0.05 or abs(cfg.glyph_tilt_deg) > 0.05):
        xs = [p[0] for p in all_xy]
        ys = [p[1] for p in all_xy]
        cx, cy = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
        k_shear = math.tan(math.radians(cfg.upward_slant_deg))
        tilt = math.radians(rng.uniform(-cfg.glyph_tilt_deg, cfg.glyph_tilt_deg))
        ct, st = math.cos(tilt), math.sin(tilt)
        warped = []
        for c in out_contours:
            nc = []
            for x, y, r in c:
                dx, dy = x - cx, y - cy
                dy2 = dy + dx * k_shear
                nc.append((dx * ct - dy2 * st + cx, dx * st + dy2 * ct + cy, r))
            warped.append(nc)
        out_contours = warped

    return out_contours


def draw_contours_to_cubic_pen(
    contours: List[List[Tuple[float, float, float]]],
    pen,
):
    """绘制多边形轮廓：所有边严格笔直，顶点可选极微钝角收口。"""
    KAPPA = 0.5522847498

    for nodes in contours:
        n = len(nodes)
        if n < 3:
            continue

        corners = []
        for i in range(n):
            x, y, rad = nodes[i]
            xp, yp, _ = nodes[(i - 1) % n]
            xn, yn, _ = nodes[(i + 1) % n]
            d_prev = math.hypot(x - xp, y - yp)
            d_next = math.hypot(xn - x, yn - y)
            r = min(rad, d_prev * 0.25, d_next * 0.25)
            if r < 1.5 or d_prev < 1e-3 or d_next < 1e-3:
                corners.append(((x, y), None, None, (x, y)))
            else:
                p_in = (x - (x - xp) / d_prev * r, y - (y - yp) / d_prev * r)
                p_out = (x + (xn - x) / d_next * r, y + (yn - y) / d_next * r)
                c1 = (p_in[0] + (x - p_in[0]) * KAPPA, p_in[1] + (y - p_in[1]) * KAPPA)
                c2 = (p_out[0] + (x - p_out[0]) * KAPPA, p_out[1] + (y - p_out[1]) * KAPPA)
                corners.append((p_in, c1, c2, p_out))

        first_in = corners[0][0]
        pen.moveTo((round(first_in[0]), round(first_in[1])))
        for i in range(n):
            p_in, c1, c2, p_out = corners[i]
            if c1 is not None and c2 is not None:
                pen.curveTo(
                    (round(c1[0]), round(c1[1])),
                    (round(c2[0]), round(c2[1])),
                    (round(p_out[0]), round(p_out[1])),
                )
            next_in = corners[(i + 1) % n][0]
            if _dist(p_out, next_in) > 0.5:
                pen.lineTo((round(next_in[0]), round(next_in[1])))
        pen.closePath()


# ==============================================================================
# 批量字形处理、官方英文合并与字体导出
# ==============================================================================

def _process_glyph_contours(args):
    glyph_name, raw_contours, upm, is_ttf, cfg_dict = args
    cfg = DoorsStyleConfig(**cfg_dict)
    if not raw_contours:
        return glyph_name, []
    digest = hashlib.md5(f"{cfg.seed}:{glyph_name}".encode("utf-8")).digest()
    rng = random.Random(int.from_bytes(digest[:8], "little"))
    stylized = transform_glyph_contours_doors(raw_contours, upm, cfg, rng, is_ttf=is_ttf)
    return glyph_name, stylized


def _update_name_table(font: TTFont, family: str, style: str):
    if "name" not in font:
        return
    name_table = font["name"]
    full_name = f"{family} {style}" if style.lower() != "regular" else family
    ps_name = "".join(ch for ch in f"{family}-{style}" if ch.isalnum() or ch == "-")[:63]
    replacements = {
        1: family,
        2: style,
        3: f"1.000;DOORS;{ps_name}",
        4: full_name,
        6: ps_name,
        16: family,
        17: style,
    }
    for name_id, value in replacements.items():
        name_table.setName(value, name_id, 3, 1, 0x409)
        name_table.setName(value, name_id, 1, 0, 0)
        if name_table.getName(name_id, 3, 1, 0x804) is not None:
            name_table.setName(value, name_id, 3, 1, 0x804)
        if name_table.getName(name_id, 3, 1, 0x404) is not None:
            name_table.setName(value, name_id, 3, 1, 0x404)


def _copy_latin_glyphs_from_ref(
    dst_font: TTFont,
    ref_path: str,
    is_dst_ttf: bool,
    dst_upm: float,
    allowed_codes: Optional[set] = None,
) -> set:
    ref_font = TTFont(ref_path)
    ref_upm = float(ref_font["head"].unitsPerEm)
    scale = dst_upm / ref_upm
    ref_cmap = ref_font.getBestCmap() or {}
    dst_cmap = dst_font.getBestCmap() or {}
    ref_gs = ref_font.getGlyphSet()
    ref_hmtx = ref_font["hmtx"]
    dst_hmtx = dst_font["hmtx"]

    replaced_gnames = set()
    is_cff = not is_dst_ttf
    cff = dst_font["CFF "].cff if is_cff else None
    top_dict = cff.topDictIndex[0] if is_cff else None
    char_strings = top_dict.CharStrings if is_cff else None
    is_cid = hasattr(top_dict, "ROS") if is_cff else False

    for code, ref_gn in ref_cmap.items():
        if allowed_codes is not None and code not in allowed_codes:
            continue
        dst_gn = dst_cmap.get(code)
        if not dst_gn or dst_gn in replaced_gnames or ref_gn not in ref_gs:
            continue

        adv, lsb = ref_hmtx[ref_gn]
        scaled_adv = int(round(adv * scale))
        scaled_lsb = int(round(lsb * scale))
        dst_hmtx[dst_gn] = (scaled_adv, scaled_lsb)

        if is_dst_ttf:
            tt_pen = TTGlyphPen(None)
            cu2qu_pen = Cu2QuPen(tt_pen, max_err=max(1.0, dst_upm * 0.002), reverse_direction=False)
            tpen = TransformPen(cu2qu_pen, (scale, 0, 0, scale, 0, 0))
            ref_gs[ref_gn].draw(tpen)
            dst_font["glyf"][dst_gn] = tt_pen.glyph()
        else:
            if dst_gn not in char_strings:
                continue
            old_cs = char_strings[dst_gn]
            fd_idx = None
            if is_cid and hasattr(top_dict, "FDSelect") and top_dict.FDSelect is not None:
                gid = dst_font.getGlyphID(dst_gn)
                fd_idx = top_dict.FDSelect[gid]
                private = top_dict.FDArray[fd_idx].Private
            else:
                private = getattr(old_cs, "private", None) or getattr(top_dict, "Private", None)
            t2_pen = T2CharStringPen(width=scaled_adv, glyphSet=None)
            tpen = TransformPen(t2_pen, (scale, 0, 0, scale, 0, 0))
            ref_gs[ref_gn].draw(tpen)
            new_cs = t2_pen.getCharString(private=private, globalSubrs=cff.GlobalSubrs)
            if fd_idx is not None:
                new_cs.fdSelectIndex = fd_idx
            char_strings[dst_gn] = new_cs

        replaced_gnames.add(dst_gn)

    return replaced_gnames


def generate_doors_font(
    input_path: str,
    output_path: str,
    cfg: DoorsStyleConfig,
    font_index: int = 0,
    chars: Optional[str] = None,
    workers: Optional[int] = None,
    merge_latin_path: Optional[str] = None,
):
    is_ttc = input_path.lower().endswith(".ttc") or input_path.lower().endswith(".otc")
    font = TTFont(input_path, fontNumber=font_index if is_ttc else -1)

    upm = float(font["head"].unitsPerEm)
    is_ttf = "glyf" in font
    is_cff = "CFF " in font
    if not is_ttf and not is_cff:
        raise ValueError("仅支持 TrueType (.ttf) 或 OpenType CFF (.otf/.ttc) 字体。")

    glyph_set = font.getGlyphSet()
    cmap = font.getBestCmap() or {}

    if chars:
        target_glyphs = []
        seen = set()
        for ch in chars:
            gname = cmap.get(ord(ch))
            if gname and gname not in seen:
                seen.add(gname)
                target_glyphs.append(gname)
    else:
        target_glyphs = [g for g in font.getGlyphOrder() if g != ".notdef"]

    merged_gnames = set()
    if merge_latin_path:
        allowed = {ord(ch) for ch in chars} if chars else None
        merged_gnames = _copy_latin_glyphs_from_ref(
            font, merge_latin_path, is_dst_ttf=is_ttf, dst_upm=upm, allowed_codes=allowed
        )
        print(f"[0/3] 已从官方英文原版字体无损移植 {len(merged_gnames)} 个拉丁/数字/符号字形。")

    target_glyphs = [g for g in target_glyphs if g not in merged_gnames]
    flatten_step = max(3.0, cfg.curve_flatten_tol * upm)
    tasks = []
    cfg_dict = asdict(cfg)

    print(f"[1/3] 正在提取 {len(target_glyphs)} 个字形轮廓 (UPM={int(upm)}, 格式={'TTF' if is_ttf else 'CFF'})...")
    for gname in target_glyphs:
        pen = PolylinePen(glyph_set, flatten_step=flatten_step)
        try:
            glyph_set[gname].draw(pen)
        except Exception:
            continue
        if pen.contours:
            tasks.append((gname, pen.contours, upm, is_ttf, cfg_dict))

    print(f"[2/3] 正在执行 V4 刚性切面 DOORS 变换（有效字形 {len(tasks)} 个）...")
    results = {}
    num_workers = workers if workers is not None else max(1, min(8, (os.cpu_count() or 2)))
    if num_workers > 1 and len(tasks) >= 50:
        with ProcessPoolExecutor(max_workers=num_workers) as pool:
            for gname, stylized in pool.map(_process_glyph_contours, tasks, chunksize=32):
                results[gname] = stylized
    else:
        for t in tasks:
            gname, stylized = _process_glyph_contours(t)
            results[gname] = stylized

    print(f"[3/3] 正在写回字体表并导出至 {output_path} ...")
    if is_ttf:
        glyf_table = font["glyf"]
        for gname, stylized in results.items():
            if not stylized:
                continue
            tt_pen = TTGlyphPen(None)
            cu2qu_pen = Cu2QuPen(tt_pen, max_err=max(1.0, upm * 0.002), reverse_direction=False)
            draw_contours_to_cubic_pen(stylized, cu2qu_pen)
            glyf_table[gname] = tt_pen.glyph()

        for tag in ("fpgm", "prep", "cvt ", "VDMX", "hdmx", "LTSH"):
            if tag in font:
                del font[tag]
    else:
        cff = font["CFF "].cff
        top_dict = cff.topDictIndex[0]
        char_strings = top_dict.CharStrings
        hmtx = font["hmtx"]
        is_cid = hasattr(top_dict, "ROS")
        for gname, stylized in results.items():
            if not stylized or gname not in char_strings:
                continue
            old_cs = char_strings[gname]
            width = hmtx[gname][0] if gname in hmtx.metrics else 0
            fd_idx = None
            if is_cid and hasattr(top_dict, "FDSelect") and top_dict.FDSelect is not None:
                gid = font.getGlyphID(gname)
                fd_idx = top_dict.FDSelect[gid]
                private = top_dict.FDArray[fd_idx].Private
            else:
                private = getattr(old_cs, "private", None) or getattr(top_dict, "Private", None)

            t2_pen = T2CharStringPen(width=width, glyphSet=None)
            draw_contours_to_cubic_pen(stylized, t2_pen)
            new_cs = t2_pen.getCharString(private=private, globalSubrs=cff.GlobalSubrs)
            if fd_idx is not None:
                new_cs.fdSelectIndex = fd_idx
            char_strings[gname] = new_cs

    _update_name_table(font, cfg.family_name, cfg.style_name)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    font.save(output_path)
    print(f"完成！已生成 DOORS 风格成品字体：{output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="DOORS 风格字体自动生成工具（V4 刚性切面定稿版：直边挺拔 + 端头斜切梯形 + 口/日外框大斜切）"
    )
    parser.add_argument("input_font", help="输入源字体路径（.ttf / .otf / .ttc）")
    parser.add_argument("output_font", help="输出字体路径（.ttf 或 .otf）")
    parser.add_argument("--font-index", type=int, default=0, help="若输入为 .ttc/.otc 集合，指定子字体索引（默认 0）")
    parser.add_argument("--name", default="DOORS CN", help="输出字体家族名")
    parser.add_argument("--seed", type=int, default=42, help="随机种子（默认 42）")
    parser.add_argument("--chars", default=None, help="仅处理指定字符（用于快速试样）")
    parser.add_argument("--poly-tol", type=float, default=0.024, help="曲线直边多边形化容差（默认 0.024）")
    parser.add_argument("--chamfer-max", type=float, default=0.085, help="外折角最大斜切比例（默认 0.082）")
    parser.add_argument("--slant-max", type=float, default=16.0, help="笔画平口端头斜切角度上限，单位度（默认 14.5）")
    parser.add_argument("--upward-slant", type=float, default=4.0, help="整体横画右上扬角度，单位度（默认 3.0）")
    parser.add_argument("--corner-round", type=float, default=0.0, help="极微钝角收口半径（默认 0.005）")
    parser.add_argument("--merge-latin", default=None, help="官方英文 DOORS 字体路径（如 DOORS (Revamped).otf）")
    parser.add_argument("--workers", type=int, default=None, help="并行进程数（默认自动）")

    args = parser.parse_args()
    cfg = DoorsStyleConfig(
        seed=args.seed,
        poly_tol=args.poly_tol,
        chamfer_max=args.chamfer_max,
        terminal_slant_max=args.slant_max,
        upward_slant_deg=args.upward_slant,
        corner_round=args.corner_round,
        family_name=args.name,
    )
    generate_doors_font(
        input_path=args.input_font,
        output_path=args.output_font,
        cfg=cfg,
        font_index=args.font_index,
        chars=args.chars,
        workers=args.workers,
        merge_latin_path=args.merge_latin,
    )


if __name__ == "__main__":
    main()