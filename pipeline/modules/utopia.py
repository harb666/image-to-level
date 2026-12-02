"""Stage 192: Scene Utopia (a Roblox world) - a scene-kid cliffside mansion with Boba Tea Utopia (the cafe), its queue, a terrace
over a fantasy valley. Built ONLY from Roblox-friendly primitives (box / cylinder / dome / ball / panel / roof / spire)
in flat colours, so the browser preview and the exported Roblox place (pipeline/export_roblox.py) look alike.

Parts the Roblox scripts drive are named: Station_<id> (Boba Tea Rush stations, ids from BobaRush/Recipes.luau),
ServePoint, Station_Bin, QueueSpot_NN, NPCSpawn, NPCExit, OrderBoard_N, Unlock_<id> (decorations shown when owned).
"""
import math
import numpy as np
from modules import structure
from architecture import local
import architecture as A

ST = dict(mobile={"static": True})
VS = dict(collision=False, outline=False, mobile={"static": True})
FL = dict(VS, intentional=["floating"])  # hanging / mounted decor and the sky props (declared, not supported)


def _P(x, y, z, yaw):
    return lambda lx, ly, lz: (lambda q: [x + q[0], y + ly, z + q[1]])(local(lx, lz, yaw))


def _star(ctx, nm, c, r, yaw, mat, th=0.12, tilt=0.0, **kw):
    """A neon star outline (10 bars) standing in the plane facing local +z (or tilted back by tilt deg)."""
    pts = [((1.0 if k % 2 == 0 else 0.42) * r * math.sin(k * math.pi / 5), (1.0 if k % 2 == 0 else 0.42) * r * math.cos(k * math.pi / 5)) for k in range(10)]
    for k in range(10):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % 10]; L = math.hypot(x1 - x0, y1 - y0); a = math.degrees(math.atan2(y1 - y0, x1 - x0))
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2; q = local(mx, 0, yaw)
        ctx.add(f"{nm}_{k + 1:02d}", "box", [c[0] + q[0], c[1] + my - th / 2, c[2] + q[1]], [L + th, th, th], mat, rot=[tilt, yaw, a], **dict(FL, **kw))


def _heart(ctx, nm, c, r, yaw, mat, **kw):
    """A chunky heart from primitives: two balls and a square turned 45 deg."""
    P = _P(c[0], c[1], c[2], yaw); kv = dict(FL, **kw)
    for sd in (-1, 1): ctx.add(f"{nm}_Lobe{'LR'[sd > 0]}", "ball", P(sd * r * 0.5, r * 0.55, 0), [r * 1.15, r * 1.15, r * 0.7], mat, rot=[0, yaw, 0], **kv)
    ctx.add(nm + "_Point", "box", P(0, -r * 0.35, 0), [r * 1.22, r * 1.22, r * 0.62], mat, rot=[0, yaw, 45], **kv)


def _cherry(ctx, nm, x, y, z, s, rg, deep=False, sub=None):
    """A cherry blossom tree: a leaning trunk, two branches, 4-6 blossom balls."""
    ctx.add(nm + "_Trunk", "cylinder", [x, y, z], [0.5 * s, 3.2 * s, 0.5 * s], "bark", sections=6, rot=[rg.uniform(-6, 6), 0, rg.uniform(-6, 6)], **ST)
    for k in range(int(rg.integers(4, 7))):
        a = rg.uniform(0, 2 * math.pi); rr = rg.uniform(0.6, 1.6) * s; hy = y + rg.uniform(2.8, 4.2) * s; d = rg.uniform(1.6, 2.6) * s
        ctx.add(f"{nm}_Bloom_{k + 1}", "ball", [x + rr * math.cos(a), hy - d / 2, z + rr * math.sin(a)], [d, d * 0.85, d], "blossom_deep" if (deep or k % 3 == 0) else "blossom", **({"subdiv": sub} if sub is not None else {}), **FL)


# ------------------------------------------------------------------ cliffs + edges
@structure("cliff_plateau", pad=False)
def cliff_plateau(ctx, s, x, y, z, yaw):
    """Rock cliffs dropping from the plateau ("rect" [x0, z0, x1, z1], top y 0) to "base" (the valley floor), jagged
    blocks with mossy lips; "skip" [[x0, z0, x1, z1], ...] leaves gaps (where a terrace juts out)."""
    n = s["id"]; x0, z0, x1, z1 = s["rect"]; base = float(s.get("base", -48.0)); rg = np.random.default_rng(int(s.get("seed", 3))); k = 0
    if s.get("style") == "strata": return _strata_cliffs(ctx, s, n, x0, z0, x1, z1, base, rg)
    for (ax, az, bx, bz, nx, nz) in ((x0, z0, x1, z0, 0, -1), (x1, z0, x1, z1, 1, 0), (x1, z1, x0, z1, 0, 1), (x0, z1, x0, z0, -1, 0)):
        L = math.hypot(bx - ax, bz - az); m = max(1, int(L / 7.0))
        for i in range(m):
            t = (i + 0.5) / m; px, pz = ax + (bx - ax) * t, az + (bz - az) * t; w = L / m + 1.5; dep = rg.uniform(5.0, 9.0)
            yaw_ = math.degrees(math.atan2(nx, nz)); k += 1
            ctx.add(f"{n}_Rock_{k:03d}", "box", [px + nx * (dep / 2 - 1.0), base, pz + nz * (dep / 2 - 1.0)], [w, -base - rg.uniform(0.0, 0.6), dep], "rock",
                    rot=[0, yaw_, rg.uniform(-2.5, 2.5)], **ST)
            if rg.random() < 0.65:  # a jutting ledge partway down
                ly = base + rg.uniform(0.25, 0.8) * -base
                ctx.add(f"{n}_Ledge_{k:03d}", "box", [px + nx * (dep - 0.5), ly, pz + nz * (dep - 0.5)], [w * rg.uniform(0.4, 0.8), rg.uniform(2, 5), rg.uniform(2, 4)], "rock_dark", rot=[0, yaw_ + rg.uniform(-10, 10), 0], **ST)
                ctx.add(f"{n}_Moss_{k:03d}", "box", [px + nx * (dep - 0.5), ly + 4.9, pz + nz * (dep - 0.5)], [w * 0.5, 0.3, 2.0], "moss", rot=[0, yaw_, 0], **VS)
            ctx.add(f"{n}_Lip_{k:03d}", "box", [px + nx * 0.4, -0.35, pz + nz * 0.4], [w, 0.5, 1.6], "moss", rot=[0, yaw_, 0], **VS)


def _strata_cliffs(ctx, s, n, x0, z0, x1, z1, base, rg):
    """Stage 193: organic layered cliffs round the plateau - overlapping strata_rock buttresses (ledges take moss /
    blossom), lower spurs jutting into the valley, an occasional overhanging crag; tops stay just under the deck."""
    k = 0; roblox_box = s.get("roblox_boxes", True)
    for (ax, az, bx, bz, nx, nz) in ((x0, z0, x1, z0, 0, -1), (x1, z0, x1, z1, 1, 0), (x1, z1, x0, z1, 0, 1), (x0, z1, x0, z0, -1, 0)):
        L = math.hypot(bx - ax, bz - az); m = max(1, int(L / 9.0)); yaw_ = math.degrees(math.atan2(nx, nz))
        for i in range(m):
            t = (i + 0.5) / m; px, pz = ax + (bx - ax) * t, az + (bz - az) * t; w = L / m; dep = rg.uniform(10.0, 16.0); k += 1
            top = -rg.uniform(0.7, 1.0); off = dep / 2 - rg.uniform(1.5, 3.0)
            if any(abs(px - nx_) + abs(pz - nz_) < nw / 2 + w / 2 for nx_, nz_, nw in s.get("notches", [])):  # Stage 193: recessed gorge behind a waterfall
                dep = rg.uniform(5.0, 7.0); off = dep / 2 - 2.5
            ctx.add(f"{n}_Strata_{k:03d}", "strata_rock", [px + nx * off, base, pz + nz * off], [w * rg.uniform(1.5, 1.9), top - base, dep], "rock",
                    rot=[0, yaw_ + rg.uniform(-6, 6), 0], seed=int(rg.integers(1, 9999)), layers=int(rg.integers(5, 9)), taper=round(float(rg.uniform(-0.05, 0.18)), 3),
                    overhang=round(float(rg.uniform(0.04, 0.12)) if rg.random() < 0.35 else 0.0, 3), top_material="moss" if rg.random() < 0.7 else "blossom_deep",
                    engines=["glb"], **ST)
            if roblox_box:  # Roblox keeps a plain block per segment (the strata mesh is preview-only; the exporter would only box it)
                ctx.add(f"{n}_Rock_{k:03d}", "box", [px + nx * (dep / 2 - 1.0), base, pz + nz * (dep / 2 - 1.0)], [w + 1.5, -base - 0.3, dep], "rock",
                        rot=[0, yaw_, 0], engines=["roblox"], **ST)
            if rg.random() < 0.45:  # a lower spur jutting further out, its ledges green
                sh = -base * rg.uniform(0.25, 0.6); so = dep + rg.uniform(2.0, 7.0)
                ctx.add(f"{n}_Spur_{k:03d}", "strata_rock", [px + nx * so, base, pz + nz * so], [w * rg.uniform(0.7, 1.2), sh, rg.uniform(8, 14)], "rock_dark",
                        rot=[0, yaw_ + rg.uniform(-25, 25), 0], seed=int(rg.integers(1, 9999)), layers=int(rg.integers(3, 6)), taper=0.3, top_material="moss",
                        engines=["glb"], **ST)


@structure("edge_rail", pad=False)
def edge_rail(ctx, s, x, y, z, yaw):
    """A scene railing along "points" [[x, z], ...] at height "y": black posts, a neon top rail, kandi-pink mid rail and
    an invisible collider wall 3 m high so nobody walks off the cliff."""
    n = s["id"]; Y = float(s.get("y", 0.0)); pts = s["points"]; mat = s.get("neon", "neon_pink")
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        L = math.hypot(b[0] - a[0], b[1] - a[1]); yw = math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])); mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        ctx.add(f"{n}_Top_{i + 1}", "box", [mx, Y + 1.05, mz], [0.12, 0.1, L], mat, rot=[0, yw, 0], **VS)
        ctx.add(f"{n}_Mid_{i + 1}", "box", [mx, Y + 0.55, mz], [0.08, 0.08, L], "timber", rot=[0, yw, 0], **VS)
        ctx.add(f"{n}_Wall_{i + 1}", "boundary", [mx, Y, mz], [L, 3.0, 0.3], rot=[0, yw - 90, 0])
        for j in range(0 if i == 0 else 1, int(L / 2.4) + 1):  # (a shared corner gets one post)
            t = j / max(1, int(L / 2.4)); ctx.add(f"{n}_Post_{i + 1}_{j + 1}", "box", [a[0] + (b[0] - a[0]) * t, Y, a[1] + (b[1] - a[1]) * t], [0.16, 1.15, 0.16], "timber", **VS)


# ------------------------------------------------------------------ the mansion
@structure("scene_mansion", pad=False)
def scene_mansion(ctx, s, x, y, z, yaw):
    """The scene mansion, front (+z) on the boardwalk: two storeys of black timber framing with pink plaster and
    checkered panels, a café hall (east, open service window), a lounge + bedroom wing (west) under steep slate gables
    with neon rake trim and neon star outlines, a tower with a stepped spire, glowing windows, wisteria, the BOBA TEA UTOPIA
    sign with a 3D cup, the Boba Bat mascot and a graffiti mural. "length" (x), "depth" (z), floor "y"."""
    n = s["id"]; W, D = float(s.get("length", 60)), float(s.get("depth", 20)); H1, H2 = 4.2, 4.2; P = _P(x, y, z, yaw)
    cafe_x0 = float(s.get("cafe_x0", 0.0))  # local x where the cafe starts (east part)
    t = 0.35  # wall thickness
    # back + end walls (full height), the floor-2 slab, front walls
    ctx.add(n + "_Back", "box", P(0, 0, -D / 2 + t / 2), [W, H1 + H2, t], "plaster_pink", rot=[0, yaw, 0], **ST)
    for sd in (-1, 1):
        if sd > 0 and s.get("cafe_windows"): _arched_end_wall(ctx, n, P, W / 2 - t / 2, D, H1 + H2, t, yaw, s["cafe_windows"]); continue
        ctx.add(f"{n}_End{'WE'[sd > 0]}", "box", P(sd * (W / 2 - t / 2), 0, 0), [t, H1 + H2, D], "plaster_violet", rot=[0, yaw, 0], **ST)
    ctx.add(n + "_Floor2", "box", P(-W / 4 + cafe_x0 / 2 + t / 4, H1, 0), [W / 2 + cafe_x0 - t / 2, 0.3, D - 2 * t], "boards", rot=[0, yaw, 0], **ST)  # upstairs over the lounge wing
    if s.get("cafe_vault"): _cafe_vault(ctx, n, P, cafe_x0, W, D, H1, H2, t, yaw, s["cafe_vault"])
    else: ctx.add(n + "_CafeCeiling", "box", P((cafe_x0 + W / 2) / 2 - t / 4, H1 + 0.2, 0), [W / 2 - cafe_x0 - t / 2, 0.3, D - 2 * t], "ceiling_dark", rot=[0, yaw, 0], **ST)
    # front: lounge wing wall with a door, the cafe front = counter + service window
    fz = D / 2 - t / 2
    dw = 3.0; lw0, lw1 = -W / 2, cafe_x0
    for a_, b_ in ((lw0 + t, -W / 4 - dw / 2), (-W / 4 + dw / 2, lw1 - 2.6)):  # leave a lounge door and a staff door into the cafe
        if s.get("storefront"):  # Stage 193: big storefront windows into the lounge - a sill, a tall glass pane (same footprint + collision), a header, mullions
            ctx.add(f"{n}_Front_{a_:.0f}", "box", P((a_ + b_) / 2, 0, fz), [b_ - a_, 0.8, t], "plaster_pink", rot=[0, yaw, 0], **ST)
            ctx.add(f"{n}_Glass_{a_:.0f}", "box", P((a_ + b_) / 2, 0.8, fz), [b_ - a_, H1 - 1.4, 0.12], "shop_glass", rot=[0, yaw, 0], outline=False, double_sided=True, mobile={"static": True})
            ctx.add(f"{n}_Header_{a_:.0f}", "box", P((a_ + b_) / 2, H1 - 0.6, fz), [b_ - a_, 0.6, t], "plaster_pink", rot=[0, yaw, 0], **ST)
            for j in range(1, int((b_ - a_) / 2.4) + 1):
                ctx.add(f"{n}_Mullion_{a_:.0f}_{j}", "box", P(a_ + j * (b_ - a_) / (int((b_ - a_) / 2.4) + 1), 0.8, fz + 0.1), [0.14, H1 - 1.4, 0.12], "timber", rot=[0, yaw, 0], **VS)
            ctx.add(f"{n}_SillGlow_{a_:.0f}", "box", P((a_ + b_) / 2, 0.8, fz + 0.2), [b_ - a_, 0.08, 0.08], "neon_yellow", rot=[0, yaw, 0], **VS)
        else:
            ctx.add(f"{n}_Front_{a_:.0f}", "box", P((a_ + b_) / 2, 0, fz), [b_ - a_, H1, t], "plaster_pink", rot=[0, yaw, 0], **ST)
    ctx.add(n + "_LoungeLintel", "box", P(-W / 4, 3.0, fz), [dw, H1 - 3.0, t], "plaster_pink", rot=[0, yaw, 0], **ST)
    ctx.add(n + "_StaffLintel", "box", P(lw1 - 1.3, 3.0, fz), [2.6, H1 - 3.0, t], "plaster_pink", rot=[0, yaw, 0], **ST)
    ctx.add(n + "_CafeHeader", "box", P((cafe_x0 + W / 2) / 2, 3.1, fz), [W / 2 - cafe_x0, H1 - 3.1, t], "plaster_violet", rot=[0, yaw, 0], **ST)
    ctx.add(n + "_UpperFront", "box", P(0, H1, fz), [W - 2 * t + 0.02, H2, t], "plaster_pink", rot=[0, yaw, 0], **ST)
    # timber framing: posts, rails, Tudor braces on the upper storey
    for i in range(int(W / 5) + 1):
        lx = -W / 2 + i * W / int(W / 5)
        ctx.add(f"{n}_Post_{i:02d}", "box", P(lx, 0, fz + 0.2), [0.35, H1 + H2, 0.18], "timber", rot=[0, yaw, 0], **VS)
        if i < int(W / 5) and i % 2 == 0:
            for sg in (-1, 1): ctx.add(f"{n}_Brace_{i:02d}{'ab'[sg > 0]}", "box", P(lx + W / int(W / 5) / 2, H1 + 0.6, fz + 0.2), [0.22, 4.0, 0.12], "timber", rot=[0, yaw, sg * 40], **VS)
    for k_, hy in enumerate((0.0, H1 - 0.2, H1 + H2 - 0.3)):
        ctx.add(f"{n}_Rail_{k_}", "box", P(0, hy, fz + 0.2), [W + 0.4, 0.3, 0.2], "timber", rot=[0, yaw, 0], **VS)
    # checkered bands on the upper front: pink / black tiles
    cs = 0.9; nx_ = int(12 / cs)
    for band, bx in enumerate((-W / 2 + 7.5, cafe_x0 + 8.0)):
        for i in range(nx_):
            for j in range(3):
                if (i + j) % 2 == 0: ctx.add(f"{n}_Check_{band}_{i:02d}{j}", "box", P(bx - nx_ * cs / 2 + (i + 0.5) * cs, H1 + 2.8 + j * cs, fz + 0.21), [cs, cs, 0.06], "check_black", rot=[0, yaw, 0], **VS)
    # windows (glowing), upper floor
    for i in range(6):
        lx = -W / 2 + 5 + i * (W - 10) / 5
        if abs(lx - (cafe_x0 + 8.0)) < 6.5 or abs(lx - (-W / 2 + 7.5)) < 6.5: continue
        ctx.add(f"{n}_Win_{i}", "panel", P(lx, H1 + 1.0, fz + 0.2), [2.2, 2.4, 0], "window_glow", rot=[0, yaw, 0], **VS)
        ctx.add(f"{n}_WinBar_{i}", "box", P(lx, H1 + 1.0, fz + 0.24), [0.12, 2.4, 0.06], "timber", rot=[0, yaw, 0], **VS)
    # roofs: a long gable + a cross gable over the cafe, neon rakes, stars on the gables
    ctx.add(n + "_Roof", "roof", P(0, H1 + H2, 0), [W + 1.2, 7.0, D + 1.6], "roof_slate", rot=[0, yaw, 0], **ST)
    gx = (cafe_x0 + W / 2) / 2
    ctx.add(n + "_CrossRoof", "roof", P(gx, H1 + H2 - 0.6, D / 2 - 1.0), [9.0, 7.5, 12.0], "roof_slate", rot=[0, yaw, 0], **ST)  # ridge front-to-back: its gable faces the boardwalk
    ctx.add(n + "_CrossGable", "box", P(gx, H1 + H2 - 0.6, D / 2 + 4.8), [8.6, 0.6, 0.3], "plaster_violet", rot=[0, yaw, 0], **VS)
    for sd in (-1, 1):  # neon rake on the cross gable's two slopes
        ang = math.degrees(math.atan2(7.5, 4.5)); ctx.add(f"{n}_Rake{'LR'[sd > 0]}", "box", P(gx + sd * 2.25, H1 + H2 - 0.6 + 3.75 - 0.07, D / 2 + 5.1), [math.hypot(4.5, 7.5), 0.14, 0.14], "neon_pink", rot=[0, yaw, -sd * ang], **VS)
    _star(ctx, n + "_GableStar", P(gx, H1 + H2 + 2.0, D / 2 + 5.2), 1.5, yaw, "neon_cyan")
    ctx.add(n + "_EaveNeon", "box", P(0, H1 + H2 - 0.1, D / 2 + 0.85), [W + 1.0, 0.12, 0.12], "neon_pink", rot=[0, yaw, 0], **VS)
    if s.get("neon_roof"):  # Stage 193: neon outlines on the main roof - ridge, back eave, both gable rakes
        rr, rh = (D + 1.6) / 2, 7.0; ang = math.degrees(math.atan2(rh, rr)); Lr = math.hypot(rr, rh)
        ctx.add(n + "_RidgeNeon", "box", P(0, H1 + H2 + rh - 0.02, 0), [W + 1.2, 0.16, 0.16], "neon_pink", rot=[0, yaw, 0], **VS)
        ctx.add(n + "_BackEaveNeon", "box", P(0, H1 + H2 - 0.1, -D / 2 - 0.85), [W + 1.0, 0.12, 0.12], "neon_violet", rot=[0, yaw, 0], **VS)
        for ex in (-1, 1):
            for sz_ in (-1, 1):
                ctx.add(f"{n}_RakeNeon_{'WE'[ex > 0]}{'BF'[sz_ > 0]}", "box", P(ex * (W / 2 + 0.62), H1 + H2 + rh / 2 - 0.07, sz_ * rr / 2), [0.14, 0.14, Lr], "neon_pink",
                        rot=[sz_ * ang, yaw, 0], **VS)
        for i in range(int(W / 1.6)):  # fairy lights hanging in loops under the front eave
            lx = -W / 2 + 0.8 + i * 1.6; sag = 0.35 * math.sin(math.pi * ((i % 5) / 4.0))
            ctx.add(f"{n}_Fairy_{i:02d}", "ball", P(lx, H1 + H2 - 0.45 - sag, D / 2 + 0.95), [0.2, 0.2, 0.2], "neon_yellow" if i % 3 else "neon_white", subdiv=1, **FL)
    for i, lx in enumerate((-W / 2 + 4, -W / 2 + 14, 8.0, W / 2 - 5)):
        _star(ctx, f"{n}_RoofStar_{i}", P(lx, H1 + H2 + 8.6, 0.0), 1.2 + 0.25 * (i % 2), yaw, ["neon_white", "neon_pink", "neon_cyan", "neon_pink"][i])  # standing on the ridge
    # tower (west) with a stepped spire and a star
    tx_ = -W / 2 + 4.0
    ctx.add(n + "_Tower", "box", P(tx_, H1 + H2 - 0.2, -D / 2 + 4.5), [6.0, 6.2, 6.0], "plaster_violet", rot=[0, yaw, 0], **ST)
    ctx.add(n + "_TowerWin", "panel", P(tx_, H1 + H2 + 2.0, -D / 2 + 7.55), [2.4, 2.6, 0], "window_glow", rot=[0, yaw, 0], **VS)
    ctx.add(n + "_Spire", "spire", P(tx_, H1 + H2 + 6.0, -D / 2 + 4.5), [7.2, 9.0, 7.2], "roof_slate", rot=[0, yaw, 0], **ST)
    _star(ctx, n + "_SpireStar", P(tx_, H1 + H2 + 16.2, -D / 2 + 4.5), 1.4, yaw, "neon_pink")
    # wisteria along the eave (purple drops)
    rg = np.random.default_rng(4)
    for i in range(18):
        lx = -W / 2 + 2 + i * (W - 4) / 17; L_ = rg.uniform(0.9, 2.2)
        ctx.add(f"{n}_Wisteria_{i:02d}", "cylinder", P(lx, H1 + H2 + 0.05 - L_, D / 2 + 0.7), [0.55, L_, 0.55], "wisteria" if i % 3 else "wisteria_glow", sections=6, **FL)  # hangs from the eave
    # the sign (BOBA TEA UTOPIA) + a 3D boba cup
    sx_ = cafe_x0 + 9.0
    ctx.add(n + "_SignBack", "box", P(sx_, 5.0, fz + 0.55), [10.5, 3.0, 0.3], "check_black", rot=[0, yaw, 0], **VS)
    ctx.add(n + "_SignFrame", "box", P(sx_, 4.85, fz + 0.52), [10.9, 3.3, 0.2], "neon_pink", rot=[0, yaw, 0], **VS)
    ctx.add(n + "_Sign", "panel", P(sx_, 5.1, fz + 0.72), [10.0, 2.8, 0], "sign_boba", rot=[0, yaw, 0], uv_region="boba",
            roblox_text={"text": s.get("sign_text", "BOBA TEA UTOPIA"), "color": "#FF4FD8", "font": "FredokaOne", "stroke": 0.0, "brightness": 3}, **VS)
    cx_ = sx_ + 7.2
    ctx.add(n + "_CupBody", "cylinder", P(cx_, 4.6, fz + 1.0), [1.7, 2.6, 1.7], "cup_glass", sections=12, **VS)
    ctx.add(n + "_CupTea", "cylinder", P(cx_, 4.7, fz + 1.0), [1.5, 1.9, 1.5], "tea_pink", sections=12, **VS)
    ctx.add(n + "_CupLid", "dome", P(cx_, 7.2, fz + 1.0), [1.75, 0.5, 1.75], "neon_white", sections=12, **VS)
    ctx.add(n + "_Straw", "cylinder", P(cx_ + 0.3, 7.3, fz + 1.0), [0.22, 1.6, 0.22], "neon_cyan", rot=[0, 0, -12], sections=6, **VS)
    for k_ in range(6): ctx.add(f"{n}_Pearl_{k_}", "ball", P(cx_ - 0.45 + (k_ % 3) * 0.45, 4.75 + (k_ // 3) * 0.4, fz + 1.75), [0.38, 0.38, 0.38], "pearl", **VS)
    # graffiti mural (an original design) on the lounge front
    mx_ = -W / 2 + 7.5
    ctx.add(n + "_Mural", "panel", P(mx_, 0.6, fz + 0.21), [8.0, 3.2, 0], "mural", rot=[0, yaw, 0], uv_region="mural",
            roblox_text={"text": "XOXO * STAY SCENE", "color": "#00F5FF", "font": "PermanentMarker", "stroke": 0.0, "brightness": 2}, **VS)
    _heart(ctx, n + "_MuralHeart", P(mx_ + 4.6, 2.2, fz + 0.5), 0.9, yaw, "neon_pink")
    if s.get("anime_mural"):  # Stage 193: an original anime-style mural over the whole west end wall, neon framed
        q = local(-W / 2 - 0.06, 0.0, yaw); mh = H1 + H2 - 1.4; mw = min(D - 3.0, mh * 1.6)  # the art is drawn at 1.6 : 1
        ctx.add(n + "_AnimeMural", "panel", [x + q[0], y + 0.7, z + q[1]], [mw, mh, 0], "anime_mural", rot=[0, yaw - 90, 0], uv_region="anime",
                roblox_text={"text": "<3 BOBA DREAMS <3", "color": "#FF8FE8", "font": "FredokaOne", "stroke": 0.0, "brightness": 2}, **VS)
        for sd in (-1, 1):
            q = local(-W / 2 - 0.12, sd * mw / 2, yaw); ctx.add(f"{n}_MuralFrame{'LR'[sd > 0]}", "box", [x + q[0], y + 0.6, z + q[1]], [0.16, mh + 0.2, 0.16], "neon_cyan", rot=[0, yaw, 0], **VS)
        for k_, hy in enumerate((0.6, 0.7 + mh)):
            q = local(-W / 2 - 0.12, 0.0, yaw); ctx.add(f"{n}_MuralFrame_{k_}", "box", [x + q[0], y + hy - 0.08, z + q[1]], [0.16, 0.16, mw + 0.3], "neon_cyan", rot=[0, yaw, 0], **VS)
    _boba_bat(ctx, n + "_Mascot", P(gx + 4.5, H1 + H2 + 0.2, D / 2 + 1.2), 1.0, yaw)


def _cafe_vault(ctx, n, P, cx0, W, D, H1, H2, t, yaw, v):
    """Stage 194: the café as a double-height hall (concept: the shop interior) - no ceiling at the first floor; a dark
    board ceiling at "ceiling" (local y, under the cross gable's roof), a gable wall closing the lounge wing's upper
    storey off, exposed tie beams with knee braces and a ridge beam, checker wall cladding on the gable."""
    R = [0, yaw, 0]; cy = float(v.get("ceiling", 7.6)); x0, x1 = cx0, W / 2 - t; L = x1 - x0; xm = (x0 + x1) / 2; d = D - 2 * t
    ctx.add(n + "_CafeVaultCeiling", "box", P(xm, cy, 0), [L, 0.2, d], "ceiling_dark", rot=R, **ST)
    ctx.add(n + "_CafeGable", "box", P(x0 + 0.15, H1, 0), [0.3, cy - H1, d], "plaster_violet", rot=R, **ST)  # closes off the lounge wing's upper storey
    ctx.add(n + "_CafeGableCheck", "box", P(x0 + 0.315, H1 + 0.3, 0), [0.03, cy - H1 - 0.3, d], v.get("cladding", "wall_checker"), rot=R, **VS)
    nb = int(v.get("beams", 6))
    for i in range(nb):  # tie beams across the hall + knee braces into both long walls
        bx = x0 + (i + 0.5) * L / nb
        ctx.add(f"{n}_CafeBeam_{i}", "box", P(bx, cy - 0.45, 0), [0.32, 0.45, d], "boards", rot=R, **VS)
        for sz in (-1, 1):
            ctx.add(f"{n}_CafeBrace_{i}{'BF'[sz > 0]}", "box", P(bx, cy - 1.55, sz * (d / 2 - 0.12)), [0.22, 1.5, 0.22], "boards", rot=[-sz * 45, yaw, 0], **VS)
    ctx.add(n + "_CafeRidgeBeam", "box", P(xm + 0.17, cy - 0.32, 0), [L - 0.34, 0.3, 0.3], "boards", rot=R, **VS)


def _arched_end_wall(ctx, n, P, ex, D, H, t, yaw, w):
    """Stage 194: the café's east end wall with tall arched windows (concept: the shop's arched windows onto the
    planet and the valley) - wall pieces round the openings (a sill band, piers, a top band and stepped spandrels
    over each arch), glass with collision, dark frames (arch, mullion, transoms) and a neon sill. w = {"at": [local z
    centres], "width", "sill", "spring"} (local y)."""
    R = [0, yaw, 0]; ww = float(w.get("width", 3.0)); r = ww / 2; y0 = float(w.get("sill", 1.3)); ys = float(w.get("spring", 5.5)); yt = ys + r
    zs = sorted(float(z) for z in w["at"]); M = "plaster_violet"
    ctx.add(n + "_EndE_Sill", "box", P(ex, 0, t / 2), [t, y0, D - t], M, rot=R, **ST)  # starts clear of the back wall (no coplanar overlap)
    ctx.add(n + "_EndE_Top", "box", P(ex, yt, t / 2), [t, H - yt, D - t], M, rot=R, **ST)
    edges = [-D / 2 + t] + [e for zc in zs for e in (zc - r, zc + r)] + [D / 2]
    for k in range(0, len(edges), 2):
        a, b = edges[k], edges[k + 1]
        if b - a > 0.01: ctx.add(f"{n}_EndE_Pier_{k // 2}", "box", P(ex, y0, (a + b) / 2), [t, yt - y0, b - a], M, rot=R, **ST)
    for i, zc in enumerate(zs):
        ctx.add(f"{n}_EndE_Glass_{i}", "box", P(ex, y0, zc), [0.08, yt - y0, ww], "shop_glass", rot=R, outline=False, double_sided=True, mobile={"static": True})
        nb = 5; hb = (yt - ys) / nb
        for j in range(nb):  # stepped spandrels: wall over the arch's corners
            ym = ys + (j + 0.5) * hb; hw = math.sqrt(max(r * r - (ym - ys) ** 2, 0.0)); sw = r - hw
            for sd in (-1, 1):
                if sw > 0.02: ctx.add(f"{n}_EndE_Span_{i}{j}{'LR'[sd > 0]}", "box", P(ex, ys + j * hb, zc + sd * (r - sw / 2)), [t, hb, sw], M, rot=R, **VS)
        for sx in (-1, 1):  # frames on both faces: arch (8 segments), centre mullion, transoms, jambs
            fx = ex + sx * 0.09
            for k in range(8):
                a0, a1 = math.pi * k / 8, math.pi * (k + 1) / 8; am = (a0 + a1) / 2; rr = r - 0.06
                ctx.add(f"{n}_EndE_Arch_{i}{k}{'IO'[sx > 0]}", "box", P(fx, ys + rr * math.sin(am) - 0.06, zc + rr * math.cos(am)), [0.1, 0.12, rr * (a1 - a0) + 0.04], "timber",
                        rot=[90 - math.degrees(am), yaw, 0], bevel=False, **VS)
            ctx.add(f"{n}_EndE_Mull_{i}{'IO'[sx > 0]}", "box", P(fx, y0, zc), [0.1, yt - y0 - 0.05, 0.1], "timber", rot=R, bevel=False, **VS)
            for k, hy in enumerate((y0 + (ys - y0) / 3, y0 + 2 * (ys - y0) / 3, ys)):
                ctx.add(f"{n}_EndE_Tran_{i}{k}{'IO'[sx > 0]}", "box", P(fx, hy - 0.05, zc), [0.1, 0.1, ww], "timber", rot=R, bevel=False, **VS)
            for sd in (-1, 1): ctx.add(f"{n}_EndE_Jamb_{i}{'LR'[sd > 0]}{'IO'[sx > 0]}", "box", P(fx, y0, zc + sd * (r - 0.05)), [0.1, ys - y0, 0.1], "timber", rot=R, bevel=False, **VS)
        ctx.add(f"{n}_EndE_SillGlow_{i}", "box", P(ex - 0.2, y0 - 0.05, zc), [0.12, 0.08, ww], "neon_cyan", rot=R, **VS)


def _boba_bat(ctx, nm, c, s, yaw):
    """The Boba Bat (an original mascot): a round black bat with big eyes, pink cheeks, felt wings and a boba cup."""
    P = _P(c[0], c[1], c[2], yaw)
    ctx.add(nm + "_Body", "ball", P(0, 0, 0), [1.8 * s, 1.7 * s, 1.6 * s], "bat_black", **VS)
    for sd in (-1, 1):
        ctx.add(f"{nm}_Ear{'LR'[sd > 0]}", "box", P(sd * 0.45 * s, 1.35 * s, 0), [0.35 * s, 0.6 * s, 0.25 * s], "bat_black", rot=[0, yaw, sd * 18], **VS)
        ctx.add(f"{nm}_Wing{'LR'[sd > 0]}", "box", P(sd * 1.35 * s, 0.6 * s, -0.1 * s), [1.4 * s, 0.9 * s, 0.12 * s], "bat_wing", rot=[0, yaw, -sd * 25], **VS)
        ctx.add(f"{nm}_Eye{'LR'[sd > 0]}", "ball", P(sd * 0.38 * s, 0.95 * s, 0.72 * s), [0.5 * s, 0.6 * s, 0.25 * s], "neon_white", **VS)
        ctx.add(f"{nm}_Pupil{'LR'[sd > 0]}", "ball", P(sd * 0.38 * s, 1.0 * s, 0.85 * s), [0.22 * s, 0.3 * s, 0.1 * s], "bat_black", **VS)
        ctx.add(f"{nm}_Cheek{'LR'[sd > 0]}", "ball", P(sd * 0.62 * s, 0.7 * s, 0.68 * s), [0.25 * s, 0.15 * s, 0.1 * s], "neon_pink", **VS)
    ctx.add(nm + "_Cup", "cylinder", P(0, 0.1 * s, 0.95 * s), [0.5 * s, 0.75 * s, 0.5 * s], "tea_pink", sections=8, **VS)
    ctx.add(nm + "_CupStraw", "cylinder", P(0.06 * s, 0.8 * s, 0.95 * s), [0.08 * s, 0.4 * s, 0.08 * s], "neon_cyan", sections=6, **VS)


# ------------------------------------------------------------------ the cafe, Boba Tea Utopia (gameplay stations)
@structure("boba_cafe", pad=False)
def boba_cafe(ctx, s, x, y, z, yaw):
    """The Boba Tea Rush cafe inside the mansion's east wing (local +z = the front / service window): checker floor
    tiles, the service counter with the ServePoint, back bar with every station (named Station_<id>), order boards,
    seating. "area" [w, d]."""
    n = s["id"]; W, D = s.get("area", [28.0, 18.0])[:2]; P = _P(x, y, z, yaw); fz = D / 2 - 0.6
    tile = 2.0; tm = s.get("tile_mats", ["check_pink", "check_black"])
    if s.get("tile"): nx_, nz_ = max(1, round(W / float(s["tile"]))), max(1, round(D / float(s["tile"]))); tx_, tz_ = W / nx_, D / nz_  # Stage 194: tiles that fit the room
    else: nx_, nz_, tx_, tz_ = int(W / tile), int(D / tile), tile, tile
    for i in range(nx_):  # checker floor (real tiles, so Roblox gets it too)
        for j in range(nz_):
            ctx.add(f"{n}_Tile_{i:02d}{j:02d}", "box", P(-W / 2 + (i + 0.5) * tx_, 0, -D / 2 + (j + 0.5) * tz_), [tx_, 0.04, tz_],
                    tm[0] if (i + j) % 2 else tm[1], rot=[0, yaw, 0], collision=False, outline=False, mobile={"static": True}, **({"bevel": False} if s.get("tile") else {}))
    if s.get("cladding"): _cafe_cladding(ctx, n, P, W, D, yaw, s["cladding"])
    # service counter along the front window (players work behind it, customers queue outside)
    ctx.add(n + "_Counter", "box", P(2.0, 0, fz), [W - 8.0, 1.1, 1.0], "counter", rot=[0, yaw, 0], **ST)
    ctx.add(n + "_CounterTop", "box", P(2.0, 1.1, fz), [W - 7.6, 0.1, 1.2], "neon_pink", rot=[0, yaw, 0], **VS)
    ctx.add("ServePoint", "box", P(6.0, 1.2, fz), [2.0, 0.08, 1.0], "neon_cyan", rot=[0, yaw, 0], roblox_text={"text": "SERVE", "color": "#00F5FF", "font": "FredokaOne"}, **VS)
    # back bar: stations along the back wall (left to right in build order)
    st_ids = (["Cup"] + [f"Tea_{t}" for t in ("Strawberry", "Taro", "Matcha", "Mango", "BrownSugar")] + ["Milk_Whole", "Milk_Oat"]
              + [f"Top_{t}" for t in ("Pearls", "Popping", "Lychee", "Rainbow", "Whipped", "Stars")] + ["Ice_None", "Ice_Less", "Ice_Regular", "Sweet_0", "Sweet_50", "Sweet_100", "Sealer"])
    cols = {"Tea_Strawberry": "tea_pink", "Tea_Taro": "tea_taro", "Tea_Matcha": "tea_matcha", "Tea_Mango": "tea_mango", "Tea_BrownSugar": "tea_brown",
            "Top_Pearls": "pearl", "Top_Popping": "neon_pink", "Top_Lychee": "lychee", "Top_Rainbow": "neon_cyan", "Top_Whipped": "neon_white", "Top_Stars": "neon_yellow"}
    bz = -D / 2 + 1.2; span = W - 2.0; step = span / len(st_ids)
    ctx.add(n + "_BackBar", "box", P(0, 0, bz), [W - 1.0, 1.0, 1.4], "counter", rot=[0, yaw, 0], **ST)
    for i, sid in enumerate(st_ids):
        lx = -span / 2 + (i + 0.5) * step; kind = sid.split("_")[0]
        if kind == "Tea":  # a glass dispenser full of tea
            ctx.add(f"Station_{sid}", "cylinder", P(lx, 1.0, bz), [step * 0.75, 1.4, step * 0.75], "cup_glass", sections=10, **ST)
            ctx.add(f"{n}_{sid}_Tea", "cylinder", P(lx, 1.05, bz), [step * 0.62, 1.0, step * 0.62], cols[sid], sections=10, **VS)
            ctx.add(f"{n}_{sid}_Cap", "cylinder", P(lx, 2.4, bz), [step * 0.8, 0.2, step * 0.8], "chrome", sections=10, **VS)
        elif kind == "Top":  # a bin of coloured toppings
            ctx.add(f"Station_{sid}", "box", P(lx, 1.0, bz + 0.2), [step * 0.85, 0.45, 0.9], "bin_white", rot=[0, yaw, 0], **ST)
            for k_ in range(3): ctx.add(f"{n}_{sid}_Ball_{k_}", "ball", P(lx - step * 0.2 + k_ * step * 0.2, 1.45, bz + 0.2), [step * 0.22, step * 0.18, step * 0.22], cols[sid], **VS)
        elif kind == "Milk":
            ctx.add(f"Station_{sid}", "cylinder", P(lx, 1.0, bz), [step * 0.6, 1.1, step * 0.6], "neon_white" if sid == "Milk_Whole" else "oat", sections=8, **ST)
        elif kind in ("Ice", "Sweet"):
            ctx.add(f"Station_{sid}", "box", P(lx, 1.0, bz), [step * 0.8, 0.6, 0.8], "ice_blue" if kind == "Ice" else "syrup", rot=[0, yaw, 0], **ST)
            ctx.add(f"{n}_{sid}_Label", "panel", P(lx, 1.12, bz + 0.43), [step * 0.7, 0.35, 0], "neon_cyan" if kind == "Ice" else "neon_pink", rot=[0, yaw, 0],
                    roblox_text={"text": sid.split("_")[1].replace("None", "No").replace("Regular", "Reg") + ("%" if kind == "Sweet" else ""), "color": "#FFFFFF", "font": "FredokaOne"}, **VS)
        elif sid == "Cup":
            ctx.add("Station_Cup", "cylinder", P(lx, 1.0, bz), [step * 0.6, 1.3, step * 0.6], "cup_glass", sections=8, **ST)
        else:  # Sealer
            ctx.add("Station_Sealer", "box", P(lx, 1.0, bz), [step * 0.9, 1.3, 1.0], "chrome", rot=[0, yaw, 0], **ST)
            ctx.add(f"{n}_SealerLight", "box", P(lx, 2.3, bz), [step * 0.9, 0.12, 1.0], "neon_cyan", rot=[0, yaw, 0], **VS)
    ctx.add("Station_Bin", "cylinder", P(W / 2 - 2.0, 0, fz - 2.0), [0.9, 1.0, 0.9], "bat_black", sections=8, **ST)
    for k_ in range(3):  # order boards over the back bar
        ctx.add(f"OrderBoard_{k_ + 1}", "panel", P(-W / 3 + k_ * W / 3, 2.6, -D / 2 + 0.155), [6.0, 1.4, 0], "screen_glow", rot=[0, yaw, 0],
                roblox_text={"text": "BOBA TEA RUSH", "color": "#FFFFFF", "font": "FredokaOne"}, **VS)
    for k_, (tx_, tz_) in enumerate(((-W / 2 + 3.0, 1.0), (-W / 2 + 3.0, -2.5))):  # a couple of stools for breaks
        ctx.add(f"{n}_Stool_{k_}", "cylinder", P(tx_, 0, tz_), [0.8, 0.75, 0.8], "neon_pink", sections=8, **ST)
    lay = dict(fz=fz, bz=bz, span=span, step=step, ids=st_ids)
    if s.get("art"): _cafe_art(ctx, n, P, W, D, yaw, s["art"], lay)
    if s.get("props"): _cafe_props(ctx, n, P, W, D, yaw, s["props"], lay)


def _ring(ctx, nm, P, c, r, y, nseg, mat, yaw, th=0.09):
    """A flat ring of nseg box segments (tangent) round local c (x, z) at height y."""
    for k in range(nseg):
        a = 2 * math.pi * (k + 0.5) / nseg; seg = 2 * r * math.tan(math.pi / nseg) + th * 0.6
        ctx.add(f"{nm}_{k:02d}", "box", P(c[0] + r * math.cos(a), y, c[1] + r * math.sin(a)), [seg, th, th], mat, rot=[0, yaw - math.degrees(a) - 90, 0], bevel=False, **FL)


def _cafe_props(ctx, n, P, W, D, yaw, pr, lay):
    """Stage 194: the café's furnishings (concept: the neon shop interior), all decor without collision in the
    work strips: neon ring chandeliers hung with stars, booths with tufted backs (atlas "tuft") and tables, glass
    bubble chairs, wisteria clusters, fairy lights on the beams, neon stars + hearts on the walls, dressing on the
    stations (taps, a sneeze guard, cup stacks, a syrup-bottle shelf), finished drinks and the Boba Bat plush on
    the counter, potted blossoms, the east wall's checker skin round its arches and the gable mural. Positions in
    the café's local frame (y = floor)."""
    fz, bz, span, step, ids = lay["fz"], lay["bz"], lay["span"], lay["step"], lay["ids"]; R0 = [0, yaw, 0]; rg = np.random.default_rng(int(pr.get("seed", 11)))
    top = float(pr.get("ceiling", 7.6)); AM = pr.get("atlas", "cafe_atlas")
    for ci, (cx, cz) in enumerate(pr.get("chandeliers", [])):  # pink outer ring, cyan inner ring, cables, hanging stars
        nm = f"{n}_Chand_{ci}"; ry = float(pr.get("ring_y", 6.0))
        _ring(ctx, nm + "_Outer", P, (cx, cz), 1.6, ry, 16, "neon_pink", yaw)
        _ring(ctx, nm + "_Inner", P, (cx, cz), 1.05, ry + 0.3, 12, "neon_cyan", yaw)
        for k in range(3):
            a = 2 * math.pi * k / 3 + 0.3; ctx.add(f"{nm}_Cable_{k}", "box", P(cx + 1.6 * math.cos(a), ry + 0.09, cz + 1.6 * math.sin(a)), [0.03, top - ry - 0.09, 0.03], "timber", rot=R0, bevel=False, **FL)
        ctx.add(nm + "_Stem", "box", P(cx, ry + 0.39, cz), [0.04, top - 0.32 - ry - 0.39, 0.04], "timber", rot=R0, bevel=False, **FL)
        for k in range(8):
            a = 2 * math.pi * (k + 0.25) / 8; drop = 0.35 + 0.55 * ((k * 5) % 8) / 7; sx_, sz_ = cx + 1.6 * math.cos(a), cz + 1.6 * math.sin(a); sz = 0.34 if k % 2 else 0.26
            ctx.add(f"{nm}_String_{k}", "box", P(sx_, ry - drop, sz_), [0.02, drop, 0.02], "timber", rot=R0, bevel=False, **FL)
            ctx.add(f"{nm}_Star_{k}", "sticker3d", P(sx_, ry - drop - sz, sz_), [sz, sz, 0.05], ["neon_yellow", "neon_pink", "neon_white", "neon_cyan"][k % 4], icon="star", rot=[0, yaw + k * 40, 0], **FL)
    for bi, tzc in enumerate(pr.get("booths", [])):  # booth pairs along the east wall: two benches facing over a table
        x0, x1 = float(pr.get("booth_x", [11.95, 14.55])[0]), float(pr.get("booth_x", [11.95, 14.55])[1]); bxm, bw = (x0 + x1) / 2, x1 - x0
        for sd in (-1, 1):
            zb = tzc + sd * 1.1; nm = f"{n}_Booth_{bi}{'AB'[sd > 0]}"
            ctx.add(nm + "_Base", "box", P(bxm, 0.04, zb), [bw, 0.36, 0.62], "timber", rot=R0, bevel=False, **ST)
            ctx.add(nm + "_Seat", "box", P(bxm, 0.4, zb), [bw, 0.12, 0.62], "sofa_pink", rot=R0, bevel=False, **VS)
            ctx.add(nm + "_Back", "box", P(bxm, 0.04, zb + sd * 0.4), [bw, 1.36, 0.2], "sofa_pink", rot=R0, bevel=False, **ST)
            ctx.add(nm + "_BackTop", "box", P(bxm, 1.4, zb + sd * 0.4), [bw + 0.04, 0.06, 0.24], "neon_pink", rot=R0, bevel=False, **VS)
            ctx.add(nm + "_Tuft", "panel", P(bxm, 0.55, zb + sd * 0.4 - sd * 0.11), [bw - 0.12, 0.8, 0], AM, rot=[0, yaw + (180 if sd > 0 else 0), 0], uv_region="tuft", roblox_color="#EE5CB0", **VS)
        nm = f"{n}_Booth_{bi}T"
        ctx.add(nm + "_Leg", "cylinder", P(bxm, 0.04, tzc), [0.14, 0.68, 0.14], "chrome", sections=8, **ST)
        ctx.add(nm + "_Foot", "cylinder", P(bxm, 0.04, tzc), [0.6, 0.04, 0.6], "chrome", sections=10, **VS)
        ctx.add(nm + "_Top", "box", P(bxm, 0.72, tzc), [bw - 0.3, 0.06, 0.9], "bin_white", rot=R0, bevel=False, **ST)
        ctx.add(nm + "_Edge", "box", P(bxm, 0.7, tzc), [bw - 0.26, 0.03, 0.94], "neon_cyan", rot=R0, bevel=False, **VS)
        for k, (dx, tea) in enumerate(((-0.45, "tea_taro"), (0.4, "tea_pink"))):
            _cup(ctx, f"{nm}_Cup_{k}", P, bxm + dx, 0.78, tzc + (0.15 if k else -0.15), tea, 0.8)
    for ci, (cx, cz) in enumerate(pr.get("bubble_chairs", [])):  # hanging glass bubble chairs
        nm = f"{n}_Bubble_{ci}"
        ctx.add(nm + "_Shell", "ball", P(cx, 0.32, cz), [1.25, 1.35, 1.25], "bubble_glass", outline=False, double_sided=True, mobile={"static": True}, collision=False)
        ctx.add(nm + "_Cushion", "ball", P(cx, 0.42, cz), [0.95, 0.32, 0.95], "sofa_pink", **VS)
        ctx.add(nm + "_Rim", "box", P(cx, 0.98, cz + 0.0), [1.2, 0.05, 0.05], "chrome", rot=R0, bevel=False, **VS)
        ctx.add(nm + "_Chain", "box", P(cx, 1.67, cz), [0.04, top - 1.67, 0.04], "chrome", rot=R0, bevel=False, **FL)
    for wi, (wx, wz, wn) in enumerate(pr.get("wisteria", [])):  # wisteria clusters hanging from the ceiling line
        for k in range(int(wn)):
            L_ = rg.uniform(0.5, 1.5); ox, oz = (k - (int(wn) - 1) / 2) * 0.2, rg.uniform(-0.1, 0.1)
            ctx.add(f"{n}_Wist_{wi:02d}{k}", "cylinder", P(wx + ox, top - 0.05 - L_, wz + oz), [0.16, L_, 0.16], "wisteria_glow" if k % 3 == 0 else "wisteria", sections=5, **FL)
    fl = pr.get("fairy")
    if fl:  # fairy lights in loops along the tie beams
        for bi, fx in enumerate(fl["x"]):
            z0, z1 = fl.get("z", [-8.6, 9.8]); nb = int(fl.get("n", 10))
            for k in range(nb):
                t = k / (nb - 1); sag = 0.22 * math.sin(math.pi * ((k % 4) / 3.0))
                ctx.add(f"{n}_Fairy_{bi}{k:02d}", "ball", P(fx + 0.2, top - 0.6 - sag, z0 + t * (z1 - z0)), [0.13, 0.13, 0.13], "neon_yellow" if k % 3 else "neon_white", subdiv=0, **FL)
    for si, st in enumerate(pr.get("stars", [])):  # neon outlines + flat icons on the walls: [x, y, z, r, material, facing yaw (local), "star"/"heart"/"sparkle"]
        x_, y_, z_, r_, m_, fy = st[:6]; ic = st[6] if len(st) > 6 else "star"
        if ic == "star" and fy % 180 == 0: _star(ctx, f"{n}_WallStar_{si:02d}", P(x_, y_, z_), r_, yaw + fy, m_, th=0.07, bevel=False)  # (the outline's roll is in the x-y plane: walls facing +-z only)
        else: ctx.add(f"{n}_WallIcon_{si:02d}", "sticker3d", P(x_, y_ - r_, z_), [2 * r_, 2 * r_, 0.05], m_, icon=ic, rot=[0, yaw + fy, 0], **VS)
    sd_ = pr.get("stations")
    if sd_:  # dressing on the back bar (never on the floor in front of it)
        for i, sid in enumerate(ids):
            lx = -span / 2 + (i + 0.5) * step
            if sid.startswith("Tea_"):  # a chrome tap on each dispenser
                ctx.add(f"{n}_{sid}_Tap", "box", P(lx, 1.12, bz + step * 0.375 + 0.05), [0.12, 0.09, 0.14], "chrome", rot=R0, bevel=False, **VS)
                ctx.add(f"{n}_{sid}_Spout", "box", P(lx, 1.04, bz + step * 0.375 + 0.1), [0.04, 0.08, 0.04], "chrome", rot=R0, bevel=False, **VS)
        tops = [i for i, s_ in enumerate(ids) if s_.startswith("Top_")]
        if tops:  # sneeze guard over the topping bins
            xa, xb = -span / 2 + tops[0] * step, -span / 2 + (tops[-1] + 1) * step
            ctx.add(f"{n}_SneezeGuard", "box", P((xa + xb) / 2, 1.62, bz + 0.72), [xb - xa, 0.5, 0.03], "cup_glass", rot=R0, outline=False, double_sided=True, collision=False, mobile={"static": True})
            for k, gx in enumerate((xa + 0.05, xb - 0.05)): ctx.add(f"{n}_GuardPost_{k}", "box", P(gx, 1.0, bz + 0.72), [0.05, 1.14, 0.05], "chrome", rot=R0, bevel=False, **VS)
            ctx.add(f"{n}_GuardRail", "box", P((xa + xb) / 2, 2.1, bz + 0.72), [xb - xa, 0.05, 0.06], "neon_pink", rot=R0, bevel=False, **VS)
        if "Cup" in ids:  # cup stacks either side of the cup station
            lx = -span / 2 + (ids.index("Cup") + 0.5) * step
            for k, dx in enumerate((-0.83, 0.59)):
                for j in range(4): ctx.add(f"{n}_CupStack_{k}{j}", "cylinder", P(lx + dx, 1.0 + j * 0.17, bz + 0.25), [0.26 - j * 0.004, 0.17, 0.26 - j * 0.004], "cup_glass" if j % 2 else "neon_white", sections=8, **VS)
        sh = sd_.get("shelf")
        if sh:  # a syrup-bottle shelf on the back wall
            sx0, sx1, sy = sh
            ctx.add(f"{n}_Shelf", "box", P((sx0 + sx1) / 2, sy, -D / 2 + 0.32), [sx1 - sx0, 0.05, 0.28], "timber", rot=R0, bevel=False, **VS)
            ctx.add(f"{n}_ShelfGlow", "box", P((sx0 + sx1) / 2, sy - 0.04, -D / 2 + 0.46), [sx1 - sx0, 0.03, 0.03], "neon_violet", rot=R0, bevel=False, **VS)
            cl = ["tea_pink", "tea_taro", "tea_matcha", "tea_mango", "tea_brown", "syrup", "neon_pink", "tea_taro"]
            nbot = int((sx1 - sx0) / 0.36)
            for k in range(nbot):
                bx_ = sx0 + (k + 0.5) * (sx1 - sx0) / nbot; h_ = 0.3 + 0.06 * (k % 3)
                ctx.add(f"{n}_Bottle_{k:02d}", "cylinder", P(bx_, sy + 0.05, -D / 2 + 0.32), [0.13, h_, 0.13], cl[k % len(cl)], sections=8, **VS)
                ctx.add(f"{n}_BottleCap_{k:02d}", "cylinder", P(bx_, sy + 0.05 + h_, -D / 2 + 0.32), [0.06, 0.08, 0.06], "chrome", sections=6, **VS)
    for k, (cx, tea) in enumerate(pr.get("counter_cups", [])):  # finished drinks waiting at pick-up
        _cup(ctx, f"{n}_Ready_{k}", P, cx, 1.2, fz + 0.1, tea, 1.0)
    if pr.get("plush") is not None: _boba_bat(ctx, n + "_Plush", P(float(pr["plush"]), 1.2, fz + 0.05), 0.28, yaw)
    for k, (px_, pz_) in enumerate(pr.get("plants", [])):  # potted blossoms
        nm = f"{n}_Pot_{k}"
        ctx.add(nm, "cylinder", P(px_, 0.04, pz_), [0.62, 0.62, 0.62], "check_black", sections=10, **ST)
        ctx.add(nm + "_Rim", "cylinder", P(px_, 0.62, pz_), [0.7, 0.07, 0.7], "neon_pink", sections=10, **VS)
        ctx.add(nm + "_Stem", "cylinder", P(px_, 0.66, pz_), [0.08, 0.7, 0.08], "bark", sections=5, **VS)
        for j in range(4):
            a = j * 1.7 + k; ctx.add(f"{nm}_Bloom_{j}", "ball", P(px_ + 0.22 * math.cos(a), 1.15 + 0.12 * j, pz_ + 0.22 * math.sin(a)), [0.5, 0.42, 0.5], "blossom_deep" if j % 2 else "blossom", subdiv=1, **VS)
    ew = pr.get("east_skin")
    if ew:  # checker skin on the inside of the arched east wall: sill band, piers, top band (spandrels stay plaster)
        ex, ws, ww, y0, yt = float(ew["x"]), sorted(ew["windows"]), float(ew["width"]), float(ew["sill"]), float(ew["spring"]) + float(ew["width"]) / 2
        za, zb_ = float(ew["z"][0]), float(ew["z"][1]); sk = lambda nm, z0, z1, ya, yb: ctx.add(f"{n}_EastSkin_{nm}", "box", P(ex, ya, (z0 + z1) / 2), [0.03, yb - ya, z1 - z0], ew.get("material", "wall_checker"), rot=R0, bevel=False, **VS) if z1 - z0 > 0.05 else None
        sk("Sill", za, zb_, 0.04, y0 - 0.06)
        edges = [za] + [e for zc in ws for e in (zc - ww / 2, zc + ww / 2)] + [zb_]
        for k in range(0, len(edges), 2): sk(f"Pier_{k // 2}", edges[k], edges[k + 1], y0 - 0.06, yt)
        sk("Top", za, zb_, yt, top)
    mu = pr.get("mural")
    if mu:  # the gable mural (an original character, colour variant), facing into the hall
        mx_, my_, mz_, mw_, mh_ = mu["at"]
        ctx.add(n + "_GableMural", "panel", P(mx_, my_, mz_), [mw_, mh_, 0], mu.get("material", "anime_mural_cafe"), rot=[0, yaw + 90, 0], uv_region="anime",
                roblox_text={"text": "<3 BOBA DREAMS <3", "color": "#FF8FE8", "font": "FredokaOne", "stroke": 0.0, "brightness": 2}, roblox_color="#2A1240", **VS)
        for sd in (-1, 1): ctx.add(f"{n}_GableMuralFrame{'LR'[sd > 0]}", "box", P(mx_ + 0.03, my_ - 0.08, mz_ + sd * (mw_ / 2 + 0.06)), [0.08, mh_ + 0.16, 0.08], "neon_pink", rot=R0, bevel=False, **VS)
        for k, hy in enumerate((my_ - 0.08, my_ + mh_)): ctx.add(f"{n}_GableMuralFrame_{k}", "box", P(mx_ + 0.03, hy, mz_), [0.08, 0.08, mw_ + 0.2], "neon_pink", rot=R0, bevel=False, **VS)


def _cup(ctx, nm, P, x, y, z, tea, s):
    """A finished boba drink: glass, tea, pearls, a domed lid, a straw."""
    ctx.add(nm + "_Glass", "cylinder", P(x, y, z), [0.26 * s, 0.46 * s, 0.26 * s], "cup_glass", sections=8, outline=False, collision=False, mobile={"static": True})
    ctx.add(nm + "_Pearls", "cylinder", P(x, y + 0.012 * s, z), [0.22 * s, 0.07 * s, 0.22 * s], "pearl", sections=8, **VS)
    ctx.add(nm + "_Tea", "cylinder", P(x, y + 0.09 * s, z), [0.21 * s, 0.29 * s, 0.21 * s], tea, sections=8, **VS)
    ctx.add(nm + "_Lid", "dome", P(x, y + 0.46 * s, z), [0.27 * s, 0.08 * s, 0.27 * s], "neon_white", sections=8, **VS)
    ctx.add(nm + "_Straw", "cylinder", P(x + 0.04 * s, y + 0.4 * s, z), [0.035 * s, 0.32 * s, 0.035 * s], "neon_cyan", sections=5, rot=[0, 0, -10], **VS)


def _cafe_art(ctx, n, P, W, D, yaw, a, lay):
    """Stage 194: the café's flat-but-detailed surface art (concept: the neon shop interior) - thin panels that all
    use ONE atlas material (a["material"], uv_region = its painted regions), so detail costs texture, not geometry
    or relief: a["panels"] [{region, at [local x, y, z], size [w, h], face "+z"/"-z", text / text_color (Roblox
    SurfaceGui) or rcolor}], drip fronts on the service counter (both faces) and the back bar, a topping surface on
    every topping bin, the till screen ("pos": [local x]). No collision anywhere (the station strips stay clear)."""
    M = a.get("material", "cafe_atlas"); fz, bz, span, step = lay["fz"], lay["bz"], lay["span"], lay["step"]
    def pan(nm, reg, at, w, h, face="+z", tilt=0.0, text=None, tcol="#FFFFFF", rcol=None, **kw):
        kv = dict(VS, uv_region=reg)
        if text: kv["roblox_text"] = {"text": text, "color": tcol, "font": "FredokaOne", "stroke": 0.0, "brightness": 2}
        if rcol: kv["roblox_color"] = rcol
        kv.update(kw); ctx.add(f"{n}_Art_{nm}", "panel", P(*at), [w, h, 0], M, rot=[tilt, yaw + (180 if face == "-z" else 0), 0], **kv)
    for i, p in enumerate(a.get("panels", [])):
        pan(p.get("name", f"{p['region']}_{i}"), p["region"], p["at"], p["size"][0], p["size"][1], p.get("face", "+z"), text=p.get("text"), tcol=p.get("text_color", "#FFFFFF"), rcol=p.get("rcolor"))
    dr = a.get("drip")
    if dr:  # drip fronts: the service counter (customer face + barista face) and the back bar's face into the room
        cw, ch = W - 8.0, 1.0; k = max(1, round(cw / (ch * 3.6)))
        for j in range(k):
            cx = 2.0 - cw / 2 + (j + 0.5) * cw / k
            pan(f"DripOut_{j}", "drip", [cx, 0.05, fz + 0.52], cw / k - 0.02, ch, "+z", rcol=dr.get("rcolor", "#C9B4E6"))
            pan(f"DripIn_{j}", "drip", [cx, 0.05, fz - 0.52], cw / k - 0.02, ch, "-z", rcol=dr.get("rcolor", "#C9B4E6"))
        bw, bh = W - 1.0, 0.92; k = max(1, round(bw / (bh * 3.6)))
        for j in range(k): pan(f"DripBar_{j}", "drip", [-bw / 2 + (j + 0.5) * bw / k, 0.04, bz + 0.72], bw / k - 0.02, bh, "+z", rcol=dr.get("rcolor", "#C9B4E6"))
    if a.get("piles"):  # the toppings themselves, filling each bin to the brim (a panel lying on the bin, read from the room)
        pc = {"Pearls": "#3A1E1A", "Popping": "#FF4AA6", "Lychee": "#F8F4EA", "Rainbow": "#7FD8FF", "Whipped": "#FFF6FA", "Stars": "#FFE046"}
        for i, sid in enumerate(lay["ids"]):
            if not sid.startswith("Top_"): continue
            lx = -span / 2 + (i + 0.5) * step; t_ = sid.split("_")[1]
            pan(f"Pile_{t_}", "pile_" + t_.lower(), [lx, 1.462, bz + 0.2 + 0.43], step * 0.8, 0.86, "+z", tilt=-90.0, rcol=pc.get(t_))
    if a.get("pos") is not None:  # the till: a dark housing on a short stand, its screen facing the barista
        px_ = float(a["pos"]); ty = 1.2
        ctx.add(f"{n}_Till_Stand", "box", P(px_, ty, fz - 0.1), [0.12, 0.22, 0.12], "chrome", rot=[0, yaw, 0], **VS)
        ctx.add(f"{n}_Till_Body", "box", P(px_, ty + 0.2, fz - 0.1), [0.62, 0.46, 0.06], "bat_black", rot=[0, yaw, 0], **VS)
        pan("Till_Screen", "pos", [px_, ty + 0.225, fz - 0.14], 0.56, 0.4, "-z", rcol="#FFB4E6")


def _cafe_cladding(ctx, n, P, W, D, yaw, c):
    """Stage 194: checker cladding (a textured 3 cm skin, 1.5 cm proud of the plaster) on the café's back wall - round
    the order boards, which stay uncovered - and on the inside of the front header. c = {"back_z", "front_z" (local
    wall faces), "top" (local y), "material"}."""
    R = [0, yaw, 0]; M = c.get("material", "wall_checker"); bz, fz, top = float(c["back_z"]), float(c["front_z"]), float(c.get("top", 7.6))
    ob = sorted((-W / 3 + k * W / 3 - 3.0, -W / 3 + k * W / 3 + 3.0) for k in range(3))  # the order boards' x extents (2.6 - 4.0 m up)
    add = lambda nm, x0, x1, y0, y1, z: ctx.add(f"{n}_Clad_{nm}", "box", P((x0 + x1) / 2, y0, z), [x1 - x0, y1 - y0, 0.03], M, rot=R, **VS) if x1 - x0 > 0.05 and y1 - y0 > 0.05 else None
    add("BackLow", -W / 2, W / 2, 1.0, 2.55, bz + 0.03)
    xs = [-W / 2] + [e for a, b in ob for e in (a, b)] + [W / 2]
    for k in range(0, len(xs), 2): add(f"BackMid_{k // 2}", xs[k], xs[k + 1], 2.55, 4.05, bz + 0.03)
    add("BackHigh", -W / 2, W / 2, 4.05, top, bz + 0.03)
    add("FrontHigh", -W / 2, W / 2, float(c.get("front_y0", 3.1)), top, fz - 0.03)


@structure("queue_lane", pad=False)
def queue_lane(ctx, s, x, y, z, yaw):
    """The customer queue on the boardwalk: chrome stanchions with neon rope in a switchback (local x along the
    boardwalk, rows towards +z), QueueSpot_NN markers (invisible, the NPCs stand on them, spot 1 at the window),
    NPCSpawn and NPCExit."""
    n = s["id"]; rows, L, gap = int(s.get("rows", 3)), float(s.get("length", 16.0)), float(s.get("gap", 1.8)); P = _P(x, y, z, yaw)
    for r in range(rows + 1):
        zz = r * gap
        for j in range(int(L / 2.0) + 1):
            ctx.add(f"{n}_Post_{r}{j:02d}", "cylinder", P(-L / 2 + j * 2.0, 0, zz), [0.18, 1.0, 0.18], "chrome", sections=6, **VS)
            ctx.add(f"{n}_Base_{r}{j:02d}", "cylinder", P(-L / 2 + j * 2.0, 0, zz), [0.5, 0.06, 0.5], "chrome", sections=8, **VS)
        lo, hi = (-L / 2 + (2.4 if r % 2 else 0)), (L / 2 - (0 if r % 2 else 2.4))
        if 0 < r < rows: ctx.add(f"{n}_Rope_{r}", "box", P((lo + hi) / 2, 0.9, zz), [hi - lo, 0.07, 0.07], "neon_pink" if r % 2 else "neon_cyan", rot=[0, yaw, 0], **VS)
    k = 0
    for r in range(rows):  # spots: row 0 nearest the window, walking back and forth
        zz = (r + 0.5) * gap; xs = [L / 2 - 1.0 - i * 2.0 for i in range(int(L / 2.0))]
        if r % 2: xs = xs[::-1]
        for xx in xs:
            k += 1; ctx.add(f"QueueSpot_{k:02d}", "box", P(xx, 0.0, zz), [1.0, 0.1, 1.0], "_invisible", rot=[0, yaw, 0], **FL)
    ctx.add("NPCSpawn", "box", P(-L / 2 - 3.0, 0.0, rows * gap / 2), [1.5, 0.1, 1.5], "_invisible", **FL)
    ctx.add("NPCExit", "box", P(L / 2 + 6.0, 0.0, rows * gap + 2.0), [1.5, 0.1, 1.5], "_invisible", **FL)
    ctx.notes.append(f"{n}: {k} queue spots")


# ------------------------------------------------------------------ terrace, garden, waterfalls
@structure("utopia_terrace", pad=False)
def utopia_terrace(ctx, s, x, y, z, yaw):
    """Terrace dressing: two glass bubble pods with pink sofas, cherry trees in planters, string lights on posts, neon
    stars, a telescope."""
    n = s["id"]; W, D = s.get("area", [20.0, 22.0])[:2]; P = _P(x, y, z, yaw); rg = np.random.default_rng(8)
    for k, (lx, lz) in enumerate(((W / 2 - 4.0, -D / 2 + 5.0), (W / 2 - 4.0, D / 2 - 6.0))):
        ctx.add(f"{n}_PodBase_{k}", "cylinder", P(lx, 0, lz), [4.4, 0.3, 4.4], "chrome", sections=16, **ST)
        ctx.add(f"{n}_Pod_{k}", "ball", P(lx, 0.3, lz), [4.2, 4.2, 4.2], "bubble_glass", collision=False, outline=False, mobile={"static": True})
        ctx.add(f"{n}_Sofa_{k}", "box", P(lx, 0.3, lz - 0.6), [2.6, 0.7, 1.2], "sofa_pink", rot=[0, yaw, 0], **ST)
        ctx.add(f"{n}_SofaBack_{k}", "box", P(lx, 0.3, lz - 1.2), [2.6, 1.4, 0.4], "sofa_pink", rot=[0, yaw, 0], **ST)
        ctx.add(f"{n}_PodLight_{k}", "ball", P(lx, 3.7, lz), [0.5, 0.5, 0.5], "neon_pink", **FL)
    for k, (lx, lz) in enumerate(((-W / 2 + 2.5, -D / 2 + 3.0), (-W / 2 + 2.5, D / 2 - 3.0), (0.0, 0.0))):
        ctx.add(f"{n}_Planter_{k}", "box", P(lx, 0, lz), [2.4, 0.8, 2.4], "check_black", rot=[0, yaw, 0], **ST)
        q = P(lx, 0.8, lz); _cherry(ctx, f"{n}_Tree_{k}", q[0], q[1], q[2], 0.9, rg, deep=k == 2)
    for k in range(6):  # string-light posts with stars
        lx = -W / 2 + 1.0 + k * (W - 2.0) / 5; lz = D / 2 - 0.8
        ctx.add(f"{n}_LightPost_{k}", "box", P(lx, 0, lz), [0.2, 3.6, 0.2], "timber", rot=[0, yaw, 0], **VS)
        _star(ctx, f"{n}_PostStar_{k}", P(lx, 4.2, lz), 0.55, yaw, "neon_pink" if k % 2 else "neon_cyan", th=0.08)
        if k < 5:
            for j in range(5): ctx.add(f"{n}_Bulb_{k}{j}", "ball", P(lx + (j + 0.5) * (W - 2.0) / 25, 3.3 - 0.35 * math.sin(math.pi * (j + 0.5) / 5), lz), [0.22, 0.22, 0.22], "neon_yellow", **FL)
    ctx.add(n + "_Scope", "cylinder", P(W / 2 - 1.5, 1.3, 0.0), [0.35, 1.6, 0.35], "chrome", rot=[0, 0, -60], sections=8, **VS)
    ctx.add(n + "_ScopeLeg", "cylinder", P(W / 2 - 1.5, 0, 0.0), [0.15, 1.35, 0.15], "timber", sections=6, **VS)


@structure("island_garden", pad=False)
def island_garden(ctx, s, x, y, z, yaw):
    """The floating island garden under the platform "on": a rock underside tapering into the void, a big cherry tree,
    a swing, lanterns and a neon heart arch."""
    n = s["id"]; R = float(s.get("radius", 8.0)); P = _P(x, y, z, yaw); rg = np.random.default_rng(21)
    EG, ER = ({"engines": ["glb"]}, {"engines": ["roblox"]}) if s.get("organic") else ({}, {})
    if s.get("organic"):  # Stage 193: one layered rock with a spiked underside, its rim ledges green (covers the square deck's corners)
        ctx.add(n + "_Strata", "strata_rock", P(0, -7.0, 0), [2 * R * 1.5, 6.75, 2 * R * 1.5], "rock", seed=31, layers=3, taper=-0.45, point=2.6, segments=12,
                top_material="moss", intentional=["floating"], **EG, **ST)
    for k in range(5):  # the rock underside, tiers shrinking downwards
        rr = R * (1.0 - 0.18 * k); ctx.add(f"{n}_Rock_{k}", "cylinder", P(0, -2.0 - 2.0 * k, 0), [2 * rr, 2.1, 2 * rr], "rock" if k % 2 else "rock_dark", rot=[0, 17 * k, 0], sections=8, **ER, **ST)
    ctx.add(n + "_Point", "spire", P(0, -9.9, 0), [R * 0.6, 6.0, R * 0.6], "rock_dark", rot=[180, 0, 0], intentional=["floating"], **ER, **ST)  # (the island floats)
    q = P(-2.5, 0.1, -2.0); _cherry(ctx, n + "_Tree", q[0], q[1], q[2], 1.6, rg, deep=True)
    ctx.add(n + "_SwingBeam", "box", P(3.0, 3.3, 2.0), [3.4, 0.25, 0.25], "timber", rot=[0, yaw, 0], **VS)
    for sd in (-1, 1):
        ctx.add(f"{n}_SwingPost{'LR'[sd > 0]}", "box", P(3.0 + sd * 1.6, 0.1, 2.0), [0.25, 3.3, 0.25], "timber", rot=[0, yaw, 0], **ST)
        ctx.add(f"{n}_SwingRope{'LR'[sd > 0]}", "box", P(3.0 + sd * 0.6, 1.0, 2.0), [0.05, 2.3, 0.05], "neon_pink", rot=[0, yaw, 0], **VS)
    ctx.add(n + "_SwingSeat", "box", P(3.0, 0.9, 2.0), [1.5, 0.12, 0.5], "sofa_pink", rot=[0, yaw, 0], **ST)
    _heart(ctx, n + "_ArchHeart", P(0, 4.3, R - 1.2), 1.0, yaw, "neon_pink")
    for sd in (-1, 1): ctx.add(f"{n}_ArchPost{'LR'[sd > 0]}", "box", P(sd * 2.0, 0.1, R - 1.2), [0.3, 4.2, 0.3], "neon_cyan", rot=[0, yaw, 0], **VS)
    ctx.add(n + "_ArchTop", "box", P(0, 4.2, R - 1.2), [4.3, 0.3, 0.3], "neon_cyan", rot=[0, yaw, 0], **VS)
    ctx.add("Unlock_BatPlush", "ball", P(-4.0, 0.1, 3.0), [1.2, 1.1, 1.0], "bat_black", **VS)


@structure("cliff_waterfall", pad=False)
def cliff_waterfall(ctx, s, x, y, z, yaw):
    """A glowing waterfall pouring off the cliff: a channel on the deck ("from" y), a curtain of translucent cyan
    sheets down to "to" y, foam balls and a splash pool. Faces local +z (the drop side)."""
    n = s["id"]; W = float(s.get("width", 4.0)); y1 = float(s.get("drop_to", -47.5)); H = y - y1; P = _P(x, y, z, yaw); core = s.get("core", "water_glow")
    if s.get("spout"):  # Stage 193: no deck channel - the water bursts from a rock spout just under the rim and falls from there
        sp = float(s.get("spout_y", -1.4)); L_ = float(s.get("spout_len", 4.0))
        ctx.add(n + "_Spout", "strata_rock", P(0, sp - 1.6, 0.4 - L_ / 2), [W + 2.4, 1.6, L_], "rock_dark", rot=[0, yaw, 0], seed=int(s.get("seed", 7)), layers=2, taper=0.1,
                top_material="moss", engines=["glb"], intentional=["floating"], **ST)
        ctx.add(n + "_Flow", "box", P(0, sp + 0.02, 0.4 - L_ / 2), [W, 0.08, L_ - 0.4], core, rot=[0, yaw, 0], collision=False, outline=False, mobile={"static": True}, intentional=["floating"])
        H = sp - y1; P0 = P; P = lambda lx, ly, lz: P0(lx, ly + sp, lz)
    else:
        ctx.add(n + "_Channel", "box", P(0, -0.3, -1.0), [W + 0.6, 0.35, 3.0], "rock_dark", rot=[0, yaw, 0], **ST)
        ctx.add(n + "_Flow", "box", P(0, 0.02, -1.0), [W, 0.08, 2.9], core, rot=[0, yaw, 0], collision=False, outline=False, mobile={"static": True})
    for k in range(3 if core == "water_glow" else 2):  # layered curtain, slightly spread as it falls: an opaque glowing core, then translucent sheet(s) in front
        if k and core != "water_glow": ctx.add(f"{n}_Sheet_{k}", "box", P(0, -H, 0.75), [W * 0.6, H, 0.12], "water_sheet", rot=[0, yaw, 0], collision=False, outline=False, mobile={"static": True},
                                               **({"intentional": ["floating"]} if s.get("spout") else {})); continue  # Stage 193: rainbow core: one narrow veil, the colours stay readable
        ctx.add(f"{n}_Sheet_{k}", "box", P(0, -H, 0.6 + k * 0.5), [W * (1.0 + 0.12 * k), H, 0.2], core if k == 0 else "water_sheet", rot=[0, yaw, 0],
                collision=False, outline=False, mobile={"static": True}, **({"intentional": ["floating"]} if s.get("spout") else {}))
    for k in range(7):
        ctx.add(f"{n}_Foam_{k}", "ball", P(-W / 2 + k * W / 6, -H - 0.6, 1.6 + (k % 2) * 0.8), [2.2, 1.6, 2.2], "foam", collision=False, outline=False, mobile={"static": True})
    ctx.add(n + "_Pool", "cylinder", P(0, -H - 0.4, 3.5), [W * 3.0, 0.3, W * 2.2], "water", sections=16, collision=False, outline=False, mobile={"static": True})
    ctx.waterfalls = getattr(ctx, "waterfalls", []) + [dict(id=n, top=[round(v, 2) for v in P(0, 0, 0.8)], bottom=[round(v, 2) for v in P(0, -H, 1.5)], width=W)]


# ------------------------------------------------------------------ the valley (scenery)
@structure("fantasy_valley", pad=False)
def fantasy_valley(ctx, s, x, y, z, yaw):
    """The scenery the mansion overlooks (east / south / north, below the cliff at "floor"): a valley floor, glowing
    lakes and a river, tiers of distant cliffs with waterfalls, cherry blossom groves, stone aqueduct bridges, floating
    islands, a distant neon city with a giant arch ring, a huge planet. Not walkable (except by falling)."""
    n = s["id"]; F = float(s.get("floor", -48.0)); rg = np.random.default_rng(int(s.get("seed", 9))); ox, oz = s.get("origin", [150.0, 0.0])
    ORG = bool(s.get("organic")); EG, ER = ({"engines": ["glb"]}, {"engines": ["roblox"]}) if ORG else ({}, {})  # Stage 193: organic preview, boxes for Roblox
    LAKES = ((95, -10, 70, 46), (175, 60, 60, 40), (130, 95, 40, 26), (210, -60, 80, 50))
    pts = [(60, 40), (100, 30), (140, 18), (180, -5), (230, -30), (300, -40)]  # a river between the lakes
    ctx.add(n + "_Floor", "box", [ox, F - 2.0, oz], [360.0, 2.0, 420.0], "valley_grass", **ER, **ST)
    if ORG:  # one heightfield (lake basins + river channels carved below the water line) under ONE water plane: organic, linked lakes
        rg2 = np.random.default_rng(int(s.get("seed", 9)) + 1)
        basins = [[lx - ox, lz - oz, w * 0.62, d * 0.62, 3.0] for lx, lz, w, d in LAKES] + \
                 [[float(rg2.uniform(-120, 160)), float(rg2.uniform(-180, 180)), float(rg2.uniform(10, 24)), float(rg2.uniform(8, 18)), 2.0] for _ in range(int(s.get("ponds", 7)))] + \
                 [[bx - ox, bz - oz, rx, rz, 2.5] for bx, bz, rx, rz in s.get("plunge_pools", [])]  # Stage 193: under the plateau's waterfalls
        ctx.add(n + "_Terrain", "valley_floor", [ox, F, oz], [360.0, 7.0, 420.0], "rock_dark", top_material="valley_grass", seed=int(s.get("seed", 9)), res=8.0,
                basins=basins, channels=[[[[a - ox, b - oz] for a, b in pts], 9.0, 2.0]], **EG, **ST)
        ctx.add(n + "_Water", "box", [ox, F + 0.05, oz], [344.0, 0.1, 404.0], "lake", collision=False, outline=False, mobile={"static": True}, **EG)
    for k, (lx, lz, w, d) in enumerate(LAKES):  # lakes
        ctx.add(f"{n}_Lake_{k}", "box", [lx, F + 0.05, lz], [w, 0.1, d], "lake", collision=False, outline=False, mobile={"static": True}, **ER)
        ctx.add(f"{n}_LakeRim_{k}", "box", [lx, F - 0.5, lz], [w + 4, 0.6, d + 4], "moss", **ER, **ST)
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        L = math.hypot(b[0] - a[0], b[1] - a[1]); ctx.add(f"{n}_River_{k}", "box", [(a[0] + b[0]) / 2, F + 0.08, (a[1] + b[1]) / 2], [7.0, 0.1, L + 3.0], "lake",
                                                         rot=[0, math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])), 0], collision=False, outline=False, mobile={"static": True}, **ER)
    for k in range(int(s.get("cliffs", 9))):  # distant cliff tiers with waterfalls
        a = math.radians(-70 + k * 140 / max(1, int(s.get("cliffs", 9)) - 1)); R = rg.uniform(230, 280); cx, cz = R * math.cos(a), R * math.sin(a); h = rg.uniform(30, 70)
        cw, yw = rg.uniform(40, 70), math.degrees(math.atan2(cx, cz)); ctw = rg.uniform(40, 66)
        if ORG:  # layered mesas: wider, taller, green ledges; the waterfall pours off the front of the wide base layer
            md, tp = rg.uniform(45, 70), round(float(rg.uniform(0.05, 0.3)), 3)
            ctx.add(f"{n}_Mesa_{k}", "strata_rock", [cx, F - 2.0, cz], [cw * 1.4, h + 2.0, md], "rock", rot=[0, yw, 0], seed=100 + k,
                    layers=int(rg.integers(5, 8)), taper=tp, overhang=0.06 if k % 3 == 0 else 0.0, top_material="moss", intentional=["floating"], **EG, **ST)
            if k % 2 == 0:
                fo = md / 2 * (1 - tp * 0.5) + 0.5; ctx.add(f"{n}_MesaFall_{k}", "box", [cx - fo * math.cos(a), F, cz - fo * math.sin(a)], [7.0, h - 1.0, 1.0], s.get("fall_core", "water_glow"), rot=[0, yw, 0],
                                                            collision=False, outline=False, mobile={"static": True}, intentional=["floating"], **EG)
        ctx.add(f"{n}_Cliff_{k}", "box", [cx, F, cz], [cw, h, 30], "rock", rot=[0, yw, 0], **ER, **ST)
        ctx.add(f"{n}_CliffTop_{k}", "box", [cx, F + h, cz], [ctw, 1.5, 30], "moss", rot=[0, yw, 0], **ER, **ST)
        if k % 2 == 0:
            ix, iz = cx - 16 * math.cos(a), cz - 16 * math.sin(a)
            ctx.add(f"{n}_Fall_{k}", "box", [ix, F, iz], [7.0, h - 1.0, 1.0], "water_glow", rot=[0, math.degrees(math.atan2(cx, cz)), 0], collision=False, outline=False, mobile={"static": True}, **ER)
    for k in range(int(s.get("trees", 60))):  # cherry blossom groves on the valley floor
        r = rg.uniform(70, 220); a = rg.uniform(-1.3, 1.3); tx, tz = r * math.cos(a), r * math.sin(a)
        _cherry(ctx, f"{n}_Cherry_{k:02d}", tx, F, tz, rg.uniform(1.6, 2.6), rg, sub=s.get("tree_subdiv"))  # Stage 193: "tree_subdiv" 1 = 80-tri blooms (seen from 50 m+)
    for k, (ax, az, bx, bz) in enumerate(((80, -60, 160, -20), (150, 40, 205, 90), (60, 70, 120, 120))):  # aqueduct bridges
        L = math.hypot(bx - ax, bz - az); yw = math.degrees(math.atan2(bx - ax, bz - az)); hb = 18.0
        ctx.add(f"{n}_Bridge_{k}", "box", [(ax + bx) / 2, F + hb, (az + bz) / 2], [4.0, 1.8, L], "stone", rot=[0, yw, 0], **ST)
        for j in range(int(L / 12) + 1):
            t = j / max(1, int(L / 12)); ctx.add(f"{n}_Pier_{k}_{j}", "box", [ax + (bx - ax) * t, F, az + (bz - az) * t], [3.0, hb, 3.0], "stone", rot=[0, yw, 0], **ST)
        ctx.add(f"{n}_BridgeGlow_{k}", "box", [(ax + bx) / 2, F + hb + 1.8, (az + bz) / 2], [0.2, 0.2, L], "neon_cyan", rot=[0, yw, 0], **VS)
    for k in range(int(s.get("islands", 6))):  # floating islands over the valley
        a = rg.uniform(-1.2, 1.2); r = rg.uniform(90, 200); ix, iz = r * math.cos(a), r * math.sin(a); iy = rg.uniform(-10, 30); rr = rg.uniform(6, 14)
        if ORG: ctx.add(f"{n}_Isle_{k}", "strata_rock", [ix, iy - 6.0, iz], [2 * rr, 6.0, 2 * rr * rg.uniform(0.75, 1.0)], "rock", seed=200 + k, layers=3, taper=-0.5,
                        point=rg.uniform(1.4, 2.4), top_material="moss", intentional=["floating"], **EG, **ST)
        for t in range(3): ctx.add(f"{n}_Isle_{k}_{t}", "cylinder", [ix, iy - 3.0 - 3.0 * t, iz], [2 * rr * (1 - 0.3 * t), 3.0, 2 * rr * (1 - 0.3 * t)], "rock" if t else "moss", sections=8, **ER, **ST)
        _cherry(ctx, f"{n}_IsleTree_{k}", ix, iy, iz, rg.uniform(1.2, 2.0), rg, sub=s.get("tree_subdiv"))
        if k % 2: ctx.add(f"{n}_IsleFall_{k}", "box", [ix + rr * 0.7, iy - 29.8, iz], [2.0, 30.0, 0.5], s.get("fall_core", "water_sheet") if ORG else "water_sheet", collision=False, outline=False, mobile={"static": True})
    for k in range(int(s.get("mesas", 0))):  # Stage 193: far layered mesas: silhouettes stepping back into the haze
        a = math.radians(-80 + k * 160 / max(1, int(s["mesas"]) - 1) + rg.uniform(-6, 6)); R = rg.uniform(330, 430); cx, cz = R * math.cos(a), R * math.sin(a)
        ctx.add(f"{n}_FarMesa_{k}", "strata_rock", [cx, F - 4.0, cz], [rg.uniform(60, 120), rg.uniform(60, 150), rg.uniform(50, 90)], "rock_dark", rot=[0, rg.uniform(0, 360), 0],
                seed=300 + k, layers=int(rg.integers(4, 8)), taper=round(float(rg.uniform(0.1, 0.4)), 3), top_material="moss", intentional=["floating"], collision=False, outline=False, mobile={"static": True}, **EG)
    cx_, cz_ = s.get("city", [330.0, 20.0])  # the distant neon city + its giant arch ring
    for k in range(18):
        a = rg.uniform(-0.6, 0.6); r = rg.uniform(0, 60); bx, bz = cx_ + r * math.cos(a) * 0.5, cz_ + rg.uniform(-120, 120); h = rg.uniform(30, 110)
        ctx.add(f"{n}_Tower_{k:02d}", "box", [bx, F, bz], [rg.uniform(8, 16), h, rg.uniform(8, 16)], "city", **ST)
        ctx.add(f"{n}_TowerGlow_{k:02d}", "box", [bx, F + h, bz], [rg.uniform(8, 16) * 0.7, 1.0, 1.0], "neon_pink" if k % 2 else "neon_cyan", **VS)
    Rr, segs = 70.0, 28
    for k in range(segs):
        a = math.pi * k / (segs - 1); ax_, ay_ = cx_ - 30, F + Rr * math.sin(a)
        ctx.add(f"{n}_Arch_{k:02d}", "box", [ax_, ay_ - 2.0, cz_ + Rr * math.cos(a)], [6.0 - 0.3 * (k % 2), 4.0 - 0.3 * (k % 2), 2 * Rr * math.sin(math.pi / (segs - 1) / 2) * 1.04 + 0.6], "neon_violet" if k % 2 else "neon_pink",
                rot=[math.degrees(a) - 90, 0, 0], **FL)
    pl = s.get("planet", [520.0, 230.0, -260.0, 150.0]); EN = {"engines": list(s["planet_engines"])} if s.get("planet_engines") else {}  # Stage 193: ["roblox"] when the preview sky paints it
    ctx.add(n + "_Planet", "ball", [pl[0], pl[1] - pl[3] / 2, pl[2]], [pl[3], pl[3], pl[3]], "planet", **FL, **EN)
    ctx.add(n + "_PlanetRing", "cylinder", [pl[0], pl[1] - 2.0, pl[2]], [pl[3] * 1.7, 2.0, pl[3] * 1.7], "planet_ring", rot=[18, 0, 12], sections=24, hole=pl[3] * 0.62, hole_res=24, **FL, **EN)
    ctx.notes.append(f"{n}: valley scenery (lakes, cliffs, falls, {int(s.get('trees', 60))} cherry trees, bridges, islands, city, arch, planet)")


@structure("star_fountain", pad=False)
def star_fountain(ctx, s, x, y, z, yaw):
    """Stage 193: the plaza's centrepiece - a star-shaped stone basin edged in neon, glowing water, a pedestal with a
    bowl pouring a ring curtain, and a big glowing star on top. "radius" (star tip radius)."""
    n = s["id"]; r = float(s.get("radius", 4.5)); P = _P(x, y, z, yaw)
    # sticker3d stars lie flat with rot x -90: they span y +-d/2 and z -size..0 about the node, hence the offsets
    ctx.add(n + "_Glow", "sticker3d", P(0, 0.29, r + 0.3), [2 * r + 0.6, 2 * r + 0.6, 0.5], "neon_pink", icon="star", rot=[-90, yaw, 0], **VS)
    ctx.add(n + "_Basin", "sticker3d", P(0, 0.36, r), [2 * r, 2 * r, 0.7], "fountain_stone", icon="star", rot=[-90, yaw, 0], **ST)
    ctx.add(n + "_Water", "sticker3d", P(0, 0.74, r - 0.5), [2 * r - 1.0, 2 * r - 1.0, 0.06], "fountain_water", icon="star", rot=[-90, yaw, 0], collision=False, outline=False, mobile={"static": True})
    ctx.add(n + "_Pedestal", "cylinder", P(0, 0.7, 0), [1.0, 2.4, 1.0], "fountain_stone", sections=10, **ST)
    ctx.add(n + "_Bowl", "cylinder", P(0, 3.1, 0), [3.2, 0.35, 3.2], "fountain_stone", sections=14, **ST)
    ctx.add(n + "_BowlWater", "cylinder", P(0, 3.42, 0), [2.9, 0.06, 2.9], "fountain_water", sections=14, collision=False, outline=False, mobile={"static": True})
    ctx.add(n + "_Curtain", "cylinder", P(0, 0.75, 0), [3.1, 2.35, 3.1], "water_sheet", sections=14, hole=1.45, hole_res=14, collision=False, outline=False, mobile={"static": True})
    ctx.add(n + "_Column", "cylinder", P(0, 3.45, 0), [0.4, 1.4, 0.4], "fountain_stone", sections=8, **VS)
    ctx.add(n + "_Star", "sticker3d", P(0, 4.8, 0), [2.4, 2.4, 0.5], "neon_yellow", icon="star", rot=[0, yaw, 0], intentional=["floating"], **VS)
    ctx.add(n + "_StarBack", "sticker3d", P(0, 4.8, 0), [2.4, 2.4, 0.5], "neon_yellow", icon="star", rot=[0, yaw + 90, 0], intentional=["floating"], **VS)


@structure("plaza_dressing", pad=False)
def plaza_dressing(ctx, s, x, y, z, yaw):
    """Stage 193: outdoor cafe dressing - transparent dining domes (glass shells with a table, stools and a neon ring;
    open: walk in), parasol tables, lantern posts with paper lanterns and fairy-light strings between them.
    Positions are absolute [x, z] lists: "domes", "tables", "lanterns" (posts in order: strings run post to post)."""
    n = s["id"]; rg = np.random.default_rng(int(s.get("seed", 12)))
    for k, (dx, dz) in enumerate(s.get("domes", [])):
        ctx.add(f"{n}_Dome_{k}", "dome_shell", [dx, y, dz], [5.6, 3.4, 5.6], "dome_glass", double_sided=True, sections=24, rings=7, collision=False, outline=False, mobile={"static": True})
        ctx.add(f"{n}_DomeRing_{k}", "cylinder", [dx, y, dz], [5.8, 0.16, 5.8], "neon_pink", sections=24, hole=2.75, hole_res=24, **VS)
        ctx.add(f"{n}_DomeTop_{k}", "ball", [dx, y + 3.3, dz], [0.35, 0.35, 0.35], "neon_cyan", subdiv=1, **FL)
        ctx.add(f"{n}_DomeTable_{k}", "cylinder", [dx, y, dz], [1.3, 0.75, 1.3], "counter", sections=10, **ST)
        ctx.add(f"{n}_DomeTableTop_{k}", "cylinder", [dx, y + 0.75, dz], [1.5, 0.06, 1.5], "plaster_pink", sections=12, **VS)
        for j in range(4):
            a = j * math.pi / 2 + 0.4; ctx.add(f"{n}_DomeStool_{k}_{j}", "cylinder", [dx + 1.4 * math.cos(a), y, dz + 1.4 * math.sin(a)], [0.6, 0.45, 0.6], "sofa_pink", sections=8, **ST)
        ctx.add(f"{n}_DomeCup_{k}", "cylinder", [dx + 0.2, y + 0.81, dz], [0.2, 0.32, 0.2], "tea_taro", sections=8, **VS)
    for k, (tx, tz) in enumerate(s.get("tables", [])):
        ctx.add(f"{n}_Table_{k}", "cylinder", [tx, y, tz], [0.25, 0.74, 0.25], "timber", sections=6, **ST)
        ctx.add(f"{n}_TableTop_{k}", "cylinder", [tx, y + 0.74, tz], [1.2, 0.06, 1.2], "check_pink" if k % 2 else "plaster_violet", sections=12, **VS)
        ctx.add(f"{n}_Pole_{k}", "cylinder", [tx, y + 0.8, tz], [0.08, 1.7, 0.08], "timber", sections=6, **VS)
        ctx.add(f"{n}_Parasol_{k}", "dome", [tx, y + 2.45, tz], [2.6, 0.7, 2.6], ["blossom_deep", "plaster_violet", "neon_cyan"][k % 3] if k % 3 != 2 else "blossom", sections=10, **FL)
        for j in range(3):
            a = j * 2 * math.pi / 3 + rg.uniform(0, 1); ctx.add(f"{n}_Chair_{k}_{j}", "cylinder", [tx + 1.05 * math.cos(a), y, tz + 1.05 * math.sin(a)], [0.5, 0.45, 0.5], "sofa_pink" if j % 2 else "plaster_violet", sections=8, **ST)
    L = s.get("lanterns", [])
    for k, (lx, lz) in enumerate(L):
        ctx.add(f"{n}_LampPost_{k}", "cylinder", [lx, y, lz], [0.18, 3.4, 0.18], "timber", sections=6, **ST)
        ctx.add(f"{n}_LampArm_{k}", "box", [lx, y + 3.3, lz], [0.9, 0.1, 0.1], "timber", **VS)
        ctx.add(f"{n}_Lantern_{k}", "ball", [lx + 0.35, y + 2.75, lz], [0.55, 0.7, 0.55], "lantern_glow" if k % 2 else "neon_pink", subdiv=1, **FL)
        ctx.add(f"{n}_LanternCap_{k}", "cylinder", [lx + 0.35, y + 3.08, lz], [0.3, 0.1, 0.3], "timber", sections=6, **FL)
    for k in range(len(L) - 1):  # fairy-light strings, a catenary from post k to post k+1
        (ax, az), (bx, bz) = L[k], L[k + 1]; dist = math.hypot(bx - ax, bz - az)
        if dist > 16: continue
        m = max(3, int(dist / 0.9))
        for j in range(1, m):
            t = j / m; sag = 0.9 * 4 * t * (1 - t)
            ctx.add(f"{n}_String_{k}_{j:02d}", "ball", [ax + (bx - ax) * t, y + 3.35 - sag, az + (bz - az) * t], [0.16, 0.16, 0.16], ["neon_yellow", "neon_pink", "neon_cyan", "neon_white"][j % 4], subdiv=1, **FL)
        for j in range(4):  # the wire: four straight pieces along the sag
            t0, t1 = j / 4, (j + 1) / 4; p0 = [ax + (bx - ax) * t0, y + 3.35 - 0.9 * 4 * t0 * (1 - t0), az + (bz - az) * t0]; p1 = [ax + (bx - ax) * t1, y + 3.35 - 0.9 * 4 * t1 * (1 - t1), az + (bz - az) * t1]
            seg = math.dist(p0, p1); pit = math.degrees(math.asin((p1[1] - p0[1]) / seg)); yw = math.degrees(math.atan2(bx - ax, bz - az))
            ctx.add(f"{n}_Wire_{k}_{j}", "box", [(p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2 - 0.02, (p0[2] + p1[2]) / 2], [0.04, 0.04, seg + 0.05], "timber", rot=[-pit, yw, 0], **FL)


def _glow_plant(ctx, nm, x, y, z, s, rg):
    """A bioluminescent plant: 3-5 thin stems with glowing bulbs (cyan / violet / pink)."""
    for k in range(int(rg.integers(3, 6))):
        a = rg.uniform(0, 2 * math.pi); r = rg.uniform(0.05, 0.35) * s; h = rg.uniform(0.4, 1.1) * s
        ctx.add(f"{nm}_Stem_{k}", "cylinder", [x + r * math.cos(a), y, z + r * math.sin(a)], [0.05 * s, h, 0.05 * s], "moss", sections=4, **VS)
        ctx.add(f"{nm}_Bulb_{k}", "ball", [x + r * math.cos(a), y + h - 0.05, z + r * math.sin(a)], [0.22 * s, 0.26 * s, 0.22 * s], ["neon_cyan", "neon_violet", "wisteria_glow", "neon_pink"][int(rg.integers(0, 4))], subdiv=0, **FL)


@structure("utopia_flora", pad=False)
def utopia_flora(ctx, s, x, y, z, yaw):
    """Stage 193: the plateau's planting. "rect" [x0, z0, x1, z1] (the cliff rim): hanging wisteria / blossom curtains
    and flower clumps all along the rim hide the plateau's edge (skipping "skip" [[x0, z0, x1, z1], ...] where decks and
    waterfalls are); "beds" [[x0, z0, x1, z1], ...] low flower beds; "trees" [[x, z, scale], ...] cherry trees;
    "glow" bioluminescent plants per bed. Decor has no collision (tree trunks do)."""
    n = s["id"]; rg = np.random.default_rng(int(s.get("seed", 17))); x0, z0, x1, z1 = s["rect"]; sk = s.get("skip", [])
    inside = lambda px, pz: any(a <= px <= c and b <= pz <= d for a, b, c, d in sk)
    hang = ["wisteria", "wisteria_glow", "blossom_deep", "wisteria", "blossom"]; k = 0
    for (ax, az, bx, bz, nx, nz) in ((x0, z0, x1, z0, 0, -1), (x1, z0, x1, z1, 1, 0), (x1, z1, x0, z1, 0, 1), (x0, z1, x0, z0, -1, 0)):
        L = math.hypot(bx - ax, bz - az); m = int(L / float(s.get("spacing", 1.3)))
        for i in range(m):
            t = (i + rg.uniform(0.2, 0.8)) / m; px, pz = ax + (bx - ax) * t + nx * rg.uniform(0.3, 0.9), az + (bz - az) * t + nz * rg.uniform(0.3, 0.9)
            if inside(px, pz): continue
            k += 1; Lh = rg.uniform(1.0, 4.2)
            ctx.add(f"{n}_Hang_{k:03d}", "cylinder", [px, y - 0.15 - Lh, pz], [rg.uniform(0.35, 0.6), Lh, rg.uniform(0.35, 0.6)], hang[int(rg.integers(0, len(hang)))], sections=5, **FL)
            if i % 2 == 0:
                d = rg.uniform(0.9, 1.7); ctx.add(f"{n}_Clump_{k:03d}", "ball", [px + nx * 0.3, y - d * 0.55, pz + nz * 0.3], [d * 1.3, d, d * 1.3],
                                                   ["blossom", "blossom_deep", "moss", "wisteria"][int(rg.integers(0, 4))], subdiv=1, **FL)
            if rg.random() < 0.06: _glow_plant(ctx, f"{n}_RimGlow_{k:03d}", px + nx * 0.6, y - 0.6, pz + nz * 0.6, 1.2, rg)
    for b, (bx0, bz0, bx1, bz1) in enumerate(s.get("beds", [])):
        cx, cz, w, d = (bx0 + bx1) / 2, (bz0 + bz1) / 2, bx1 - bx0, bz1 - bz0
        ctx.add(f"{n}_Bed_{b}", "box", [cx, y, cz], [w, 0.12, d], "moss", **VS)
        ctx.add(f"{n}_BedRim_{b}", "box", [cx, y, cz], [w + 0.3, 0.08, d + 0.3], "neon_violet", **VS)
        for j in range(int(w * d / 1.4)):
            fx, fz = rg.uniform(bx0 + 0.3, bx1 - 0.3), rg.uniform(bz0 + 0.3, bz1 - 0.3); fs = rg.uniform(0.3, 0.55)
            ctx.add(f"{n}_Flower_{b}_{j:02d}", "ball", [fx, y + 0.1, fz], [fs, fs * 0.8, fs], ["blossom", "blossom_deep", "wisteria", "tea_mango", "neon_white"][int(rg.integers(0, 5))], subdiv=0, **VS)
        for j in range(int(s.get("glow", 2))):
            _glow_plant(ctx, f"{n}_Glow_{b}_{j}", rg.uniform(bx0 + 0.5, bx1 - 0.5), y + 0.12, rg.uniform(bz0 + 0.5, bz1 - 0.5), 1.0, rg)
    for t, (tx, tz, sc) in enumerate(s.get("trees", [])):
        _cherry(ctx, f"{n}_Tree_{t}", tx, y, tz, sc, rg, deep=t % 2 == 1, sub=1)


@structure("stair_flight", pad=False)
def stair_flight(ctx, s, x, y, z, yaw):
    """An explicit flight of stairs (base centre x, y, z; climbs towards local +z after "yaw"): "width", "rise", "run"."""
    n = s["id"]
    ctx.add(n, "stairs", [x, y, z], [float(s.get("width", 2.5)), float(s["rise"]), float(s["run"])], s.get("material", "boards"), rot=[0, yaw, 0], connector=True, **ST)
    for sd in (-1, 1):  # neon handrails
        q = local(sd * (float(s.get("width", 2.5)) / 2 + 0.05), 0, yaw); ang = math.degrees(math.atan2(float(s["rise"]), float(s["run"])))
        ctx.add(f"{n}_Rail{'LR'[sd > 0]}", "box", [x + q[0], y + float(s["rise"]) / 2 + 0.95, z + q[1]], [0.08, 0.08, math.hypot(float(s["rise"]), float(s["run"]))], "neon_pink",
                rot=[-ang, yaw, 0], **FL)



@structure("scene_lounge", pad=False)
def scene_lounge(ctx, s, x, y, z, yaw):
    """The cosy ground floor of the mansion's west wing (open-plan to the café): a scene bedroom corner (checker
    blanket, heart headboard, plushies, posters, fairy lights, gaming desk) and a lounge (pink sofa, TV, arcade cabinet,
    bookshelf). It is also the home of the Boba Tea Rush decorations players unlock - every part of one is named
    Unlock_<id>_* (ids from BobaRush/Progress.luau), and the Roblox server shows them only while someone present owns
    them. "area" [w, d] of the room; local -z = the back wall, +z = the front with the lounge door."""
    n = s["id"]; W, D = s.get("area", [30.0, 19.0])[:2]; P = _P(x, y, z, yaw); bw = -D / 2 + 0.05; R = [0, yaw, 0]
    CH = float(s.get("ceiling", 4.2))
    # -- bedroom corner (west)
    bx = -W / 2 + 3.0
    ctx.add(n + "_BedFrame", "box", P(bx, 0, bw + 2.4), [3.2, 0.5, 4.6], "timber", rot=R, **ST)
    ctx.add(n + "_Mattress", "box", P(bx, 0.5, bw + 2.4), [3.0, 0.3, 4.4], "bin_white", rot=R, **ST)
    for i in range(4):
        for j in range(4):
            ctx.add(f"{n}_Blanket_{i}{j}", "box", P(bx - 1.5 + (i + 0.5) * 0.75, 0.8, bw + 1.6 + (j + 0.5) * 0.75), [0.75, 0.06, 0.75],
                    "check_pink" if (i + j) % 2 else "check_black", rot=R, **VS)
    ctx.add(n + "_Pillow", "ball", P(bx, 0.8, bw + 0.9), [2.2, 0.4, 0.8], "neon_white", rot=R, **VS)
    ctx.add(n + "_Headboard", "box", P(bx, 0, bw + 0.12), [3.4, 1.9, 0.2], "check_black", rot=R, **ST)
    _heart(ctx, n + "_BedHeart", P(bx, 1.55, bw + 0.3), 0.5, yaw, "neon_pink")
    for k, (px, pz, c) in enumerate(((-0.9, 2.4, "tea_taro"), (0.8, 3.0, "neon_cyan"), (0.1, 3.9, "tea_pink"))):
        ctx.add(f"{n}_Plush_{k}", "ball", P(bx + px, 0.86, bw + pz), [0.55, 0.55, 0.45], c, rot=R, **VS)
    ctx.add(n + "_Nightstand", "box", P(bx + 2.3, 0, bw + 0.5), [0.9, 0.7, 0.8], "check_black", rot=R, **ST)
    ctx.add(n + "_NightLamp", "ball", P(bx + 2.3, 0.7, bw + 0.5), [0.45, 0.45, 0.45], "neon_violet", rot=R, **VS)
    for k, (px, txt) in enumerate(((-2.6, "RAWR XD"), (2.0, "SCENE 4EVA"), (4.6, "<3 <3 <3"))):
        ctx.add(f"{n}_Poster_{k}", "panel", P(bx + px + 1.2, 2.5, bw + 0.02), [1.5, 1.9, 0], "window_glow" if k % 2 else "neon_violet", rot=R,
                roblox_text={"text": txt, "color": "#14101C", "font": "PermanentMarker"}, **VS)
    for k in range(12):
        ctx.add(f"{n}_Fairy_{k:02d}", "ball", P(-W / 2 + 0.8 + k * 0.85, 3.7 - 0.18 * abs(math.sin(k * 0.9)), bw + 0.12), [0.18, 0.18, 0.18],
                ["neon_pink", "neon_cyan", "neon_yellow"][k % 3], **FL)
    dx = bx + 6.0
    ctx.add(n + "_Desk", "box", P(dx, 0, bw + 0.6), [2.4, 0.8, 1.0], "counter", rot=R, **ST)
    ctx.add(n + "_Monitor", "box", P(dx, 0.85, bw + 0.35), [1.3, 0.8, 0.08], "screen_glow", rot=R, **VS)
    ctx.add(n + "_MonitorStand", "box", P(dx, 0.8, bw + 0.35), [0.2, 0.1, 0.2], "chrome", rot=R, **VS)
    ctx.add(n + "_ChairSeat", "box", P(dx, 0, bw + 1.7), [0.8, 0.55, 0.8], "neon_pink", rot=R, **ST)
    ctx.add(n + "_ChairBack", "box", P(dx, 0.55, bw + 2.05), [0.8, 0.9, 0.12], "check_black", rot=R, **VS)
    # -- lounge (middle / east)
    lx = 1.0
    ctx.add(n + "_SofaSeat", "box", P(lx, 0, bw + 1.0), [6.0, 0.55, 1.6], "sofa_pink", rot=R, **ST)
    ctx.add(n + "_SofaBack", "box", P(lx, 0.55, bw + 0.35), [6.0, 0.8, 0.4], "sofa_pink", rot=R, **VS)
    for sd in (-1, 1): ctx.add(f"{n}_SofaArm{'LR'[sd > 0]}", "box", P(lx + sd * 3.2, 0, bw + 1.0), [0.45, 0.85, 1.6], "sofa_pink", rot=R, **ST)
    for k, c in enumerate(("neon_cyan", "check_black", "neon_yellow")):
        ctx.add(f"{n}_Cushion_{k}", "ball", P(lx - 2.0 + 2.0 * k, 0.55, bw + 0.75), [0.7, 0.6, 0.3], c, rot=[-15, yaw, 0], **VS)
    ctx.add(n + "_CoffeeTable", "box", P(lx, 0, bw + 3.2), [2.4, 0.45, 1.2], "check_black", rot=R, **ST)
    ctx.add(n + "_BobaOnTable", "cylinder", P(lx + 0.5, 0.45, bw + 3.2), [0.22, 0.4, 0.22], "tea_taro", sections=8, **VS)
    ctx.add(n + "_TVStand", "box", P(lx, 0, bw + 5.6), [3.0, 0.6, 0.6], "counter", rot=R, **ST)
    ctx.add(n + "_TV", "box", P(lx, 0.6, bw + 5.6), [2.8, 1.6, 0.12], "screen_glow", rot=R, **VS)
    ctx.add(n + "_ArcadeCab", "box", P(lx + 8.0, 0, bw + 0.6), [1.2, 2.2, 1.0], "check_black", rot=R, **ST)
    ctx.add(n + "_ArcadeScreen", "box", P(lx + 8.0, 1.25, bw + 1.13), [0.9, 0.7, 0.05], "screen_glow", rot=R, **VS)
    ctx.add(n + "_ArcadeTrim", "box", P(lx + 8.0, 2.2, bw + 0.6), [1.25, 0.1, 1.05], "neon_cyan", rot=R, **VS)
    ctx.add(n + "_Shelf", "box", P(lx - 4.6, 0, bw + 0.35), [1.8, 2.4, 0.6], "timber", rot=R, **ST)
    for r_ in range(2):
        for k in range(5):
            ctx.add(f"{n}_Book_{r_}{k}", "box", P(lx - 5.25 + k * 0.32, 0.55 + r_ * 0.9, bw + 0.68), [0.25, 0.6 - 0.08 * (k % 2), 0.1],
                    ["neon_pink", "tea_taro", "neon_cyan", "check_black", "neon_yellow"][(k + r_) % 5], rot=R, **VS)
    for k in range(4):
        ctx.add(f"{n}_CeilLight_{k}", "cylinder", P(-W / 2 + 4.0 + k * (W - 8.0) / 3, CH - 0.06, 0.0), [0.9, 0.06, 0.9], "neon_white", sections=12, **FL)
    for k, px in enumerate((-W / 2 + 0.7, W / 2 - 3.0)):
        ctx.add(f"{n}_Pot_{k}", "cylinder", P(px, 0, D / 2 - 0.9), [0.7, 0.6, 0.7], "check_black", sections=8, **ST)
        ctx.add(f"{n}_PotPlant_{k}", "ball", P(px, 0.5, D / 2 - 0.9), [1.0, 1.1, 1.0], "valley_grass", **VS)
    # -- the unlockable decorations (Unlock_<id>_*)
    for i in range(6):
        for j in range(4):
            ctx.add(f"Unlock_CheckerRug_{i}{j}", "box", P(lx - 2.25 + (i + 0.5) * 0.75, 0, bw + 1.9 + (j + 0.5) * 0.75), [0.75, 0.04, 0.75],
                    "check_pink" if (i + j) % 2 else "neon_white", rot=R, **VS)
    hx = lx + 4.1
    ctx.add("Unlock_HeartLamp_Base", "cylinder", P(hx, 0, bw + 0.6), [0.6, 0.06, 0.6], "chrome", sections=10, **VS)
    ctx.add("Unlock_HeartLamp_Pole", "cylinder", P(hx, 0.06, bw + 0.6), [0.08, 1.8, 0.08], "chrome", sections=6, **VS)
    _heart(ctx, "Unlock_HeartLamp_Heart", P(hx, 2.1, bw + 0.6), 0.38, yaw, "neon_pink")
    ctx.add("Unlock_BeanBag", "ball", P(lx - 4.2, 0, bw + 3.4), [1.5, 1.0, 1.5], "wisteria", rot=R, **VS)
    for k in range(7):
        sx = lx - 3.0 + k * 1.0
        ctx.add(f"Unlock_StarCurtain_Str_{k}", "box", P(sx, 1.7, bw + 0.04), [0.03, 2.1, 0.03], "neon_white", rot=R, **FL)
        for m in range(3):
            ctx.add(f"Unlock_StarCurtain_Bulb_{k}{m}", "ball", P(sx, 2.0 + m * 0.65 + 0.2 * (k % 2), bw + 0.08), [0.2, 0.2, 0.2], ["neon_pink", "neon_cyan", "neon_yellow"][(k + m) % 3], **FL)
    ctx.add("Unlock_DiscoBall_Cord", "box", P(lx, CH - 0.9, bw + 3.2), [0.03, 0.9, 0.03], "chrome", rot=R, **FL)
    ctx.add("Unlock_DiscoBall_Ball", "ball", P(lx, CH - 1.7, bw + 3.2), [0.8, 0.8, 0.8], "chrome", **FL)
    gx = lx + 11.0
    ctx.add("Unlock_GoldCup_Plinth", "box", P(gx, 0, bw + 0.7), [1.0, 1.1, 1.0], "check_black", rot=R, **VS)
    ctx.add("Unlock_GoldCup_Cup", "cylinder", P(gx, 1.1, bw + 0.7), [0.5, 0.8, 0.5], "gold", sections=10, **VS)
    ctx.add("Unlock_GoldCup_Lid", "dome", P(gx, 1.9, bw + 0.7), [0.55, 0.2, 0.55], "gold", sections=10, **VS)
    ctx.add("Unlock_GoldCup_Straw", "cylinder", P(gx + 0.1, 2.0, bw + 0.7), [0.07, 0.5, 0.07], "neon_pink", sections=6, rot=[0, 0, -10], **VS)
    ctx.add("Unlock_GoldCup_Plaque", "panel", P(gx, 0.5, bw + 1.21), [0.9, 0.35, 0], "neon_yellow", rot=R,
            roblox_text={"text": "BARISTA LEGEND", "color": "#14101C", "font": "FredokaOne"}, **VS)


def deck_on_posts(ctx, p, base_y, centre):
    """Platform style "deck": a 0.4 m boardwalk slab at "top" on timber posts at the corners and back middle, a beam
    along the open front and a neon rail on the sides named in "rails" (n/e/s/w, default "nes") - you can walk
    underneath (the café queue runs under the Scene Utopia balcony)."""
    n, (cx, cz), (w, d), top = p["id"], p["center"], p["size"], p["top"]
    g = ctx.add(n, "group", [cx, 0, cz]); th = 0.4
    ctx.floor_of[n] = ctx.add(n + "_Deck", "box", [0, top - th, 0], [w, th, d], p.get("material", "boards"), g, mobile={"static": True})
    ctx.add(n + "_Beam", "box", [0, top - th - 0.35, d / 2 - 0.15], [w, 0.35, 0.3], "timber", g, **VS)
    posts = [(-w / 2 + 0.2, -d / 2 + 0.2), (w / 2 - 0.2, -d / 2 + 0.2), (-w / 2 + 0.2, d / 2 - 0.2), (w / 2 - 0.2, d / 2 - 0.2), (0, -d / 2 + 0.2)]
    for i, (px, pz) in enumerate(posts):
        ctx.add(f"{n}_Post_{i}", "box", [px, base_y, pz], [0.3, top - th - base_y, 0.3], "timber", g, mobile={"static": True})
    hr = 1.0
    for side in p.get("rails", "nes"):
        if side in "ns":
            zz = (-1 if side == "n" else 1) * (d / 2 - 0.05); L_, pos, sz = w, lambda t: [t, top, zz], lambda L: [L, 0.1, 0.1]
        else:
            xx = (-1 if side == "w" else 1) * (w / 2 - 0.05); L_, pos, sz = d - 0.25, lambda t: [xx, top, t], lambda L: [0.1, 0.1, L]
        ctx.add(f"{n}_Rail_{side}", "box", [pos(0)[0], top + hr - 0.1, pos(0)[2]], sz(L_), "neon_pink" if side in "ns" else "neon_cyan", g, **VS)
        ctx.add(f"{n}_Guard_{side}", "box", [pos(0)[0], top, pos(0)[2]], [min(sz(L_)[0], 0.06) if side in "ew" else L_ - 0.04, hr - 0.12, min(sz(L_)[2], 0.06) if side in "ns" else L_ - 0.04], "_invisible", g, outline=False, mobile={"static": True})
        k_n = max(2, int(L_ / 1.5))
        for k in range(k_n + 1):
            t = -L_ / 2 + 0.1 + k * (L_ - 0.2) / k_n
            ctx.add(f"{n}_Baluster_{side}{k:02d}", "box", pos(t), [0.08, hr - 0.1, 0.08], "timber", g, **VS)
    ctx.walkable.append(A._walk_rect(p, top))


A.PLATFORM_STYLES["deck"] = deck_on_posts
