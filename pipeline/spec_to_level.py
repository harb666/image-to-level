"""Stage 7: scene spec -> level.json (deterministic; the CPU half of image -> level).

  python3 pipeline/spec_to_level.py levels/<name>/scene_spec.json [--force] [--dry-run]

Reads Claude's scene_spec.json (see SCENE_SPEC.md), validates it (scene_spec.py), assembles named objects with the
architecture modules (architecture.py), assigns role materials from the theme palette (+ per-role overrides and shared
variants), adds environment (Stage 2 sky/background), effects (Stage 4, "auto" rules), spawns, walkable areas, bounds,
and writes levels/<name>/level.json + gen_state.json. Then build with build_level.py (or run generate.py for the whole
pipeline).

Re-generation keeps manual edits: gen_state.json stores a hash of everything the generator produced last time. On the
next run, an object/material/effect/environment entry that was EDITED since (hash differs) is kept as edited, one that
was DELETED stays deleted, MANUALLY ADDED ones are kept, untouched generated ones are replaced by the new generation.
An existing level.json without gen_state.json (hand-made level) is never overwritten unless --force.
Every regeneration snapshots the previous level.json into .history/ (edit_level.py undo restores it).
"""
import copy, hashlib, json, math, os, sys
import architecture as A
import world as WM
from scene_spec import validate
from gameplay import load_gameplay

H = lambda v: hashlib.sha1(json.dumps(v, sort_keys=True).encode()).hexdigest()[:16]
INDOOR_LAYERS = {"factory_interior"}  # background layer types allowed under arena.ceiling (the rest is sky scenery)
UNITS = "metres, y-up; position = centre of object's base, in parent space; rotation = degrees XYZ"


def mode_of(spec):
    return "hybrid" if spec.get("world") and spec.get("arena") else "open" if spec.get("world") else "structured"


def generate(spec, G, level_dir=None):
    spec = copy.deepcopy(spec); ctx = A.Ctx(spec, G); ctx.level_dir = level_dir; ctx.TR = None
    ar, W = spec.get("arena"), spec.get("world"); auto = []
    fy = ar["floor"]["y"] if ar else float(W.get("base_y", 0.0)); ctx.floor_y = fy
    centre = tuple(ar.get("center", [0, 0])) if ar else tuple(W.get("center") or [(a + b) / 2 for a, b in zip(WM.extent_of(W)[:2], WM.extent_of(W)[2:])])
    if W: _, auto = WM.build_world(ctx, spec, W, fy, centre)  # Stage 9: terrain definition, pads, foundations, boundary, auto bridges
    if ar: A.arena(ctx, ar, fy)
    for ax in spec.get("annexes", []): A.arena(ctx, dict(ax, floor=ax.get("floor") or ar["floor"]), fy, pre=ax["id"] + "_")  # extra roofed wings (Stage 17)
    for t in spec.get("terrain", []):
        ctx.element = (t["id"], t.get("source", "visible")); A.terrain(ctx, t, fy)
    base_y = 0.0 if ar and ar["floor"]["kind"] == "hazard" else fy
    plats = {}
    for p in spec.get("platforms", []):
        ctx.element = (p["id"], p.get("source", "visible")); pb = base_y
        if ctx.TR is not None and not (ar and _in_arena(ar, p["center"])):  # on open terrain: supports reach below the lowest ground under it
            pb = A.ground_height(ctx, p["center"][0], p["center"][1], fy, max(p["size"]) / 2) - 0.6
        A.platform(ctx, p, pb, centre); plats[p["id"]] = p
    for c in spec.get("connections", []):
        ctx.element = (c["id"], c.get("source", "visible")); A.connection(ctx, c, plats[c["from"]], plats[c["to"]], fy)
    blocks = {}
    for s in spec.get("structures", []) + auto:
        ctx.element = (s["id"], s.get("source", "visible"))
        if s.get("from") and s.get("to") and not s.get("position") and not s.get("on"):  # line modules: wall, bridge, street, walkway, tunnel
            (ax, az), (bx, bz) = s["from"], s["to"]; x, z = (ax + bx) / 2, (az + bz) / 2; yaw = A.yaw_to(bx - ax, bz - az) if (ax, az) != (bx, bz) else 0.0
            y = s.get("y", A.ground_height(ctx, x, z, fy) if ctx.TR is not None else fy) if s["kind"] != "wall" else s.get("y", fy)
            if s["kind"] in ("bridge", "walkway") and "y" not in s and ctx.TR is not None:  # decks land on the banks at both ends, never on the bed
                import numpy as np
                t_ = np.linspace(0, 1, 41); L_ = math.hypot(bx - ax, bz - az) or 1; nx_, nz_ = -(bz - az) / L_, (bx - ax) / L_; hw_ = s.get("width", 5.0) / 2
                H_ = np.max([ctx.TR.height(ax + (bx - ax) * t_ + nx_ * o_, az + (bz - az) * t_ + nz_ * o_) for o_ in (-hw_, 0.0, hw_)], axis=0)  # across the deck width
                ya, yb = s.get("y_from", float(H_[:3].max()) + 0.1), s.get("y_to", float(H_[-3:].max()) + 0.1)
                lift = max(0.0, float((H_ + 0.12 - (ya + (yb - ya) * t_)).max()))  # the whole deck clears the ground under it
                s = dict(s, y_from=round(ya + lift, 2), y_to=round(yb + lift, 2)); y = (s["y_from"] + s["y_to"]) / 2
        else: x, y, z, yaw = A._place(ctx, s, plats, fy, centre)
        A.STRUCTURES[s["kind"]](ctx, s, x, y, z, yaw)
        if s.get("on"):
            blocks.setdefault(s["on"], []).append((x, z, max(s.get("size", [2, 2, 2])[0], s.get("size", [2, 2, 2])[-1]) / 2 + 0.8))
            ctx.platform_blocks = getattr(ctx, "platform_blocks", []) + [blocks[s["on"]][-1]]  # cover keeps clear of it
    for p in spec.get("pipes", []):
        ctx.element = (p["id"], p.get("source", "visible")); A.pipe(ctx, p, fy, ar or {"center": list(centre), "size": [0, 0]})
    A.clear_outlets(ctx)  # Stage 30: no TV / machine in front of a pour
    A.party_walls(ctx)
    A.place_covers(ctx)  # after connections: cover never stands in a landing (Stage 8)
    A.dress_ceilings(ctx)  # Stage 18: "varied" ceilings, after every deck exists (lamp pods keep headroom)
    A.cut_doorways(ctx)  # Stage 77: doorways cut through walls built earlier (exit hall)
    A.bore_tunnels(ctx, spec)  # Stage 69: arched water tunnels through walls (before the slime decals / corrosion see the walls)
    if spec.get("omit"):  # Stage 70: generated pieces the level does without (e.g. one wall light strip), children included
        import fnmatch
        gone = {o["name"] for o in ctx.objects if any(fnmatch.fnmatchcase(o["name"], p_) for p_ in spec["omit"])}; n0 = -1
        while len(gone) != n0: n0 = len(gone); gone |= {o["name"] for o in ctx.objects if o.get("parent") in gone}
        ctx.objects[:] = [o for o in ctx.objects if o["name"] not in gone]
        miss = [p_ for p_ in spec["omit"] if not any(fnmatch.fnmatchcase(n_, p_) for n_ in gone)]
        if miss: ctx.notes.append(f"omit: nothing matched {miss}")
    import weathering; weathering.leaks(ctx, spec); weathering.crate_skin(ctx, spec)  # slime decals, printed crates (visual only)
    for h in spec.get("hazards", []):
        ctx.element = (h["id"], h.get("source", "visible")); x0, z0, x1, z1 = h["area"]
        ctx.hazards.append(ctx.add(h["id"], "box", [(x0 + x1) / 2, 0, (z0 + z1) / 2], [abs(x1 - x0), h["y"], abs(z1 - z0)], h.get("material", "hazard")))
    A.clear_fixtures(ctx)  # Stage 37: nothing poking into fans / vents
    A.clear_ducts(ctx)  # Stage 50: ceiling ducts end before columns / vats instead of running through them
    A.clear_portals(ctx)  # Stage 59: no strut through a doorway portal
    weathering.corrosion(ctx, spec)  # Stage 28: corroded band where the liquid meets walls (after the pools exist)
    for bl_ in getattr(ctx, "boss_lifts", []):  # Stage 173: the trigger deck (walkables exist now)
        tr_ = next((w for w in ctx.walkable if w["name"] == bl_["trigger"]), None) if isinstance(bl_["trigger"], str) else bl_["trigger"]
        bl_["trigger"] = dict(name=tr_["name"], min=tr_["min"], max=tr_["max"], y=tr_["y"]) if tr_ else None
    if getattr(ctx, "jets", None):  # Stage 170: jet screens fly a collision-free show (planned against the finished level)
        from modules.assembly import plan_jets; plan_jets(ctx)
    ctx.element = None
    # materials: only roles in use (+ spec overrides; variants follow their base override)
    over = spec.get("materials", {}).get("roles", {}); theme = spec.get("theme", "industrial"); mats = {}
    for r in sorted(ctx.roles):
        m = A.role_material(theme, r); base = r[:-3] if r.endswith("_v2") else r
        if base in over:
            m = dict(m, **over[base])
            if r != base and "color" in over[base]: m["color"] = [round(min(1, c * f), 3) for c, f in zip(over[base]["color"], (0.92, 0.95, 0.9))]
        if spec.get("materials", {}).get("srgb_plain") and m.get("plain"): m = dict(m, srgb=True)  # Stage 193: plain colours are sRGB -> linear glTF factors
        mats[r] = m
    ctx.mats = mats
    regions = None
    if W and not spec.get("spawns"):  # Stage 9: player / enemy spawn regions on open terrain
        blocked = [(o["position"][0], o["position"][2], max(o["size"][0], o["size"][2]) / 2) for o in ctx.objects
                   if not o.get("parent") and o.get("size") and o["type"] not in ("boundary", "group")]
        blocked += [(s["position"][0], s["position"][-1], max(s.get("size", [3, 3, 3])[0], s.get("size", [3, 3, 3])[-1]) / 2 + 1.0)
                    for s in spec.get("structures", []) + auto if s.get("position") and not s.get("on")]
        blocked += [((s["from"][0] + s["to"][0]) / 2, (s["from"][1] + s["to"][1]) / 2, math.hypot(s["to"][0] - s["from"][0], s["to"][1] - s["from"][1]) / 2)
                    for s in spec.get("structures", []) + auto if s.get("from") and s.get("to") and s["kind"] in ("bridge", "walkway", "tunnel")]
        blocked += [(p["center"][0], p["center"][1], max(p["size"]) / 2) for p in spec.get("platforms", [])]
        if ar: blocked.append((ar.get("center", [0, 0])[0], ar.get("center", [0, 0])[1], max(ar["size"]) / 2 + 3))
        regions = WM.spawn_regions(ctx, spec, W, G, blocked)
        pl = next((r for r in regions if r["team"] == "player" and r["points"]), None)
        if pl is None: raise SystemExit("world: no safe player spawn point found in any player spawn region")
        spawn = dict(position=pl["points"][0], yaw_deg=pl["yaw_deg"]); spawns = [dict(id=f"{r['id']}_{k + 1}", position=p, yaw_deg=r["yaw_deg"], team=r["team"])
                                                                                 for r in regions for k, p in enumerate(r["points"]) if p is not pl["points"][0]]
        ctx.walkable += [dict(name=r["id"], min=[r["points"][0][0] - 1.5, r["points"][0][2] - 1.5], max=[r["points"][0][0] + 1.5, r["points"][0][2] + 1.5],
                              y=r["points"][0][1]) for r in regions if r["points"]]
    else: spawn, spawns = _spawns(spec, plats, blocks, centre, ctx, G)
    if ctx.TR is not None and W.get("terrain_playable", True): ctx.walkable += WM.walk_samples(ctx)
    env, glow = _environment(spec, ctx)
    b = _bounds(spec, ctx) if ctx.TR is None else WM.world_bounds(ctx, max([p["top"] for p in spec.get("platforms", [])] + [0]))
    from sky import PRESETS
    L = dict(version=1, units=UNITS, source=f"scene_spec.json - {spec.get('title', spec['name'])}",
             generator=dict(tool="pipeline/spec_to_level.py", spec_sha=H(spec), theme=theme, detail=spec.get("detail", "medium")),
             interpretation=spec.get("interpretation", {}), sky_color=PRESETS[env["sky"]["preset"]]["horizon"],
             spawn=spawn, spawns=spawns, hazards=ctx.hazards, effects=_effects(spec, ctx, plats, env, glow), environment=env,
             bounds=b, walkable=ctx.walkable, materials=mats, objects=ctx.objects, mobile=dict(profile=spec.get("profile", "balanced"), **spec.get("mobile", {})), **({"style": spec["style"]} if spec.get("style") else {}), **({"exits": ctx.exits} if ctx.exits else {}), **({"entrances": ctx.entrances} if ctx.entrances else {}), **({"gates": ctx.gates} if getattr(ctx, "gates", None) else {}), **({"skeletons": ctx.skeletons} if getattr(ctx, "skeletons", None) else {}), **({"crushers": ctx.crushers} if getattr(ctx, "crushers", None) else {}), **({"risers": ctx.risers} if getattr(ctx, "risers", None) else {}), **({"terminals": ctx.terminals} if getattr(ctx, "terminals", None) else {}), **({"winds": ctx.winds} if getattr(ctx, "winds", None) else {}), **({"pickups": ctx.pickups} if getattr(ctx, "pickups", None) else {}), **({k_: getattr(ctx, k_) for k_ in ("saws", "belts", "kills", "sweepers", "lifts", "jets", "floaters", "characters", "boss_lifts") if getattr(ctx, k_, None)}), **({"encounters": spec["encounters"]} if spec.get("encounters") else {}),
             validation=dict(ignore_objects=[]), generator_notes=ctx.notes, relations=ctx.relations)
    if spec.get("gameplay"): L["gameplay"] = spec["gameplay"]
    if spec.get("campaign"): L["campaign"] = spec["campaign"]  # where this level sits in a multi-part level (previous / next part)
    if W: L["gameplay"] = dict({"nav": {"cell": 1.0}}, **L.get("gameplay", {}))  # open worlds: 1 m nav cells (large areas)
    L["generator"]["mode"] = mode_of(spec)
    if ctx.TR is not None:
        L["terrain"] = ctx.terrain_def; L["spawn_regions"] = regions or []
        L["materials"].update({k: v for k, v in ctx.TR.materials().items() if k not in L["materials"]})
        for k in list(L["materials"]):  # spec material overrides for terrain layers ("ter_grass": {...})
            if k in spec.get("materials", {}).get("roles", {}) and k.startswith("ter_"): L["materials"][k] = dict(L["materials"][k], **spec["materials"]["roles"][k])
    return L


def _in_arena(ar, p):
    (cx, cz), (w, d) = ar.get("center", [0, 0]), ar["size"]; return abs(p[0] - cx) <= w / 2 and abs(p[1] - cz) <= d / 2


def _spawns(spec, plats, blocks, centre, ctx, G):
    rq = G["design"]["spawn_clearance"] + G["player"]["radius"]; out = []
    want = spec.get("spawns") or [{"id": "spawn", "on": max(plats, key=lambda k: plats[k]["center"][1]) if plats else None}]
    for i, s in enumerate(want):
        if s.get("position"): x, y, z = s["position"]
        elif s.get("at"): x, y, z = ctx.arrival_spawns[s["at"]]  # standing on an arriving elevator car
        elif s.get("on"):
            p = plats[s["on"]]; (cx, cz), (w, d) = p["center"], p["size"]; y = p["top"]; best = None
            hx, hz = max(0.0, w / 2 - rq), max(0.0, d / 2 - rq)
            for gx in [cx + hx * k / 4 for k in range(-4, 5)]:
                for gz in [cz + hz * k / 4 for k in range(-4, 5)]:
                    obs = blocks.get(s["on"], []) + [(cx + ox, cz + oz, 1.4) for ox, oz in ((-w / 4, -d / 4), (w / 4, d / 4), (w / 4, -d / 4), (-w / 4, d / 4))[:int(p.get("cover", 0))]]
                    if p.get("shape") in ("octagon", "circle") and math.hypot(gx - cx, gz - cz) > min(w, d) / 2 * 0.85 - rq: continue
                    clear = min([math.hypot(gx - ox, gz - oz) - r for ox, oz, r in obs] or [99])
                    score = (clear >= rq, -math.hypot(gx - cx, gz - cz) if clear >= rq else clear)
                    if best is None or score > best[0]: best = (score, gx, gz)
            x, z = best[1], best[2]
        else:
            fy = spec["arena"]["floor"]["y"]; x, y, z = centre[0], fy, centre[1] + spec["arena"]["size"][1] * 0.35  # (world levels use spawn regions)
        yaw = s.get("yaw", 180.0 if s.get("at") else math.degrees(math.atan2(-(centre[0] - x), -(centre[1] - z))) if math.hypot(centre[0] - x, centre[1] - z) > 1 else 0.0)
        out.append(dict(id=s.get("id", "spawn" if i == 0 else f"spawn_{i + 1}"), position=[round(x, 2), round(y, 2), round(z, 2)], yaw_deg=round(yaw, 1),
                        **({"team": s["team"]} if s.get("team") else {})))
    first = dict(position=out[0]["position"], yaw_deg=out[0]["yaw_deg"])
    return first, out[1:]


def _environment(spec, ctx):
    at, bg, th = spec.get("atmosphere", {}), spec.get("background", {}), ctx.theme
    if ctx.TR is not None:  # world: the detailed terrain + its middle ring replace the flat ground skirt
        e = ctx.TR; R = math.hypot(e.x1 - e.x0, e.z1 - e.z0) / 2; f = max(1.0, R / 120.0)
    else: ar = spec["arena"]; R = math.hypot(*ar["size"]) / 2; f = max(1.0, R / 51.0)
    glow = at.get("glow_color") or A.role_material(spec.get("theme", "industrial"), "glow").get("emissive", [0.5, 1.0, 0.3])
    sky = dict(preset=at.get("sky", th["sky"]), **at.get("sky_overrides", {}))
    atm = {k: at[k] for k in ("fog_start", "fog_end", "height_fog", "fog_color") if k in at}
    LK = ("sun_energy", "sun_color", "ambient_energy", "exposure"); lit = at.get("lighting", {})  # light -> env.lighting, grading -> atmosphere
    atm.update({k: v for k, v in lit.items() if k not in LK}); atm.setdefault("fog_start", round(60 * f) if ctx.TR is None else round(R * 0.9))
    if "layers" in bg: layers = bg["layers"]
    else:
        d = dict(th["background"], **{k: v for k, v in bg.items() if k != "source"}); mh = d.get("mountain_height", [70, 160])
        layers = [] if ctx.TR is not None else [dict(id="Ground", type="ground", radius=[0, round(470 * f)], flat_radius=round(R + 12), rise=16, roughness=5,
                       **({"material_type": d["ground_type"], "color": d.get("ground_color", [0.3, 0.3, 0.25])} if d.get("ground_type") else {}))]
        if d.get("town"):  # distant houses (walls + matching roofs) so the town continues beyond the playable square
            tr = [round(R + 6), round(R * 2.5 + 70)]
            layers += [dict(id="Town_Walls", type="townscape", part="walls", radius=tr, height=[8, 15], count=34, seed=11, fade=0.15),
                       dict(id="Town_Roofs", type="townscape", part="roofs", radius=tr, height=[8, 15], count=34, seed=11, fade=0.15,
                            material_type="roof_tiles", color=[0.52, 0.29, 0.22], tile_m=3.0)]
        if d["mountains"] in ("both", "far"): layers.append(dict(id="Mountains_Far", type="mountain_ring", radius=round(430 * f), depth=70, height=mh, fade=0.55, seed=3))
        if d["mountains"] in ("both", "near"): layers.append(dict(id="Mountains_Near", type="mountain_ring", radius=round(290 * f), depth=45, height=[round(mh[0] * 0.26), round(mh[1] * 0.35)], fade=0.3, seed=8, frequency=3.5, sharpness=2.2))
        if d.get("spires"): layers.append(dict(id="Spires", type="spires", radius=[round(R * 1.9), round(210 * f)], count=16, height=[22, 65], fade=0.15, seed=5))
        if d.get("skyline"): layers.append(dict(id="Skyline_North", type="skyline", radius=round(250 * f), azimuth_deg=[-55, 40], count=26, height=[18, 60], fade=0.35, glow=glow, lit=0.12))
        for i, az in enumerate([48, 105, 215, 290, 160, 340][:d.get("factories", 0)]):
            layers.append(dict(id=f"Factory_{i + 1:02d}", type="factory", azimuth_deg=az, distance=round((165 + 12 * i) * f), scale=round(0.9 + 0.1 * (i % 3), 2), seed=i + 1, glow=glow, fade=0.15))
    indoor = getattr(ctx, "ceiling_y", None)
    if indoor is not None: layers = [l for l in layers if l.get("type") in INDOOR_LAYERS]  # roofed arena: no sky scenery, only what the windows show
    env = dict(quality=spec.get("profile", "balanced"), horizon_distance=round(460 * f), sky=sky, atmosphere=atm, background=layers)
    if indoor is not None: env["indoor"] = dict(ceiling_y=round(indoor, 2), note="roofed level: sky/background never visible; sun casts no shadows (the roof would shade the whole hall)")
    dm = ((spec.get("arena") or {}).get("ceiling") or {}).get("dome") if isinstance((spec.get("arena") or {}).get("ceiling"), dict) else None
    if indoor is not None and dm:  # Stage 129: the roof dome is a skylight - the real sky shows through it (sharp panorama)
        env["indoor"].update(skylight=dict(at=dm.get("at"), radius=dm.get("radius"), sky_width=int(dm.get("sky_width", 4096))),
                             note="roofed level with a skylight dome: the real sky shows through it (full-detail panorama); sun casts no shadows")
    if any(k in lit for k in LK): env["lighting"] = {k: lit[k] for k in LK if k in lit}
    if at.get("render"): env["render"] = at["render"]  # Stage 193: opt-in viewer render options (light rig, sky body sprites) - other levels unchanged
    if at.get("sky_width"): env["sky_width"] = int(at["sky_width"])
    if ctx.TR is not None and "radius" not in ctx.terrain_def["zones"]["middle"]:  # middle zone runs into the far mountains (no gap)
        mr = [l for l in layers if l.get("type") == "mountain_ring"]
        if mr:
            m = min(mr, key=lambda l: l["radius"]); ctx.terrain_def["zones"]["middle"]["radius"] = round(m["radius"] - 0.3 * m.get("depth", 60))
        else: ctx.terrain_def["zones"]["middle"]["radius"] = round(min(env["horizon_distance"] * 0.85, max(R * 2.6, 380)))
    return env, glow


def _ripple_points(ctx, hz, cap=24):
    """Stage 49: where the liquid surface `hz` ripples - [x, z, amplitude, radius]: pour impacts (strong rings) and the
    plinths / pier footings standing in it (gentle rings from their edge). At most `cap` (shader uniform array)."""
    from anchors import world_matrices, world_anchor
    W, by = world_matrices({"objects": ctx.objects}); o = by.get(hz)
    if not o or not o.get("size"): return []
    c = W[hz][:3, 3]; hx, hz_ = o["size"][0] / 2, o["size"][2] / 2; top = c[1] + o["size"][1]
    inside = lambda x, z: abs(x - c[0]) < hx - 0.5 and abs(z - c[2]) < hz_ - 0.5
    pts = []
    for st in getattr(ctx, "pours", []):
        if st in by:
            k = world_anchor(W, by[st], "sink")["pos"]
            if inside(k[0], k[2]): pts.append([round(float(k[0]), 2), round(float(k[2]), 2), 1.0, round(by[st]["size"][0] / 2, 2)])
    for n, ob in by.items():
        if not (n.endswith("_Plinth") or n.endswith("_Support_Footing")) or not ob.get("size"): continue
        P = W[n][:3, 3]
        if P[1] < top < P[1] + ob["size"][1] + 0.5 and inside(P[0], P[2]):
            pts.append([round(float(P[0]), 2), round(float(P[2]), 2), 0.45 if n.endswith("_Plinth") else 0.3, round(max(ob["size"][0], ob["size"][2]) / 2, 2)])
    return sorted(pts, key=lambda q: -q[2])[:cap]


def _effects(spec, ctx, plats, env, glow):
    E = spec.get("effects", "auto")
    if E == "none": return []
    if isinstance(E, list): return E
    cfg = E if isinstance(E, dict) else {"auto": True}; out = []
    toxic = A.role_material(spec.get("theme", "industrial"), "hazard")["type"] == "toxic"
    if cfg.get("auto", True):
        if spec.get("arena"): ar = spec["arena"]; (cx, cz), (w, d) = ar.get("center", [0, 0]), ar["size"]; fy = ar["floor"]["y"]
        else:
            P = ctx.boundary; xs, zs = [p[0] for p in P], [p[1] for p in P]; cx, cz, w, d = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2, max(xs) - min(xs), max(zs) - min(zs)
            fy = float(ctx.TR.height_at(cx, cz))
        for i, hz in enumerate(ctx.hazards):
            sfx = "" if i == 0 else f"_{i + 1}"
            out += [dict(id="Hazard_Surface" + sfx, type="liquid_surface", target=hz, scroll=[0.03, 0.015], swirl=0.03, pulse_speed=0.2, pulse_amount=0.18,
                         ripples=_ripple_points(ctx, hz))]
            if toxic: out += [dict(id="Hazard_Bubbles" + sfx, type="bubbles", area_from=hz, rate=45), dict(id="Hazard_Mist" + sfx, type="fog_sheet", area_from=hz, height=0.5, opacity=0.3, color=glow)]
        if ctx.pours:
            out += [dict(id="Pour_Flow", type="liquid_flow", targets_glob=list(ctx.pours), speed=3.0),
                    dict(id="Pour_Splash", type="splash", at_targets_glob=list(ctx.pours), anchor="bottom"),
                    dict(id="Pour_Steam", type="steam", at_targets_glob=list(ctx.pours), anchor="bottom")]
        for f in getattr(ctx, "fountains", []): out.append(dict(id=f + "_Ripple", type="liquid_surface", target=f, scroll=[0.02, 0.01], swirl=0.02, pulse_speed=0.1, pulse_amount=0.05))
        tubes = [o for o in ctx.objects if o.get("tube") and o.get("bubbles", True)]
        if tubes:  # Stage 48: bubbles rising up the see-through tubes (one shader-animated mesh for all of them; replaces the Stage 20 glow blobs)
            from anchors import world_matrices
            Wm, _ = world_matrices({"objects": ctx.objects}); per = {}
            for o in tubes:  # one tube per structure: a column's glass sections are one shaft (bubbles pass behind its bands)
                p0 = Wm[o["name"]] @ [0, 0, 0, 1]; br = o.get("bubble_range")
                lo, hi = (float(p0[1]) + br[0], float(p0[1]) + br[1]) if br else (float(p0[1]) + 0.3, float(p0[1]) + o["size"][1])
                t = per.setdefault(o.get("parent") or o["name"], [p0[:3], 1e9, -1e9, o["size"][0] / 2])
                t[1] = min(t[1], lo); t[2] = max(t[2], hi)
            tb = [[round(float(c0[0]), 2), round(y0, 2), round(float(c0[2]), 2), round(y1 - y0, 2), round(r, 2)] for (c0, y0, y1, r) in per.values() if y1 - y0 >= 2.0]
            if tb: out.append(dict(id="Tube_Bubbles", type="tube_bubbles", tubes=tb, **({"nozzles": ctx.tube_nozzles} if getattr(ctx, "tube_nozzles", None) else {})))  # Stage 165
        fl = getattr(ctx, "fan_lights", [])
        if fl: out.append(dict(id="Fan_Lights", type="point_light", positions=[q[:3] for q in fl], color=[1.0, 0.8, 0.3], energy=1.0, range=16.0))  # Stage 39
        dl = getattr(ctx, "dome_lights", [])
        if dl: out.append(dict(id="Dome_Light", type="point_light", positions=[list(map(float, q)) for q in dl], color=list(getattr(ctx, "dome_light_color", [1.0, 0.82, 0.36])), energy=1.3, range=34.0))  # Stage 126: daylight through the glass dome (fan-light yellow)
        for ps_ in getattr(ctx, "pit_surfaces", []):  # Stage 138: brimming showcase pits - churning surface + bubbles
            out += [dict(id=ps_ + "_Surface", type="liquid_surface", target=ps_, scroll=[0.05, 0.03], swirl=0.05, pulse_speed=0.35, pulse_amount=0.3),
                    dict(id=ps_ + "_Bubbles", type="bubbles", area_from=ps_, rate=30)]
        for ch_ in getattr(ctx, "characters", []):  # Stage 152: animated characters (the specimen in the vat)
            out.append(dict(id=ch_["id"] + "_Anim", type="character", character=ch_))
        if getattr(ctx, "tunnel_flows", None):  # Stage 149: slime running out of the tunnels (top face: local z -> glTF -v)
            out.append(dict(id="Tunnel_Flow", type="liquid_flow", targets_glob=list(ctx.tunnel_flows), speed=1.6, flow_uv=[0.0, -1.0]))
        if getattr(ctx, "glass_pipes", None):  # Stage 142: bubbles streaming through the glass pipes (v = arc length from the path's start; glTF v is flipped)
            out.append(dict(id="Pipe_Bubbles", type="liquid_flow", targets_glob=list(ctx.glass_pipes), speed=1.4, flow_uv=[0.0, -1.0]))
        if getattr(ctx, "pit_splashes", None):  # Stage 139: a row of splash bursts + spray along each waterfall's foot
            if getattr(ctx, "pit_veils", None): out.append(dict(id="Pit_Veil_Flow", type="liquid_flow", targets_glob=list(ctx.pit_veils), speed=4.6))
            out += [dict(id="Pit_Splash", type="splash", positions=ctx.pit_splashes, rate=26.0, speed=[1.5, 3.4], size=[0.4, 0.12], spread=55),
                    dict(id="Pit_Spray", type="steam", positions=ctx.pit_splashes[1::2])]
        for cl_ in getattr(ctx, "claw_lines", []):  # Stage 169: the canister claws ride the runway (assembly_line runtime: move only, no stations)
            out.append(dict(id=cl_["id"] + "_Run", type="assembly_line", line=dict(move=[cl_["group"]], axis=list(cl_.get("axis", [1.0, 0.0, 0.0])), speed=cl_["speed"], spacing=cl_["spacing"], stations=[])))
        for sm_ in getattr(ctx, "screen_pulses", []):  # Stage 168: a monitor's picture breathes a little (a live feed); Stage 171: or a dict (beacons flash)
            q_ = sm_ if isinstance(sm_, dict) else dict(material=sm_, speed=0.6, amount=0.12)
            out.append(dict(id="Screen_Pulse_" + q_["material"], type="pulse_light", target_material=q_["material"], speed=q_["speed"], amount=q_["amount"], phase=0.0))
        for es in getattr(ctx, "extra_steam", []):  # Stage 164: steam out of structure vents (the reactor's cap)
            out.append(dict(id=es["id"], type="steam", positions=es["positions"], **({"rate": es["rate"]} if es.get("rate") else {})))
        for xl in getattr(ctx, "extra_lights", []):  # Stage 135: structure lights (showcase tank / banner)
            out.append(dict(id=xl["id"], type="point_light", positions=xl["positions"], color=xl["color"], energy=xl.get("energy", 1.0), range=xl.get("range", 16.0)))
        dmo = getattr(ctx, "dome_motes", None)
        if dmo:  # Stage 130: dust drifting in the dome's light (the rays catch it), the beams breathing slowly
            c_ = list(getattr(ctx, "dome_light_color", [1.0, 0.8, 0.5]))
            out.append(dict(id="Dome_Motes", type="ambient_particles", area=dmo["area"], count=180, lifetime=10.0, speed=[0.04, 0.18], size=[0.08, 0.2], alpha=0.85, color=c_))
            for m_ in ("sunbeam", "sunbeam_haze", "light_pool"):
                if m_ in ctx.roles: out.append(dict(id="Dome_Breath_" + m_, type="pulse_light", target_material=m_, speed=0.11 if m_ != "sunbeam" else 0.17, amount=0.3, phase=1.3 if m_ == "sunbeam" else 0.0))
        spins = [o["name"] for o in ctx.objects if o.get("spin")]
        if spins: out.append(dict(id="Fan_Spin", type="spin", targets=spins))  # Stage 19: rotating fan rotors
        for ln_, A_ in getattr(ctx, "assembly", {}).items():  # Stage 61: working assembly lines (parcels, arm dips, part reveals)
            import math as _m
            u = A_["axis"]; S, v = A_["spacing"], A_["speed"]; P = S / v; st_ = []
            for stn in A_["stations"]:
                arm = getattr(ctx, "assembly_arms", {}).get(stn["arm"])
                if not arm: ctx.notes.append(f"{ln_}: station arm {stn['arm']} missing / has no task - skipped"); continue
                tip, pv = arm["tip"], arm["pivot"]; sk = (tip[0] - A_["start"][0]) * u[0] + (tip[2] - A_["start"][2]) * u[2]
                t0 = round(((sk - A_["s0"]) % S) / v, 4)  # a parcel's centre is under the claw at t0 (+ k * P)
                gap = tip[1] - A_["top"]; drop = gap + 0.025 if arm["task"] == "add" else gap - 0.4
                r = _m.hypot(tip[0] - pv[0], tip[2] - pv[2]); dy = tip[1] - pv[1]; R = _m.hypot(r, dy)
                ang = _m.degrees(_m.atan2(dy, r) - _m.asin(max(-1.0, min(1.0, (dy - drop) / R))))
                ex = {}
                if arm.get("bin_yaw") is not None:  # Stage 63: after the drop it turns to its bin, reaches in for the next canister, turns back
                    dropb = (tip[1] + 0.01) - (arm["bin_top"] - 0.35)
                    ex = dict(bin_yaw_deg=arm["bin_yaw"], bin_angle_deg=round(_m.degrees(_m.atan2(dy, r) - _m.asin(max(-1.0, min(1.0, (dy - dropb) / R)))), 3), turn=1.3, bin_window=1.6)
                if arm.get("ring"): ex = dict(ring=arm["ring"], ring_travel=arm["ring_travel"], sweeps=2)
                if arm.get("rig"):  # Stage 65/66: a skinned arm run by a motion program (pipeline/arm_motion.py): servo moves through its joints only
                    import arm_motion
                    rg = arm["rig"]; bh = None; bn = None
                    if arm.get("bin_yaw") is not None:  # bin centre: the rest tip turned bin_yaw about the base (as built)
                        ps = _m.radians(arm["bin_yaw"]); rx, rz = tip[0] - pv[0], tip[2] - pv[2]
                        bn = [round(pv[0] + rx * _m.cos(ps) + rz * _m.sin(ps), 4), tip[1], round(pv[2] - rx * _m.sin(ps) + rz * _m.cos(ps), 4)]
                        bh = round((arm["bin_top"] - 0.36) - tip[1], 4)
                    pr = arm_motion.program(arm["task"], v, round(drop, 4), bh)
                    need = max(max(sg[0], sg[1]) for sg in pr["segs"]) - pr["start"]
                    if P < need + 0.3: ctx.notes.append(f"{ln_}: {stn['arm']} motion program needs {need + 0.3:.2f} s, parcels come every {P:.2f} s - slow the belt or space parcels out")
                    ex["rig"] = dict(bones={j_["name"].rsplit("_J", 1)[1].lower(): j_["name"] for j_ in rg["joints"]}, axes={j_["name"].rsplit("_J", 1)[1].lower(): j_["axis"] for j_ in rg["joints"]},
                                     base=[pv[0], pv[2]], py=pv[1], yaw0=rg["yaw0"], l1=rg["l1"], l2=rg["l2"], a1=rg["a1"], a2=rg["a2"],
                                     claw=round(pv[1] + rg["wrist"][1] - tip[1], 4), tip=tip, axis=[u[0], 0.0, u[2]], **({"bin": bn} if bn else {}), program=pr)
                    rr = arm_motion.reach(ex["rig"], pr, v, P)
                    if rr > 0.93: ctx.notes.append(f"{ln_}: {stn['arm']} works at {rr:.0%} of its reach - move it closer or scale it up (near full stretch the elbow swings hard)")
                st_.append(dict(task=arm["task"], arm=stn["arm"], groups=arm["groups"], held=arm["held"], scan=arm["scan"], pivot=pv, hinge=arm["hinge"], **ex,
                                angle_deg=round(ang, 3), t0=t0, period=round(P, 4), window=round(min(1.8 if arm["task"] == "add" else 2.6, 0.7 * P), 3),
                                reveal=dict(group=stn["group"], s0=A_["s0"], spacing=S, s_arm=round(sk, 4), id_step=10.0)))
            tile = float((getattr(ctx, "mats", {}).get("belt") or {}).get("tile_m", 2.0))  # Stage 68: the belt surface runs with the parcels (UV offset / s:
            belt = dict(material="belt", scroll=[round(-u[0] * v / tile, 5), round(-u[2] * v / tile, 5)])  # top-face UVs = world (x, z) / tile - measured in the preview)
            out.append(dict(id=ln_ + "_Line", type="assembly_line", line=dict(move=[ln_ + "_Parcels"] + [s_["group"] for s_ in A_["stations"]], axis=u, speed=v, spacing=S,
                                                                             stations=st_, belt=belt)))
        for c_ in getattr(ctx, "crushers", []):  # Stage 72: rams slamming onto their pads (kill box while pressed)
            out.append(dict(id=c_["id"] + "_Slam", type="crusher", crusher=c_))
        for w_ in getattr(ctx, "winds", []):  # Stage 82: turbine fans blowing players off (cycled)
            out.append(dict(id=w_["id"] + "_Wind", type="wind", wind=w_))
        for sp_ in getattr(ctx, "sweepers", []):  # Stage 98: spinner arms sweeping a deck
            out.append(dict(id=sp_["id"] + "_Sweep", type="sweeper", sweeper=sp_))
            D_ = sp_.get("drive")
            if D_:  # Stage 104: steam blasts round the head on impact and out of the gland as the press lets go (synced to its cycle)
                sy = dict(period=D_["period"], phase=D_["phase"])
                J_ = D_["jets"]; sl_, rel_ = D_["slam"], D_["slam"] + D_["hold"]  # Stage 105: jets out of the press's nozzles
                out.append(dict(id=sp_["id"] + "_GlandJets", type="steam_jet", jets=J_["gland"], sync=dict(sy, at=[sl_, rel_]), speed=[9.0, 12.5], emit_time=0.5))
                out.append(dict(id=sp_["id"] + "_HeadJets", type="steam_jet", jets=J_["head"], sync=dict(sy, at=[sl_]), speed=[7.0, 10.0], emit_time=0.35, burst=24))
                out.append(dict(id=sp_["id"] + "_CrownJets", type="steam_jet", jets=J_["crown"], sync=dict(sy, at=[rel_]), speed=[6.0, 9.0], emit_time=0.9, burst=36, lifetime=1.4))
                if D_.get("sparks"):  # Stage 157: electrical sparks spraying off the electrodes inside the plasma chambers on the impact (and crackles after)
                    out.append(dict(id=sp_["id"] + "_Sparks", type="sparks", positions=D_["sparks"], sync=dict(sy, at=[round(sl_ + d_, 3) for d_ in (0.0, 0.18, 0.42, 0.8, 1.3, 1.9, 2.6)]),
                                    burst=44, lifetime=0.5, speed=[1.2, 2.4], gravity=-3.0, size=[0.32, 0.05], color=[1.0, 0.75, 0.82], spread=180))
        for pp_ in getattr(ctx, "pod_paths", []):  # Stage 186: pods riding a bent pipe (skinned rig, one bone per pod)
            out.append(dict(id=pp_["id"] + "_Pods", type="pod_path", pod_path=pp_))
        for f_ in getattr(ctx, "floaters", []):  # Stage 123: floating (bobbing) walkable pads
            out.append(dict(id=f_["id"] + "_Bob", type="floater", floater=f_))
        for j_ in getattr(ctx, "jets", []):  # Stage 119: jetpack screens
            out.append(dict(id=j_["id"] + "_Jet", type="jet", jet=j_))
        for bl_ in getattr(ctx, "boss_lifts", []):  # Stage 173: the boss lift coming down the roof shaft
            out.append(dict(id=bl_["id"] + "_Descent", type="boss_lift", boss_lift=bl_))
        for lf_ in getattr(ctx, "lifts", []):  # Stage 108: ride-on lift pads
            out.append(dict(id=lf_["id"] + "_Ride", type="lift", lift=lf_))
        for sw_ in getattr(ctx, "saws", []):  # Stage 97: saw blades swinging out over walkways
            out.append(dict(id=sw_["id"] + "_Swing", type="saw", saw=sw_))
        for bl_ in getattr(ctx, "belts", []):  # Stage 97: conveyor ramps (chevrons slide, riders are carried)
            out.append(dict(id=bl_["id"] + "_Run", type="belt", belt=bl_))
        cp_ = getattr(ctx, "cog_pumps", [])
        if cp_:  # Stage 187: the cog towers' pumps - steam out of the gearbox vents at the bottom of each stroke, the pump glow surging with it
            sy_ = dict(period=cp_[0]["period"], phase=0.0, at=[cp_[0]["bdc"]])
            out.append(dict(id="Cog_Pump_Steam", type="steam_jet", jets=[j for c in cp_ for j in c["jets"]], sync=sy_, speed=[4.0, 6.0], emit_time=0.45, burst=7, lifetime=1.0, size=[0.15, 1.4]))
            out.append(dict(id="Cog_Pump_Glow", type="pulse_light", target_material=cp_[0]["material"], speed=round(1.0 / cp_[0]["period"], 5), amount=0.85, phase=cp_[0]["pulse_phase"]))
        for rf_ in getattr(ctx, "ribbon_flows", []):  # Stage 191: rainbow ribbons scroll along their length
            out.append(dict(id=rf_["id"] + "_Flow", type="liquid_flow", targets_glob=rf_["targets"], speed=rf_["speed"], flow_uv=[1.0, 0.0], glow_energy=1.6, wobble=0.0))
        for sw_ in getattr(ctx, "swings", []):  # Stage 191: floating decor, butterflies, sweeping lasers
            out.append(dict(id=sw_["id"] + "_Swing", type="swing", swing=sw_))
        for b_ in getattr(ctx, "bobs", []):  # Stage 92: a specimen drifting in its tank
            out.append(dict(id=b_["id"] + "_Bob", type="bob", bob=b_))
        for r_ in getattr(ctx, "risers", []):  # Stage 80: pads surging up out of the liquid when a player comes near
            out.append(dict(id=r_["id"] + "_Emerge", type="emerge", riser=r_))
        la = getattr(ctx, "launches", [])
        if la:  # Stage 49: a slime pod shooting up each column every few seconds (own period / phase per column)
            from modules.factory import POD_SPEED
            ln = [dict(l, targets=[o["name"] for o in ctx.objects if o.get("launch") and o.get("mobile", {}).get("group") == l["group"]]) for l in la]
            out.append(dict(id="Tube_Pods", type="tube_pods", launches=ln, speed=POD_SPEED))
        SC = spec.get("screens") or {}
        for i, sm in enumerate(sorted(r for r in ctx.roles if r in ("screen", "bigscreen"))):  # Stage 23: live screens flicker a little (CRT feel)
            if SC.get("static", 0.85) > 0:  # Stage 26: TV static (snow) over the picture, the picture breaks through now and then
                R_ = (spec.get("materials", {}).get("roles", {}).get(sm) or {}); eg = R_.get("egg") or {}; atl = R_.get("atlas") or {}
                egg = {}
                if eg and eg.get("cell") in atl:  # Stage 52: easter egg - atlas cell in glTF UV space (v from the top): x, y, w, h
                    u0, v0, u1, v1 = atl[eg["cell"]]; egg = dict(egg_id=float(eg.get("screen", 1)), egg_rect=[u0, round(1 - v1, 4), round(u1 - u0, 4), round(v1 - v0, 4)],
                                                                 egg_every=float(eg.get("every", 45)), egg_len=float(eg.get("len", 3.5)))
                out.append(dict(id=f"Screen_Static_{sm}", type="tv_static", target_material=sm, amount=SC.get("static", 0.85), seed=float(i * 2.3),
                                **{k: SC[k] for k in ("signal_every", "signal_len") if k in SC}, **egg))
            else: out.append(dict(id=f"Screen_Flicker_{sm}", type="flicker", target_material=sm, rate=5, amount=0.12))
        for rl, R_ in sorted((spec.get("materials", {}).get("roles") or {}).items()):  # Stage 93: a role asking for a soft flicker (e.g. the schematic monitor)
            if rl in ctx.roles and R_.get("flicker"): out.append(dict(id=f"Flicker_{rl}", type="flicker", target_material=rl, rate=float(R_["flicker"].get("rate", 4)), amount=float(R_["flicker"].get("amount", 0.1))))
        if "laser" in ctx.roles: out.append(dict(id="Laser_Flicker", type="flicker", target_material="laser", rate=14, amount=0.35))  # Stage 59: crackling gate beams
        if "glow" in ctx.roles: out.append(dict(id="Glow_Pulse", type="pulse_light", target_material="glow", speed=0.9, amount=0.4))
        if "trim" in ctx.roles and A.role_material(spec.get("theme", "industrial"), "trim").get("emissive"): out.append(dict(id="Trim_Pulse", type="pulse_light", target_material="trim", speed=0.35, amount=0.35))
        if "structure" in ctx.roles and A.role_material(spec.get("theme", "industrial"), "structure").get("emissive"): out.append(dict(id="Machinery_Flicker", type="flicker", target_material="structure", rate=6, amount=0.2))
        towers = [s for s in spec.get("structures", []) if s["kind"] in ("tower", "machinery", "building")]
        if towers and spec.get("theme", "industrial") in ("industrial", "toxic_industrial", "scifi"):
            pts = []
            for s in towers[:3]:
                o = next(o for o in ctx.objects if o["name"] == s["id"]); w_ = s.get("size", [4, 4, 4])
                pts.append([round(o["position"][0] + w_[0] / 2 + 0.2, 2), round(o["position"][1] + 0.4, 2), round(o["position"][2] + w_[-1] / 2 + 0.2, 2)])
            out.append(dict(id="Sparks", type="sparks", positions=pts))
        amb = spec.get("atmosphere", {}).get("ambient", ctx.theme["ambient"])
        if amb != "none":
            col = {"spores": glow, "dust": [0.9, 0.85, 0.7], "embers": [1.0, 0.5, 0.15], "snow": [0.95, 0.97, 1.0]}[amb]
            out.append(dict(id="Ambient_" + amb.capitalize(), type="ambient_particles", area=[cx - w / 2, fy, cz - d / 2, cx + w / 2, fy + 15, cz + d / 2],
                            count=int(spec.get("atmosphere", {}).get("ambient_count", 220 if amb != "dust" else 160)), color=col,  # (Stage 187: per-level override)
                            **({"blend": "alpha", "alpha": 0.35} if amb == "dust" else {})))
        if any(l.get("type") == "factory" for l in env["background"]): out.append(dict(id="Factory_Smoke", type="smoke", at_background="factory_chimneys"))
        if getattr(ctx, "ceiling_y", None) is None:  # roofed levels never see the sky
            out.append(dict(id="Sky_Drift", type="sky_drift", speed_deg_s=0.25)); out += _clouds(spec, ctx, plats)
    out = [e for e in out if e["id"] not in set(cfg.get("disable", []))] + list(cfg.get("extra", []))
    return out


def _clouds(spec, ctx, plats):
    """atmosphere.clouds -> layered cloud effects (cloud_layer discs + cloud_puffs rings) that bury the lower parts of
    columns, islands and distant cliffs in cloud while staying BELOW the playable decks (combat sightlines stay clear).
    Keys: layers [{y, radius, opacity, coverage, scale, layers}], collars {glob, y}|false, islands true|false,
    distant true|false, horizon [radius, ...], color / shade / glow, below (m under the lowest deck kept clear)."""
    C = spec.get("atmosphere", {}).get("clouds")
    if not C: return []
    tint = {k: C[k] for k in ("color", "shade", "glow") if k in C}; out = []
    decks = [p["top"] for p in (plats.values() if isinstance(plats, dict) else plats)] or [0.0]; clear = min(decks) - C.get("below", 6.0)  # nothing above this height
    for i, l in enumerate(C.get("layers", [])):
        out.append(dict(id=f"Cloud_Layer_{i + 1}", type="cloud_layer", center=l.get("center", [0, 0]), **tint,
                        **{k: (min(v, clear) if k == "y" else v) for k, v in l.items() if k != "center"}))
    col = C.get("collars", {"glob": ["*_Column"]})
    if col:
        y = col.get("y", [clear - 14, clear]); y = [y[0], min(y[1], clear)]
        out.append(dict(id="Cloud_Collars", type="cloud_puffs", around_targets_glob=col.get("glob", ["*_Column"]), y=y, size=col.get("size", [7.0, 13.0]), **tint))
    TD = getattr(ctx, "terrain_def", None) or {}; feats = TD.get("features", []) if ctx.TR is not None else []
    base = TD.get("base_y", 0.0)
    def top(f): return base + f.get("height", 10)
    near = [f for f in feats if f.get("radius") and f.get("center") and f.get("type") in ("mesa", "plateau", "hill", "mountain") and math.hypot(*f["center"]) < 120]
    far = [f for f in feats if f.get("radius") and f.get("center") and f.get("type") in ("mesa", "plateau", "hill", "mountain", "cliff", "ridge") and math.hypot(*f["center"]) >= 120]
    if C.get("islands", True) and near:
        out.append(dict(id="Cloud_Islands", type="cloud_puffs", size=C.get("island_size", [14.0, 24.0]), **tint,
                        around_points=[[f["center"][0], f["center"][1], f["radius"] * 1.05, min(top(f) - 16, clear - 4), min(top(f) - 7, clear)] for f in near]))
    if C.get("distant", True):
        pts = [[f["center"][0], f["center"][1], f["radius"] * 1.1, top(f) * 0.25, top(f) * 0.6] for f in far]
        pts += [[0, 0, r, min(0.0, clear - 20), clear - 8, max(16, int(r / 14))] for r in C.get("horizon", [])]
        if pts: out.append(dict(id="Cloud_Distant", type="cloud_puffs", size=C.get("distant_size", [50.0, 110.0]), opacity=0.85, **tint, around_points=pts))
    return out


def _bounds(spec, ctx):
    ar = spec["arena"]; (cx, cz), (w, d) = ar.get("center", [0, 0]), ar["size"]; t = ar.get("walls", {}).get("thickness", 0) + 1
    xs, zs = [cx - w / 2 - t, cx + w / 2 + t], [cz - d / 2 - t, cz + d / 2 + t]; top = ar.get("walls", {}).get("height", 10)
    for o in ctx.objects:
        if o.get("parent") is None and o["type"] != "boundary":
            xs.append(o["position"][0]); zs.append(o["position"][2])
    for p in spec.get("platforms", []): top = max(top, p["top"])
    for s in spec.get("structures", []): top = max(top, s.get("size", [0, 0, 0])[1] + 10)
    return dict(min=[round(min(xs), 2), 0, round(min(zs), 2)], max=[round(max(xs), 2), round(top + 2, 2), round(max(zs), 2)])


# ------------------------------------------------------------------ merge with an existing (possibly edited) level
def _merge(new, cur, state, key, rep, label):
    out = {}
    for n, it in new.items():
        if n in cur:
            if n in state and H(cur[n]) != state[n]: out[n] = cur[n]; rep["kept_edited"].append(f"{label}:{n}")
            elif n not in state: out[n] = cur[n]; rep["kept_manual"].append(f"{label}:{n}")
            else: out[n] = it
        elif n in state: rep["kept_deleted"].append(f"{label}:{n}")
        else: out[n] = it
    for n, it in cur.items():
        if n in out: continue
        if isinstance(it, dict) and it.get("gen") and it.get("autofix"):  # Stage 79: a generated piece the generator no longer makes, changed only by an
            rep.setdefault("dropped_stale", []).append(f"{label}:{n}"); continue  # automatic repair (not a hand edit): it goes too
        if n not in state: out[n] = it; rep["kept_manual"].append(f"{label}:{n}")
        elif H(it) != state[n]: out[n] = it; rep["kept_edited"].append(f"{label}:{n} (no longer generated)")
    return out


TOP_KEYS = ("spawn", "spawns", "bounds", "sky_color", "validation", "gameplay", "mobile", "interpretation", "spawn_regions", "style", "exits", "entrances", "gates", "encounters", "skeletons", "crushers", "risers", "terminals", "winds", "pickups", "saws", "belts", "kills", "sweepers", "lifts", "jets", "floaters", "characters", "boss_lifts")


def merge(Lnew, Lcur, state):
    rep = dict(kept_edited=[], kept_manual=[], kept_deleted=[])
    objs = _merge({o["name"]: o for o in Lnew["objects"]}, {o["name"]: o for o in Lcur.get("objects", [])}, state.get("objects", {}), "name", rep, "object")
    order, seen = [], set()  # parents before children
    def visit(n, stack=()):
        if n in seen or n not in objs or n in stack: return
        p = objs[n].get("parent")
        if p: visit(p, stack + (n,))
        seen.add(n); order.append(objs[n])
    for n in objs: visit(n)
    L = dict(Lnew); L["objects"] = order
    L["materials"] = _merge(Lnew["materials"], Lcur.get("materials", {}), state.get("materials", {}), None, rep, "material")
    L["effects"] = list(_merge({e["id"]: e for e in Lnew["effects"]}, {e["id"]: e for e in Lcur.get("effects", [])}, state.get("effects", {}), None, rep, "effect").values())
    env_new, env_cur = Lnew["environment"], Lcur.get("environment", {})
    env = _merge({k: v for k, v in env_new.items() if k != "background"}, {k: v for k, v in env_cur.items() if k != "background"}, state.get("environment", {}), None, rep, "environment")
    env["background"] = list(_merge({l["id"]: l for l in env_new.get("background", [])}, {l["id"]: l for l in env_cur.get("background", [])}, state.get("background", {}), None, rep, "background").values())
    L["environment"] = env
    if isinstance(Lnew.get("terrain"), dict):  # Stage 9: terrain settings + features merged by id (edited features survive regeneration)
        tn, tc = Lnew["terrain"], Lcur.get("terrain") if isinstance(Lcur.get("terrain"), dict) else {}; st = state.get("terrain", {})
        T = _merge({k: v for k, v in tn.items() if k != "features"}, {k: v for k, v in tc.items() if k != "features"}, st.get("keys", {}), None, rep, "terrain")
        T["features"] = list(_merge({f["id"]: f for f in tn["features"]}, {f["id"]: f for f in tc.get("features", [])}, st.get("features", {}), None, rep, "terrain_feature").values())
        L["terrain"] = T
    for k in TOP_KEYS:
        if k in Lcur and k in state.get("top", {}) and H(Lcur[k]) != state["top"][k]: L[k] = Lcur[k]; rep["kept_edited"].append(f"top:{k}")
    names = {o["name"] for o in L["objects"]}
    key = lambda r: (r["type"], r["a"], r.get("a_anchor"), r.get("b"))
    L["relations"] = [r for r in Lnew.get("relations", []) if r["a"] in names] + [r for r in Lcur.get("relations", []) if r.get("manual") and key(r) not in {key(x) for x in Lnew.get("relations", [])}]
    L["hazards"] = [h for h in dict.fromkeys(Lnew["hazards"] + Lcur.get("hazards", [])) if h in names]
    L["walkable"] = Lnew["walkable"] + [w for w in Lcur.get("walkable", []) if w.get("name") not in {x.get("name") for x in Lnew["walkable"]} and w.get("manual")]
    missing = sorted({o["parent"] for o in L["objects"] if o.get("parent") and o["parent"] not in names})
    if missing: rep["warnings"] = [f"children whose parent was deleted: {missing}"]
    return L, rep


def state_of(L):
    return dict(objects={o["name"]: H(o) for o in L["objects"]}, materials={k: H(v) for k, v in L["materials"].items()},
                effects={e["id"]: H(e) for e in L["effects"]}, environment={k: H(v) for k, v in L["environment"].items() if k != "background"},
                background={l["id"]: H(l) for l in L["environment"].get("background", [])}, top={k: H(L[k]) for k in TOP_KEYS if k in L},
                **({"terrain": dict(keys={k: H(v) for k, v in L["terrain"].items() if k != "features"}, features={f["id"]: H(f) for f in L["terrain"]["features"]})}
                   if isinstance(L.get("terrain"), dict) else {}))


def run(spec_path, level_dir=None, force=False, dry=False, verbose=True):
    import styles
    spec = styles.apply(json.load(open(spec_path))); E, W = validate(spec)  # art_style preset deep-merged UNDER the spec
    for w in W: verbose and print("warning:", w)
    if E: raise SystemExit("scene spec invalid:\n  " + "\n  ".join(E))
    level_dir = level_dir or os.path.dirname(os.path.abspath(spec_path)); lp = os.path.join(level_dir, "level.json"); sp = os.path.join(level_dir, "gen_state.json")
    G = load_gameplay(level_dir, {"gameplay": spec.get("gameplay")} if spec.get("gameplay") else None)
    if spec.get("world") and os.path.exists(lp) and os.path.exists(sp):  # Stage 9: kept terrain features (repairs / manual) shape the generation too
        Lc, st = json.load(open(lp)), json.load(open(sp)); gen_ids = set(st.get("terrain", {}).get("features", {}))
        own = {f["id"] for f in spec["world"].get("features", [])}
        extra = [f for f in (Lc.get("terrain") or {}).get("features", []) if f["id"] not in own and (f.get("gen") == "repair" or f["id"] not in gen_ids)]
        if extra: spec = copy.deepcopy(spec); spec["world"]["features"] = list(spec["world"].get("features", [])) + extra
    Lnew = generate(spec, G, level_dir); rep = dict(kept_edited=[], kept_manual=[], kept_deleted=[])
    if os.path.exists(lp):
        Lcur = json.load(open(lp))
        if not os.path.exists(sp) and not force: raise SystemExit(f"{lp} exists and was not made by spec_to_level.py (no gen_state.json): use --force to replace it")
        state = json.load(open(sp)) if os.path.exists(sp) else {}
        L, rep = merge(Lnew, Lcur, state) if state else (Lnew, rep)
        if not dry:
            from edit_level import snapshot
            snapshot(level_dir, Lcur, "regenerate from " + os.path.basename(spec_path))
    else: L = Lnew
    for k in ("build_stats",):
        if os.path.exists(lp) and k in json.load(open(lp)): pass
    summary = dict(objects=len(L["objects"]), materials=len(L["materials"]), effects=len(L["effects"]), background_layers=len(L["environment"]["background"]),
                   walkable_areas=len(L["walkable"]), notes=Lnew["generator_notes"], **{k: v for k, v in rep.items() if v})
    if dry:
        verbose and print(json.dumps(summary, indent=1)); return L, summary
    os.makedirs(level_dir, exist_ok=True)
    json.dump(L, open(lp, "w"), indent=1); json.dump(state_of(Lnew), open(sp, "w"), indent=0)
    verbose and print(json.dumps(summary, indent=1))
    return L, summary


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    run(a[0], a[1] if len(a) > 1 else None, force="--force" in sys.argv, dry="--dry-run" in sys.argv)
