import os
import sys
import math
import ctypes
import traceback
import subprocess
import numpy as np
import ezdxf
from ezdxf import path as ezpath
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union, polygonize, nearest_points
from shapely.affinity import rotate
import trimesh

# === ПУТИ К ФАЙЛАМ И СЛАЙСЕРАМ ===
LOG_FILE   = r"C:\3D_Macros\log.txt"
BAMBU_PATH = r"C:\Program Files\Bambu Studio\bambu-studio.exe"
ORCA_PATH  = r"C:\Program Files\OrcaSlicer\orca-slicer.exe"

def write_log(msg: str):
    """Записывает диагностическое сообщение в файл лога (для отладки в фоновом режиме)."""
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


                     # === БЛОК 2: ЧТЕНИЕ DXF И ГРУППИРОВКА 2D-КОНТУРОВ ===
from shapely.ops import orient, linemerge, snap

def load_polygons_from_dxf(dxf_path: str) -> list[Polygon]:
    """Читает все типы контуров из DXF (Spline, LWPolyline, Line, Arc) и вычитает островки."""
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()
    raw_lines = []
    direct_polys = []

    for entity in msp:
        dxftype = entity.dxftype()
        try:
            # 1. Прямое чтение замкнутых LWPOLYLINE (часто именно так Corel экспортирует треугольники)
            if dxftype == "LWPOLYLINE" and entity.closed:
                pts = [(p[0], p[1]) for p in entity.get_points()]
                if len(pts) >= 3:
                    p_poly = Polygon(pts).buffer(0)
                    if not p_poly.is_empty and p_poly.area > 1.0:
                        direct_polys.append(p_poly)
                        continue

            # 2. Общий путь для SPLINE, ARC, LINE, POLYLINE
            p = ezpath.make_path(entity)
            pts = list(p.flattening(distance=0.015))
            if len(pts) >= 2:
                coords = [(pt.x, pt.y) for pt in pts]
                if math.hypot(coords[0][0] - coords[-1][0], coords[0][1] - coords[-1][1]) < 0.15:
                    coords[-1] = coords[0]
                    if len(coords) >= 4:
                        p_poly = Polygon(coords).buffer(0)
                        if not p_poly.is_empty and p_poly.area > 1.0:
                            direct_polys.append(p_poly)
                raw_lines.append(LineString(coords))
        except Exception:
            pass

    raw_polys = list(direct_polys)
    if raw_lines:
        merged_lines = linemerge(unary_union(raw_lines))
        geoms = merged_lines.geoms if hasattr(merged_lines, "geoms") else [merged_lines]
        closed_lines = []
        for g in geoms:
            if isinstance(g, LineString) and len(g.coords) >= 3:
                c = list(g.coords)
                if math.hypot(c[0][0] - c[-1][0], c[0][1] - c[-1][1]) < 0.2:
                    c[-1] = c[0]
                closed_lines.append(LineString(c))
        if closed_lines:
            snapped = snap(unary_union(closed_lines), unary_union(closed_lines), 0.05)
            raw_polys.extend(list(polygonize(snapped)))

    if not raw_polys:
        raise ValueError("Не найдено ни одного замкнутого контура в DXF!")

    # Собираем уникальные внешние оболочки всех замкнутых контуров
    shells = []
    for p in raw_polys:
        sub = p.geoms if hasattr(p, "geoms") else [p]
        for sp in sub:
            if isinstance(sp, Polygon) and sp.area > 1.0:
                ext_poly = orient(Polygon(sp.exterior.coords).buffer(0), sign=1.0)
                if not ext_poly.is_empty and ext_poly.area > 1.0:
                    if not any(ext_poly.symmetric_difference(s).area < 0.5 for s in shells):
                        shells.append(ext_poly)

    shells.sort(key=lambda p: p.area, reverse=True)
    write_log(f"Найдено уникальных замкнутых контуров: {len(shells)}")

    final_letters = []
    used = set()
    for i, outer in enumerate(shells):
        if i in used:
            continue
        used.add(i)

        letter_poly = outer
        holes_cnt = 0
        for j in range(i + 1, len(shells)):
            if j in used:
                continue
            cand = shells[j]
            if outer.contains(cand.representative_point()):
                letter_poly = letter_poly.difference(cand)
                used.add(j)
                holes_cnt += 1

        write_log(f"Буква #{len(final_letters)+1}: площадь={outer.area:.1f} мм2, вырезано островков={holes_cnt}")
        letter_poly = orient(letter_poly, sign=1.0)
        if not letter_poly.is_empty and letter_poly.area > 1.0:
            if hasattr(letter_poly, "geoms"):
                for g in letter_poly.geoms:
                    if isinstance(g, Polygon) and g.area > 1.0:
                        final_letters.append(g)
            else:
                final_letters.append(letter_poly)

    return final_letters





                   # === БЛОК 3: ВЕКТОРНЫЕ ЦИФРЫ, ОТВЕРСТИЯ И РАСПОЗНАВАНИЕ ЛОГОТИПА ===
DIGIT_STROKES = {
    '0': [((0,0),(1,0)), ((1,0),(1,2)), ((1,2),(0,2)), ((0,2),(0,0))],
    '1': [((0.5,0),(0.5,2)), ((0.2,1.6),(0.5,2))],
    '2': [((0,2),(1,2)), ((1,2),(1,1)), ((1,1),(0,1)), ((0,1),(0,0)), ((0,0),(1,0))],
    '3': [((0,2),(1,2)), ((1,2),(1,0)), ((0,1),(1,1)), ((0,0),(1,0))],
    '4': [((0,2),(0,1)), ((0,1),(1,1)), ((1,2),(1,0))],
    '5': [((1,2),(0,2)), ((0,2),(0,1)), ((0,1),(1,1)), ((1,1),(1,0)), ((1,0),(0,0))],
    '6': [((1,2),(0,2)), ((0,2),(0,0)), ((0,0),(1,0)), ((1,0),(1,1)), ((1,1),(0,1))],
    '7': [((0,2),(1,2)), ((1,2),(0.4,0))],
    '8': [((0,0),(1,0)), ((1,0),(1,2)), ((1,2),(0,2)), ((0,2),(0,0)), ((0,1),(1,1))],
    '9': [((1,0),(1,2)), ((1,2),(0,2)), ((0,2),(0,1)), ((0,1),(1,1)), ((0,0),(1,0))]
}

def make_number_2d(num_str: str, cx: float, cy: float, height_mm: float):
    """Строит 2D-полигон номера (например, '01') с центром в точке (cx, cy)."""
    scale = height_mm / 2.0
    half_w = max(0.25, scale * 0.12)
    char_step = scale * 1.45
    total_w = (len(num_str) - 1) * char_step + scale
    bars = []

    for idx, ch in enumerate(num_str):
        strokes = DIGIT_STROKES.get(ch, [])
        x_off = cx - (total_w / 2.0) + idx * char_step
        y_off = cy - (height_mm / 2.0)
        for (x1, y1), (x2, y2) in strokes:
            line = LineString([
                (x_off + x1 * scale, y_off + y1 * scale),
                (x_off + x2 * scale, y_off + y2 * scale)
            ])
            if line.length > 0.01:
                bars.append(line.buffer(half_w, cap_style=3, join_style=2))

    return unary_union(bars) if bars else None

def find_safe_stamp_center(insert_poly: Polygon, box_w: float, box_h: float, margin: float = 2.8):
    """Находит точку внутри вставки, где номер с запасом margin не заденет стенки."""
    req_pad = max((box_w / 2.0) + margin, (box_h / 2.0) + margin)
    safe_zone = insert_poly.buffer(-req_pad, join_style=2)

    if safe_zone.is_empty:
        safe_zone = insert_poly.buffer(-(min(box_w, box_h) * 0.4), join_style=2)
    if safe_zone.is_empty:
        return None

    com = insert_poly.centroid
    if safe_zone.contains(com):
        return (com.x, com.y)
    rep = safe_zone.representative_point()
    return (rep.x, rep.y)

def get_hole_near_neighbor(insert_poly: Polygon, neighbor_poly: Polygon, hole_diam: float) -> tuple[float, float]:
    """Находит координаты центра отверстия внутри вставки напротив соседа с приоритетом нижней части (YMin)."""
    safe_margin = (hole_diam / 2.0) + 1.8
    safe_zone = insert_poly.buffer(-safe_margin, join_style=2)
    if safe_zone.is_empty:
        safe_zone = insert_poly.buffer(-(hole_diam / 2.0 + 0.5), join_style=2)
    if safe_zone.is_empty:
        rep = insert_poly.representative_point()
        return (rep.x, rep.y)

    # Находим минимальное расстояние от безопасной зоны до соседней детали
    min_dist = safe_zone.distance(neighbor_poly)
    
    # Находим все участки границы safe_zone на этом минимальном расстоянии (+допуск 0.5 мм)
    near_region = safe_zone.boundary.intersection(neighbor_poly.buffer(min_dist + 0.5))
    
    if not near_region.is_empty:
        pts = []
        geoms = near_region.geoms if hasattr(near_region, "geoms") else [near_region]
        for g in geoms:
            if hasattr(g, "coords"):
                pts.extend(list(g.coords))
        if pts:
            # Сортируем по Y по возрастанию и берем самую НИЖНЮЮ точку (минимальный Y)
            pts.sort(key=lambda c: (round(c[1], 1), c[0]))
            return (pts[0][0], pts[0][1])

    p_near, _ = nearest_points(safe_zone, neighbor_poly)
    return (p_near.x, p_near.y)

def is_logo_elements(polys: list[Polygon]) -> bool:
    """Анализирует выравнивание элементов: возвращает True для логотипов и False для ровного текста."""
    if len(polys) <= 2:
        return False

    heights = [p.bounds[3] - p.bounds[1] for p in polys]
    max_h = max(heights)
    main_polys = [p for p in polys if (p.bounds[3] - p.bounds[1]) > max_h * 0.4]
    n = len(main_polys)
    if n <= 2:
        return True

    # Группируем элементы в горизонтальные строки по центру Y
    sorted_by_y = sorted(main_polys, key=lambda p: (p.bounds[1] + p.bounds[3]) / 2.0)
    rows = []
    for p in sorted_by_y:
        yc = (p.bounds[1] + p.bounds[3]) / 2.0
        placed = False
        for row in rows:
            ref = next(iter(row))
            ref_yc = (ref.bounds[1] + ref.bounds[3]) / 2.0
            ref_h = ref.bounds[3] - ref.bounds[1]
            if abs(yc - ref_yc) <= ref_h * 0.25:
                row.append(p)
                placed = True
                break
        if not placed:
            rows.append([p])

    # Проверяем, сколько элементов лежат в ровных строках одинаковой высоты
    text_like = 0
    for row in rows:
        if len(row) >= 3:
            rh = [p.bounds[3] - p.bounds[1] for p in row]
            med_h = sorted(rh)[len(rh) // 2]
            cons = [h for h in rh if abs(h - med_h) <= med_h * 0.28]
            if len(cons) >= len(row) * 0.75:
                text_like += len(cons)

    return not (text_like >= n * 0.70)



                         # === БЛОК 4: ВЫДАВЛИВАНИЕ 3D-СЛОЕВ ОСНОВЫ И ВСТАВКИ ===
import mapbox_earcut

def triangulate_and_extrude(poly: Polygon, z_bottom: float, height: float):
    """Надежно триангулирует полигон с любыми дырками (включая треугольные) и выдавливает в 3D."""
    poly = orient(poly, sign=1.0)
    ext_coords = np.array(poly.exterior.coords[:-1], dtype=np.float64)
    if len(ext_coords) < 3:
        return None

    rings = [ext_coords]
    ring_ends = [len(ext_coords)]

    for interior in poly.interiors:
        # Ориентируем дырку по часовой стрелке (-1.0)
        hole_coords = np.array(interior.coords[:-1], dtype=np.float64)[::-1]
        if len(hole_coords) >= 3:
            rings.append(hole_coords)
            ring_ends.append(ring_ends[-1] + len(hole_coords))

    verts_2d = np.vstack(rings)
    rings_arr = np.array(ring_ends, dtype=np.uint32)
    triangles = mapbox_earcut.triangulate_float64(verts_2d, rings_arr).reshape(-1, 3)

    if len(triangles) == 0:
        return None

    n_pts = len(verts_2d)
    # Нижние и верхние вершины
    v_bot = np.column_stack([verts_2d, np.full(n_pts, z_bottom)])
    v_top = np.column_stack([verts_2d, np.full(n_pts, z_bottom + height)])
    vertices = np.vstack([v_bot, v_top])

    # Крышка (нормаль вверх) и дно (нормаль вниз)
    faces_top = triangles + n_pts
    faces_bot = triangles[:, ::-1]

    # Боковые стенки по всем кольцам (внешнему и внутренним островкам)
    side_faces = []
    start_idx = 0
    for end_idx in ring_ends:
        ring_len = end_idx - start_idx
        for k in range(ring_len):
            i0 = start_idx + k
            i1 = start_idx + ((k + 1) % ring_len)
            j0 = i0 + n_pts
            j1 = i1 + n_pts
            side_faces.append([i0, i1, j1])
            side_faces.append([i0, j1, j0])
        start_idx = end_idx

    all_faces = np.vstack([faces_bot, faces_top, np.array(side_faces, dtype=np.uint32)])
    mesh = trimesh.Trimesh(vertices=vertices, faces=all_faces, process=True)
    mesh.fix_normals()
    return mesh

def extrude_layer(poly_2d, z_bottom: float, height: float):
    """Выдавливает 2D-полигон или набор полигонов в единую 3D-сетку."""
    if poly_2d is None or poly_2d.is_empty or height <= 0.001:
        return None
    geoms = poly_2d.geoms if hasattr(poly_2d, "geoms") else [poly_2d]
    meshes = []
    for g in geoms:
        if isinstance(g, Polygon) and g.area > 0.05:
            m = triangulate_and_extrude(g, z_bottom, height)
            if m is not None:
                meshes.append(m)
    if not meshes:
        return None
    return trimesh.util.concatenate(meshes) if len(meshes) > 1 else meshes[0]

def create_part_meshes(item: dict, idx: int, need_mark: bool, cfg: dict) -> tuple:
    p = item["poly"]
    ins_p = item["ins_poly"]
    offset = cfg["offset"]
    floor_h = cfg["floor_h"]
    rim_h = cfg["rim_h"]
    step = cfg["step"]
    ins_h = cfg["ins_h"]
    hole_d = cfg["hole_d"]
    mark_depth = cfg["mark_depth"]
    mark_h = cfg["mark_h"]

    p_out = orient(p.buffer(offset, join_style=2).buffer(0), sign=1.0)
    p_in  = orient(p.buffer(-offset, join_style=2).buffer(0), sign=1.0)

    if item["holes"]:
        drill_2d = unary_union([Point(hx, hy).buffer(hole_d / 2.0, resolution=24) for hx, hy in item["holes"]])
        p_out = p_out.difference(drill_2d)
        ins_p = ins_p.difference(drill_2d)

    num_2d = None
    if need_mark and mark_depth > 0.01:
        scale = mark_h / 2.0
        box_w = scale * 1.45 + scale
        center_pt = find_safe_stamp_center(ins_p, box_w, mark_h, margin=2.8)
        if center_pt:
            cx, cy = center_pt
            num_2d = make_number_2d(f"{idx:02d}", cx, cy, mark_h)

    base_layers = []
    if floor_h > 0:
        if num_2d and floor_h > mark_depth + 0.2:
            m_f1 = extrude_layer(p_out, 0.0, floor_h - mark_depth)
            m_f2 = extrude_layer(p_out.difference(num_2d), floor_h - mark_depth, mark_depth)
            if m_f1: base_layers.append(m_f1)
            if m_f2: base_layers.append(m_f2)
        else:
            m_f = extrude_layer(p_out, 0.0, floor_h)
            if m_f: base_layers.append(m_f)

    m_w1 = extrude_layer(p_out.difference(p_in), floor_h, rim_h - step)
    if m_w1: base_layers.append(m_w1)

    m_w2 = extrude_layer(p_out.difference(p), floor_h + rim_h - step, step)
    if m_w2: base_layers.append(m_w2)

    base_mesh = trimesh.util.concatenate(base_layers)

    ins_layers = []
    if num_2d and ins_h > mark_depth + 0.2:
        m_i1 = extrude_layer(ins_p, 0.0, ins_h - mark_depth)
        m_i2 = extrude_layer(ins_p.difference(num_2d), ins_h - mark_depth, mark_depth)
        if m_i1: ins_layers.append(m_i1)
        if m_i2: ins_layers.append(m_i2)
    else:
        m_i = extrude_layer(ins_p, 0.0, ins_h)
        if m_i: ins_layers.append(m_i)

    ins_mesh = trimesh.util.concatenate(ins_layers)
    return base_mesh, ins_mesh



                    # === БЛОК 5: РАСКЛАДКА ПО СТОЛАМ С УЧЕТОМ ДИАГОНАЛИ И ЭКСПОРТ .3MF ===
def fit_poly_angle(poly: Polygon, plate_size: float) -> tuple[float, Polygon]:
    """Подбирает угол поворота (шаг 2°), чтобы деталь вписалась в квадрат стола plate_size."""
    minx, miny, maxx, maxy = poly.bounds
    if (maxx - minx) <= plate_size and (maxy - miny) <= plate_size:
        return 0.0, poly

    best_angle = 0.0
    best_poly = poly
    best_dim = max(maxx - minx, maxy - miny)

    for angle in range(2, 180, 2):
        cand = rotate(poly, angle, origin='center', use_radians=False)
        cx1, cy1, cx2, cy2 = cand.bounds
        w, h = cx2 - cx1, cy2 - cy1
        if w <= plate_size and h <= plate_size:
            return float(angle), cand
        if max(w, h) < best_dim:
            best_dim = max(w, h)
            best_angle = float(angle)
            best_poly = cand

    return best_angle, best_poly

def pack_and_save_3mf(built_parts: list[dict], plate_size: float, target_3mf: str, prefix: str = ""):
    """Раскладывает черные основы в нижний ряд столов, белые вставки — выше (+50 мм) и сохраняет .3mf."""
    scene = trimesh.Scene()
    plate_gap = 40.0
    part_gap = 8.0

    # 1. Раскладка черных основ
    p_idx, cx, cy, row_h, max_black_y = 0, 0.0, 0.0, 0.0, 0.0
    for part in built_parts:
        ang, rot_p = fit_poly_angle(part["poly_ref"], plate_size)
        x1, y1, x2, y2 = rot_p.bounds
        w, h = x2 - x1, y2 - y1

        if cx > 0 and (cx + w) > plate_size:
            cx = 0.0; cy += row_h + part_gap; row_h = 0.0
        if cy > 0 and (cy + h) > plate_size:
            p_idx += 1; cx = 0.0; cy = 0.0; row_h = 0.0

        m = part["base_mesh"].copy()
        if ang != 0.0:
            c2d = part["poly_ref"].centroid
            m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(ang), [0, 0, 1], [c2d.x, c2d.y, 0]))

        bmin, bmax = m.bounds[0], m.bounds[1]
        m.apply_translation([
            p_idx * (plate_size + plate_gap) + cx - bmin[0],
            cy - bmin[1],
            -bmin[2]
        ])
        max_black_y = max(max_black_y, m.bounds[1][1])
        cx += w + part_gap
        row_h = max(row_h, h)

        name = f"{prefix}Part_{part['idx']:02d}_Black_Base"
        scene.add_geometry(m, node_name=name, geom_name=name)

    # 2. Раскладка белых вставок выше самого верхнего края основ (+50 мм)
    start_y = max_black_y + 50.0
    p_idx, cx, cy, row_h = 0, 0.0, 0.0, 0.0
    for part in built_parts:
        ang, rot_p = fit_poly_angle(part["poly_ref"], plate_size)
        x1, y1, x2, y2 = rot_p.bounds
        w, h = x2 - x1, y2 - y1

        if cx > 0 and (cx + w) > plate_size:
            cx = 0.0; cy += row_h + part_gap; row_h = 0.0
        if cy > 0 and (cy + h) > plate_size:
            p_idx += 1; cx = 0.0; cy = 0.0; row_h = 0.0

        m = part["ins_mesh"].copy()
        if ang != 0.0:
            c2d = part["poly_ref"].centroid
            m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(ang), [0, 0, 1], [c2d.x, c2d.y, 0]))

        bmin = m.bounds[0]
        m.apply_translation([
            p_idx * (plate_size + plate_gap) + cx - bmin[0],
            start_y + cy - bmin[1],
            -bmin[2]
        ])
        cx += w + part_gap
        row_h = max(row_h, h)

        name = f"{prefix}Part_{part['idx']:02d}_White_Insert"
        scene.add_geometry(m, node_name=name, geom_name=name)

    scene.export(target_3mf)


                       # === БЛОК 6: ГЛАВНЫЙ КОНВЕЙЕР, БЕЗОПАСНЫЙ ЗАПУСК СЛАЙСЕРОВ И ТОЧКА ВХОДА ===
def launch_slicer(exe_path: str, file_path: str):
    """Запускает слайсер как полностью независимый процесс, не блокирующий папку _MEI PyInstaller."""
    if os.path.exists(exe_path):
        DETACHED_PROCESS = 0x00000008
        CREATE_NEW_PROCESS_GROUP = 0x00000200
        subprocess.Popen(
            [exe_path, file_path],
            creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
            close_fds=True,
            cwd=os.path.dirname(exe_path)
        )
    else:
        write_log(f"Слайсер не найден по пути: {exe_path}")

def build_and_export(cfg: dict):
    """Основной процесс обработки: сортировка букв, построение 3D, расчет веса и вызов слайсеров."""
    polys = load_polygons_from_dxf(cfg["dxf"])
    offset = cfg["offset"]
    gap = cfg["gap"]
    hole_d = cfg["hole_d"]
    bambu_pl = cfg["bambu_pl"]
    ender_pl = cfg["ender_pl"]

    # 1. Привязываем верхние диакритические знаки (галочка Й, точки Ё) к основным буквам
    items = []
    for p in polys:
        x1, y1, x2, y2 = p.bounds
        items.append({
            "poly": p, "xmin": x1, "xmax": x2, "ymin": y1, "ymax": y2,
            "xc": (x1 + x2) / 2.0, "yc": (y1 + y2) / 2.0,
            "h": y2 - y1, "area": p.area, "diacritics": [], "holes": []
        })

    items.sort(key=lambda x: x["area"], reverse=True)
    main_items = []
    for it in items:
        attached = False
        for par in main_items:
            if (it["area"] < par["area"] * 0.35 and
                par["xmin"] <= it["xc"] <= par["xmax"] and
                0 < (it["ymin"] - par["ymax"]) < par["h"] * 0.5):
                par["diacritics"].append(it)
                attached = True
                break
        if not attached:
            main_items.append(it)

    # 2. Разбиваем на текстовые строки и расставляем отверстия по цепочке слева направо
    avg_h = sum(it["h"] for it in main_items) / len(main_items)
    main_items.sort(key=lambda it: it["yc"], reverse=True)
    rows = []
    for it in main_items:
        placed = False
        for r in rows:
            ref = next(iter(r))
            if abs(it["yc"] - ref["yc"]) < avg_h * 0.5:
                r.append(it)
                placed = True
                break
        if not placed:
            rows.append([it])

    ordered_items = []
    for r in rows:
        r.sort(key=lambda it: it["xc"])
        n = len(r)
        for idx, it in enumerate(r):
            ins_p = it["poly"].buffer(-(offset + gap), join_style=2)
            it["ins_poly"] = ins_p if not ins_p.is_empty else it["poly"].buffer(-0.2)

            for d in it["diacritics"]:
                d_ins = d["poly"].buffer(-(offset + gap), join_style=2)
                d["ins_poly"] = d_ins if not d_ins.is_empty else d["poly"].buffer(-0.2)

            if hole_d > 0:
                if n == 1:
                    rep = it["ins_poly"].representative_point()
                    it["holes"].append((rep.x, rep.y))
                else:
                    if idx > 0:
                        nb_ins = r[idx - 1]["poly"].buffer(-(offset + gap), join_style=2)
                        it["holes"].append(get_hole_near_neighbor(it["ins_poly"], nb_ins, hole_d))
                    if idx < n - 1:
                        nb_ins = r[idx + 1]["poly"].buffer(-(offset + gap), join_style=2)
                        it["holes"].append(get_hole_near_neighbor(it["ins_poly"], nb_ins, hole_d))

                for d in it["diacritics"]:
                    d["holes"].append(get_hole_near_neighbor(d["ins_poly"], it["ins_poly"], hole_d))
                    it["holes"].append(get_hole_near_neighbor(it["ins_poly"], d["ins_poly"], hole_d))

            ordered_items.append(it)
            ordered_items.extend(it["diacritics"])

    # 3. Генерируем 3D-детали и суммируем объемы
    need_mark = True if cfg["mark"] == "ALWAYS" else (
        is_logo_elements([it["poly"] for it in ordered_items]) if cfg["mark"] == "AUTO" else False
    )

    built_parts = []
    vol_black_mm3, vol_white_mm3 = 0.0, 0.0
    for idx, it in enumerate(ordered_items, start=1):
        b_mesh, i_mesh = create_part_meshes(it, idx, need_mark, cfg)
        vol_black_mm3 += abs(b_mesh.volume)
        vol_white_mm3 += abs(i_mesh.volume)
        built_parts.append({
            "idx": idx,
            "poly_ref": it["poly"].buffer(offset, join_style=2),
            "base_mesh": b_mesh,
            "ins_mesh": i_mesh
        })

    # 4. Проверяем вместимость на стол Bambu (с учетом диагонали) и сохраняем файлы
    is_oversized = False
    for p in built_parts:
        _, rot_p = fit_poly_angle(p["poly_ref"], bambu_pl)
        x1, y1, x2, y2 = rot_p.bounds
        if (x2 - x1) > bambu_pl or (y2 - y1) > bambu_pl:
            is_oversized = True
            break

    out_3mf = cfg["out_3mf"]
    base_no_ext, _ = os.path.splitext(out_3mf)
    slicer_mode = cfg["slicer"]

    if slicer_mode == "AUTO":
        if is_oversized:
            b_file, e_file = f"{base_no_ext}_Bambu256.3mf", f"{base_no_ext}_Ender400.3mf"
            pack_and_save_3mf(built_parts, bambu_pl, b_file, "B_")
            pack_and_save_3mf(built_parts, ender_pl, e_file, "E_")
            launch_slicer(BAMBU_PATH, b_file)
            launch_slicer(ORCA_PATH, e_file)
        else:
            pack_and_save_3mf(built_parts, bambu_pl, out_3mf)
            launch_slicer(BAMBU_PATH, out_3mf)
    elif slicer_mode == "BAMBU":
        pack_and_save_3mf(built_parts, bambu_pl, out_3mf)
        launch_slicer(BAMBU_PATH, out_3mf)
    elif slicer_mode == "ORCA":
        pack_and_save_3mf(built_parts, ender_pl, out_3mf)
        launch_slicer(ORCA_PATH, out_3mf)
    else:
        pack_and_save_3mf(built_parts, ender_pl if is_oversized else bambu_pl, out_3mf)

    # 5. Расчет веса PETG и вывод итогового окна
    w_black = (vol_black_mm3 / 1000.0) * cfg["density"] * cfg["coeff"]
    w_white = (vol_white_mm3 / 1000.0) * cfg["density"] * cfg["coeff"]
    mark_status = "ДА (определен логотип)" if need_mark else "НЕТ (текстовая строка)"

    report = (
        f"Модели успешно созданы ({len(built_parts)} шт.)!\n"
        f"Маркировка номерами: {mark_status}\n\n"
        f"Расчетный вес пластика PETG:\n"
        f"• Черный PETG (основа): {w_black:.1f} г\n"
        f"• Белый PETG (вставки): {w_white:.1f} г\n"
        f"-------------------------------------\n"
        f"• ИТОГО общий вес: {w_black + w_white:.1f} г"
    )
    write_log(report)
    ctypes.windll.user32.MessageBoxW(0, report, "Расчет веса 3D-букв (PETG)", 0x40 | 0x40000)

if __name__ == "__main__":
    try:
        if os.path.exists(LOG_FILE):
            os.remove(LOG_FILE)
        write_log("Запуск LettersEngine.exe...")

        cfg = {
            "dxf":        os.environ.get("COREL_DXF_PATH", ""),
            "out_3mf":    os.environ.get("COREL_OUT_3MF", ""),
            "slicer":     os.environ.get("COREL_SLICER", "AUTO"),
            "mark":       os.environ.get("COREL_MARK", "AUTO"),
            "rim_h":      float(os.environ.get("COREL_RIM_H", "60.0")),
            "floor_h":    float(os.environ.get("COREL_FLOOR_H", "1.6")),
            "offset":     float(os.environ.get("COREL_OFFSET", "0.8")),
            "step":       float(os.environ.get("COREL_STEP", "3.0")),
            "gap":        float(os.environ.get("COREL_GAP", "0.5")),
            "ins_h":      float(os.environ.get("COREL_INS_H", "1.0")),
            "hole_d":     float(os.environ.get("COREL_HOLE_D", "4.0")),
            "mark_depth": float(os.environ.get("COREL_MARK_DEPTH", "0.2")),
            "mark_h":     float(os.environ.get("COREL_MARK_H", "6.0")),
            "bambu_pl":   float(os.environ.get("COREL_BAMBU_PL", "245.0")),
            "ender_pl":   float(os.environ.get("COREL_ENDER_PL", "390.0")),
            "density":    float(os.environ.get("COREL_DENSITY", "1.27")),
            "coeff":      float(os.environ.get("COREL_COEFF", "1.02")),
        }

        if cfg["dxf"] and os.path.exists(cfg["dxf"]) and cfg["out_3mf"]:
            build_and_export(cfg)
        else:
            write_log("Ошибка: Не передан путь к DXF или выходному 3MF.")
    except Exception:
        err = traceback.format_exc()
        write_log(f"ОШИБКА:\n{err}")
        ctypes.windll.user32.MessageBoxW(0, f"Ошибка генерации:\n{err}", "LettersEngine Error", 0x10 | 0x40000)

