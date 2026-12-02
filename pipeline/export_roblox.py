"""Stage 192: export a generated level to a Roblox place file (.rbxlx, XML) - native Parts only (no uploaded meshes or
textures needed), so it opens straight in Roblox Studio.

    python3 pipeline/export_roblox.py levels/<name> [out.rbxlx]

Format: mirrors known-good files from rojo-rbx/rbx-test-files (Part: Color3uint8 0xFFRRGGBB, lowercase "size", token
"shape" 0 Ball / 1 Block / 2 Cylinder, token "Material"; Lighting Color3 R/G/B; scripts as ProtectedString CDATA) and enum
values from the rbx-dom reflection database (Material Plastic 256, SmoothPlastic 272, Neon 288, Wood 512, WoodPlanks 528,
Marble 784, Slate 800, Concrete 816, Brick 848, Cobblestone 880, Metal 1088, Grass 1280, Sand 1296, Fabric 1312, Ice 1536,
Glass 1568, ForceField 1584, Water 2048, Carpet 2305, ClayRoofTiles 2307, Plaster 2310; MeshType Sphere 3; NormalId
Back 2; Technology Future 4). Roblox Cylinder parts are round about their local X (the pipeline's cylinders about Y).

Geometry: every level.json object becomes Parts in metres / metres_per_stud (levels/<name>/gameplay.json "roblox",
default 0.28): box -> Block, cylinder / pole -> Cylinder (rings -> block segments), stairs -> one Block per step,
ramp -> a tilted slab, roof (gable) -> two roof planes, spire -> stepped tiers, dome / ball / gem -> an ellipsoid (Block
+ SpecialMesh Sphere), panel -> a thin Block (a SurfaceGui TextLabel when the object has "roblox_text"), anything else
-> its oriented bounding box (counted as approximated). boundary -> invisible colliders. Materials map from the level's
material roles (glow -> Neon, alpha -> Glass ...), overridden by levels/<name>/roblox.json {"materials": {role:
{"color": "#RRGGBB", "material": "WoodPlanks", "transparency": 0.0}}}. Parts go in Workspace/Level/<element> folders.

Scripts: levels/<name>/roblox/src/<Service>/... (Rojo layout): *.server.luau -> Script, *.client.luau -> LocalScript,
other *.luau -> ModuleScript; folders -> Folder. Services: ServerScriptService, ReplicatedStorage, StarterPlayerScripts
(under StarterPlayer), StarterGui, ServerStorage.
"""
import json, math, os, sys, uuid
import numpy as np
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from trimesh.transformations import euler_matrix, translation_matrix

MATERIAL = {"Plastic": 256, "SmoothPlastic": 272, "Neon": 288, "Wood": 512, "WoodPlanks": 528, "Marble": 784, "Slate": 800, "Concrete": 816, "Granite": 832,
            "Brick": 848, "Pebble": 864, "Cobblestone": 880, "Rock": 896, "Sandstone": 912, "CorrodedMetal": 1040, "DiamondPlate": 1056, "Foil": 1072, "Metal": 1088,
            "Grass": 1280, "LeafyGrass": 1284, "Sand": 1296, "Fabric": 1312, "Snow": 1328, "Ground": 1360, "Ice": 1536, "Glacier": 1552, "Glass": 1568, "ForceField": 1584,
            "Water": 2048, "Carpet": 2305, "CeramicTiles": 2306, "ClayRoofTiles": 2307, "RoofShingles": 2308, "Plaster": 2310, "Rubber": 2311}
SHAPE = {"Ball": 0, "Block": 1, "Cylinder": 2}
RZ90 = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], float)  # local x -> y (Roblox cylinder axis X -> the pipeline's Y)


def _ref():
    return "RBX" + uuid.uuid4().hex.upper()


def _f(v):
    return repr(round(float(v), 5))


class Doc:
    def __init__(self): self.out = []; self.counts = {}

    def item(self, cls, props, children=(), indent=1):
        t = "\t" * indent; self.counts[cls] = self.counts.get(cls, 0) + 1
        s = [f'{t}<Item class="{cls}" referent="{_ref()}">', f"{t}\t<Properties>"] + [t + "\t\t" + p for p in props] + [f"{t}\t</Properties>"]
        for c in children: s.append(c)
        s.append(f"{t}</Item>"); return "\n".join(s)


def P_bool(n, v): return f'<bool name="{n}">{"true" if v else "false"}</bool>'
def P_float(n, v): return f'<float name="{n}">{_f(v)}</float>'
def P_int(n, v): return f'<int name="{n}">{int(v)}</int>'
def P_tok(n, v): return f'<token name="{n}">{int(v)}</token>'
def P_str(n, v): return f'<string name="{n}">{escape(str(v))}</string>'
def P_v3(n, v): return f'<Vector3 name="{n}"><X>{_f(v[0])}</X><Y>{_f(v[1])}</Y><Z>{_f(v[2])}</Z></Vector3>'
def P_c3(n, c): return f'<Color3 name="{n}"><R>{_f(c[0])}</R><G>{_f(c[1])}</G><B>{_f(c[2])}</B></Color3>'
def P_c3u8(n, c):
    r, g, b = (max(0, min(255, int(round(v * 255)))) for v in c[:3]); return f'<Color3uint8 name="{n}">{(0xFF << 24) | (r << 16) | (g << 8) | b}</Color3uint8>'
def P_cf(n, pos, R):
    rr = "".join(f"<R{i}{j}>{_f(R[i][j])}</R{i}{j}>" for i in range(3) for j in range(3))
    return f'<CoordinateFrame name="{n}"><X>{_f(pos[0])}</X><Y>{_f(pos[1])}</Y><Z>{_f(pos[2])}</Z>{rr}</CoordinateFrame>'
def P_udim2(n, xs, xo, ys, yo): return f'<UDim2 name="{n}"><XS>{_f(xs)}</XS><XO>{int(xo)}</XO><YS>{_f(ys)}</YS><YO>{int(yo)}</YO></UDim2>'
def P_src(n, src): return f'<ProtectedString name="{n}"><![CDATA[{src.replace("]]>", "]]]]><![CDATA[>")}]]></ProtectedString>'  # split CDATA: the source survives byte for byte


def _hex(h):
    h = h.lstrip("#"); return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def material_map(L, over):
    """role -> (rgb, Roblox material name, transparency)."""
    out = {}
    for k, m in L["materials"].items():
        o = (over or {}).get(k) or {}
        col = list(m.get("emissive") if (m.get("type") == "glow" and m.get("emissive")) else m.get("color", [0.7, 0.7, 0.7]))[:3]
        if isinstance(m.get("accent"), str) and m.get("type") in ("neon_checker",): col = _hex(m["accent"])
        mat = "Neon" if m.get("type") == "glow" else "Glass" if m.get("alpha") is not None and m.get("alpha", 1) < 0.95 else \
              "Metal" if m.get("plain") and m.get("metal", 0) > 0.6 else "SmoothPlastic"
        tr = 0.0 if mat != "Glass" else round(min(0.85, max(0.3, 1 - float(m.get("alpha", 0.5)))), 2)
        if o.get("color"): col = _hex(o["color"]) if isinstance(o["color"], str) else o["color"]
        out[k] = (col, o.get("material", mat), float(o.get("transparency", tr)))
    out["_invisible"] = ([1, 1, 1], "SmoothPlastic", 1.0)
    return out


def world_matrices(L):
    by = {o["name"]: o for o in L["objects"]}; cache = {}
    def M(n):
        if n in cache: return cache[n]
        o = by[n]; r = np.radians(o.get("rotation", [0, 0, 0]))
        m = translation_matrix(o.get("position", [0, 0, 0])) @ euler_matrix(*r, "sxyz")
        if o.get("parent") in by: m = M(o["parent"]) @ m
        cache[n] = m; return m
    return M


def parts_for(o, Mw, k):
    """Primitive parts (cls, shape, centre (studs), R, size (studs), extra) for one object, plus an 'approx' flag."""
    t = o["type"]; w, h, d = (o.get("size") or [0, 0, 0]) + [0] * (3 - len(o.get("size") or []))
    R = Mw[:3, :3]; S = lambda v: np.asarray(v, float) / k; ctr = lambda lp: (Mw @ np.r_[lp, 1.0])[:3] / k
    if t in ("box", "boundary"): return [("Part", "Block", ctr([0, h / 2, 0]), R, S([w, h, d]), {})], False
    if t in ("cylinder", "pole") and not o.get("hole"):
        dia = (w + d) / 2; return [("Part", "Cylinder", ctr([0, h / 2, 0]), R @ RZ90, S([h, dia, dia]), {})], False
    if t == "cylinder":  # a ring: block segments round it
        n = max(8, int(o.get("hole_res", o.get("sections", 16)))); ro, ri = (w + d) / 4, float(o["hole"]); out = []
        for i in range(n):
            a = 2 * math.pi * (i + 0.5) / n; Ry = np.array([[math.cos(-a), 0, math.sin(-a)], [0, 1, 0], [-math.sin(-a), 0, math.cos(-a)]])
            rm = (ro + ri) / 2; seg = 2 * ro * math.tan(math.pi / n) * 1.02
            out.append(("Part", "Block", ctr([rm * math.cos(a), h / 2, rm * math.sin(a)]), R @ Ry, S([ro - ri, h, seg]), {}))
        return out, False
    if t == "stairs":
        n = max(2, int(round(h / 0.25))); out = []
        for i in range(n): out.append(("Part", "Block", ctr([0, h * (i + 1) / n / 2, -d / 2 + d / n * (i + 0.5)]), R, S([w, h * (i + 1) / n, d / n]), {}))
        return out, False
    if t == "ramp":  # a slab whose top is the slope (rises towards +z)
        L_ = math.hypot(h, d); ang = math.atan2(h, d); th = 0.3; Rx = np.array([[1, 0, 0], [0, math.cos(-ang), -math.sin(-ang)], [0, math.sin(-ang), math.cos(-ang)]])
        return [("Part", "Block", ctr([0, h / 2 - th / 2 * math.cos(ang), th / 2 * math.sin(ang)]), R @ Rx, S([w, th, L_]), {})], False
    if t == "roof":  # two roof planes over the gable
        out = []; along_x = w >= d; run = (d if along_x else w) / 2; L_ = math.hypot(run, h); ang = math.atan2(h, run); th = 0.25
        for sd in (-1, 1):
            if along_x:
                Rx = np.array([[1, 0, 0], [0, math.cos(sd * ang), -math.sin(sd * ang)], [0, math.sin(sd * ang), math.cos(sd * ang)]])
                out.append(("Part", "Block", ctr([0, h / 2, -sd * run / 2]), R @ Rx, S([w + 0.4, th, L_ + 0.3]), {}))
            else:
                Rz = np.array([[math.cos(-sd * ang), -math.sin(-sd * ang), 0], [math.sin(-sd * ang), math.cos(-sd * ang), 0], [0, 0, 1]])
                out.append(("Part", "Block", ctr([-sd * run / 2, h / 2, 0]), R @ Rz, S([L_ + 0.3, th, d + 0.4]), {}))
        return out, False
    if t == "spire":  # stepped tiers
        n = 5; return [("Part", "Block", ctr([0, h * (i + 0.5) / n, 0]), R, S([w * (1 - i / n), h / n, d * (1 - i / n)]), {}) for i in range(n)], False
    if t in ("dome", "gem", "ball"):
        cy = 0.0 if t == "dome" else h / 2; hh = 2 * h if t == "dome" else h
        return [("Part", "Block", ctr([0, cy, 0]), R, S([w, hh, d]), {"mesh": "Sphere"})], False
    if t == "panel":
        return [("Part", "Block", ctr([0, h / 2, 0.025]), R, S([w, h, 0.05]), {"text": o.get("roblox_text")})], False
    # anything else: its oriented bounding box
    import shapes, build_level
    try:
        m = build_level.shape(o); lo, hi = m.bounds; c = (lo + hi) / 2; sz = np.maximum(hi - lo, 0.05)
        return [("Part", "Block", ctr(c), R, S(sz), {})], True
    except Exception:
        return [], True


def part_xml(doc, name, shape, ctr, R, size, col, mat, tr, collide, extra, indent):
    cls = "Part"; props = [P_bool("Anchored", True), P_cf("CFrame", ctr, R), P_bool("CanCollide", collide), P_bool("CanTouch", collide),
                           P_bool("CastShadow", mat != "Neon" and tr < 0.5 and min(size) > 0.6), P_c3u8("Color3uint8", col), P_tok("Material", MATERIAL.get(mat, 272)),
                           P_str("Name", name), P_float("Transparency", tr), P_tok("shape", SHAPE[shape]), P_v3("size", [max(0.05, v) for v in size]),
                           P_tok("TopSurface", 0), P_tok("BottomSurface", 0)]
    kids = []
    if extra.get("mesh") == "Sphere":
        kids.append(doc.item("SpecialMesh", [P_tok("MeshType", 3), P_v3("Scale", [1, 1, 1]), P_str("Name", "Mesh")], indent=indent + 1))
    tx = extra.get("text")
    if tx:
        lab = doc.item("TextLabel", [P_str("Name", "Label"), P_float("BackgroundTransparency", 1), P_udim2("Size", 1, 0, 1, 0), P_str("Text", tx.get("text", "")),
                                     P_c3("TextColor3", _hex(tx["color"]) if isinstance(tx.get("color"), str) else tx.get("color", [1, 1, 1])), P_bool("TextScaled", True),
                                     P_float("TextStrokeTransparency", tx.get("stroke", 0.0)), P_c3("TextStrokeColor3", [0.03, 0.0, 0.06]),
                                     f'<Font name="FontFace"><Family><url>rbxasset://fonts/families/{tx.get("font", "FredokaOne")}.json</url></Family><Weight>{int(tx.get("weight", 700))}</Weight><Style>Normal</Style></Font>'],
                       indent=indent + 2)
        kids.append(doc.item("SurfaceGui", [P_str("Name", "Sign"), P_tok("Face", 2), P_tok("SizingMode", 1), P_float("PixelsPerStud", 25), P_float("LightInfluence", 0),
                                            P_float("Brightness", tx.get("brightness", 2.0))], [lab], indent=indent + 1))
    return doc.item(cls, props, kids, indent=indent)


def _lighting(doc, L, cfg):
    Lc = cfg.get("lighting", {})
    eff = [doc.item("Atmosphere", [P_str("Name", "Atmosphere"), P_c3("Color", Lc.get("atmosphere_color", [1.0, 0.72, 0.9])), P_c3("Decay", Lc.get("atmosphere_decay", [0.55, 0.3, 0.75])),
                                   P_float("Density", Lc.get("atmosphere_density", 0.32)), P_float("Glare", 0.5), P_float("Haze", 1.6), P_float("Offset", 0.1)], indent=2),
           doc.item("BloomEffect", [P_str("Name", "Bloom"), P_bool("Enabled", True), P_float("Intensity", Lc.get("bloom", 0.9)), P_float("Size", 28), P_float("Threshold", 0.92)], indent=2),
           doc.item("ColorCorrectionEffect", [P_str("Name", "Grade"), P_bool("Enabled", True), P_float("Brightness", 0.03), P_float("Contrast", 0.12), P_float("Saturation", 0.28),
                                              P_c3("TintColor", Lc.get("tint", [1.0, 0.94, 1.0]))], indent=2),
           doc.item("SunRaysEffect", [P_str("Name", "SunRays"), P_bool("Enabled", True), P_float("Intensity", 0.08), P_float("Spread", 0.6)], indent=2),
           doc.item("Sky", [P_str("Name", "Sky"), P_bool("CelestialBodiesShown", True), P_int("StarCount", 3000), P_float("SunAngularSize", 18), P_float("MoonAngularSize", 9)], indent=2)]
    return doc.item("Lighting", [P_str("Name", "Lighting"), P_c3("Ambient", Lc.get("ambient", [0.42, 0.28, 0.5])), P_float("Brightness", Lc.get("brightness", 2.2)),
                                 P_float("ClockTime", Lc.get("clock", 17.7)), P_c3("ColorShift_Top", Lc.get("shift_top", [1.0, 0.6, 0.85])), P_c3("ColorShift_Bottom", [0.3, 0.1, 0.5]),
                                 P_float("EnvironmentDiffuseScale", 1), P_float("EnvironmentSpecularScale", 1), P_float("ExposureCompensation", 0.15),
                                 P_c3("FogColor", Lc.get("fog", [0.9, 0.55, 0.85])), P_float("FogEnd", 100000), P_float("FogStart", 0), P_bool("GlobalShadows", True),
                                 P_c3("OutdoorAmbient", Lc.get("outdoor", [0.62, 0.42, 0.7])), P_bool("Outlines", False), P_token_safe("Technology", TECHNOLOGY[Lc.get("technology", "Future")]), P_float("GeographicLatitude", 20)],
                    eff, indent=1)


def P_token_safe(n, v): return P_tok(n, v)


TECHNOLOGY = {"Legacy": 0, "Voxel": 1, "Compatibility": 2, "ShadowMap": 3, "Future": 4}  # Enum.Technology (rbx-dom database)


def _scripts(doc, root, svc, indent):
    """Items for the files under root/<svc> (Rojo naming)."""
    base = os.path.join(root, svc); out = []
    if not os.path.isdir(base): return out
    def walk(d, ind):
        items = []
        for nm in sorted(os.listdir(d)):
            p = os.path.join(d, nm)
            if os.path.isdir(p): items.append(doc.item("Folder", [P_str("Name", nm)], walk(p, ind + 1), indent=ind)); continue
            if not nm.endswith(".luau"): continue
            src = open(p).read(); stem = nm[:-5]
            if stem.endswith(".server"): cls, stem = "Script", stem[:-7]
            elif stem.endswith(".client"): cls, stem = "LocalScript", stem[:-7]
            else: cls = "ModuleScript"
            pr = [P_str("Name", stem), P_src("Source", src)]
            if cls != "ModuleScript": pr.append(P_bool("Disabled", False))
            items.append(doc.item(cls, pr, indent=ind))
        return items
    return walk(base, indent)


def export(level_dir, out=None):
    L = json.load(open(os.path.join(level_dir, "level.json")))
    G = {}; gp = os.path.join(level_dir, "gameplay.json")
    if os.path.exists(gp): G = json.load(open(gp))
    k = float((G.get("roblox") or {}).get("metres_per_stud", 0.28))
    cfg = {}; cp = os.path.join(level_dir, "roblox.json")
    if os.path.exists(cp): cfg = json.load(open(cp))
    mats = material_map(L, cfg.get("materials")); Mw = world_matrices(L); doc = Doc()
    folders, approx, nparts = {}, [], 0; stats = dict(neon=0, transparent=0, no_collide=0)
    skip = set(cfg.get("skip_prefixes", [])); min_size = float(cfg.get("min_part_m", 0.0))
    for o in L["objects"]:
        if o["type"] == "group" or not o.get("size") or any(o["name"].startswith(p) for p in skip): continue
        if "roblox" not in o.get("engines", ("roblox",)): continue  # Stage 193: per-object engine flag (e.g. preview-only sky dressing)
        if min_size and max(o["size"]) < min_size and o["type"] != "boundary": continue
        prims, ap = parts_for(o, Mw(o["name"]), k)
        if ap: approx.append(o["name"])
        role = "_invisible" if o["type"] == "boundary" else o.get("material", "_invisible")
        col, mat, tr = mats.get(role, ([0.7, 0.7, 0.7], "SmoothPlastic", 0.0))
        if o.get("roblox_material"): mat = o["roblox_material"]
        if o.get("roblox_color"): col = _hex(o["roblox_color"])  # Stage 194: per-object colour (atlas panels: one material, many looks)
        collide = o.get("collision", True) is not False
        fold = (o.get("gen") or "Misc").split(".")[0]
        for i, (cls, shp, c, R, sz, ex) in enumerate(prims):
            nm = o["name"] if len(prims) == 1 else f"{o['name']}_{i + 1}"; stats["neon"] += mat == "Neon"; stats["transparent"] += tr > 0; stats["no_collide"] += not collide
            folders.setdefault(fold, []).append(part_xml(doc, nm, shp, c, R, sz, col, mat, tr, collide, ex, 4)); nparts += 1
    nlights = 0; ep = os.path.join(level_dir, "effects.json")  # point lights -> an invisible anchored part + PointLight (no shadows)
    if os.path.exists(ep) and cfg.get("lights", True):
        for e in json.load(open(ep)).get("effects", []):
            if e.get("type") != "point_light": continue
            q = (e.get("quality") or {}).get("balanced", {}); prm = q.get("params", {})
            if q.get("enabled") is False: continue
            for i, em in enumerate(e.get("emitters", [])):
                light = doc.item("PointLight", [P_str("Name", "Light"), P_bool("Enabled", True), P_bool("Shadows", False), P_c3("Color", prm.get("color", [1, 1, 1])),
                                                P_float("Brightness", round(1.5 * float(prm.get("energy", 1.0)), 3)), P_float("Range", min(60.0, float(prm.get("range", 12)) / k))], indent=5)
                folders.setdefault("Lights", []).append(doc.item("Part", [P_bool("Anchored", True), P_cf("CFrame", np.asarray(em["pos"], float) / k, np.eye(3)), P_bool("CanCollide", False),
                                                                          P_bool("CanTouch", False), P_bool("CastShadow", False), P_str("Name", f"{e['id']}_{i + 1}"), P_float("Transparency", 1.0),
                                                                          P_tok("shape", 1), P_v3("size", [1, 1, 1])], [light], indent=4)); nparts += 1; nlights += 1
    stats["lights"] = nlights
    level_items = [doc.item("Folder", [P_str("Name", f)], items, indent=3) for f, items in sorted(folders.items())]
    sp = L["spawn"]; spawn = doc.item("SpawnLocation", [P_bool("Anchored", True), P_cf("CFrame", np.asarray(sp["position"], float) / k + [0, 0.5, 0], np.eye(3)),
                                                        P_c3u8("Color3uint8", _hex(cfg.get("spawn_color", "#FF4FB8"))), P_tok("Material", 288), P_str("Name", "SpawnLocation"),
                                                        P_bool("Neutral", True), P_bool("Enabled", True), P_int("Duration", 0), P_v3("size", [8, 1, 8]), P_tok("shape", 1),
                                                        P_float("Transparency", 0.2), P_bool("CanCollide", True)], indent=2)
    ws = doc.item("Workspace", [P_str("Name", "Workspace"), P_bool("StreamingEnabled", bool(cfg.get("streaming", True))), P_float("FallenPartsDestroyHeight", cfg.get("void_y", -300))],
                  [doc.item("Folder", [P_str("Name", "Level")], level_items, indent=2), spawn], indent=1)
    root = os.path.join(level_dir, "roblox", "src")
    svcs = [ws, _lighting(doc, L, cfg)]
    for svc in ("ReplicatedStorage", "ServerScriptService", "ServerStorage", "StarterGui"):
        svcs.append(doc.item(svc, [P_str("Name", svc)], _scripts(doc, root, svc, 2), indent=1))
    sps = doc.item("StarterPlayerScripts", [P_str("Name", "StarterPlayerScripts")], _scripts(doc, root, "StarterPlayerScripts", 3), indent=2)
    svcs.append(doc.item("StarterPlayer", [P_str("Name", "StarterPlayer"), P_float("CharacterWalkSpeed", (G.get("roblox") or {}).get("walk_speed_studs", 16)),
                                           P_float("CharacterJumpPower", (G.get("roblox") or {}).get("jump_power", 50)), P_bool("CharacterUseJumpPower", True)], [sps], indent=1))
    xml = ('<roblox xmlns:xmime="http://www.w3.org/2005/05/xmlmime" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
           'xsi:noNamespaceSchemaLocation="http://www.roblox.com/roblox.xsd" version="4">\n\t<Meta name="ExplicitAutoJoints">true</Meta>\n\t<External>null</External>\n\t<External>nil</External>\n'
           + "\n".join(svcs) + "\n</roblox>\n")
    out = out or os.path.join(level_dir, "roblox", os.path.basename(os.path.normpath(level_dir)) + ".rbxlx")
    os.makedirs(os.path.dirname(out), exist_ok=True); open(out, "w").write(xml)
    rep = dict(file=out, parts=nparts, instances=sum(doc.counts.values()), classes=doc.counts, approximated=len(approx), approximated_objects=approx[:40],
               metres_per_stud=k, technology=(cfg.get("lighting") or {}).get("technology", "Future"), **stats, kb=round(os.path.getsize(out) / 1024, 1))
    json.dump(rep, open(os.path.join(os.path.dirname(out), "export_report.json"), "w"), indent=1)
    return rep


if __name__ == "__main__":
    r = export(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print(json.dumps({k: v for k, v in r.items() if k != "approximated_objects"}, indent=1))
