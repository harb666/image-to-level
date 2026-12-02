"""Stage 3 primitive library: closed, low-poly, game-ready meshes (local space, base at y=0, centred on x/z).
All return trimesh.Trimesh; every solid is closed (no open backs). Sizes are o["size"] = [w (x), h (y), d (z)].

  box + "bevel": m      chamfered box (edges catch light, silhouette less "primitive")
  railing               posts every ~1.5 m + top & mid rail along x (w = length, h = height, d = thickness)
  ibeam                 I-section girder along x
  rock                  seeded jittered boulder filling the size box ("seed")
  cliff                 jagged rock wall along x, thick base, closed
  arch                  gateway/tunnel along z: two piers + lintel, opening = "opening" fraction of w (passable)
  pipe_elbow            90° bend of radius w/2 tube (h = bend radius), capped ends
  vent                  box with horizontal louvre slats on the +z face
  tank                  vertical cylinder with domed top
  machinery             seeded cluster of boxes/cylinders filling the size box ("seed")
  hip_roof              four-sided roof (hips at "pitch", default 45°); "overhang" m beyond the size box   (Stage 7)
  round_arch            gateway along z with a semicircular opening ("opening" fraction of w); passable    (Stage 7)
  battlement            ring of merlons round a w x d top (h = merlon height, "thickness")                  (Stage 7)
  wedge                 buttress / sloped block: full height at -z, 0 at +z                                  (Stage 7)
  stream                liquid leaving an outlet: origin = outlet centre, local +z = outlet direction; gravity arc
                        down to y = -size[1] (drop incl. submersion); "section" circle | rect | sheet, size[0] = outlet
                        width (diameter), size[2] = section depth; "speed" m/s, "pitch" deg (-90 = vertical drain),
                        "inset" m started inside the opening (covers the mouth). Closed, few triangles.      (Stage 8)
  channel               open U trough along local z (rectangular drain / spillway lip): floor + two side walls (Stage 8)
  berm                  earth cover over a tunnel: top from "heights" grid ("xs", "zs"), flat base (Stage 9)
  rock_arch             natural stone arch along x (span w, top h, depth d), flared buried legs (Stage 9)
  cave                  rock mass with a walk-in cave on its +z face, flat floor at y=0, closed back (Stage 9)
  overhang              rock shelf with a lip jutting forward (+z) over a recess (Stage 9)
  frustum               tapered block, full footprint on top, "bottom_scale" at the base; rect or n-gon (Stage 9)
"""
import math
import numpy as np, trimesh
from trimesh.transformations import rotation_matrix


def bevel_box(w, h, d, b):
    """Chamfered box: convex hull of each corner pushed in by b along its three axes (44 triangles)."""
    b = max(0.0, min(b, 0.4 * min(w, h, d)))
    if b <= 1e-4:
        m = trimesh.creation.box([w, h, d]); m.apply_translation([0, h / 2, 0]); return m
    pts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                cx, cy, cz = sx * w / 2, sy * h / 2, sz * d / 2
                pts += [[cx - sx * b, cy, cz], [cx, cy - sy * b, cz], [cx, cy, cz - sz * b]]
    m = trimesh.convex.convex_hull(np.array(pts)); m.apply_translation([0, h / 2, 0]); return m


def _box(w, h, d, x=0, y=0, z=0, b=0):
    m = bevel_box(w, h, d, b); m.apply_translation([x, y, z]); return m


def _cyl(r, h, x=0, y=0, z=0, sections=10, axis="y"):
    c = trimesh.creation.cylinder(radius=r, height=h, sections=sections)
    if axis == "y": c.apply_transform(rotation_matrix(-np.pi / 2, [1, 0, 0])); c.apply_translation([x, y + h / 2, z])
    elif axis == "x": c.apply_transform(rotation_matrix(np.pi / 2, [0, 1, 0])); c.apply_translation([x, y, z])
    return c


def railing(w, h, d, o):
    n = max(2, int(round(w / o.get("post_spacing", 1.5))) + 1); t = max(d, 0.05)
    parts = [_box(t, h, t, -w / 2 + i * w / (n - 1) * (1 - 1e-3) + t / 2 * (1 if i == 0 else -1 if i == n - 1 else 0)) for i in range(n)]
    parts += [_box(w, t * 1.2, t * 1.4, y=h - t * 1.2), _box(w, t * 0.8, t, y=h * 0.5)]
    return trimesh.util.concatenate(parts)


def rail_posts(points, spacing=1.6):
    """Post base points along a railing polyline (local coords, each ON its supporting surface): every vertex
    (corners, slope changes) plus evenly spaced posts between them (<= spacing apart, measured in plan)."""
    P = np.asarray(points, float); out = [P[0]]
    for a, b in zip(P[:-1], P[1:]):
        n = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[2] - a[2]) / spacing - 1e-6)))
        out += [a + (b - a) * k / n for k in range(1, n + 1)]
    return np.array(out)


def _beam(a, b, t, h):
    """Box of cross-section t (wide) x h (tall) from point a to point b, kept upright (no roll) on slopes."""
    a, b = np.asarray(a, float), np.asarray(b, float); v = b - a; L = np.linalg.norm(v)
    if L < 1e-6: return None
    m = trimesh.creation.box([t, h, L]); f = v / L; s = np.cross([0, 1, 0], f)
    s = s / np.linalg.norm(s) if np.linalg.norm(s) > 1e-6 else np.array([1.0, 0, 0]); u = np.cross(f, s)
    T = np.eye(4); T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = s, u, f, (a + b) / 2; m.apply_transform(T); return m


def rail_run(w, h, d, o):
    """Engineered safety railing along a polyline that follows the walking surface (flat, sloped, cornered).
    o["points"]: base points in the object's local frame, each ON the supporting surface. Posts stay vertical and
    are sunk 2 cm into the floor; top rail, mid rail and kick plate follow the slope continuously and meet at the
    corner posts (extended by half a post: closed joints). size = [length, height, post thickness]."""
    P = np.asarray(o.get("points") or [[-w / 2, 0, 0], [w / 2, 0, 0]], float); t = max(d, 0.05); posts = rail_posts(P, o.get("post_spacing", 1.6)); parts = []
    for p in posts: parts.append(_box(t, h + 0.02, t, p[0], p[1] - 0.02, p[2]))
    for a, b in zip(P[:-1], P[1:]):
        f = (b - a) / max(np.linalg.norm(b - a), 1e-6) * t / 2  # half-post overlap at each end: no gaps at corners
        for dy, th, tw in ((h - 0.045, 0.09, t * 1.3), (h * 0.5, 0.06, t * 0.8)):
            parts.append(_beam(a - f + [0, dy, 0], b + f + [0, dy, 0], tw, th))
        if o.get("kick", True): parts.append(_beam(a + [0, 0.11, 0], b + [0, 0.11, 0], t * 0.45, 0.14))
    return trimesh.util.concatenate([p for p in parts if p is not None])


def ibeam(w, h, d, o):
    f = max(h * 0.12, 0.04); web = max(d * 0.18, 0.03)
    return trimesh.util.concatenate([_box(w, f, d), _box(w, f, d, y=h - f), _box(w, h - 2 * f, web, y=f)])


def rock(w, h, d, o):
    rng = np.random.default_rng(int(o.get("seed", 1)))
    m = trimesh.creation.icosphere(subdivisions=1, radius=1.0)
    v = m.vertices * rng.uniform(0.72, 1.12, (len(m.vertices), 1))
    v[:, 1] = np.where(v[:, 1] < -0.3, -0.3 + (v[:, 1] + 0.3) * 0.2, v[:, 1])  # flatter buried base (order kept: no folds)
    v = (v - v.min(0)) / np.ptp(v, 0) * [w, h * 1.08, d] - [w / 2, h * 0.08, d / 2]
    return trimesh.convex.convex_hull(v) if o.get("convex", False) else trimesh.Trimesh(v, m.faces, process=True)


def cliff(w, h, d, o):
    """Rock wall along x: jagged top profile and front face, flat buried base/back, closed."""
    rng = np.random.default_rng(int(o.get("seed", 2))); n = max(4, int(w / o.get("step", 3.0)))
    xs = np.linspace(-w / 2, w / 2, n + 1); top = h * rng.uniform(0.7, 1.0, n + 1); top[[0, -1]] *= 0.85
    fz = d / 2 * rng.uniform(0.75, 1.0, n + 1); mz = d * rng.uniform(0.05, 0.25, n + 1)  # front & mid-front depth
    rows = [np.c_[xs, np.full(n + 1, -1.0), fz],                      # front base (buried)
            np.c_[xs, top * rng.uniform(0.4, 0.6, n + 1), fz * 0.9],  # front ledge
            np.c_[xs, top, mz],                                        # ridge
            np.c_[xs, top * 0.95, np.full(n + 1, -d / 2)],             # back top
            np.c_[xs, np.full(n + 1, -1.0), np.full(n + 1, -d / 2)]]   # back base
    P = np.array(rows); R = len(rows); idx = np.arange(R * (n + 1)).reshape(R, n + 1); f = []
    for r in range(R):  # ring closes back to the front base (bottom face)
        r2 = (r + 1) % R
        for c in range(n):
            a, b_, cc, dd = idx[r, c], idx[r, c + 1], idx[r2, c + 1], idx[r2, c]; f += [[a, cc, b_], [a, dd, cc]]
    ends = [idx[:, 0], idx[:, -1]]
    for k, e in enumerate(ends):  # cap both ends with fans
        for i in range(1, R - 1): f.append([e[0], e[i], e[i + 1]] if k else [e[0], e[i + 1], e[i]])
    m = trimesh.Trimesh(P.reshape(-1, 3), np.array(f), process=True); m.fix_normals(); return m


def arch(w, h, d, o):
    """Gate/tunnel along z. Opening width = opening*w, height = opening_h*h; piers + lintel (+ optional floor)."""
    ow = w * o.get("opening", 0.6); oh = h * o.get("opening_h", 0.75); pw = (w - ow) / 2
    parts = [_box(pw, h, d, -(ow + pw) / 2, b=o.get("bevel", 0)), _box(pw, h, d, (ow + pw) / 2, b=o.get("bevel", 0)),
             _box(ow + 0.02, h - oh, d, y=oh, b=o.get("bevel", 0))]
    return trimesh.util.concatenate(parts)


def pipe_elbow(w, h, d, o):
    """Quarter torus: tube radius w/2, bend radius h; starts along +z at origin, turns to +x. Capped (Stage 186:
    "open": true leaves the ends open - a glass bend things travel through)."""
    r, R, seg, sides = w / 2, max(h, w), int(o.get("segments", 6)), int(o.get("sections", 10))
    ang = np.linspace(0, np.pi / 2, seg + 1); phi = np.linspace(0, 2 * np.pi, sides, endpoint=False); V = []
    for a in ang:
        cx, cz = R - R * np.cos(a), R * np.sin(a); tx, tz = np.sin(a), np.cos(a)  # centre & tangent
        nx, nz = tz, -tx
        for p in phi: V.append([cx + r * np.cos(p) * nx, r * np.sin(p) + r, cz + r * np.cos(p) * nz])
    V = np.array(V); f = []
    for i in range(seg):
        for j in range(sides):
            a, b_, c, dd = i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j
            f += [[a, b_, c], [a, c, dd]]
    if o.get("open"):  # outward normals (the build's double_sided adds the inside)
        m = trimesh.Trimesh(V, np.array(f), process=False); C = np.array([[R - R * np.cos(a), r, R * np.sin(a)] for a in ang])
        k_ = np.arange(len(m.faces)) // (2 * sides); out = np.einsum("ij,ij->i", m.face_normals, m.triangles_center - (C[k_] + C[k_ + 1]) / 2)
        if (out < 0).mean() > 0.5: m.faces = m.faces[:, ::-1]
        return m
    c0 = len(V); c1 = c0 + 1; V = np.vstack([V, V[:sides].mean(0), V[-sides:].mean(0)])
    for j in range(sides):
        f += [[c0, (j + 1) % sides, j], [c1, seg * sides + j, seg * sides + (j + 1) % sides]]
    m = trimesh.Trimesh(V, np.array(f), process=True); m.fix_normals(); return m


def vent(w, h, d, o):
    n = max(3, int(h / 0.18)); parts = [_box(w, h, d * 0.7, z=-d * 0.15)]
    frame = 0.08 * min(w, h)
    parts += [_box(w, frame, d, y=0), _box(w, frame, d, y=h - frame), _box(frame, h, d, -w / 2 + frame / 2), _box(frame, h, d, w / 2 - frame / 2)]
    for i in range(n):
        y = frame + (h - 2 * frame) * (i + 0.5) / n
        s = _box(w - 2 * frame, 0.035, d * 0.35); s.apply_transform(rotation_matrix(np.radians(-30), [1, 0, 0])); s.apply_translation([0, y, d * 0.2])
        parts.append(s)
    return trimesh.util.concatenate(parts)


def tank(w, h, d, o):
    r = min(w, d) / 2; body = _cyl(r, h - r * 0.5, sections=int(o.get("sections", 12)))
    dome = trimesh.creation.icosphere(subdivisions=1, radius=r); dome.vertices[:, 1] = np.maximum(dome.vertices[:, 1], 0) * 0.5
    dome.apply_translation([0, h - r * 0.5, 0])
    ring = _cyl(r * 1.05, 0.15 * r, y=h * 0.3, sections=int(o.get("sections", 12)))
    return trimesh.util.concatenate([body, trimesh.convex.convex_hull(dome.vertices), ring])


def machinery(w, h, d, o):
    rng = np.random.default_rng(int(o.get("seed", 3))); parts = [_box(w, h * 0.45, d, b=0.05 * min(w, d))]
    for i in range(int(rng.integers(2, 4))):
        bw, bd = w * rng.uniform(0.25, 0.45), d * rng.uniform(0.3, 0.6); bh = h * rng.uniform(0.3, 0.55)
        parts.append(_box(bw, bh, bd, rng.uniform(-1, 1) * (w - bw) / 2, h * 0.45, rng.uniform(-1, 1) * (d - bd) / 2, b=0.04 * bw))
    r = min(w, d) * 0.12; parts.append(_cyl(r, h * 0.55, rng.uniform(-0.3, 0.3) * w, h * 0.45, rng.uniform(-0.3, 0.3) * d))
    return trimesh.util.concatenate(parts)


def hip_roof(w, h, d, o):
    """Hip roof over w x d (+ overhang): ridge along the longer side, 4 sloped faces. Closed (flat underside)."""
    ov = o.get("overhang", 0.0); w2, d2 = w / 2 + ov, d / 2 + ov
    if w >= d: r = max(0.0, w2 - d2 * o.get("hip", 1.0)); ridge = [[-r, h, 0], [r, h, 0]]
    else: r = max(0.0, d2 - w2 * o.get("hip", 1.0)); ridge = [[0, h, -r], [0, h, r]]
    return trimesh.convex.convex_hull(np.array([[-w2, 0, -d2], [w2, 0, -d2], [w2, 0, d2], [-w2, 0, d2]] + ridge))


def round_arch(w, h, d, o):
    """Gate along z with a round-topped opening: two piers + an arch ring of convex segments (each closed)."""
    ow = w * o.get("opening", 0.55); r = ow / 2; spring = max(0.0, min(h * o.get("opening_h", 0.75) - r, h - r - 0.3))
    pw = (w - ow) / 2; parts = [_box(pw, h, d, -(ow + pw) / 2), _box(pw, h, d, (ow + pw) / 2)]
    n = int(o.get("segments", 8)); top = h

    def outer(a):  # ray from the arch centre at angle a hits the rectangle [-ow/2, ow/2] x [spring, top]
        dx, dy = np.cos(a), np.sin(a); ts = []
        if abs(dx) > 1e-9: ts.append((np.sign(dx) * ow / 2) / dx)
        if dy > 1e-9: ts.append((top - spring) / dy)
        t = min(t for t in ts if t > 0); return [dx * t, spring + dy * t]
    corners = [[ow / 2, top], [-ow / 2, top]]
    for i in range(n):
        a0, a1 = np.pi * i / n, np.pi * (i + 1) / n
        pts = [[r * np.cos(a0), spring + r * np.sin(a0)], [r * np.cos(a1), spring + r * np.sin(a1)], outer(a0), outer(a1)]
        pts += [c for c in corners if np.arctan2(c[1] - spring, c[0]) > a0 + 1e-6 and np.arctan2(c[1] - spring, c[0]) < a1 - 1e-6]
        P = np.array([[x, y, z] for x, y in pts for z in (-d / 2, d / 2)])
        parts.append(trimesh.convex.convex_hull(P))
    return trimesh.util.concatenate(parts)


def battlement(w, h, d, o):
    """Merlons round the top edge of a w x d footprint (outer faces flush with the footprint)."""
    t = o.get("thickness", 0.5); mw = o.get("merlon", 0.8); parts = []
    for L, along_x, off in ((w, True, d / 2 - t / 2), (w, True, -d / 2 + t / 2), (d - 2 * t, False, w / 2 - t / 2), (d - 2 * t, False, -w / 2 + t / 2)):
        n = max(2, int(round(L / (2 * mw))))
        for i in range(n):
            c = -L / 2 + (i + 0.5) * L / n
            parts.append(_box(mw, h, t, c, 0, off) if along_x else _box(t, h, mw, off, 0, c))
    return trimesh.util.concatenate(parts)


def wedge(w, h, d, o):
    return trimesh.convex.convex_hull(np.array([[-w / 2, 0, -d / 2], [w / 2, 0, -d / 2], [-w / 2, 0, d / 2], [w / 2, 0, d / 2], [-w / 2, h, -d / 2], [w / 2, h, -d / 2]]))


def stream_path(h, o, n=None):
    """Centre-line of a stream (outlet at the origin, local +z forward): list of (point, tangent, fraction 0..1).
    Grid sheets (o["grid"], terrain waterfalls): the middle column of the grid."""
    if o.get("grid"):
        G = np.asarray(o["grid"], float); C = G.shape[1]; P = 0.5 * (G[:, (C - 1) // 2] + G[:, C // 2])
        seg = np.diff(P, axis=0); L = np.r_[0, np.cumsum(np.linalg.norm(seg, axis=1))]; T = np.vstack([seg, seg[-1:]])
        T = T / (np.linalg.norm(T, axis=1, keepdims=True) + 1e-9)
        return [(P[i], T[i], L[i] / (L[-1] or 1)) for i in range(len(P))]
    sp = float(o.get("speed", 2.5)); p = np.radians(float(o.get("pitch", 0.0))); g = 9.81; vz, vy = sp * np.cos(p), sp * np.sin(p)
    if abs(vz) < 1e-3:  # vertical: straight column
        t_end = 1.0; pos = lambda t: np.array([0.0, -h * t, 0.0]); tan = lambda t: np.array([0.0, -1.0, 0.0])
    else:
        t_end = (vy + np.sqrt(vy * vy + 2 * g * h)) / g  # y(t) = vy t - g t^2 / 2 = -h
        pos = lambda t: np.array([0.0, vy * t - 0.5 * g * t * t, vz * t]); tan = lambda t: (lambda v: v / np.linalg.norm(v))(np.array([0.0, vy - g * t, vz]))
    n = n or (3 if abs(vz) < 1e-3 else int(o.get("segments", 8)))
    ts = t_end * (np.linspace(0, 1, n + 1) ** 1.3); out = []
    inset = float(o.get("inset", 0.2)); d0 = tan(0.0)
    out.append((-d0 * inset, d0, 0.0))
    for t in ts: out.append((pos(t), tan(t), t / t_end))
    return out


def grid_sheet(G, d, closed=False):
    """Curved liquid sheet from G = (rows, cols, 3) centre surface (row 0 upstream, col 0 = -x side). Default: one
    surface facing out / up (its back faces the cliff and is never seen; 4x fewer triangles than a slab); closed=True:
    slab of thickness d. Own UVs (metadata["uv"], trimesh convention): u across, v down the flow (arc length / 4 m),
    so the liquid texture flows along v everywhere, also over the curved lip."""
    G = np.asarray(G, float); R, C = G.shape[:2]
    du = np.gradient(G, axis=1); dv = np.gradient(G, axis=0); N = np.cross(du, dv); N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-9
    if N[..., 2].mean() + N[..., 1].mean() < 0: N = -N  # front faces downstream / up
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G.mean(1), axis=0), axis=1))]; across = np.linspace(0, 1, C) * np.linalg.norm(G[0, -1] - G[0, 0]) / 4
    U = np.stack(np.meshgrid(across, -arc / 4), -1)  # (R, C, 2): v decreases downstream in trimesh = increases in glTF
    V, UV, F = [], [], []
    def surf(P, uv, flip):
        b = len(V); V.extend(P.reshape(-1, 3)); UV.extend(uv.reshape(-1, 2)); idx = b + np.arange(R * C).reshape(R, C)
        for i in range(R - 1):
            for j in range(C - 1):
                a, b_, c, e = idx[i, j], idx[i, j + 1], idx[i + 1, j + 1], idx[i + 1, j]
                F.extend([[a, e, c], [a, c, b_]] if not flip else [[a, c, e], [a, b_, c]])
        return idx
    if not closed:
        surf(G, U, False); m = trimesh.Trimesh(np.array(V), np.array(F), process=False)
        if np.mean(m.face_normals[:, 1] + m.face_normals[:, 2]) < 0: m.invert()
        m.metadata["uv"] = np.array(UV); return m
    front, back = G + N * d / 2, G - N * d / 2
    surf(front, U, False); surf(back, U, True)
    def strip(A, B, uvA, uvB, flip):  # side / cap strip between two polylines
        b = len(V); n = len(A); V.extend(A); V.extend(B); UV.extend(uvA); UV.extend(uvB)
        for k in range(n - 1):
            a, b_, c, e = b + k, b + k + 1, b + n + k + 1, b + n + k
            F.extend([[a, c, b_], [a, e, c]] if not flip else [[a, b_, c], [a, c, e]])
    strip(front[:, 0], back[:, 0], U[:, 0], U[:, 0], False); strip(front[:, -1], back[:, -1], U[:, -1], U[:, -1], True)
    strip(front[0], back[0], U[0], U[0], True); strip(front[-1], back[-1], U[-1], U[-1], False)
    m = trimesh.Trimesh(np.array(V), np.array(F), process=False)
    if m.volume < 0: m.invert()
    m.metadata["uv"] = np.array(UV); return m


def cut_panel(w, h, cut, seed=0, layout=None):
    """Flat shapes in the panel plane (x across, y up, facing +z; base y = 0) with their own UVs 0..1 (trimesh v up):
    "pennant": banner with a swallowtail V-cut at the bottom; layout (h_emblem_rel, v_bands) maps the middle band
      to a fixed-aspect emblem area of the texture so the emblem never stretches whatever the banner's aspect.
    "drip": liquid running down a wall: a band along the top edge with 2-4 tongues of random length.
    "ragged": worn wall plate - the rectangle with irregularly eaten-away edges (Stage 29).
    "blob": irregular puddle (in the panel plane; lay it flat with rotation [-90, yaw, 0]).
    "sleeve" / "sleeve<n>": inward-facing open cylinder (24 / n sides) + bottom disc (bottomless-shaft darkness, atlas cell "void").
    "rect": the plain rectangle, u across / v = y / h (an atlas cell on a panel of a material that cuts its panels)."""
    rng = np.random.default_rng(seed); P, T = [], []
    if cut == "pennant":
        ea, (b0, b1), at = (tuple(layout) + (None,))[:3] if layout else (1.3, (0.2, 0.8), None); notch = min(0.9 * w, 0.18 * h)
        lo, hi = notch + 0.05 * h, h - min(0.35 * w, 0.1 * h)  # emblem band: w x ea*w when the banner is long enough (else squashed)
        if at is None: y2 = hi; y1 = max(y2 - w * ea, lo)  # near the top
        else: he = min(w * ea, hi - lo); yc = float(np.clip(at * h, lo + he / 2, hi - he / 2)); y1, y2 = yc - he / 2, yc + he / 2  # centred at at*h
        vb = lambda y: np.interp(y, [0, y1, y2, h], [0, b0, b1, 1])
        pts = [(-w / 2, 0), (0, notch), (w / 2, 0), (w / 2, y1), (-w / 2, y1), (w / 2, y2), (-w / 2, y2), (w / 2, h), (-w / 2, h)]
        P = [(x, y) for x, y in pts]; T = [[0, 1, 4], [1, 3, 4], [1, 2, 3], [4, 3, 5], [4, 5, 6], [6, 5, 7], [6, 7, 8]]
        uv = [((x + w / 2) / w, vb(y)) for x, y in P]
    elif cut == "ragged":  # Stage 29 worn wall plate: rectangle eaten away irregularly at every edge (fan from the centre)
        amp = min(0.9, 0.18 * min(w, h)); n = max(24, int(2 * (w + h) / 0.45)); ph = rng.uniform(0, 6.283, 6)
        t = np.linspace(0, 1, n, endpoint=False); per = 2 * (w + h); d = t * per; Q = []
        for di in d:  # walk the perimeter: bottom, right, top, left
            if di < w: q = (-w / 2 + di, 0.0, 0, 1)
            elif di < w + h: q = (w / 2, di - w, -1, 0)
            elif di < 2 * w + h: q = (w / 2 - (di - w - h), h, 0, -1)
            else: q = (-w / 2, h - (di - 2 * w - h), 1, 0)
            Q.append(q)
        k = np.arange(n) / n * 6.283
        bite = (0.5 + 0.25 * np.sin(3 * k + ph[0]) + 0.15 * np.sin(7 * k + ph[1]) + 0.1 * np.sin(17 * k + ph[2])) * amp
        bite = np.clip(bite + rng.uniform(-0.12, 0.12, n) * amp, 0.05 * amp, amp)
        P = [(0.0, h / 2)] + [(qx + nx * b, qy + ny * b) for (qx, qy, nx, ny), b in zip(Q, bite)]
        T = [[0, 1 + i, 1 + (i + 1) % n] for i in range(n)]
        uv = [((x + w / 2) / w, y / h) for x, y in P]
    elif cut == "drip":
        band = min(0.3 * h, 0.5); n = int(rng.integers(2, 5)); xs = np.sort(rng.uniform(-w / 2 + 0.1, w / 2 - 0.1, n))
        tw = np.minimum(w / (n + 0.5), 0.42) * rng.uniform(0.55, 1.0, n); L = (h - band) * rng.uniform(0.25, 1.0, n); L[int(rng.integers(n))] = h - band  # one runs the full length
        P = [(-w / 2, h - band), (w / 2, h - band), (w / 2, h), (-w / 2, h)]; T = [[0, 1, 2], [0, 2, 3]]
        for x, t_, l in zip(xs, tw, L):  # tongue swelling into a drop with a pointed tip (3 triangles)
            x0, x1 = max(-w / 2, x - t_ / 2), min(w / 2, x + t_ / 2); c = (x0 + x1) / 2; hw = (x1 - x0) / 2
            yt = h - band + 0.01; yd = max(t_ * 0.9, yt - l + t_ * 0.9); k = len(P)
            P += [(x0, yt), (x1, yt), (c + hw * 1.25, yd), (c - hw * 1.25, yd), (c, max(0.0, yd - t_ * 0.9))]
            T += [[k, k + 3, k + 2], [k, k + 2, k + 1], [k + 3, k + 4, k + 2]]
        uv = [((x + w / 2) / w, y / h) for x, y in P]
    elif cut == "blob":
        n = 12; a = np.linspace(0, 2 * np.pi, n, endpoint=False) + rng.uniform(0, 0.4); r = 0.5 * (0.7 + 0.3 * rng.random(n))
        r = 0.5 * r + 0.25 * (np.roll(r, 1) + np.roll(r, -1))  # soften
        P = [(0.0, h / 2)] + [(w * rr * np.cos(q), h / 2 + h * rr * np.sin(q)) for q, rr in zip(a, r)]
        T = [[0, 1 + i, 1 + (i + 1) % n] for i in range(n)]
        uv = [((x + w / 2) / w, y / h) for x, y in P]
    elif cut == "rect":  # Stage 77: e.g. "void" fade panels in the accent material (whose panels are banners otherwise)
        m = trimesh.Trimesh([[-w / 2, 0, 0], [w / 2, 0, 0], [w / 2, h, 0], [-w / 2, h, 0]], [[0, 1, 2], [0, 2, 3]], process=False)
        m.metadata["uv"] = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float); return m
    elif cut.startswith("sleeve"):  # open cylinder (diameter w, height h) seen from INSIDE + bottom disc; u fixed at 0.5, v = y / h ("sleeve12": 12 sides)
        n = int(cut[6:] or 24); a = np.linspace(0, 2 * np.pi, n, endpoint=False); r = w / 2; ca, sa = np.cos(a), np.sin(a)
        V = np.r_[np.c_[r * ca, np.zeros(n), r * sa], np.c_[r * ca, np.full(n, h), r * sa], [[0, 0, 0]], np.c_[r * ca, np.zeros(n), r * sa]]; F = []
        for i in range(n):  # wall faces the axis; the disc has its own rim vertices (flat normal, no shading from the wall)
            j = (i + 1) % n; F += [[i, j, n + j], [i, n + j, n + i], [2 * n, 2 * n + 1 + j, 2 * n + 1 + i]]
        m = trimesh.Trimesh(V, np.array(F), process=False)
        m.metadata["uv"] = np.c_[np.full(len(V), 0.5), V[:, 1] / h]; return m
    else: raise ValueError(cut)
    m = trimesh.Trimesh(np.c_[np.array(P), np.zeros(len(P))], np.array(T), process=False)
    flip = m.face_normals[:, 2] < 0
    if flip.any(): f = m.faces.copy(); f[flip] = f[flip][:, ::-1]; m = trimesh.Trimesh(m.vertices, f, process=False)
    m.metadata["uv"] = np.array(uv, float); return m


def stream(w, h, d, o):
    if o.get("grid"): return grid_sheet(o["grid"], d, o.get("closed", False))
    sec = o.get("section", "circle"); sides = int(o.get("sides", 10)) if sec == "circle" else 4
    widen, thin = float(o.get("widen", 0.2)), float(o.get("thin", 0.35)); V, rings = [], []
    for P, T, f in stream_path(h, o):
        S = np.array([1.0, 0.0, 0.0]); N = np.cross(T, S); N /= np.linalg.norm(N) or 1
        a, b = (w / 2) * (1 + widen * f), (d / 2) * (1 - thin * f)
        if sec == "circle": ang = np.linspace(0, 2 * np.pi, sides, endpoint=False); pts = [P + S * a * np.cos(q) + N * b * np.sin(q) for q in ang]
        else: pts = [P + S * sx * a + N * sy * b for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        rings.append(len(V)); V += pts
    f = []; k = sides
    for i in range(len(rings) - 1):
        for j in range(k):
            a0, a1, b0, b1 = rings[i] + j, rings[i] + (j + 1) % k, rings[i + 1] + j, rings[i + 1] + (j + 1) % k
            f += [[a0, b0, b1], [a0, b1, a1]]
    c0 = len(V); V.append(np.mean(V[rings[0]:rings[0] + k], 0)); c1 = len(V); V.append(np.mean(V[rings[-1]:rings[-1] + k], 0))
    for j in range(k):
        f += [[c0, rings[0] + (j + 1) % k, rings[0] + j], [c1, rings[-1] + j, rings[-1] + (j + 1) % k]]
    m = trimesh.Trimesh(np.array(V), np.array(f), process=True); m.fix_normals(); return m


def channel(w, h, d, o):
    t = float(o.get("wall", 0.2))
    return trimesh.util.concatenate([_box(w, t, d), _box(t, h, d, -w / 2 + t / 2), _box(t, h, d, w / 2 - t / 2)])


def berm(w, h, d, o):
    """Earth/rock cover over a tunnel (Stage 9): top surface from o["heights"] (rows along z, cols along x at o["xs"],
    o["zs"]), flat base at y=0, closed sides."""
    H = np.asarray(o.get("heights", np.full((3, 3), h)), float); nl, nw = H.shape  # flat cover of height h by default
    xs = np.asarray(o.get("xs", np.linspace(-w / 2, w / 2, nw)), float); zs = np.asarray(o.get("zs", np.linspace(-d / 2, d / 2, nl)), float)
    X, Z = np.meshgrid(xs, zs); top = np.c_[X.ravel(), H.ravel(), Z.ravel()]; bot = top.copy(); bot[:, 1] = 0.0
    V = np.vstack([top, bot]); idx = np.arange(nl * nw).reshape(nl, nw); F = []
    for i in range(nl - 1):
        for j in range(nw - 1):
            a, b, c, d_ = idx[i, j], idx[i, j + 1], idx[i + 1, j + 1], idx[i + 1, j]
            F += [[a, d_, c], [a, c, b], [a + nl * nw, c + nl * nw, d_ + nl * nw], [a + nl * nw, b + nl * nw, c + nl * nw]]
    ring = list(idx[0, :]) + list(idx[1:, -1]) + list(idx[-1, -2::-1]) + list(idx[-2:0:-1, 0])
    for k in range(len(ring)):
        a, b = ring[k], ring[(k + 1) % len(ring)]; F += [[a, b + nl * nw, b], [a, a + nl * nw, b + nl * nw]]
    m = trimesh.Trimesh(V, F, process=True); m.fix_normals(); return m


def _ring_sweep(rings, cap_start=True, cap_end=True):
    """Closed tube through a list of (n,3) rings (same n); fan caps at both ends."""
    R = len(rings); n = len(rings[0]); V = np.vstack(rings); F = []
    for r in range(R - 1):
        for k in range(n):
            a, b, c, d_ = r * n + k, r * n + (k + 1) % n, (r + 1) * n + (k + 1) % n, (r + 1) * n + k; F += [[a, b, c], [a, c, d_]]
    V = list(V)
    for r, on in ((0, cap_start), (R - 1, cap_end)):
        if not on: continue
        ci = len(V); V.append(np.mean(rings[r], 0))
        for k in range(n): F.append([ci, r * n + (k + 1) % n, r * n + k])
    m = trimesh.Trimesh(np.array(V), F, process=True); m.fix_normals(); return m



def strata_rock(w, h, d, o):
    """Stage 193: a layered rock mass (mesa, cliff buttress, sea stack, floating island): "layers" strata stacked from
    y = -1 (buried) to h, each a jittered ring that starts inset and swells outwards, so every layer boundary is a
    ledge (flat -> gets the object's top_material: moss / blossom) or, with "overhang", a lip hanging over the layer
    below. "taper" < 0 widens upwards; "point" pulls the bottom into a spike (islands). Footprint w x d, closed."""
    rng = np.random.default_rng(int(o.get("seed", 4))); n = int(o.get("segments", 11)); L = max(1, int(o.get("layers", 5)))
    taper, over, point = float(o.get("taper", 0.25)), float(o.get("overhang", 0.0)), float(o.get("point", 0.0))
    a = np.linspace(0, 2 * np.pi, n, endpoint=False) + rng.uniform(-0.25, 0.25, n) * (2 * np.pi / n)
    foot = rng.uniform(0.84, 1.0, n)  # one footprint wobble for all layers: reads as one mass
    th = rng.uniform(0.45, 1.6, L); y0 = -1.0 if point <= 0 else 0.0; ys = y0 + np.r_[0, np.cumsum(th) / th.sum()] * (h - y0)
    sc = np.array([1 - taper * (i / max(1, L - 1)) + (over if i == L - 1 and over else 0.0) for i in range(L)]) * rng.uniform(0.92, 1.08, L); sc = sc / sc.max()
    off = np.cumsum(rng.normal(0, 0.035, (L, 2)), 0) * [w, d]; off -= off.mean(0)  # layers drift sideways: no wedding-cake stack
    rings = []
    def ring(y, k, jit, c=(0.0, 0.0)):
        r = foot * k * rng.uniform(1 - jit, 1 + jit, n); return np.c_[c[0] + np.cos(a) * w / 2 * r, np.full(n, y), c[1] + np.sin(a) * d / 2 * r]
    for i in range(L):
        inset = rng.uniform(0.8, 0.95) if i else 1.0; top = ys[i + 1] - (0.0 if i == L - 1 else 0.02 * h / L)
        rings.append(ring(ys[i], sc[i] * inset, 0.05, off[i]))
        rings.append(ring(ys[i] + (top - ys[i]) * rng.uniform(0.35, 0.65), sc[i] * rng.uniform(0.94, 1.04), 0.09, off[i]))  # a crease mid-wall
        rings.append(ring(top, sc[i], 0.07, off[i]))
    top_y = ys[-1]; cap = np.mean(rings[-1], 0); cap[1] = top_y + rng.uniform(0.0, 1.0) * min(0.04 * h, float(o.get("dome_max", 0.25)))
    if point > 0:  # floating island: the underside narrows to a spike point*h below the base
        tip = np.array([rng.uniform(-0.1, 0.1) * w, -point * h, rng.uniform(-0.1, 0.1) * d]); rings.insert(0, ring(-point * h * 0.45, 0.45, 0.08))
    R = len(rings); V = list(np.vstack(rings)); F = []
    for r in range(R - 1):
        for k in range(n):
            a_, b_, c_, d_ = r * n + k, r * n + (k + 1) % n, (r + 1) * n + (k + 1) % n, (r + 1) * n + k; F += [[a_, c_, b_], [a_, d_, c_]]
    ci = len(V); V.append(cap)
    for k in range(n): F.append([ci, (R - 1) * n + k, (R - 1) * n + (k + 1) % n])
    bi = len(V); V.append(tip if point > 0 else np.mean(rings[0], 0))
    for k in range(n): F.append([bi, (k + 1) % n, k])
    m = trimesh.Trimesh(np.array(V), np.array(F), process=True); m.fix_normals(); return m


def valley_floor(w, h, d, o):
    """Stage 193: a valley heightfield, w x d, local y 0 = water level. Gentle noise hills up to h, "basins"
    [[x, z, rx, rz, depth], ...] and "channels" [[[x, z], ...], width, depth] (local metres) carved below 0, so ONE flat
    water plane at y 0 shows organic, linked lakes and rivers; a skirt closes the edges down to -h."""
    from sky import fbm3
    res = float(o.get("res", 6.0)); nx, nz = max(2, int(w / res)), max(2, int(d / res)); sd = int(o.get("seed", 7))
    X, Z = np.meshgrid(np.linspace(-w / 2, w / 2, nx + 1), np.linspace(-d / 2, d / 2, nz + 1))
    Y = 0.4 + h * fbm3(X / 70.0, Z / 70.0, 0.37, sd, 4) ** 1.6
    for bx, bz, rx, rz, dep in o.get("basins", []):
        q = ((X - bx) / rx) ** 2 + ((Z - bz) / rz) ** 2; wob = 0.75 + 0.5 * fbm3(X / 18.0, Z / 18.0, 1.7, sd + 3, 3)
        Y = np.minimum(Y, -dep + (dep + 1.2) * np.clip(q / wob, 0, 1.6) ** 1.5)
    for pts, cw, dep in o.get("channels", []):
        P = np.asarray(pts, float); dist = np.full(X.shape, 1e9)
        for (ax, az), (bx, bz) in zip(P, P[1:]):
            vx, vz = bx - ax, bz - az; t = np.clip(((X - ax) * vx + (Z - az) * vz) / (vx * vx + vz * vz), 0, 1)
            dist = np.minimum(dist, np.hypot(X - ax - t * vx, Z - az - t * vz))
        Y = np.minimum(Y, -dep + (dep + 1.0) * np.clip(dist / (cw / 2), 0, 1.5) ** 2)
    Y[0, :] = Y[-1, :] = Y[:, 0] = Y[:, -1] = -h  # skirt edges
    V = np.c_[X.ravel(), Y.ravel(), Z.ravel()]; idx = np.arange(V.shape[0]).reshape(Y.shape)
    a, b, c, e = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    F = np.r_[np.c_[a, c, b], np.c_[a, e, c]]
    return trimesh.Trimesh(V, F, process=True)


def rock_arch(w, h, d, o):
    """Natural stone arch along x: span w, top at h, depth d; legs flare, buried 1 m; seeded noise."""
    rng = np.random.default_rng(int(o.get("seed", 3))); t = o.get("thickness", max(1.2, h * 0.2)); nr, ns = 16, 8; rings = []
    for i in range(nr):
        u = i / (nr - 1); ang = np.pi * (1 - u)  # left foot -> top -> right foot
        cx, cy = (w / 2 - t * 0.7) * np.cos(ang), (h - t / 2) * np.sin(ang) - (1.0 if i in (0, nr - 1) else 0.0)
        tan = np.array([-np.sin(ang) * (w / 2), np.cos(ang) * h, 0]); tan /= np.linalg.norm(tan); nrm = np.array([-tan[1], tan[0], 0])
        flare = 1 + 0.6 * (1 - np.sin(ang)) ** 2; jit = rng.uniform(0.85, 1.15, ns)
        a = np.linspace(0, 2 * np.pi, ns, endpoint=False)
        ring = np.array([[cx, cy, 0]]) + (np.cos(a) * t / 2 * flare * jit)[:, None] * nrm + (np.sin(a) * d / 2 * flare * jit)[:, None] * np.array([0, 0, 1])
        rings.append(ring)
    return _ring_sweep(rings)


def cave(w, h, d, o):
    """Rock mass with a cave opening on its +z face going back (-z) to a closed end: annular extrusion (outer rock
    shell + inner tunnel with a flat floor at y=0); width w, height h, depth d; "opening" = inner width fraction."""
    from terrain import stitch
    rng = np.random.default_rng(int(o.get("seed", 5))); op = o.get("opening", 0.5); n = 14; rows = 7; a = np.linspace(0, np.pi, n); O, I = [], []
    for i in range(rows):
        z = d / 2 - d * i / (rows - 1); f = 1 - 0.35 * i / (rows - 1); jo = rng.uniform(0.9, 1.1, n); ji = rng.uniform(0.93, 1.07, n)
        arc = np.c_[w / 2 * np.cos(a) * jo, h * np.sin(a) * jo * (0.85 + 0.15 * f), np.full(n, z)]          # +x foot -> top -> -x foot
        O.append(np.vstack([[[w / 2, -1.0, z]], arc[1:-1], [[-w / 2, -1.0, z]]]))                       # closes along the buried base
        I.append(np.c_[w / 2 * op * f * np.cos(a) * ji, 0.02 + h * 0.62 * f * np.sin(a) * ji, np.full(n, z)])  # closes along the floor
    no, ni = len(O[0]), len(I[0]); st = no + ni; V = [p for r in range(rows) for p in list(O[r]) + list(I[r])]; F = []
    oi = lambda r, k: r * st + k; ii = lambda r, k: r * st + no + k
    for r in range(rows - 1):
        for k in range(no):
            k2 = (k + 1) % no; F += [[oi(r, k), oi(r, k2), oi(r + 1, k2)], [oi(r, k), oi(r + 1, k2), oi(r + 1, k)]]
        for k in range(ni):
            k2 = (k + 1) % ni; F += [[ii(r, k), ii(r + 1, k2), ii(r, k2)], [ii(r, k), ii(r + 1, k), ii(r + 1, k2)]]
    F += stitch([oi(0, k) for k in range(no)], np.linspace(0, 1, no, endpoint=False), [ii(0, k) for k in range(ni)], np.linspace(0, 1, ni, endpoint=False))
    cb = len(V); V.append(O[-1].mean(0)); ci = len(V); V.append(I[-1].mean(0))  # closed back
    for k in range(no): F.append([cb, oi(rows - 1, (k + 1) % no), oi(rows - 1, k)])
    for k in range(ni): F.append([ci, ii(rows - 1, k), ii(rows - 1, (k + 1) % ni)])
    m = trimesh.Trimesh(np.array(V), F, process=True); m.fix_normals(); return m


def overhang(w, h, d, o):
    """Rock shelf along x whose top lip juts forward (+z) over its base: buried base, closed, seeded."""
    rng = np.random.default_rng(int(o.get("seed", 4))); n = max(4, int(w / 2.5)); xs = np.linspace(-w / 2, w / 2, n + 1); j = lambda a, b: rng.uniform(a, b, n + 1)
    lip = d / 2 * o.get("lip", 1.0)
    rows = [np.c_[xs, np.full(n + 1, -1.0), np.full(n + 1, d * 0.05) * j(0.8, 1.2)],      # front base (set back)
            np.c_[xs, h * 0.45 * j(0.85, 1.1), d * 0.1 * j(0.5, 1.5)],                     # recess
            np.c_[xs, h * 0.72 * j(0.9, 1.05), lip * j(0.8, 1.05)],                         # lip underside
            np.c_[xs, h * j(0.9, 1.0), lip * 0.8 * j(0.85, 1.0)],                           # lip top
            np.c_[xs, h * j(0.95, 1.05), np.full(n + 1, -d / 2)],                           # back top
            np.c_[xs, np.full(n + 1, -1.0), np.full(n + 1, -d / 2)]]                         # back base
    P = np.array(rows); R = len(rows); idx = np.arange(R * (n + 1)).reshape(R, n + 1); f = []
    for r in range(R):
        r2 = (r + 1) % R
        for c in range(n):
            a, b_, cc, dd = idx[r, c], idx[r, c + 1], idx[r2, c + 1], idx[r2, c]; f += [[a, cc, b_], [a, dd, cc]]
    for k, e in enumerate([idx[:, 0], idx[:, -1]]):
        for i in range(1, R - 1): f.append([e[0], e[i], e[i + 1]] if k else [e[0], e[i + 1], e[i]])
    m = trimesh.Trimesh(P.reshape(-1, 3), np.array(f), process=True); m.fix_normals(); return m


def crystals(w, h, d, o):
    """Cluster of hexagonal crystals with pointed tips inside w x h x d (seeded), bases buried 0.3 m."""
    rng = np.random.default_rng(int(o.get("seed", 6))); parts = []
    for k in range(int(o.get("count", 7))):
        hh = h * rng.uniform(0.35, 1.0); r = min(w, d) * rng.uniform(0.07, 0.15); a = np.linspace(0, 2 * np.pi, 6, endpoint=False)
        pts = np.r_[np.c_[r * np.cos(a), np.full(6, -0.3), r * np.sin(a)], np.c_[r * np.cos(a), np.full(6, hh * 0.8), r * np.sin(a)], [[0, hh, 0]]]
        c = trimesh.convex.convex_hull(pts); c.apply_transform(rotation_matrix(rng.uniform(-0.4, 0.4), [rng.uniform(-1, 1), 0, rng.uniform(-1, 1)]))
        c.apply_translation([rng.uniform(-w / 3, w / 3), 0, rng.uniform(-d / 3, d / 3)]); parts.append(c)
    return trimesh.util.concatenate(parts)


def tube(r_top, r_bot, r_in, h, n=24, phase=0.0, rz_top=None, rz_bot=None):
    """Closed hollow ring (annulus / hollow frustum) with a vertical round hole r_in through it, base at y=0. Outer
    radius r_top at y=h, r_bot at y=0 (rz_*: elliptical z radius). Outer wall faces out, hole wall faces the axis."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False) + phase; ca, sa = np.cos(a), np.sin(a)
    rz_top = r_top if rz_top is None else rz_top; rz_bot = r_bot if rz_bot is None else rz_bot
    V = np.vstack([np.c_[r_top * ca, np.full(n, h), rz_top * sa], np.c_[r_bot * ca, np.zeros(n), rz_bot * sa],
                   np.c_[r_in * ca, np.full(n, h), r_in * sa], np.c_[r_in * ca, np.zeros(n), r_in * sa]])
    OT, OB, IT, IB = 0, n, 2 * n, 3 * n; F = []
    for i in range(n):
        j = (i + 1) % n
        F += [[OT + i, OT + j, OB + j], [OT + i, OB + j, OB + i]]   # outer wall
        F += [[IT + i, IB + j, IT + j], [IT + i, IB + i, IB + j]]   # hole wall
        F += [[OT + i, IT + j, OT + j], [OT + i, IT + i, IT + j]]   # top ring
        F += [[OB + i, OB + j, IB + j], [OB + i, IB + j, IB + i]]   # bottom ring
    m = trimesh.Trimesh(V, np.array(F), process=True); m.fix_normals(); return m


def holed(w, h, d, hole, sections=0, phase=0.0, k=1.0, res=24):
    """Block with a round vertical hole of radius `hole` through its centre, base at y=0, outline unchanged: sections 0 =
    w x d rectangle, n = regular n-gon (circumradius w/2, d/2; first corner at `phase`); k = base scale (frustum). The
    outline is resampled to a multiple of n vertices (>= 24) so the hole stays round (tube())."""
    if sections: n, sx, sz = int(sections), w / 2, d / 2
    else: n, phase, sx, sz = 4, np.pi / 4, w / 2 * np.sqrt(2), d / 2 * np.sqrt(2)
    m = n * int(np.ceil(res / n)); a = np.linspace(0, 2 * np.pi, m, endpoint=False)  # res: Stage 34 lighter rings (16)
    f = np.cos(np.pi / n) / np.cos(np.mod(a, 2 * np.pi / n) - np.pi / n)  # polygon radius along each ray (1 at corners)
    if hole >= min(sx, sz) * np.cos(np.pi / n) - 0.05: raise ValueError(f"hole r {hole} does not fit inside a {w} x {d} outline")
    return tube(sx * f, sx * f * k, float(hole), h, m, phase, sz * f, sz * f * k)


def dome(w, h, d, o):
    """Stage 88: a closed faceted dome - "sections" sides (8), base ellipse w x d at y = 0, apex at y = h; 3 rings of
    latitude (0, 30, 60 deg) (a smooth cap for the vat tops instead of a flat striped lid)."""
    n = int(o.get("sections", 8) or 8); a = np.linspace(0, 2 * np.pi, n, endpoint=False); P = [[0.0, h, 0.0]]
    for k in range(3):
        phi = np.pi / 2 * k / 3; P += np.c_[w / 2 * np.cos(phi) * np.cos(a), np.full(n, h * np.sin(phi)), d / 2 * np.cos(phi) * np.sin(a)].tolist()
    return trimesh.convex.convex_hull(np.array(P))


def frustum(w, h, d, o):
    """Tapered block: full w x d footprint at the top (y=h), "bottom_scale" x at the base (y=0). "sections" 0 = rectangular,
    n = regular n-gon (flats facing the axes, like the rotated platform cylinders). Closed (Stage 9 sky-pylon underframes).
    "hole": r -> a round vertical hole of radius r through it (elevator shafts)."""
    k = o.get("bottom_scale", 0.5); n = int(o.get("sections", 0) or 0)
    if o.get("hole"): return holed(w, h, d, float(o["hole"]), n, np.pi / n if n else 0.0, k, res=int(o.get("hole_res", 24)))
    if n: a = np.linspace(0, 2 * np.pi, n, endpoint=False) + np.pi / n; ring = np.c_[w / 2 * np.cos(a), d / 2 * np.sin(a)]
    else: ring = np.array([[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]])
    top = np.c_[ring[:, 0], np.full(len(ring), h), ring[:, 1]]; bot = np.c_[ring[:, 0] * k, np.zeros(len(ring)), ring[:, 1] * k]
    return trimesh.convex.convex_hull(np.vstack([top, bot]))


def fan_rotor(w, h, d, o):
    """Smooth fan rotor (Stage 19, from the user's wall-fan reference): o["blades"] (8) swept, twisted blades that are
    narrow at the hub and broad at the tip, rounded tip corners, a stepped hub with a domed cap. Axis +y, centred on
    the origin (spins about its node's local y). Vertices are shared, so normals are smooth; own planar UVs."""
    n = int(o.get("blades", 8)); R = w / 2; r0 = R * o.get("hub", 0.2); T = h * 0.22; ns, nc = (5, 4) if o.get("detail", "high") == "high" else (4, 3); parts = []  # (Stage 85: "low" for big fast rotors)
    sweep = math.radians(o.get("sweep", 22)); p0, p1 = math.radians(o.get("pitch_root", 38)), math.radians(o.get("pitch_tip", 16))
    gap = 2 * math.pi / n * o.get("solidity", 0.5)  # angular width at the tip
    for b in range(n):
        base = 2 * math.pi * b / n; top = np.zeros((ns, nc, 3))
        for i, t in enumerate(np.linspace(0, 1, ns)):
            r = r0 * 1.05 + (R - r0 * 1.05) * t; span = (gap * 0.45 + gap * 0.55 * t ** 0.8)  # chord grows towards the tip
            pitch = p0 + (p1 - p0) * t; thc = base + sweep * t ** 1.4
            for j, sc in enumerate(np.linspace(-0.5, 0.5, nc)):
                rr = r - (R * 0.06 * (2 * sc) ** 4 if i == ns - 1 else 0.0)  # rounded tip corners
                th = thc + sc * span; chord = span * rr
                top[i, j] = [rr * math.cos(th), -sc * chord * math.sin(pitch) * 0.6, rr * math.sin(th)]
        bot = top - [0, T, 0]
        V = np.concatenate([top.reshape(-1, 3), bot.reshape(-1, 3)]); off = ns * nc; F = []
        idx = lambda i, j: i * nc + j
        for i in range(ns - 1):
            for j in range(nc - 1):
                a, b_, c_, d_ = idx(i, j), idx(i, j + 1), idx(i + 1, j + 1), idx(i + 1, j)
                F += [[a, c_, b_], [a, d_, c_], [a + off, b_ + off, c_ + off], [a + off, c_ + off, d_ + off]]
        for i in range(ns - 1):  # leading / trailing edges
            for j, s_ in ((0, 1), (nc - 1, -1)):
                a, b_ = idx(i, j), idx(i + 1, j)
                F += ([[a, b_, b_ + off], [a, b_ + off, a + off]] if s_ > 0 else [[a, b_ + off, b_], [a, a + off, b_ + off]])
        for j in range(nc - 1):  # tip and root caps
            for i, s_ in ((ns - 1, 1), (0, -1)):
                a, b_ = idx(i, j), idx(i, j + 1)
                F += ([[a, b_, b_ + off], [a, b_ + off, a + off]] if s_ > 0 else [[a, b_ + off, b_], [a, a + off, b_ + off]])
        m = trimesh.Trimesh(V + [0, T / 2, 0], np.array(F), process=False); m.fix_normals(); parts.append(m)
    hs = 12 if o.get("detail", "high") == "high" else 8  # Stage 89: lighter hub on "low"
    hub = _cyl(r0 * 1.2, h, y=-h / 2, sections=hs); cap = trimesh.creation.icosphere(subdivisions=1 if hs == 12 else 0, radius=r0 * 0.95); cap.vertices[:, 1] = np.maximum(cap.vertices[:, 1], 0) * 0.45
    cap.apply_translation([0, h / 2, 0]); ring = _cyl(r0 * 1.45, h * 0.35, y=-h / 2, sections=hs)
    m = trimesh.util.concatenate(parts + [hub, trimesh.convex.convex_hull(cap.vertices), ring])
    m.metadata["uv"] = (m.vertices[:, [0, 2]] / w + 0.5); return m


def _rrect(x0, y0, x1, y1, r, n=4):
    """Rounded rectangle outline (counter-clockwise, same point count for any size: rings line up)."""
    r = min(r, (x1 - x0) / 2 - 1e-3, (y1 - y0) / 2 - 1e-3); pts = []
    for (cx, cy, a0) in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n); pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return np.array(pts)


def tv_body(w, h, d, o):
    """Wall TV / monitor body (Stage 23): moulded bezel with rounded corners (front at z = d), a screen opening set
    "border" (fraction of w) in from the sides / top and "chin" (fraction of h) up from the bottom, recessed "recess" m
    with a back plate the screen panel sits in front of, and a tapered CRT-style back housing down to the wall (z = 0).
    Base at y = 0, centred on x. Planar front UVs (u = x / w, v = y / h): the tv_casing texture is laid out for this."""
    b, cf, rc, fd, rec = o.get("border", 0.07) * w, o.get("chin", 0.2) * h, o.get("radius", 0.06) * min(w, h), o.get("front", 0.35), o.get("recess", 0.12)
    O = _rrect(-w / 2, 0, w / 2, h, rc); I = _rrect(-w / 2 + b, cf, w / 2 - b, h - b, rc * 0.6); n = len(O); V, F = [], []
    def ring(P, z): V.extend([[x, y, z] for x, y in P]); return len(V) - n
    of, ob, if_, ib = ring(O, d), ring(O, d - fd), ring(I, d), ring(I, d - rec)
    for k in range(n):
        k2 = (k + 1) % n
        F += [[of + k, of + k2, if_ + k2], [of + k, if_ + k2, if_ + k]]            # bezel front ring
        F += [[ob + k, ob + k2, of + k2], [ob + k, of + k2, of + k]]                # outer side wall
        F += [[if_ + k, if_ + k2, ib + k2], [if_ + k, ib + k2, ib + k]]             # recess wall (faces inwards)
        F += [[ob + k, ib + k2, ob + k2], [ob + k, ib + k, ib + k2]]                # back of the bezel (closes the solid)
    front = trimesh.Trimesh(np.array(V), np.array(F), process=False); front.fix_normals()
    Ip = _rrect(-w / 2 + b + 0.02, cf + 0.02, w / 2 - b - 0.02, h - b - 0.02, rc * 0.6)  # back plate behind the screen: thin closed slab, 2 cm inside the recess walls
    plate = trimesh.convex.convex_hull(np.array([[x_, y_, z_] for x_, y_ in Ip for z_ in (d - rec - 0.04, d - rec)]))
    hb = trimesh.convex.convex_hull(np.array([[sx * w * 0.46, y_, d - fd + 0.01] for sx in (-1, 1) for y_ in (h * 0.05, h * 0.95)]
                                             + [[sx * w * 0.3, y_, 0.0] for sx in (-1, 1) for y_ in (h * 0.2, h * 0.8)]))  # back housing
    m = trimesh.util.concatenate([front, plate, hb]); m.metadata["uv"] = np.c_[(m.vertices[:, 0] + w / 2) / w, m.vertices[:, 1] / h]; return m


def band(w, h, d, o):
    """Stage 28 corrosion band: o["segments"] = [{"pts": [[x, z], ...], "y0", "y1"}] in level coordinates (object at the
    origin, no rotation); vertical strips facing out of the polyline's solid. UV u = metres along / o["tile"]; the image
    runs from its top row at o["band_top"] to its bottom row at y0 (the texture's liquid line stays at the same height)."""
    V, F, UV = [], [], []; tile = float(o.get("tile", 2.6))
    for s in o["segments"]:
        pts = np.asarray(s["pts"], float); y0, y1 = s["y0"], s["y1"]; Ht = (o.get("band_top", y1) - y0) or 1.0
        acc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        b = len(V)
        for (x, z), u in zip(pts, acc):
            V += [[x, y0, z], [x, y1, z]]; UV += [[u / tile, 0.0], [u / tile, 1.0 - (o.get("band_top", y1) - y1) / Ht]]  # trimesh UVs are bottom-up (flipped on glTF export)
        for k in range(len(pts) - 1):
            i = b + 2 * k; F += [[i, i + 2, i + 3], [i, i + 3, i + 1]]
    m = trimesh.Trimesh(np.array(V, float), np.array(F, int), process=False)
    m.metadata["uv"] = np.array(UV, float); return m


def spike_ball(w, h, d, o):
    """Stage 98: a mace head - a ball (diameter w * 0.62, icosphere) with a pyramid spike out of each of its 12 icosahedron
    corners reaching to w / 2, centred on the origin."""
    R = w / 2; rb = R * 0.62; ball = trimesh.creation.icosphere(subdivisions=1, radius=rb); parts = [ball]
    for v in trimesh.creation.icosahedron().vertices:
        u = v / np.linalg.norm(v); a = np.cross(u, [0, 1, 0] if abs(u[1]) < 0.9 else [1, 0, 0]); a /= np.linalg.norm(a); b_ = np.cross(u, a); s = rb * 0.32
        base = [u * rb * 0.9 + (a * np.cos(k) + b_ * np.sin(k)) * s for k in np.linspace(0, 2 * np.pi, 4, endpoint=False)]
        parts.append(trimesh.convex.convex_hull(np.array(base + [u * R])))
    return trimesh.util.concatenate(parts)


def pole(w, h, d, o):
    """Stage 106: a round pole (like "cylinder": diameter w, base at y 0, height h along +y, "sections" sides) with its
    own wrap-around UVs: u = length / "uv_len" m, v = once round the circumference (seam on local -z, the underside of
    a pole laid out along a bearing) - so a "hazard_wrap" texture runs on it as clean diagonal stripes. A closed body;
    the UVs are per face corner (metadata "uv_corner": the build splits the seam)."""
    n = int(o.get("sections", 10)); r = w / 2; L = float(o.get("uv_len", 1.0)); a = np.linspace(0, 2 * np.pi, n, endpoint=False) - np.pi / 2
    V = [[r * np.cos(q), yy, r * np.sin(q)] for yy in (0.0, h) for q in a] + [[0, 0, 0], [0, h, 0]]; F, UV = [], []
    for k in range(n):
        k1 = (k + 1) % n; v0, v1 = k / n, (k + 1) / n
        if o.get("uv_mode") == "band":  # Stage 112: a wrapped band texture (corrosion): u round it (whole tiles), image top at the top
            nt = max(1, round(np.pi * w / L)); u0, u1 = v0 * nt, v1 * nt
            F += [[k, n + k, k1], [k1, n + k, n + k1]]; UV += [[u0, 0.0], [u0, 1.0], [u1, 0.0], [u1, 0.0], [u0, 1.0], [u1, 1.0]]  # (trimesh UVs are bottom-up, flipped on glTF export - as shapes.band)
        else:
            F += [[k, n + k, k1], [k1, n + k, n + k1]]; UV += [[0, v0], [h / L, v0], [0, v1], [0, v1], [h / L, v0], [h / L, v1]]
        if not o.get("open"): F += [[2 * n, k, k1], [2 * n + 1, n + k1, n + k]]; UV += [[0.02, 0.02]] * 6  # caps (the texture's dark corner; Stage 186: "open" = a sleeve)
    m = trimesh.Trimesh(np.array(V, float), np.array(F), process=False)
    if o.get("open"): m.remove_unreferenced_vertices()
    if (np.einsum("ij,ij->i", m.face_normals, m.triangles_center - [0, h / 2, 0]) < 0).mean() > 0.5: m.faces = m.faces[:, ::-1]; UV = [UV[i - i % 3 + (2 - i % 3)] for i in range(len(UV))]
    m.metadata["uv_corner"] = np.array(UV); return m


def _mace_dirs():
    """Stage 104: the 11 spike directions of a mace head - icosahedron corners turned so one points along -z (the pole it
    is mounted on comes in from -z) and dropped: no spike near the pole, one straight out along +z."""
    V = trimesh.creation.icosahedron().vertices; V = V / np.linalg.norm(V, axis=1)[:, None]
    v0 = V[np.argmax(V[:, 2])]; tgt = np.array([0.0, 0.0, -1.0]); ax = np.cross(v0, tgt); s = np.linalg.norm(ax); c = float(np.dot(v0, tgt))
    if s < 1e-9: Rm = np.diag([1.0, -1.0, -1.0])
    else:
        ax = ax / s; K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]]); Rm = np.eye(3) + s * K + (1 - c) * K @ K
    U = V @ Rm.T; return [u for u in U if u[2] > -0.9]


def _ngon(u, r, n=6):
    a = np.cross(u, [0, 1, 0] if abs(u[1]) < 0.9 else [1, 0, 0]); a /= np.linalg.norm(a); b_ = np.cross(u, a)
    return [(a * np.cos(k) + b_ * np.sin(k)) * r for k in np.linspace(0, 2 * np.pi, n, endpoint=False)]


def mace(w, h, d, o):
    """Stage 104: a mace head (concept art): a smooth gunmetal ball (diameter w * 0.66) with eleven tapered hexagonal spike
    bases (the tips are "mace_tips", a second material) - centred on the origin, mounted on a pole coming in from -z."""
    R = w / 2; rc = R * 0.66; parts = [trimesh.creation.uv_sphere(radius=rc, count=[12, 10])]; mid = rc + (R - rc) * 0.42
    for u in _mace_dirs():
        u = np.asarray(u); parts.append(trimesh.convex.convex_hull(np.array([u * rc * 0.82 + q for q in _ngon(u, rc * 0.3)] + [u * mid + q for q in _ngon(u, rc * 0.17)])))
    return trimesh.util.concatenate(parts)


def mace_tips(w, h, d, o):
    """Stage 104: the spike tips of a "mace" of the same size (glowing red in the concept art)."""
    R = w / 2; rc = R * 0.66; mid = rc + (R - rc) * 0.42; parts = []
    for u in _mace_dirs():
        u = np.asarray(u); parts.append(trimesh.convex.convex_hull(np.array([u * (mid - 0.01) + q for q in _ngon(u, rc * 0.17)] + [u * R])))
    return trimesh.util.concatenate(parts)


def saw_blade(w, h, d, o):
    """Stage 97: circular saw blade - a flat disc (diameter w, thickness h along +y, centred on the origin) whose rim is
    "teeth" hooked sawteeth (each rises from 0.84 R to R then drops back), a fan from the centre on both faces."""
    n = int(o.get("teeth", 28)); R = w / 2; P = []
    for k in range(n):
        a0 = 2 * np.pi * k / n; a1 = a0 + 2 * np.pi / n * 0.78
        P += [(0.84 * R * np.cos(a0), 0.84 * R * np.sin(a0)), (R * np.cos(a1), R * np.sin(a1))]
    P = np.array(P); m = len(P); V = np.r_[np.c_[P[:, 0], np.full(m, h / 2), P[:, 1]], np.c_[P[:, 0], np.full(m, -h / 2), P[:, 1]], [[0, h / 2, 0], [0, -h / 2, 0]]]
    ct, cb = 2 * m, 2 * m + 1; F = []
    for i in range(m):
        j = (i + 1) % m; F += [[ct, j, i], [cb, m + i, m + j], [i, j, m + j], [i, m + j, m + i]]
    mm = trimesh.Trimesh(V, np.array(F), process=True); mm.fix_normals(); return mm


def prism(w, h, d, o):
    """Stage 59: a flat convex plate - o["poly"] = [[x, y], ...] (convex, counter-clockwise seen from +z, local x/y
    in metres) extruded from z = 0 to z = d. Angular armour plates, pointed pillars, trapezoid lights. size [w, h, d]
    is only its bounding size (bookkeeping); the poly sets the shape."""
    P = np.asarray(o.get("poly") or [[-w / 2, 0], [w / 2, 0], [w / 2, h], [-w / 2, h]], float)  # default: a w x h plate
    if len(P) < 3: raise ValueError("prism poly needs 3+ points")
    if np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]) < 0: P = P[::-1]  # make it counter-clockwise (signed area)
    n = len(P); V = np.r_[np.c_[P, np.zeros(n)], np.c_[P, np.full(n, float(d))]]
    F = [[n, n + i, n + i + 1] for i in range(1, n - 1)] + [[0, i + 1, i] for i in range(1, n - 1)]  # front (+z), back (-z): fans (convex)
    for i in range(n):
        j = (i + 1) % n; F += [[i, j, n + j], [i, n + j, n + i]]  # sides
    m = trimesh.Trimesh(V, np.array(F), process=False); m.fix_normals(); return m


def dome_shell(w, h, d, o):
    """Stage 126: an OPEN dome surface (no floor; pair with double_sided): base ellipse w x d at y = 0, apex at y = h,
    "sections" (32) round and "rings" (8) of latitude on a quarter-ellipse profile. Own UVs (u round it x "u_tiles",
    v up). Glass skylights and the glowing sky behind them."""
    n, k, ut = int(o.get("sections", 32)), int(o.get("rings", 8)), float(o.get("u_tiles", 1.0)); V, UV, F = [], [], []
    for j in range(k + 1):
        phi = np.pi / 2 * j / k; r, y = np.cos(phi), h * np.sin(phi)
        for i in range(n + 1):
            a = 2 * np.pi * i / n; V.append((w / 2 * r * np.cos(a), y, d / 2 * r * np.sin(a)))
            UV.append((0.5 + r * np.cos(a) / 2, 0.5 + r * np.sin(a) / 2) if o.get("uv") == "planar" else (ut * i / n, j / k))  # Stage 127: planar = seen from below, no pinch
    for j in range(k):
        for i in range(n):
            a_ = j * (n + 1) + i; b_ = a_ + n + 1; F.append([a_, b_, a_ + 1])
            if j < k - 1: F.append([a_ + 1, b_, b_ + 1])  # the top row closes on the apex (no slivers)
    m = trimesh.Trimesh(np.array(V, float), np.array(F), process=False); m.metadata["uv"] = np.array(UV, float); return m


def beam_cone(w, h, d, o):
    """Stage 127: an OPEN tapered tube (no caps; pair with double_sided): w x d ellipse at the top (y = h), "bottom_scale"
    x that at y = 0, "sections" (12) round. UVs: u round it, v = 0 at the bottom .. 1 at the top (fade maps)."""
    n, k = int(o.get("sections", 12)), float(o.get("bottom_scale", 1.0)); V, UV, F = [], [], []
    for j, (y, sc) in enumerate(((0.0, k), (h, 1.0))):
        for i in range(n + 1):
            a = 2 * np.pi * i / n; V.append((w / 2 * sc * np.cos(a), y, d / 2 * sc * np.sin(a))); UV.append((i / n, float(j)))
    for i in range(n): F += [[i, i + 1, n + 2 + i], [i, n + 2 + i, n + 1 + i]]
    m = trimesh.Trimesh(np.array(V, float), np.array(F), process=False); m.metadata["uv"] = np.array(UV, float); return m


def pipe_path(w, h, d, o):
    """Stage 140: a bent pipe - a tube (diameter w) along o["path"] [[x, y], ...] in the local x-y plane (default: an
    inverted U), corners rounded by o["bend"] (m, >= 1.5 x the tube radius). Closed (capped ends). size: bookkeeping.
    Stage 142: o["part"] "all" (default) | "straight" (only the straight runs: glass sections) | "bend" (only the
    rounded corners, each run on "sleeve" m past its ends: metal elbows over the glass). UVs per face corner
    (metadata "uv_corner"): u round the tube, v = arc length / "tile" (m) from the path's start - a texture
    scrolled along v flows through the whole pipe (bubbles)."""
    P = np.asarray(o.get("path") or [[0, 0], [0, 1.2], [1.0, 1.2], [1.0, 0.4]], float); r = w / 2; rb = max(float(o.get("bend", 0.35)), 1.5 * r)
    pts, tag = [P[0]], [-1]  # tag: -1 straight point, k corner k's curve
    for i in range(1, len(P) - 1):  # each corner: a quadratic curve between the points rb before / after it (clamped to half the legs)
        A, B, C = P[i - 1], P[i], P[i + 1]; u, v = B - A, C - B; lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        t = min(rb, lu / 2, lv / 2); a0, a1 = B - u / lu * t, B + v / lv * t
        for q in np.linspace(0, 1, 7): pts.append((1 - q) ** 2 * a0 + 2 * (1 - q) * q * B + q * q * a1); tag.append(i)
    pts.append(P[-1]); tag.append(-1); pts = np.array(pts, float); S = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    part = o.get("part", "all"); pieces = []
    if part == "all": pieces = [list(range(len(pts)))]
    elif part == "bend":
        for k in sorted(set(t for t in tag if t > 0)): pieces.append([j for j, t in enumerate(tag) if t == k])
    else:  # straight runs: from a path end / a curve's last point to the next curve's first point / the path end
        cut = [0] + [j for j in range(1, len(pts) - 1) if tag[j] > 0 and (tag[j - 1] != tag[j] or tag[j + 1] != tag[j])] + [len(pts) - 1]
        pieces = [[a, b] for a, b in zip(cut[0::2], cut[1::2]) if np.linalg.norm(pts[b] - pts[a]) > 1e-3]
    n = int(o.get("sections", 10)); tile = float(o.get("tile", 1.0)); wr = int(o.get("wraps", 1)); sl = float(o.get("sleeve", 0.08)) if part == "bend" else 0.0
    V, F, UV = [], [], []
    for pc in pieces:
        Q = [pts[j] for j in pc]; SS = [S[j] for j in pc]
        T = [(Q[min(i + 1, len(Q) - 1)] - Q[max(i - 1, 0)]) for i in range(len(Q))]; T = [t_ / (np.linalg.norm(t_) or 1) for t_ in T]
        if sl: Q = [Q[0] - T[0] * sl] + Q + [Q[-1] + T[-1] * sl]; SS = [SS[0] - sl] + SS + [SS[-1] + sl]; T = [T[0]] + T + [T[-1]]
        b0 = len(V)
        for p_, t_ in zip(Q, T):
            n1 = np.array([-t_[1], t_[0], 0.0]); n2 = np.array([0.0, 0.0, 1.0])
            V += [[p_[0], p_[1], 0.0] + r * (np.cos(f) * n1 + np.sin(f) * n2) for f in np.linspace(0, 2 * np.pi, n, endpoint=False)]
        R_ = len(Q)
        for a in range(R_ - 1):
            for k in range(n):
                k2 = (k + 1) % n; i0, i1, i2, i3 = b0 + a * n + k, b0 + a * n + k2, b0 + (a + 1) * n + k2, b0 + (a + 1) * n + k
                u0, u1, v0, v1 = k / n * wr, (k + 1) / n * wr, SS[a] / tile, SS[a + 1] / tile  # Stage 166: "wraps" - the texture round the tube that many times (round bubbles on thick pipes)
                F += [[i0, i1, i2], [i0, i2, i3]]; UV += [[u0, v0], [u1, v0], [u1, v1], [u0, v0], [u1, v1], [u0, v1]]
        for a, flip in ((0, True), (R_ - 1, False)):  # caps
            c = len(V); V.append(np.mean(V[b0 + a * n:b0 + a * n + n], 0))
            for k in range(n):
                f_ = [c, b0 + a * n + (k + 1) % n, b0 + a * n + k]; F.append(f_ if flip else f_[::-1]); UV += [[0.5, SS[a] / tile]] * 3
    m = trimesh.Trimesh(np.array(V, float), np.array(F), process=False)
    if m.volume < 0: m.invert(); UV = [uv for tri in np.array(UV).reshape(-1, 3, 2) for uv in tri[::-1]]
    m.metadata["uv_corner"] = np.array(UV, float); return m

def gear(w, h, d, o):
    """Stage 181/184: a spur gear - "teeth" square-ish teeth round a toothed rim (tip diameter w), thickness h along +y,
    base at y 0, centred on the axis (spin it about local y); "depth" tooth depth (m), "phase" (rad) turns the teeth (so
    meshing gears interlock). Stage 184 (industrial): "spokes" > 0 opens it up - a rim ("rim" m wide) on that many
    spokes from a thick hub ("hub" radius, standing proud on both faces) with a ring of hex bolt heads ("bolts") on its
    front face; spokes 0: the plain disc. One closed mesh per part (it spins as one). Stage 188: "part" "machined" = the
    toothed rim, hub, spokes as ribs, bolts (and crank pin); "cast" = the recessed web disc behind the ribs - two objects
    in two tones spinning together."""
    N = int(o.get("teeth", 12)); R = w / 2; dep = float(o.get("depth", min(0.25, R * 0.18))); r0 = R - dep; ph = float(o.get("phase", 0.0))
    pts, ang = [], []
    for k in range(N):  # tooth k centred at angle ph + 2 pi k / N: flank, top land, flank, root land
        c = ph + 2 * np.pi * k / N; tw = np.pi / N * 0.48; rw = np.pi / N * 0.62
        for a_, r_ in ((c - rw, r0), (c - tw, R), (c + tw, R), (c + rw, r0)): pts.append((r_ * np.cos(a_), r_ * np.sin(a_))); ang.append(a_)
    P = np.array(pts); n = len(P); ns = int(o.get("spokes", 0))
    if not ns:
        V = [[x, 0.0, z] for x, z in P] + [[x, h, z] for x, z in P] + [[0, 0, 0], [0, h, 0]]; F = []
        for i in range(n):
            j = (i + 1) % n; F += [[i, j, n + j], [i, n + j, n + i], [2 * n, j, i], [2 * n + 1, n + i, n + j]]
        m = trimesh.Trimesh(np.array(V, float), np.array(F), process=False)
        if (np.einsum("ij,ij->i", m.face_normals, m.triangles_center - [0, h / 2, 0]) < 0).mean() > 0.5: m.invert()
        return m
    rw_ = float(o.get("rim", max(0.12, R * 0.16))); ri = r0 - rw_  # the toothed rim: outer profile + an inner circle at the same angles (quads between)
    # Stage 188: the inner circle has one vertex per tooth (at the tooth boundaries, c - pi / N), each tooth's face a fan
    # from its two inner corners (was 4 per tooth - the mobile budget)
    Q = np.array([[ri * np.cos(ph + 2 * np.pi * k / N - np.pi / N), ri * np.sin(ph + 2 * np.pi * k / N - np.pi / N)] for k in range(N)])
    V = [[x, 0.0, z] for x, z in P] + [[x, h, z] for x, z in P] + [[x, 0.0, z] for x, z in Q] + [[x, h, z] for x, z in Q]; F = []; I0, I1 = 2 * n, 2 * n + N
    for i in range(n):
        j = (i + 1) % n; F += [[i, j, n + j], [i, n + j, n + i]]  # outer wall
    def _ear(Pp):  # ear-clip a simple polygon (2D, counter-clockwise) -> triangles as index triples
        idx, T = list(range(len(Pp))), []
        while len(idx) > 3:
            for q in range(len(idx)):
                a0, a1, a2 = idx[q - 1], idx[q], idx[(q + 1) % len(idx)]; A, B, C = Pp[a0], Pp[a1], Pp[a2]
                if (B[0] - A[0]) * (C[1] - A[1]) - (B[1] - A[1]) * (C[0] - A[0]) <= 1e-12: continue  # reflex
                if any(_inside(Pp[r], A, B, C) for r in idx if r not in (a0, a1, a2)): continue
                T.append((a0, a1, a2)); idx.pop(q); break
            else: raise ValueError("gear: cannot triangulate the tooth")
        return T + [tuple(idx)]
    def _inside(p_, A, B, C):
        d = lambda u, v, w: (u[0] - w[0]) * (v[1] - w[1]) - (v[0] - w[0]) * (u[1] - w[1])
        s1, s2, s3 = d(p_, A, B), d(p_, B, C), d(p_, C, A); return not ((s1 < 0 or s2 < 0 or s3 < 0) and (s1 > 0 or s2 > 0 or s3 > 0))
    loc = [("i", 0), ("o", 0), ("o", 1), ("o", 2), ("o", 3), ("o", 4), ("i", 1)]  # tooth 0 + the root gap after it: inner corner, outer 0..3, next tooth's outer 0, next inner corner
    P2 = np.array([Q[0] if t == "i" and q == 0 else Q[1 % N] if t == "i" else P[q % n] for t, q in loc])
    if (np.roll(P2[:, 0], -1) - P2[:, 0]) @ (np.roll(P2[:, 1], -1) + P2[:, 1]) > 0: loc, P2 = loc[::-1], P2[::-1]  # counter-clockwise in (x, z)
    TRI = _ear(P2)
    for k in range(N):
        k1 = (k + 1) % N
        F += [[I0 + k1, I0 + k, I1 + k], [I0 + k1, I1 + k, I1 + k1]]  # inner wall
        g = lambda t, q: (I0 + (k if q == 0 else k1)) if t == "i" else (4 * k + q) % n
        for t_ in TRI:
            a0, a1, a2 = (g(*loc[q]) for q in t_)
            F += [[a0, a1, a2], [n + a0 if a0 < n else a0 - I0 + I1, n + a2 if a2 < n else a2 - I0 + I1, n + a1 if a1 < n else a1 - I0 + I1]]  # bottom, top (flipped)
    rim = trimesh.Trimesh(np.array(V, float), np.array(F), process=False); rim.fix_normals()
    rh = float(o.get("hub", max(0.32, R * 0.3))); part = o.get("part")  # Stage 188: "machined" (rim, hub, ribs, bolts, crank pin) / "cast" (the web disc) / None: all
    mach, cast = part in (None, "machined"), part in (None, "cast"); parts = [rim] if mach else []
    if mach:
        hub = trimesh.creation.cylinder(radius=rh, height=h * 1.5, sections=8); hub.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0])); hub.apply_translation([0, h / 2, 0]); parts.append(hub)
    sw = float(o.get("spoke_w", max(0.12, R * 0.14)))
    if cast and part == "cast":  # Stage 188: a cast web - a solid disc between hub and rim, recessed to a third of the rim's thickness (the ribs stand on it)
        web = trimesh.creation.annulus(r_min=rh - 0.03, r_max=ri + 0.03, height=h * 0.34, sections=max(12, N)); web.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))
        web.apply_translation([0, h / 2, 0]); parts.append(web)
    for k in range(ns if mach else 0):  # spokes from the hub into the rim (sunk 3 cm at both ends), a little thinner than the rim (Stage 188: bright ribs over the cast web)
        a_ = ph + np.pi / N + 2 * np.pi * k / ns; L_ = ri - rh + 0.06; sp = trimesh.creation.box(extents=[L_, h * 0.7, sw * (0.75 if part == "machined" else 1.0)])
        sp.apply_translation([rh - 0.03 + L_ / 2, h / 2, 0]); sp.apply_transform(trimesh.transformations.rotation_matrix(-a_, [0, 1, 0])); parts.append(sp)
    nb = int(o.get("bolts", 6)) if mach else 0; bz = h * 1.25
    for k in range(nb):  # hex bolt heads on the hub's front face
        a_ = ph + 2 * np.pi * k / nb; b_ = trimesh.creation.cylinder(radius=rh * 0.2, height=0.12, sections=6)
        b_.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0])); b_.apply_translation([rh * 0.68 * np.cos(a_), bz + 0.05, -rh * 0.68 * np.sin(a_)]); parts.append(b_)
    if o.get("crank") and mach:  # Stage 187: a crank pin standing out of the front face at [radius, world angle (rad), length] (+ a washer)
        cr, ca, cl = (float(v) for v in o["crank"])
        for rad_, y0_, y1_ in ((0.09, 0.16, cl), (0.14, cl - 0.06, cl)):  # (the pin starts inside the cast web)
            pin = trimesh.creation.cylinder(radius=rad_, height=y1_ - y0_, sections=8); pin.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))
            pin.apply_translation([cr * np.cos(ca), (y0_ + y1_) / 2, -cr * np.sin(ca)]); parts.append(pin)
    m = trimesh.util.concatenate(parts); m.metadata["uv"] = np.full((len(m.vertices), 2), 0.5); return m


# ---------------------------------------------------------------- Stage 191: scenecore shapes (scene_rave)
def _ear_clip2(P):
    """Ear-clip a simple polygon (N, 2), counter-clockwise -> triangles (index triples)."""
    def cross(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    def inside(p_, A, B, C):
        s1, s2, s3 = cross(A, B, p_), cross(B, C, p_), cross(C, A, p_); return s1 >= 0 and s2 >= 0 and s3 >= 0
    idx, T = list(range(len(P))), []
    while len(idx) > 3:
        for q in range(len(idx)):
            a0, a1, a2 = idx[q - 1], idx[q], idx[(q + 1) % len(idx)]
            if cross(P[a0], P[a1], P[a2]) <= 1e-12: continue
            if any(inside(P[r], P[a0], P[a1], P[a2]) for r in idx if r not in (a0, a1, a2)): continue
            T.append((a0, a1, a2)); idx.pop(q); break
        else: raise ValueError("cannot triangulate the outline")
    return T + [tuple(idx)]


def _outline(kind, n=40):
    """Stage 191: a unit outline (x right, y up, about [-1, 1]) - heart / star / bolt / wing / diamond2d."""
    if kind == "heart":
        P = [(16 * math.sin(t) ** 3 / 16, (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 16) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    elif kind == "star":
        P = [((1.0 if k % 2 == 0 else 0.45) * math.sin(k * math.pi / 5), (1.0 if k % 2 == 0 else 0.45) * math.cos(k * math.pi / 5)) for k in range(10)]
    elif kind == "bolt":
        P = [(-0.15, 1.0), (0.55, 1.0), (0.1, 0.15), (0.6, 0.15), (-0.35, -1.0), (-0.05, -0.1), (-0.55, -0.1)]
    elif kind == "wing":  # a butterfly's upper + lower wing (the body at the origin, the wing out along +x)
        P = [(0.0, 0.05), (0.35, 0.75), (0.85, 0.95), (1.0, 0.6), (0.75, 0.2), (0.55, 0.0), (0.9, -0.35), (0.7, -0.8), (0.3, -0.7), (0.0, -0.15)]
    else:  # diamond2d
        P = [(0.0, 1.0), (0.75, 0.25), (0.0, -1.0), (-0.75, 0.25)]
    P = np.array(P, float)
    ar = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
    return P if ar > 0 else P[::-1]


def sticker3d(w, h, d, o):
    """Stage 191: a chunky extruded icon - o["icon"] heart / star / bolt / wing / diamond2d - fitted to w x h (x, y),
    d thick along z, base at y 0, centred on x / z. Closed; UVs planar on the face (x, y over the size)."""
    P = _outline(o.get("icon", "heart")); lo, hi = P.min(0), P.max(0); P = (P - lo) / (hi - lo) * [w, h] - [w / 2, 0]
    n = len(P); T = _ear_clip2(P); V = [[x, y, d / 2] for x, y in P] + [[x, y, -d / 2] for x, y in P]; F = []
    for a, b, c in T: F += [[a, b, c], [n + a, n + c, n + b]]
    for i in range(n): j = (i + 1) % n; F += [[i, n + i, n + j], [i, n + j, j]]
    m = trimesh.Trimesh(np.array(V, float), np.array(F), process=False)
    if m.volume < 0: m.invert()
    m.metadata["uv"] = np.c_[(m.vertices[:, 0] + w / 2) / w, m.vertices[:, 1] / h]; return m


def ball(w, h, d, o):
    """Stage 192: an ellipsoid w x h x d, base at y 0 (a Roblox Ball / Sphere-mesh Part on export)."""
    sub = int(o.get("subdiv", 2 if max(w, h, d) > 2.5 else 1))  # small balls: 80 tris, big ones 320
    m = trimesh.creation.icosphere(subdivisions=sub, radius=0.5); m.apply_scale([w, h, d]); m.apply_translation([0, h / 2, 0]); return m


def gem(w, h, d, o):
    """Stage 191: a brilliant-cut gem - octagonal table, crown, girdle and a deep pavilion to a point at y 0; w across,
    h tall. Closed (convex hull); faceted (flat shading)."""
    R = w / 2; n = int(o.get("facets", 8)); pts = [[0, 0, 0]]
    for k in range(n * 2):
        a = 2 * math.pi * k / (n * 2); pts.append([R * math.cos(a), h * 0.58, R * math.sin(a)])
    for k in range(n):
        a = 2 * math.pi * (k + 0.5) / n; pts.append([R * 0.92 * math.cos(a), h * 0.66, R * 0.92 * math.sin(a)])
        pts.append([R * 0.55 * math.cos(a + math.pi / n), h, R * 0.55 * math.sin(a + math.pi / n)])
    return trimesh.convex.convex_hull(np.array(pts, float))


def ribbon(w, h, d, o):
    """Stage 191: a light-trail ribbon - an open strip of width w along o["path"] (local [x, y, z] points, Catmull-Rom
    smoothed), turned so its width runs along o["up"] (default world up) across the travel; UV u = metres along /
    o["tile"] (scroll it), v = 0..1 across (rainbow bands). Pair with double_sided."""
    Q = np.asarray(o["path"], float); up = np.asarray(o.get("up", [0, 1, 0]), float); seg = int(o.get("subdiv", 8)); tile = float(o.get("tile", 6.0))
    if len(Q) >= 3:
        Qe = np.vstack([2 * Q[0] - Q[1], Q, 2 * Q[-1] - Q[-2]]); C = []
        for i in range(1, len(Qe) - 2):
            p0, p1, p2, p3 = Qe[i - 1], Qe[i], Qe[i + 1], Qe[i + 2]
            for t in np.linspace(0, 1, seg, endpoint=False):
                C.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
        C.append(Q[-1]); Q = np.array(C)
    T = np.gradient(Q, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
    S_ = up[None, :] - (T @ up)[:, None] * T; S_ /= np.linalg.norm(S_, axis=1)[:, None] + 1e-9
    acc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; V, UV, F = [], [], []
    for k, (q, s_) in enumerate(zip(Q, S_)):
        V += [q - s_ * w / 2, q + s_ * w / 2]; UV += [[acc[k] / tile, 0.0], [acc[k] / tile, 1.0]]
        if k: i = 2 * k; F += [[i - 2, i, i + 1], [i - 2, i + 1, i - 1]]
    m = trimesh.Trimesh(np.array(V, float), np.array(F), process=False); m.metadata["uv"] = np.array(UV); return m


SHAPES = dict(strata_rock=strata_rock, ball=ball, sticker3d=sticker3d, gem=gem, gear=gear, spike_ball=spike_ball, pole=pole, mace=mace, mace_tips=mace_tips, saw_blade=saw_blade, prism=prism, tv_body=tv_body, fan_rotor=fan_rotor, railing=railing, rail_run=rail_run, ibeam=ibeam, rock=rock, cliff=cliff, arch=arch, pipe_elbow=pipe_elbow, vent=vent, tank=tank, machinery=machinery,
              hip_roof=hip_roof, round_arch=round_arch, battlement=battlement, wedge=wedge,
              stream=stream, channel=channel, berm=berm, rock_arch=rock_arch, cave=cave, overhang=overhang, crystals=crystals, frustum=frustum, dome=dome, pipe_path=pipe_path)


def box_faces(w, h, d, side, top, front=None, front_axis="z"):
    """Box (base y = 0) whose sides each show a whole atlas rectangle and whose top / bottom show `top` (rects u0, v0,
    u1, v1, trimesh v up) - crates with a printed face on every side (metadata["uv"]). `front` (optional) goes on the
    two faces across `front_axis` ("z": +z / -z, "x": +x / -x), `side` on the other two."""
    x, z = w / 2, d / 2; V, UV, F = [], [], []; fz = front or side
    fz, fx = (fz, side) if front_axis == "z" else (side, fz)
    def quad(p, r):  # p: 4 corners counter-clockwise seen from outside, starting bottom-left
        b = len(V); V.extend(p); u0, v0, u1, v1 = r; UV.extend([(u0, v0), (u1, v0), (u1, v1), (u0, v1)]); F.extend([[b, b + 1, b + 2], [b, b + 2, b + 3]])
    quad([(-x, 0, z), (x, 0, z), (x, h, z), (-x, h, z)], fz); quad([(x, 0, -z), (-x, 0, -z), (-x, h, -z), (x, h, -z)], fz)
    quad([(x, 0, z), (x, 0, -z), (x, h, -z), (x, h, z)], fx); quad([(-x, 0, -z), (-x, 0, z), (-x, h, z), (-x, h, -z)], fx)
    quad([(-x, h, z), (x, h, z), (x, h, -z), (-x, h, -z)], top); quad([(-x, 0, -z), (x, 0, -z), (x, 0, z), (-x, 0, z)], top)
    m = trimesh.Trimesh(np.array(V, float), np.array(F), process=False); m.metadata["uv"] = np.array(UV, float); return m


def make(o, bevel=0.0):
    """Builder entry for Stage 3 types; returns None if the type isn't handled here."""
    t = o["type"]; w, h, d = o["size"]
    if t in ("box", "cylinder") and o.get("hole"):  # hollow: a round hole straight through (elevator shafts)
        n = int(o.get("sections", 12)) if t == "cylinder" else 0; r = min(w, d)
        return holed(r if n else w, h, r if n else d, float(o["hole"]), n, res=int(o.get("hole_res", 24)))
    if t == "box" and o.get("faces"):  # printed crate (atlas cells)
        F = o["faces"]; return box_faces(w, h, d, F["side"], F["top"], F.get("front"), F.get("front_axis", "z"))
    if t == "box" and (o.get("bevel", bevel) or 0) > 0: return bevel_box(w, h, d, o.get("bevel", bevel))
    if t == "band": return band(w, h, d, o)  # open strips by design (not in SHAPES: those are closed solids)
    if t == "ribbon": return ribbon(w, h, d, o)  # Stage 191: light trails (open strip)
    if t == "dome_shell": return dome_shell(w, h, d, o)
    if t == "valley_floor": return valley_floor(w, h, d, o)  # Stage 193: open heightfield (skirted, no bottom)
    if t == "beam_cone": return beam_cone(w, h, d, o)  # Stage 127: open light shafts  # Stage 126: open by design too (glass / sky shells, double-sided)
    if t in SHAPES: return SHAPES[t](w, h, d, o)
    return None
