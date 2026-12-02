"""Stage 5: mobile-optimised export (level.json stays the editable master; level.glb stays the dev export).

  python3 pipeline/export_mobile.py levels/<name> [--profile performance|balanced|quality]

Writes levels/<name>/mobile/:
  level_mobile.glb     static meshes MERGED by material inside spatial cells (draw calls down, frustum culling still
                       works); small props merged into separate cells with a view distance; objects that effects animate
                       per node, hazards and the spawn marker stay separate nodes with their original names. Faces hidden
                       under opaque hazard liquid are removed. Textures capped per profile, WebP (EXT_texture_webp). Faces buried in / pressed against
                       solid boxes are removed (Stage 25). Merge lists (node -> source objects) live in mobile_manifest.json.
  background_mobile.glb  background with textures capped per profile
  collision.json       authoritative lightweight colliders from level.json shapes (box/cylinder/convex/heightmap),
                       stairs as ramps, arches keep their opening, panels/decals excluded, hazards as areas
  collision.glb        same colliders as meshes named "<name>-convcolonly" / "-colonly" (Godot import creates static bodies)
  mobile_manifest.json merge map (node -> source objects), per-node shadows + visibility ranges, Godot import settings,
                       dev-vs-mobile metrics incl. estimated visible draw calls from sampled third-person cameras
  apply_mobile.gd      Godot starter (UNTESTED): visibility ranges, shadow flags, hazard Area3Ds from the manifest
"""
import json, math, os, shutil, sys, numpy as np, trimesh
from trimesh.transformations import quaternion_from_matrix
from glb_tools import dedupe_images, downscale_images, set_node_extras, restore_images, add_skins
from glb_stats import stats

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILES = {
    "performance": dict(cell=64, tex_max=256, bg_tex_max=64, prop_range=45, small=2.0, webp=78),
    "balanced": dict(cell=48, tex_max=512, bg_tex_max=128, prop_range=70, small=2.0, webp=80),
    "quality": dict(cell=32, tex_max=1024, bg_tex_max=256, prop_range=110, small=2.0, webp=88),
}
NO_COLLISION = {"panel", "group"}
CONVEX_FROM_MESH = {"rock", "cliff", "tank", "machinery", "spire", "roof", "pipe_elbow", "vent", "ramp"}


def world_matrices(L):
    from build_level import node_matrix
    W, by = {}, {o["name"]: o for o in L["objects"]}
    def get(n):
        if n not in W:
            o = by[n]; W[n] = (get(o["parent"]) if o.get("parent") in by else np.eye(4)) @ node_matrix(o)
        return W[n]
    for n in by: get(n)
    return W, by


def quat_xyzw(M):
    w, x, y, z = quaternion_from_matrix(M); return [round(float(v), 5) for v in (x, y, z, w)]


def colliders(L, level_dir=None):
    """Lightweight collision primitives in world space from level.json (not from render meshes)."""
    import shapes
    from build_level import shape as render_shape
    W, by = world_matrices(L); hazards = set(L.get("hazards", [])); out, haz = [], []
    hazard_mats = {by[h].get("material") for h in hazards if h in by}  # e.g. toxic falls share the pool's material -> also hazards
    hazards |= {o["name"] for o in L["objects"] if o.get("material") in hazard_mats and o.get("collision") is not True}
    for o in L["objects"]:
        t = o["type"]; M = W[o["name"]]
        if t in NO_COLLISION or o.get("collision") is False: continue
        if o.get("lift") or o.get("floater"): continue  # Stage 108: a lift pad's collider moves with it (apply_effects.gd _lift), never a static one
        if t == "stream" and o["name"] not in hazards: continue  # Stage 8: liquid is never a solid collider
        if o["name"] in hazards:
            b = render_shape(o).bounds; c = np.array([[x, y, z, 1] for x in b[:, 0] for y in b[:, 1] for z in b[:, 2]]) @ M.T
            haz.append(dict(name=o["name"], shape="box_area", center=((c[:, :3].min(0) + c[:, :3].max(0)) / 2).round(3).tolist(),
                            size=(c[:, :3].max(0) - c[:, :3].min(0)).round(3).tolist(), rotation=[0, 0, 0, 1])); continue
        R = M.copy(); R[:3, 3] = 0
        def box(nm, w, h, d, local=(0, 0, 0)):
            c = M @ [local[0], local[1] + h / 2, local[2], 1]
            out.append(dict(name=nm, source=o["name"], shape="box", center=c[:3].round(3).tolist(), size=[round(w, 3), round(h, 3), round(d, 3)], rotation=quat_xyzw(R)))
        if t == "terrain":
            out.append(dict(name=o["name"], source=o["name"], shape="heightmap", origin=M[:3, 3].round(3).tolist(), cell=o["cell"], heights=o["heights"]))
            continue
        if o.get("collision_mesh"):  # concave on purpose (cave, arch, overhang, tunnel berm): a hull would fill the opening
            m = render_shape(o); v = (np.c_[m.vertices, np.ones(len(m.vertices))] @ M.T)[:, :3]
            out.append(dict(name=o["name"], source=o["name"], shape="mesh", vertices=v.round(3).tolist(), faces=m.faces.tolist())); continue
        w, h, d = o["size"]
        if t == "rail_run":  # one thin convex wall per polyline segment, following the slope (a hull of the whole run would fill corners)
            P = np.asarray(o["points"], float)
            for k, (a, b) in enumerate(zip(P[:-1], P[1:])):
                f = b - a; f[1] = 0; f /= max(np.linalg.norm(f), 1e-6); s = np.array([-f[2], 0, f[0]]) * max(d, 0.05) / 2
                pts = [a + s, a - s, b + s, b - s]; pts += [p + [0, h, 0] for p in pts]
                out.append(dict(name=f"{o['name']}_{k + 1:02d}", source=o["name"], shape="convex", points=(np.c_[np.array(pts), np.ones(8)] @ M.T)[:, :3].round(3).tolist()))
            continue
        if t in ("box", "boundary", "railing", "ibeam"):
            box(o["name"], w, h, d)
        elif t == "cylinder":
            c = M @ [0, h / 2, 0, 1]
            out.append(dict(name=o["name"], source=o["name"], shape="cylinder", center=c[:3].round(3).tolist(), radius=round(min(w, d) / 2, 3), height=round(h, 3), rotation=quat_xyzw(R)))
        elif t == "arch":  # keep the opening passable: two piers + lintel
            ow = w * o.get("opening", 0.6); oh = h * o.get("opening_h", 0.75); pw = (w - ow) / 2
            box(o["name"] + "_PierL", pw, h, d, (-(ow + pw) / 2, 0, 0)); box(o["name"] + "_PierR", pw, h, d, ((ow + pw) / 2, 0, 0))
            box(o["name"] + "_Lintel", ow, h - oh, d, (0, oh, 0))
        elif t == "stairs":  # smooth ramp collider: friendlier for character controllers, far fewer shapes
            pts = np.array([[-w/2, 0, -d/2], [w/2, 0, -d/2], [-w/2, 0, d/2], [w/2, 0, d/2], [-w/2, h, d/2], [w/2, h, d/2]])
            out.append(dict(name=o["name"], source=o["name"], shape="convex", points=(np.c_[pts, np.ones(6)] @ M.T)[:, :3].round(3).tolist()))
        elif t in CONVEX_FROM_MESH or t in shapes.SHAPES:
            hull = render_shape(o).convex_hull; v = hull.vertices
            if len(v) > 32: v = trimesh.convex.convex_hull(v[np.linspace(0, len(v) - 1, 32).astype(int)]).vertices  # cap point count
            out.append(dict(name=o["name"], source=o["name"], shape="convex", points=(np.c_[v, np.ones(len(v))] @ M.T)[:, :3].round(3).tolist()))
    if isinstance(L.get("terrain"), dict):  # Stage 9: one HeightMapShape3D per terrain chunk + scatter trunks / boulders
        from terrain import Terrain
        TR = Terrain(L["terrain"], level_dir)
        for i, j in TR.chunk_ids(): out.append(dict(name=f"TR_{i}_{j}", source="terrain", **TR.collider(i, j)))
        tj = os.path.join(level_dir or ".", "terrain.json")
        if level_dir and os.path.exists(tj):
            from scatter import colliders as sc_col
            out += sc_col(L, json.load(open(tj)))
    return out, haz


def collider_mesh(c):
    if c["shape"] == "box":
        m = trimesh.creation.box(c["size"]); x, y, z, w = c["rotation"]
        T = trimesh.transformations.quaternion_matrix([w, x, y, z]); T[:3, 3] = c["center"]; m.apply_transform(T); return m
    if c["shape"] == "cylinder":
        m = trimesh.creation.cylinder(radius=c["radius"], height=c["height"], sections=12)
        m.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0])); x, y, z, w = c["rotation"]
        T = trimesh.transformations.quaternion_matrix([w, x, y, z]); T[:3, 3] = c["center"]; m.apply_transform(T); return m
    if c["shape"] == "convex":
        return trimesh.convex.convex_hull(np.array(c["points"]))
    if c["shape"] == "mesh":
        return trimesh.Trimesh(np.array(c["vertices"]), np.array(c["faces"]), process=False)
    if c["shape"] == "heightmap":
        h = np.array(c["heights"], float); nz, nx = h.shape; zz, xx = np.mgrid[:nz, :nx] * c["cell"]
        v = np.c_[xx.ravel(), h.ravel(), zz.ravel()] + c["origin"]; i = np.arange(nz * nx).reshape(nz, nx)
        a, b, cc, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
        return trimesh.Trimesh(v, np.r_[np.c_[a, d, cc], np.c_[a, cc, b]])


# ---------------------------------------------------------------- visible draw-call estimate (frustum + distance culling)
def frustum_planes(pos, yaw, pitch, vfov=70, aspect=19.5 / 9, far=800):
    f = np.array([-math.sin(yaw) * math.cos(pitch), math.sin(pitch), -math.cos(yaw) * math.cos(pitch)])
    r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    tv = math.tan(math.radians(vfov) / 2); th = tv * aspect; P = []
    for n in (np.cross(u, f + r * th), np.cross(f - r * th, u), np.cross(r, f - u * tv), np.cross(f + u * tv, r)):
        n = n / np.linalg.norm(n); P.append((n, -n @ pos))
    P.append((f, -f @ pos - 0.1)); P.append((-f, f @ pos + far)); return P


def visible(boxes, planes):
    lo, hi = boxes[:, 0], boxes[:, 1]; ok = np.ones(len(boxes), bool)
    for n, d in planes:
        p = np.where(n > 0, hi, lo); ok &= (p @ n + d) >= 0
    return ok


def node_list(glb, ranges=None):
    """[(node, aabb, triangles, (range_begin, range_end))]; ranges: node -> end or (begin, end)."""
    s = trimesh.load(glb, force="scene"); out = []
    for node in s.graph.nodes_geometry:
        M, g = s.graph[node]; m = s.geometry[g]; b = m.bounds
        c = np.array([[x, y, z, 1] for x in b[:, 0] for y in b[:, 1] for z in b[:, 2]]) @ M.T
        r = (ranges or {}).get(node, 0); r = r if isinstance(r, tuple) else (0, r)
        out.append((node, np.array([c[:, :3].min(0), c[:, :3].max(0)]), len(m.faces), r))
    return out


def estimate(L, nodes, far=800):
    pts = [L["spawn"]["position"]] + [[(w["min"][0] + w["max"][0]) / 2, w["y"], (w["min"][1] + w["max"][1]) / 2] for w in L.get("walkable", [])]
    B = np.array([n[1] for n in nodes]); T = np.array([n[2] for n in nodes]); R = np.array([n[3][1] for n in nodes], float); R0 = np.array([n[3][0] for n in nodes], float)
    C = (B[:, 0] + B[:, 1]) / 2; draws, tris = [], []
    for p in pts:
        head = np.array(p, float) + [0, 1.9, 0]
        for yaw in np.radians(np.arange(0, 360, 45)):
            cam = head + 5 * np.array([math.sin(yaw), 0.35, math.cos(yaw)]) / np.linalg.norm([1, 0.35])  # behind & above
            vis = visible(B, frustum_planes(cam, yaw, math.radians(-12), far=far))
            dist = np.linalg.norm(C - cam, axis=1); vis &= ((R <= 0) | (dist <= R)) & (dist >= R0)  # visibility_range_begin / end
            draws.append(int(vis.sum())); tris.append(int(T[vis].sum()))
    return dict(cameras=len(draws), visible_draw_calls_mean=round(float(np.mean(draws)), 1), visible_draw_calls_max=int(max(draws)),
                visible_triangles_mean=int(np.mean(tris)), visible_triangles_max=int(max(tris)))


def _terrain_mobile(L, level_dir, src, nodes, scene, manifest_nodes, ranges, extras, glow):
    """Stage 9: terrain chunks as LOD0/1/2 nodes with complementary visibility ranges (borders full-res: crack-free at
    any LOD mix), middle ring + water as plain nodes, scatter nodes with their view distance (vegetation stops there)."""
    from terrain import Terrain, textured, lod_settings, shifted
    from materials import make_material
    TR = Terrain(L["terrain"], level_dir); r0, r1 = lod_settings(L["terrain"])["ranges"]; mobj = {}
    for node, M, g in nodes: mobj[src.geometry[g].visual.material.name] = src.geometry[g].visual.material
    tj = os.path.join(level_dir, "terrain.json"); inst = json.load(open(tj)).get("instances", {}) if os.path.exists(tj) else {}
    margin = 4.0
    for i, j in TR.chunk_ids():
        b = TR.chunk_bounds(i, j); G = TR.grid(); C = TR.C
        c = np.array([(b[0] + b[2]) / 2, float(G["H"][i * C:(i + 1) * C + 1, j * C:(j + 1) * C + 1].mean()), (b[1] + b[3]) / 2])
        for lod, (rb, re) in enumerate(((0, r0 + margin), (r0, r1 + margin), (r1, 0))):
            for mname, m in sorted(TR.chunk_mesh(i, j, lod, broad=lod > 0, far=lod == 2, L=L).items()):
                if mname not in mobj and mname != "ter_far": mobj[mname] = make_material(mname, L["materials"][mname])[0]
                m = shifted(m, -c); textured(m, mobj.get(mname)); node = f"TR_{i}_{j}_{mname[4:]}_L{lod}"
                if mname == "ter_far": node = f"TR_{i}_{j}_L2_far"
                scene.add_geometry(m, node_name=node, geom_name=node, transform=trimesh.transformations.translation_matrix(c)); ranges[node] = (rb, re)
                info = dict(node=node, kind=f"terrain_lod{lod}", material=mname, triangles=int(len(m.faces)), visibility_range_begin=rb, visibility_range_end=re,
                            cast_shadow=lod == 0, source_objects=[f"terrain chunk TR_{i}_{j}"])
                manifest_nodes.append(info); extras[node] = dict(kind=info["kind"], chunk=f"TR_{i}_{j}", lod=lod, visibility_range_begin=rb, visibility_range_end=re,
                                                               visibility_range_margin=margin, cast_shadow=lod == 0)
    for node, M, g in nodes:
        if node.startswith("TR_"): continue
        m = src.geometry[g]; mat = m.visual.material.name; rng = 0; kind = {"TRM": "terrain_middle", "TW": "water"}.get(node.split("_")[0], "scatter")
        if kind == "scatter":
            sid = node.split("_", 1)[1].split("__")[0]; rng = inst.get(sid, {}).get("nodes", {}).get(node, 160)
        scene.add_geometry(m, node_name=node, geom_name=node, transform=M); ranges[node] = (0, rng)
        manifest_nodes.append(dict(node=node, kind=kind, material=mat, triangles=int(len(m.faces)), visibility_range_end=rng,
                                   cast_shadow=kind == "scatter" and node.startswith("SC_"), source_objects=[node],
                                   reason={"terrain_middle": "middle zone (no collision, not playable)", "water": "water surface", "scatter": "instanced scatter (merged per cell)"}[kind]))
        extras[node] = dict(kind=kind, visibility_range_end=rng, cast_shadow=manifest_nodes[-1]["cast_shadow"])


def _occluders(L, level_dir, keep, P):
    """Boxes that hide what is pressed against / buried in them on mobile: opaque "box" objects with a matching box
    collider, never cutaway (the preview hides those), never moving (mobile group / merge false), never effect targets
    or hazards, never glass / alpha, and big or static (small props get a visibility range: they would leave holes)."""
    by = {o["name"]: o for o in L["objects"]}; mats = L.get("materials", {}); out = []
    cols, _ = colliders(L, level_dir)
    for c in cols:
        o = by.get(c.get("source"))
        if c["shape"] != "box" or not o or o.get("type") != "box" or o.get("cutaway") or o["name"] in keep: continue
        mb = o.get("mobile") or {}
        if mb.get("group") or mb.get("merge") is False or (mats.get(o.get("material")) or {}).get("alpha") or o.get("material") in ("glass", "ink"): continue
        if not np.allclose(sorted(c["size"]), sorted(o["size"]), atol=0.02): continue  # collider == the visible box
        if max(o["size"]) < P["small"] and not mb.get("static"): continue
        R = trimesh.transformations.quaternion_matrix([c["rotation"][3]] + list(c["rotation"][:3]))[:3, :3]
        out.append((c["source"], np.asarray(c["center"], float), np.asarray(c["size"], float) / 2, R))
    return out


def _hidden(m, occ, own, gap=0.03, eps=0.005):
    """Faces of world-space mesh m whose three corners, nudged gap metres out along the face normal, all lie inside ONE
    occluder box (other than the face's own object): the whole face is covered by that box (boxes are convex)."""
    tri = m.triangles; n = m.face_normals; c = tri.mean(1, keepdims=True)
    pts = (tri * 0.99 + c * 0.01) + n[:, None, :] * gap  # (F, 3, 3)
    lo, hi = pts.reshape(-1, 3).min(0), pts.reshape(-1, 3).max(0); hid = np.zeros(len(tri), bool)
    for name, ctr, h, R in occ:
        if name == own: continue
        r = np.abs(R).dot(h)
        if np.any(ctr - r > hi) or np.any(ctr + r < lo): continue  # AABB reject
        loc = (pts - ctr) @ R; hid |= np.all(np.abs(loc) <= h - eps, axis=(1, 2))
    return hid


# ---------------------------------------------------------------- export
def _joint_weights(o, V, joints):
    """Stage 65: (N, 4) joint indices + weights for an object's vertices. mobile.joint = joint name (rigid), or [a, b] with
    mobile.blend = [p0, p1] (world): weights slide from a to b along p0 -> p1 (hose cables bend with the arm)."""
    names = [j["name"] for j in joints]; mb = o.get("mobile") or {}; j = mb.get("joint", names[0]); n = len(V)
    J = np.zeros((n, 4), int); W = np.zeros((n, 4))
    if isinstance(j, str): J[:, 0] = names.index(j); W[:, 0] = 1.0; return J, W
    p0, p1 = np.asarray(mb["blend"], float); d = p1 - p0; t = np.clip((np.asarray(V) - p0) @ d / max(d @ d, 1e-9), 0, 1)
    J[:, 0], J[:, 1] = names.index(j[0]), names.index(j[1]); W[:, 0], W[:, 1] = 1 - t, t; return J, W


def plain_palette(L, FX, block=8, per_row=16):
    """Stage 193 (opt-in "mobile": {"plain_atlas": true}): every PLAIN (flat colour, untextured), non-emissive material
    that no effect animates becomes one 8x8 block of a small sRGB palette texture; materials sharing metal / rough
    share ONE atlas material, so ~40 flat colours cost ~2 draw calls per cell instead of ~40. Returns
    {material: (atlas index, uv)} and the atlas materials [(name, PIL image, metal, rough)]."""
    from PIL import Image
    fx_mats = {e.get("target_material") for e in FX.get("effects", [])} - {None}
    cand = sorted(k for k, m in L["materials"].items() if m.get("plain") and not m.get("emissive") and k not in fx_mats and k != "ink" and m.get("alpha") is None)
    groups = {}
    for k in cand:
        m = L["materials"][k]; groups.setdefault((round(float(m.get("metal", 0.2)), 2), round(float(m.get("rough", 0.55)), 2)), []).append(k)
    out, atlases = {}, []
    for gi, ((metal, rough), ks) in enumerate(sorted(groups.items())):
        if len(ks) < 2: continue  # a lone colour gains nothing
        rows = (len(ks) + per_row - 1) // per_row; S = block * per_row; img = Image.new("RGB", (S, max(block, block * rows))); px = img.load()
        for i, k in enumerate(ks):
            mk = L["materials"][k]; cl = [min(1.0, max(0.0, float(v))) for v in mk.get("color", [0.5, 0.5, 0.5])[:3]]
            if not mk.get("srgb"): cl = [12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055 for v in cl]  # a linear factor -> sRGB texel
            c = tuple(int(round(v * 255)) for v in cl); bx, by = (i % per_row) * block, (i // per_row) * block
            for yy in range(by, by + block):
                for xx in range(bx, bx + block): px[xx, yy] = c
            out[k] = (len(atlases), ((bx + block / 2) / S, 1 - (by + block / 2) / img.size[1]))  # texel-block centre (trimesh v up)
        atlases.append((f"plain_atlas_{gi}", img, metal, rough))
    return out, atlases


def export(level_dir, profile=None):
    L = json.load(open(os.path.join(level_dir, "level.json"))); mob = L.get("mobile", {})
    profile = profile or mob.get("profile") or L.get("environment", {}).get("quality", "balanced")
    P = dict(PROFILES[profile], **{k: v for k, v in mob.items() if k in PROFILES[profile]})  # per-level overrides (e.g. "cell": 64)
    out_dir = os.path.join(level_dir, "mobile"); os.makedirs(out_dir, exist_ok=True)
    fxp = os.path.join(level_dir, "effects.json"); FX = json.load(open(fxp)) if os.path.exists(fxp) else {"effects": []}
    keep = set(L.get("hazards", [])) | {o["name"] for o in L["objects"] if o.get("mobile", {}).get("merge") is False}
    fx_merge = {}  # node -> merged FX node: an effect's shader targets become ONE node (one draw call, one material override)
    for e in FX["effects"]:
        if e["category"] == "surface_shader":
            tg = e.get("targets", []); keep |= set(tg)
            if len(tg) > 1 and not set(tg) & set(L.get("hazards", [])):
                for n in tg: fx_merge[n] = "FX_" + e["id"]
    by = {o["name"]: o for o in L["objects"]}
    cull_y = mob.get("cull_below_y")
    if cull_y is None and L.get("hazards"):
        cull_y = max(o["position"][1] + o["size"][1] for o in L["objects"] if o["name"] in L["hazards"] and o.get("size"))
    occ = _occluders(L, level_dir, keep, P) if mob.get("cull_hidden", True) else []
    src = trimesh.load(os.path.join(level_dir, "level.glb"), force="scene")
    scene = trimesh.Scene(); groups, removed, removed_hidden, gone = {}, 0, 0, set(); separate = []; terrain_nodes = []
    PAL, PMAT = ({}, [])
    if mob.get("plain_atlas"):
        PAL, at = plain_palette(L, FX); PMAT = [trimesh.visual.material.PBRMaterial(name=nm, baseColorTexture=img, metallicFactor=mt, roughnessFactor=rf) for nm, img, mt, rf in at]
    for node in src.graph.nodes_geometry:
        M, g = src.graph[node]; m0 = src.geometry[g]; mat = getattr(getattr(m0.visual, "material", None), "name", "")
        if node.startswith("Boundary") or mat == "Collider_invisible": continue  # invisible walls live in collision only
        if node.startswith(("TR_", "TRM_", "TW_", "SC_", "SCN_")): terrain_nodes.append((node, M, g)); continue  # Stage 9: handled below
        if node in keep or by.get(node, {}).get("mobile", {}).get("merge") is False:
            separate.append((node, M, g)); continue
        m = m0.copy(); m.apply_transform(M)
        mg = by.get(node, {}).get("mobile", {}).get("group") or by.get(node.split("__")[0], {}).get("mobile", {}).get("group")
        if mg:  # "mobile": {"group": G}: merged per material into its own nodes G__<mat> (moving elevator car, cutaway ceiling)
            groups.setdefault(("G:" + mg, 0, 0, mat), []).append((node, m)); continue
        if cull_y is not None:  # faces entirely under opaque hazard liquid can never be seen
            hid = m.triangles[:, :, 1].max(1) < cull_y - 0.01
            if hid.any():
                removed += int(hid.sum()); m.update_faces(~hid); m.remove_unreferenced_vertices()
                if not len(m.faces): continue
        if occ and mat != "ink":  # faces buried in / pressed against a solid box can never be seen (Stage 25)
            hid = _hidden(m, occ, node.split("__")[0])
            if hid.any():
                removed_hidden += int(hid.sum()); m.update_faces(~hid); m.remove_unreferenced_vertices()
                if not len(m.faces): gone.add(node); continue  # wholly covered: never visible
        if mat in PAL:  # Stage 193: flat colour -> its palette block in the shared atlas material
            ai, uv = PAL[mat]; m.visual = trimesh.visual.TextureVisuals(uv=np.tile(uv, (len(m.vertices), 1)), material=PMAT[ai]); mat = PMAT[ai].name
        size = np.ptp(m.bounds, 0); c = m.bounds.mean(0)
        small = size.max() < P["small"] and not by.get(node, {}).get("mobile", {}).get("static")  # "mobile": {"static": true} = architectural detail, merged with the static cell
        if mat == "ink":  # cartoon outline shells: untextured + cheap -> coarse cells (4x), never split off as props (fewer draw calls)
            ic = P["cell"] * 4; o0 = np.add(L["bounds"]["min"], L["bounds"]["max"]) / 2 - ic / 2  # grid centred on the level (no split at x/z = 0)
            key = ("S", int((c[0] - o0[0]) // ic), int((c[2] - o0[2]) // ic), mat)
        else:  # cells on a grid starting at the level's min corner (a grid anchored at 0 splits a centred level in two; this one uses the fewest cells)
            g0 = np.asarray(L["bounds"]["min"], float)
            key = ("P" if small else "S", int((c[0] - g0[0]) // P["cell"]), int((c[2] - g0[2]) // P["cell"]), mat)
        groups.setdefault(key, []).append((node, m))
    manifest_nodes, ranges, extras, pick = [], {}, {}, {}
    glow = {k for k, v in L["materials"].items() if v.get("emissive")}
    SK = L.get("skeletons") or {}; sk_of = {gr: k for k, v in SK.items() for gr in v["groups"]}; skinned = {}
    for (kind, ix, iz, mat), items in sorted(groups.items()):
        name = f"{kind[2:]}__{mat}" if kind.startswith("G:") else f"M_{mat}_{ix}_{iz}" + ("_props" if kind == "P" else "")
        skn = sk_of.get(kind[2:]) if kind.startswith("G:") else None
        if skn:  # Stage 65: skinned group (robot arm): welded per part only - every vertex keeps its own joint
            for i in items: i[1].merge_vertices(merge_tex=False, merge_norm=False)
            m = trimesh.util.concatenate([i[1] for i in items]); JW = [_joint_weights(by.get(nd.split("__")[0], {}), mm.vertices, SK[skn]["joints"]) for nd, mm in items]
            skinned[name] = (skn, np.concatenate([a for a, _ in JW]), np.concatenate([b for _, b in JW]), np.asarray(m.vertices, float).copy())
        else:
            m = trimesh.util.concatenate([i[1] for i in items])
            m.merge_vertices(merge_tex=False, merge_norm=False)  # weld only identical position+UV (flat shading kept)
        scene.add_geometry(m, node_name=name, geom_name=name)
        rng = P["prop_range"] if kind == "P" else 0; ranges[name] = rng
        info = dict(node=name, kind="group" if kind.startswith("G:") else "props" if kind == "P" else "static", material=mat, triangles=int(len(m.faces)),
                    visibility_range_end=rng, cast_shadow=not (mat.split("__")[0] in glow or kind == "P" or mat == "ink"), source_objects=[i[0] for i in items])
        if kind.startswith("G:"): info["group"] = kind[2:]
        manifest_nodes.append(info); extras[name] = {k: info[k] for k in ("kind", "source_objects", "visibility_range_end", "cast_shadow") + (("group",) if "group" in info else ())}
        pick[name] = {n: [round(float(v), 2) for v in mm.bounds.ravel()] for n, mm in items}  # tap-to-identify in merged meshes (preview only: pick.json)
    fx_groups = {}
    for node, M, g in [x for x in separate if x[0] in fx_merge]:
        m = src.geometry[g].copy(); m.apply_transform(M); fx_groups.setdefault(fx_merge[node], []).append((node, m))
    for name, items in fx_groups.items():
        m = trimesh.util.concatenate([i[1] for i in items]); m.merge_vertices(merge_tex=False, merge_norm=False)
        scene.add_geometry(m, node_name=name, geom_name=name); mat = m.visual.material.name
        manifest_nodes.append(dict(node=name, kind="effect_target", material=mat, triangles=int(len(m.faces)), visibility_range_end=0,
                                   cast_shadow=mat.split("__")[0] not in glow, source_objects=[i[0] for i in items], reason="merged targets of one shader effect"))
        extras[name] = dict(kind="effect_target", source_objects=[i[0] for i in items])
        pick[name] = {n: [round(float(v), 2) for v in mm.bounds.ravel()] for n, mm in items}
    separate = [x for x in separate if x[0] not in fx_merge]
    for node, M, g in separate:
        scene.add_geometry(src.geometry[g], node_name=node, geom_name=g, transform=M)
        mat = src.geometry[g].visual.material.name
        manifest_nodes.append(dict(node=node, kind="separate", material=mat, triangles=int(len(src.geometry[g].faces)), visibility_range_end=0,
                                   cast_shadow=mat.split("__")[0] not in glow, source_objects=[node],
                                   reason="hazard" if node in L.get("hazards", []) else "animated by an effect / merge disabled"))
    if terrain_nodes: _terrain_mobile(L, level_dir, src, terrain_nodes, scene, manifest_nodes, ranges, extras, glow)
    sp = L["spawn"]; scene.graph.update(frame_from=scene.graph.base_frame, frame_to="PlayerSpawn",
                                        matrix=trimesh.transformations.translation_matrix(sp["position"]) @ trimesh.transformations.euler_matrix(0, math.radians(sp["yaw_deg"]), 0))
    lg = os.path.join(out_dir, "level_mobile.glb"); scene.export(lg)
    if skinned: add_skins(lg, {k: v["joints"] for k, v in SK.items()}, skinned)
    restore_images(lg, os.path.join(level_dir, "level.glb")); dedupe_images(lg)
    downscale_images(lg, P["tex_max"], hd=(L.get("mobile") or {}).get("hd_textures")); set_node_extras(lg, extras)  # Stage 178: hero screens may keep more pixels
    if terrain_nodes:
        from glb_tools import far_material
        far_material(lg)
    if FX["effects"]:  # effects.json for the mobile scene: shader targets renamed to their merged FX node
        FXm = json.loads(json.dumps(FX)); src2node = {s_: mn["node"] for mn in manifest_nodes for s_ in mn.get("source_objects", [])}
        for e in FXm["effects"]:
            if e.get("targets"):  # FX-merged node, else the merged cell node that now contains the object
                e["targets"] = sorted({fx_merge.get(n) or src2node.get(n, n) for n in e["targets"] if n not in gone})
            for l in e.get("launches", []):  # Stage 49: per-column pods -> their merged group nodes
                l["targets"] = sorted({src2node.get(n, n) for n in l["targets"] if n not in gone})
        FXm["note"] = "Mobile copy of ../effects.json: targets renamed to merged nodes of level_mobile.glb. " + FX.get("note", "")
        json.dump(FXm, open(os.path.join(out_dir, "effects_mobile.json"), "w"), indent=1)
    bg_src = os.path.join(level_dir, "background.glb"); bg = None
    if os.path.exists(bg_src):
        bg = os.path.join(out_dir, "background_mobile.glb"); shutil.copy(bg_src, bg); downscale_images(bg, P["bg_tex_max"])
    elif os.path.exists(os.path.join(out_dir, "background_mobile.glb")): os.remove(os.path.join(out_dir, "background_mobile.glb"))  # stale (level lost its background)
    json.dump(pick, open(os.path.join(out_dir, "pick.json"), "w"), separators=(",", ":"))  # preview tap-to-identify; not part of the game package
    from glb_tools import slim  # Stage 16: 16-bit indices, no normal / ORM maps on toon materials, unused images dropped
    toon = {k for k, v in L["materials"].items() if v.get("toon")} | {"bg_" + l["id"].lower() for l in L.get("environment", {}).get("background", []) if l.get("toon")}
    slim_report = {os.path.basename(f): slim(f, toon, drop_extras=("source_objects",), webp=P["webp"] or None) for f in (lg, bg) if f}  # Stage 25: merge lists live in the manifest / pick.json
    if PMAT:
        from glb_tools import quantize_uv
        quantize_uv(lg, "plain_atlas_")  # Stage 193: palette UVs as 16-bit
    cols, haz = colliders(L, level_dir)
    json.dump(dict(note="World-space colliders generated from level.json shapes. Godot: BoxShape3D / CylinderShape3D / ConvexPolygonShape3D / "
                        "HeightMapShape3D (cell size = 'cell'). Hazards are areas (Area3D), not solid. Triggers (level exits) are areas too.",
                        colliders=cols, hazards=haz, triggers=L.get("exits", []), entrances=L.get("entrances", []), gates=L.get("gates", []), encounters=L.get("encounters", []), crushers=L.get("crushers", []), terminals=L.get("terminals", []), risers=L.get("risers", []), winds=L.get("winds", []), pickups=L.get("pickups", []), saws=L.get("saws", []), belts=L.get("belts", []), kills=L.get("kills", []), sweepers=L.get("sweepers", []), lifts=L.get("lifts", []), jets=L.get("jets", []), floaters=L.get("floaters", []), characters=L.get("characters", []), boss_lifts=L.get("boss_lifts", [])),
              open(os.path.join(out_dir, "collision.json"), "w"), indent=1)
    cs = trimesh.Scene()
    for c in cols:
        m = collider_mesh(c); suffix = "-colonly" if c["shape"] == "heightmap" else "-convcolonly"
        cs.add_geometry(m, node_name=c["name"] + suffix, geom_name=c["name"] + suffix)
    cg = os.path.join(out_dir, "collision.glb"); cs.export(cg); slim_report["collision.glb"] = slim(cg, mesh_meta=False)
    shutil.copy(os.path.join(HERE, "godot_fx", "apply_mobile.gd"), out_dir)
    if isinstance(L.get("terrain"), dict): shutil.copy(os.path.join(HERE, "godot_fx", "apply_scatter_multimesh.gd"), out_dir)
    elif os.path.exists(os.path.join(out_dir, "apply_scatter_multimesh.gd")): os.remove(os.path.join(out_dir, "apply_scatter_multimesh.gd"))
    # ---- metrics: dev vs mobile (file + estimated visible draw calls from sampled third-person cameras)
    dev_glb = os.path.join(level_dir, "level.glb"); far = 800
    dev_nodes = [n for n in node_list(dev_glb) if not n[0].startswith("Boundary")]
    mob_nodes = node_list(lg, ranges); bg_nodes = node_list(bg_src) if bg else []
    fx_q = FX.get("totals", {}).get(profile, {})
    metrics = dict(profile=profile, note="File numbers are measured; draw calls / triangles visible and GPU memory are ESTIMATES (no device benchmark).",
                   dev=dict(level=stats(dev_glb), visible=estimate(L, dev_nodes + bg_nodes, far)),
                   mobile=dict(level=stats(lg), background=stats(bg) if bg else None, collision=dict(colliders=len(cols), hazards=len(haz), glb_kb=round(os.path.getsize(cg) / 1024)),
                               visible=estimate(L, mob_nodes + bg_nodes, far), hidden_faces_removed=removed, occluded_faces_removed=removed_hidden, occluded_objects=sorted(gone), effects_extra_draw_calls=fx_q.get("extra_draw_calls", 0),
                               effects_max_particles=fx_q.get("max_particles", 0),
                               slimmed_kb={k: [round(a / 1024), round(b / 1024)] for k, (a, b) in slim_report.items()}))
    godot = dict(project_settings={"rendering/textures/vram_compression/import_etc2_astc": True, "rendering/renderer/rendering_method.mobile": "mobile",
                                   "rendering/lights_and_shadows/directional_shadow/size.mobile": 2048, "rendering/anti_aliasing/quality/msaa_3d": "2x"},
                 import_level_glb={"meshes/generate_lods": True, "meshes/light_baking": "Static Lightmaps (optional)", "textures": "VRAM Compressed (Godot compresses embedded images to ASTC/ETC2 on import)"},
                 import_collision_glb="nodes named *-convcolonly / *-colonly become StaticBody3D colliders; meshes are discarded",
                 directional_light={"shadow_enabled": False, "note": "indoor level: the roof would shadow the whole hall"} if L.get("environment", {}).get("indoor") else {"shadow_enabled": True, "directional_shadow_mode": "PSSM 2 splits", "directional_shadow_max_distance": 60},
                 note="Settings are recommendations for Godot 4 mobile; not verified in Godot here. KTX2/Basis is not used: Godot re-compresses on import.")
    M = dict(generated_by="image-to-level Stage 5 (pipeline/export_mobile.py)", profile=profile, settings=P, files=dict(
        level="level_mobile.glb", background="background_mobile.glb" if bg else None, collision="collision.glb", collision_data="collision.json",
        effects="effects_mobile.json" if FX["effects"] else None, environment="../environment.json"), godot=godot, metrics=metrics, nodes=manifest_nodes)
    json.dump(M, open(os.path.join(out_dir, "mobile_manifest.json"), "w"), indent=1)
    d, mm = metrics["dev"], metrics["mobile"]
    print(json.dumps(dict(profile=profile, dev=dict(kb=d["level"]["glb_kb"], tris=d["level"]["triangles"], draws=d["level"]["draw_calls_unbatched"], vis=d["visible"]["visible_draw_calls_mean"]),
                          mobile=dict(kb=mm["level"]["glb_kb"], tris=mm["level"]["triangles"], draws=mm["level"]["draw_calls_unbatched"], vis=mm["visible"]["visible_draw_calls_mean"],
                                      tex_gpu_mb=mm["level"]["tex_mem_gpu_compressed_mb"], colliders=len(cols), hidden_faces_removed=removed, occluded_faces_removed=removed_hidden))))
    return M


if __name__ == "__main__":
    prof = sys.argv[sys.argv.index("--profile") + 1] if "--profile" in sys.argv else None
    export(sys.argv[1], prof)
