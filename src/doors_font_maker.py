import argparse
import hashlib
import math
import os
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional, Sequence, Set, Tuple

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

Point = Tuple[float, float]
Node = Tuple[float, float, float]
Contour = List[Point]
StyledContour = List[Node]

KAPPA = 0.5522847498
TTF_DROP_TABLES = ("fpgm", "prep", "cvt ", "VDMX", "hdmx", "LTSH")


@dataclass
class DoorsStyleConfig:
    seed: int = 42
    curve_flatten_tol: float = 0.008
    poly_tol: float = 0.024
    elbow_chamfer_prob: float = 0.88
    chamfer_min: float = 0.044
    chamfer_max: float = 0.085
    term_bevel_prob: float = 0.35
    terminal_slant_min: float = 9.0
    terminal_slant_max: float = 16.0
    terminal_flare_max: float = 0.12
    upward_slant_deg: float = 4.0
    glyph_tilt_deg: float = 1.5
    corner_round: float = 0.0
    family_name: str = "DOORS CN"
    style_name: str = "Regular"


class PolylinePen(BasePen):
    def __init__(self, glyphSet, flatten_step: float = 8.0):
        super().__init__(glyphSet)
        self.flatten_step = max(2.0, flatten_step)
        self.contours: List[Contour] = []
        self._current: Contour = []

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
        approx_len = 0.5 * (_dist(p0, p3) + _dist(p0, p1) + _dist(p1, p2) + _dist(p2, p3))
        steps = max(2, min(32, int(math.ceil(approx_len / self.flatten_step))))
        for i in range(1, steps + 1):
            t = i / steps
            mt = 1.0 - t
            x = (mt**3) * p0[0] + 3 * (mt**2) * t * p1[0] + 3 * mt * (t**2) * p2[0] + (t**3) * p3[0]
            y = (mt**3) * p0[1] + 3 * (mt**2) * t * p1[1] + 3 * mt * (t**2) * p2[1] + (t**3) * p3[1]
            self._lineTo((x, y))

    def _qCurveToOne(self, p1, p2):
        p0 = self._current[-1]
        approx_len = 0.5 * (_dist(p0, p2) + _dist(p0, p1) + _dist(p1, p2))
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


def _dist(a: Point, b: Point) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def _signed_area(pts: Sequence[Point]) -> float:
    n = len(pts)
    area = 0.0
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return 0.5 * area


def _turn_deg(a: Point, b: Point, c: Point) -> float:
    v1 = (b[0] - a[0], b[1] - a[1])
    v2 = (c[0] - b[0], c[1] - b[1])
    l1, l2 = math.hypot(*v1), math.hypot(*v2)
    if l1 < 1e-3 or l2 < 1e-3:
        return 0.0
    dot = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
    return math.degrees(math.acos(dot))


def _point_line_dist(p: Point, a: Point, b: Point) -> float:
    vx, vy = b[0] - a[0], b[1] - a[1]
    wx, wy = p[0] - a[0], p[1] - a[1]
    len_sq = vx * vx + vy * vy
    if len_sq < 1e-9:
        return math.hypot(wx, wy)
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / len_sq))
    return math.hypot(p[0] - (a[0] + t * vx), p[1] - (a[1] + t * vy))


def _rdp_open(pts: Contour, eps: float) -> Contour:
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


def simplify_closed_polygon(pts: Contour, eps: float) -> Contour:
    if len(pts) <= 4:
        return list(pts)

    arr = np.array(pts, dtype=np.float64)
    i0 = int(np.argmax(np.sum((arr - arr[0]) ** 2, axis=1)))
    i1 = int(np.argmax(np.sum((arr - arr[i0]) ** 2, axis=1)))
    if i0 > i1:
        i0, i1 = i1, i0

    s1 = _rdp_open(pts[i0 : i1 + 1], eps)
    s2 = _rdp_open(pts[i1:] + pts[: i0 + 1], eps)
    merged = s1[:-1] + s2[:-1]

    min_step = max(1.0, eps * 0.55)
    cleaned: Contour = []
    for p in merged:
        if not cleaned or _dist(cleaned[-1], p) > min_step:
            cleaned.append(p)
    if len(cleaned) >= 2 and _dist(cleaned[0], cleaned[-1]) <= min_step:
        cleaned.pop()

    m = len(cleaned)
    if m < 3:
        return pts

    final = [
        cleaned[i]
        for i in range(m)
        if _point_line_dist(cleaned[i], cleaned[(i - 1) % m], cleaned[(i + 1) % m]) > eps * 0.25
    ]
    return final if len(final) >= 3 else cleaned


def _min_gap_for_point(
    pts_np: List[np.ndarray],
    c_idx: int,
    p_idx: int,
    pt: Point,
) -> float:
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


def _apply_terminal_slant(
    pts: List[List[float]],
    pts_np: List[np.ndarray],
    c_idx: int,
    upm: float,
    cfg: DoorsStyleConfig,
    rng: random.Random,
    is_small_stroke: bool,
) -> Set[int]:
    n = len(pts)
    terminal_verts: Set[int] = set()
    used_edge: Set[int] = set()

    for i in range(n):
        j = (i + 1) % n
        if i in used_edge or j in used_edge:
            continue
        p_prev = pts[(i - 1) % n]
        p0, p1 = pts[i], pts[j]
        p_next = pts[(j + 1) % n]
        seg_len = _dist((p0[0], p0[1]), (p1[0], p1[1]))
        if not (upm * 0.042 <= seg_len <= upm * 0.175):
            continue

        a1 = _turn_deg((p_prev[0], p_prev[1]), (p0[0], p0[1]), (p1[0], p1[1]))
        a2 = _turn_deg((p0[0], p0[1]), (p1[0], p1[1]), (p_next[0], p_next[1]))
        v_in = (p0[0] - p_prev[0], p0[1] - p_prev[1])
        v_out = (p_next[0] - p1[0], p_next[1] - p1[1])
        l_in, l_out = math.hypot(*v_in), math.hypot(*v_out)
        if l_in < seg_len * 0.65 or l_out < seg_len * 0.65:
            continue

        side_dot = (v_in[0] * v_out[0] + v_in[1] * v_out[1]) / (l_in * l_out)
        if not (60.0 <= a1 <= 120.0 and 60.0 <= a2 <= 120.0 and side_dot < -0.55):
            continue

        terminal_verts.update((i, j))
        used_edge.update((i, j))

        gap_end = min(
            _min_gap_for_point(pts_np, c_idx, i, (p0[0], p0[1])),
            _min_gap_for_point(pts_np, c_idx, j, (p1[0], p1[1])),
        )
        safe_shift = min(upm * (0.012 if is_small_stroke else 0.032), gap_end * 0.24)

        sgn = 1.0 if rng.random() < 0.5 else -1.0
        scale = 0.5 if is_small_stroke else 1.0
        ang = math.radians(sgn * rng.uniform(cfg.terminal_slant_min * scale, cfg.terminal_slant_max * scale))
        s_c = max(-safe_shift, min(safe_shift, math.tan(ang) * (seg_len * 0.5)))

        pts[i][0] += (v_in[0] / l_in) * s_c
        pts[i][1] += (v_in[1] / l_in) * s_c
        pts[j][0] -= (v_out[0] / l_out) * s_c
        pts[j][1] -= (v_out[1] / l_out) * s_c

        dx, dy = pts[j][0] - pts[i][0], pts[j][1] - pts[i][1]
        cl = math.hypot(dx, dy)
        if cl > 1e-3 and cfg.terminal_flare_max > 0 and not is_small_stroke:
            safe_flare = min(upm * 0.018, gap_end * 0.20)
            flare = cl * rng.uniform(-cfg.terminal_flare_max * 0.45, cfg.terminal_flare_max)
            flare = max(-min(upm * 0.012, safe_flare), min(safe_flare, flare))
            pts[i][0] -= (dx / cl) * flare
            pts[i][1] -= (dy / cl) * flare
            pts[j][0] += (dx / cl) * flare
            pts[j][1] += (dy / cl) * flare

    return terminal_verts


def _chamfer_contour(
    pts_t: Contour,
    terminal_verts: Set[int],
    is_out: bool,
    upm: float,
    cfg: DoorsStyleConfig,
    rng: random.Random,
    rad: float,
) -> StyledContour:
    area_sign = 1.0 if _signed_area(pts_t) > 0 else -1.0
    chamfered: StyledContour = []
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
        is_convex = ((v_in[0] * v_out[1] - v_in[1] * v_out[0]) * area_sign) > 0
        cut: Optional[Tuple[float, float]] = None

        if is_out:
            is_elbow = (
                is_convex
                and i not in terminal_verts
                and 60.0 <= ang <= 130.0
                and l_in >= upm * 0.11
                and l_out >= upm * 0.11
            )
            is_term_bevel = (
                is_convex
                and i in terminal_verts
                and 65.0 <= ang <= 120.0
                and l_in >= upm * 0.08
                and l_out >= upm * 0.08
            )
            if is_elbow and rng.random() < cfg.elbow_chamfer_prob:
                cut = (
                    min(l_in * 0.28, rng.uniform(cfg.chamfer_min * upm, cfg.chamfer_max * upm)),
                    min(l_out * 0.28, rng.uniform(cfg.chamfer_min * upm, cfg.chamfer_max * upm)),
                )
            elif is_term_bevel and rng.random() < cfg.term_bevel_prob:
                cut = (
                    min(l_in * 0.22, rng.uniform(upm * 0.022, upm * 0.042)),
                    min(l_out * 0.22, rng.uniform(upm * 0.022, upm * 0.042)),
                )
        elif 70.0 <= ang <= 115.0 and l_in >= upm * 0.14 and l_out >= upm * 0.14 and rng.random() < 0.55:
            cut = (
                min(l_in * 0.18, rng.uniform(upm * 0.018, upm * 0.036)),
                min(l_out * 0.18, rng.uniform(upm * 0.018, upm * 0.036)),
            )

        if cut is not None:
            d1, d2 = cut
            chamfered.append((p_curr[0] - v_in[0] / l_in * d1, p_curr[1] - v_in[1] / l_in * d1, rad))
            chamfered.append((p_curr[0] + v_out[0] / l_out * d2, p_curr[1] + v_out[1] / l_out * d2, rad))
        else:
            chamfered.append((p_curr[0], p_curr[1], rad))

    return chamfered


def _apply_global_slant(
    contours: List[StyledContour],
    cfg: DoorsStyleConfig,
    rng: random.Random,
) -> List[StyledContour]:
    all_xy = [(x, y) for c in contours for x, y, _ in c]
    if not all_xy or (abs(cfg.upward_slant_deg) <= 0.05 and abs(cfg.glyph_tilt_deg) <= 0.05):
        return contours

    xs = [p[0] for p in all_xy]
    ys = [p[1] for p in all_xy]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    k_shear = math.tan(math.radians(cfg.upward_slant_deg))
    tilt = math.radians(rng.uniform(-cfg.glyph_tilt_deg, cfg.glyph_tilt_deg))
    ct, st = math.cos(tilt), math.sin(tilt)

    warped: List[StyledContour] = []
    for c in contours:
        nc: StyledContour = []
        for x, y, r in c:
            dx, dy = x - cx, y - cy
            dy2 = dy + dx * k_shear
            nc.append((dx * ct - dy2 * st + cx, dx * st + dy2 * ct + cy, r))
        warped.append(nc)
    return warped


def transform_glyph_contours_doors(
    raw_contours: List[Contour],
    upm: float,
    cfg: DoorsStyleConfig,
    rng: random.Random,
    is_ttf: bool = True,
) -> List[StyledContour]:
    poly_eps = max(1.0, cfg.poly_tol * upm)
    rad = cfg.corner_round * upm

    polys: List[Contour] = []
    is_outers: List[bool] = []
    for c in raw_contours:
        area = _signed_area(c)
        is_out = (area < 0) if is_ttf else (area > 0)
        p = simplify_closed_polygon(c, eps=poly_eps if is_out else poly_eps * 0.45)
        if len(p) >= 3:
            polys.append(p)
            is_outers.append(is_out)

    pts_np = [np.array(p, dtype=np.float64) for p in polys]
    out_contours: List[StyledContour] = []

    for c_idx, (poly, is_out) in enumerate(zip(polys, is_outers)):
        pts = [list(p) for p in poly]
        xs_c = [p[0] for p in poly]
        ys_c = [p[1] for p in poly]
        is_small_stroke = math.hypot(max(xs_c) - min(xs_c), max(ys_c) - min(ys_c)) < upm * 0.24

        terminal_verts: Set[int] = set()
        if is_out and len(poly) >= 4:
            terminal_verts = _apply_terminal_slant(pts, pts_np, c_idx, upm, cfg, rng, is_small_stroke)

        pts_t = [(p[0], p[1]) for p in pts]
        out_contours.append(_chamfer_contour(pts_t, terminal_verts, is_out, upm, cfg, rng, rad))

    return _apply_global_slant(out_contours, cfg, rng)


def draw_contours_to_cubic_pen(contours: List[StyledContour], pen) -> None:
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
            _, c1, c2, p_out = corners[i]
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


def _process_glyph_contours(args) -> Tuple[str, List[StyledContour]]:
    glyph_name, raw_contours, upm, is_ttf, cfg_dict = args
    cfg = DoorsStyleConfig(**cfg_dict)
    if not raw_contours:
        return glyph_name, []
    digest = hashlib.md5(f"{cfg.seed}:{glyph_name}".encode("utf-8")).digest()
    rng = random.Random(int.from_bytes(digest[:8], "little"))
    return glyph_name, transform_glyph_contours_doors(raw_contours, upm, cfg, rng, is_ttf=is_ttf)


def _resolve_cff_private(font: TTFont, top_dict, is_cid: bool, gname: str, old_cs):
    if is_cid and hasattr(top_dict, "FDSelect") and top_dict.FDSelect is not None:
        fd_idx = top_dict.FDSelect[font.getGlyphID(gname)]
        return top_dict.FDArray[fd_idx].Private, fd_idx
    private = getattr(old_cs, "private", None) or getattr(top_dict, "Private", None)
    return private, None


def _update_name_table(font: TTFont, family: str, style: str) -> None:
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
        for lang_id in (0x804, 0x404):
            if name_table.getName(name_id, 3, 1, lang_id) is not None:
                name_table.setName(value, name_id, 3, 1, lang_id)


def _copy_latin_glyphs_from_ref(
    dst_font: TTFont,
    ref_path: str,
    is_dst_ttf: bool,
    dst_upm: float,
    allowed_codes: Optional[Set[int]] = None,
) -> Set[str]:
    ref_font = TTFont(ref_path)
    scale = dst_upm / float(ref_font["head"].unitsPerEm)
    ref_cmap = ref_font.getBestCmap() or {}
    dst_cmap = dst_font.getBestCmap() or {}
    ref_gs = ref_font.getGlyphSet()
    ref_hmtx = ref_font["hmtx"]
    dst_hmtx = dst_font["hmtx"]

    replaced: Set[str] = set()
    cff = None if is_dst_ttf else dst_font["CFF "].cff
    top_dict = None if cff is None else cff.topDictIndex[0]
    char_strings = None if top_dict is None else top_dict.CharStrings
    is_cid = False if top_dict is None else hasattr(top_dict, "ROS")

    for code, ref_gn in ref_cmap.items():
        if allowed_codes is not None and code not in allowed_codes:
            continue
        dst_gn = dst_cmap.get(code)
        if not dst_gn or dst_gn in replaced or ref_gn not in ref_gs:
            continue

        adv, lsb = ref_hmtx[ref_gn]
        scaled_adv = int(round(adv * scale))
        dst_hmtx[dst_gn] = (scaled_adv, int(round(lsb * scale)))

        if is_dst_ttf:
            tt_pen = TTGlyphPen(None)
            cu2qu_pen = Cu2QuPen(tt_pen, max_err=max(1.0, dst_upm * 0.002), reverse_direction=False)
            ref_gs[ref_gn].draw(TransformPen(cu2qu_pen, (scale, 0, 0, scale, 0, 0)))
            dst_font["glyf"][dst_gn] = tt_pen.glyph()
        else:
            if dst_gn not in char_strings:
                continue
            private, fd_idx = _resolve_cff_private(dst_font, top_dict, is_cid, dst_gn, char_strings[dst_gn])
            t2_pen = T2CharStringPen(width=scaled_adv, glyphSet=None)
            ref_gs[ref_gn].draw(TransformPen(t2_pen, (scale, 0, 0, scale, 0, 0)))
            new_cs = t2_pen.getCharString(private=private, globalSubrs=cff.GlobalSubrs)
            if fd_idx is not None:
                new_cs.fdSelectIndex = fd_idx
            char_strings[dst_gn] = new_cs

        replaced.add(dst_gn)

    return replaced


def _select_target_glyphs(font: TTFont, chars: Optional[str]) -> List[str]:
    if not chars:
        return [g for g in font.getGlyphOrder() if g != ".notdef"]
    cmap = font.getBestCmap() or {}
    targets: List[str] = []
    seen: Set[str] = set()
    for ch in chars:
        gname = cmap.get(ord(ch))
        if gname and gname not in seen:
            seen.add(gname)
            targets.append(gname)
    return targets


def _write_ttf_glyphs(font: TTFont, results: Dict[str, List[StyledContour]], upm: float) -> None:
    glyf_table = font["glyf"]
    max_err = max(1.0, upm * 0.002)
    for gname, stylized in results.items():
        if not stylized:
            continue
        tt_pen = TTGlyphPen(None)
        draw_contours_to_cubic_pen(stylized, Cu2QuPen(tt_pen, max_err=max_err, reverse_direction=False))
        glyf_table[gname] = tt_pen.glyph()
    for tag in TTF_DROP_TABLES:
        if tag in font:
            del font[tag]


def _write_cff_glyphs(font: TTFont, results: Dict[str, List[StyledContour]]) -> None:
    cff = font["CFF "].cff
    top_dict = cff.topDictIndex[0]
    char_strings = top_dict.CharStrings
    hmtx = font["hmtx"]
    is_cid = hasattr(top_dict, "ROS")

    for gname, stylized in results.items():
        if not stylized or gname not in char_strings:
            continue
        width = hmtx[gname][0] if gname in hmtx.metrics else 0
        private, fd_idx = _resolve_cff_private(font, top_dict, is_cid, gname, char_strings[gname])
        t2_pen = T2CharStringPen(width=width, glyphSet=None)
        draw_contours_to_cubic_pen(stylized, t2_pen)
        new_cs = t2_pen.getCharString(private=private, globalSubrs=cff.GlobalSubrs)
        if fd_idx is not None:
            new_cs.fdSelectIndex = fd_idx
        char_strings[gname] = new_cs


def generate_doors_font(
    input_path: str,
    output_path: str,
    cfg: DoorsStyleConfig,
    font_index: int = 0,
    chars: Optional[str] = None,
    workers: Optional[int] = None,
    merge_latin_path: Optional[str] = None,
) -> None:
    is_ttc = input_path.lower().endswith((".ttc", ".otc"))
    font = TTFont(input_path, fontNumber=font_index if is_ttc else -1)

    upm = float(font["head"].unitsPerEm)
    is_ttf = "glyf" in font
    is_cff = "CFF " in font
    if not is_ttf and not is_cff:
        raise ValueError("Only TrueType (.ttf) and OpenType CFF (.otf/.ttc) fonts are supported.")

    target_glyphs = _select_target_glyphs(font, chars)
    merged_gnames: Set[str] = set()
    if merge_latin_path:
        allowed = {ord(ch) for ch in chars} if chars else None
        merged_gnames = _copy_latin_glyphs_from_ref(
            font, merge_latin_path, is_dst_ttf=is_ttf, dst_upm=upm, allowed_codes=allowed
        )
        print(f"[0/3] Merged {len(merged_gnames)} Latin/symbol glyphs.")

    target_glyphs = [g for g in target_glyphs if g not in merged_gnames]
    glyph_set = font.getGlyphSet()
    flatten_step = max(3.0, cfg.curve_flatten_tol * upm)
    cfg_dict = asdict(cfg)
    tasks = []

    print(f"[1/3] Extracting {len(target_glyphs)} glyphs (UPM={int(upm)}, {'TTF' if is_ttf else 'CFF'})...")
    for gname in target_glyphs:
        pen = PolylinePen(glyph_set, flatten_step=flatten_step)
        try:
            glyph_set[gname].draw(pen)
        except Exception:
            continue
        if pen.contours:
            tasks.append((gname, pen.contours, upm, is_ttf, cfg_dict))

    print(f"[2/3] Transforming {len(tasks)} glyphs...")
    results: Dict[str, List[StyledContour]] = {}
    num_workers = workers if workers is not None else max(1, min(8, os.cpu_count() or 2))
    if num_workers > 1 and len(tasks) >= 50:
        with ProcessPoolExecutor(max_workers=num_workers) as pool:
            for gname, stylized in pool.map(_process_glyph_contours, tasks, chunksize=32):
                results[gname] = stylized
    else:
        for task in tasks:
            gname, stylized = _process_glyph_contours(task)
            results[gname] = stylized

    print(f"[3/3] Writing font to {output_path}...")
    if is_ttf:
        _write_ttf_glyphs(font, results, upm)
    else:
        _write_cff_glyphs(font, results)

    _update_name_table(font, cfg.family_name, cfg.style_name)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    font.save(output_path)
    print(f"Done: {output_path}")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="DOORS-style font generator")
    parser.add_argument("input_font")
    parser.add_argument("output_font")
    parser.add_argument("--font-index", type=int, default=0)
    parser.add_argument("--name", default="DOORS CN")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--chars", default=None)
    parser.add_argument("--poly-tol", type=float, default=0.024)
    parser.add_argument("--chamfer-max", type=float, default=0.085)
    parser.add_argument("--slant-max", type=float, default=16.0)
    parser.add_argument("--upward-slant", type=float, default=4.0)
    parser.add_argument("--corner-round", type=float, default=0.0)
    parser.add_argument("--merge-latin", default=None)
    parser.add_argument("--workers", type=int, default=None)
    return parser


def main() -> None:
    args = build_arg_parser().parse_args()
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