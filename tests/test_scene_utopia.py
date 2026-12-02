"""Stage 192: Scene Utopia (a Roblox world) - the built level has everything the Boba Tea Rush scripts look up by name,
the .rbxlx export round-trips (geometry, anchoring, collision, invisible markers, scripts byte for byte, lighting), and
the Luau scripts only use Roblox classes / services / enums / properties that exist (checked against a subset of the
rbx-dom reflection database vendored in tests/data/roblox_api.json - a static check: nothing here runs in Roblox)."""
import glob, json, os, re, sys, tempfile, unittest
import xml.etree.ElementTree as ET
import numpy as np
from _util import ROOT, PIPE

LVL = os.path.join(ROOT, "levels", "scene_utopia")
SRC = os.path.join(LVL, "roblox", "src")
MOD = os.path.join(SRC, "ReplicatedStorage", "BobaRush")
API = json.load(open(os.path.join(ROOT, "tests", "data", "roblox_api.json")))
PART_TARGET = 5000  # our own budget for a mobile-friendly Roblox place (not a Roblox limit)


def station_ids():
    src = open(os.path.join(MOD, "Recipes.luau")).read()
    block = src[src.index("Recipes.Stations = {"):src.index("Recipes.Menu")]
    return re.findall(r'\{ id = "(\w+)"', block)


def unlock_ids():
    src = open(os.path.join(MOD, "Progress.luau")).read()
    return re.findall(r'\{ id = "(\w+)", name =', src)


def level():
    return json.load(open(os.path.join(LVL, "level.json")))


class UtopiaLevel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.L = level(); cls.names = {o["name"] for o in cls.L["objects"]}

    def test_checks_and_reachability(self):
        r = json.load(open(os.path.join(LVL, "checks", "report.json"))); self.assertEqual(r["counts"]["error"], 0)
        nav = json.load(open(os.path.join(LVL, "checks", "navigation.json")))
        fr = [a.get("reachable_fraction") for a in nav.get("intended_areas", [])]
        self.assertGreaterEqual(len(fr), 6); self.assertTrue(all(f == 1.0 for f in fr), fr)

    def test_every_station_and_marker_exists(self):
        ids = station_ids(); self.assertEqual(len(ids), 21)
        for sid in ids: self.assertIn(f"Station_{sid}", self.names)
        for nm in ("ServePoint", "Station_Bin", "NPCSpawn", "NPCExit", "OrderBoard_1", "OrderBoard_2", "OrderBoard_3"): self.assertIn(nm, self.names)
        spots = sorted(n for n in self.names if re.fullmatch(r"QueueSpot_\d\d", n))
        self.assertEqual(spots, [f"QueueSpot_{i:02d}" for i in range(1, 25)])  # contiguous: the server walks 1..N

    def test_every_unlockable_has_parts(self):
        ids = unlock_ids(); self.assertEqual(len(ids), 7)
        for u in ids:
            self.assertTrue(any(n == f"Unlock_{u}" or n.startswith(f"Unlock_{u}_") for n in self.names), u)
        # the server matches ^Unlock_(%w+): ids must be letters / digits only
        for u in ids: self.assertRegex(u, r"^[A-Za-z0-9]+$")

    def test_balcony_is_a_deck_you_walk_under(self):
        o = {o["name"]: o for o in self.L["objects"]}
        self.assertNotIn("Balcony_Base", o); self.assertIn("Balcony_Deck", o)
        self.assertLessEqual(o["Balcony_Deck"]["size"][1], 0.5)  # a slab on posts, not a block over the queue

    def test_lounge_is_furnished(self):
        self.assertGreaterEqual(sum(n.startswith("Lounge_") for n in self.names), 40)


class RobloxExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, PIPE); import export_roblox as X
        cls.X = X; cls.out = os.path.join(tempfile.mkdtemp(prefix="rbx_"), "scene_utopia.rbxlx")
        cls.rep = X.export(LVL, cls.out); cls.tree = ET.parse(cls.out); cls.L = level()
        cls.k = json.load(open(os.path.join(LVL, "gameplay.json")))["roblox"]["metres_per_stud"]
        cls.parts = {}
        for it in cls.tree.iter("Item"):
            if it.get("class") == "Part": cls.parts[it.find("Properties").find("string[@name='Name']").text] = it.find("Properties")

    def test_budget(self):
        self.assertLessEqual(self.rep["parts"], PART_TARGET); self.assertEqual(len(self.parts), self.rep["parts"])

    def test_anchored_collision_invisible(self):
        for nm, P in self.parts.items(): self.assertEqual(P.find("bool[@name='Anchored']").text, "true", nm)
        objs = {o["name"]: o for o in self.L["objects"]}
        for nm, P in self.parts.items():
            o = objs.get(nm)
            if not o: continue
            if o.get("collision") is False: self.assertEqual(P.find("bool[@name='CanCollide']").text, "false", nm)
            if o.get("material") == "_invisible" or o["type"] == "boundary": self.assertEqual(float(P.find("float[@name='Transparency']").text), 1.0, nm)
        for nm in ("QueueSpot_01", "NPCSpawn", "NPCExit", "Balcony_Guard_s"): self.assertIn(nm, self.parts)

    def test_geometry_round_trip(self):
        import build_level
        Mw = self.X.world_matrices(self.L); n = bad = 0
        for o in self.L["objects"]:
            if o["type"] != "box" or o["name"] not in self.parts: continue
            P = self.parts[o["name"]]; cf = P.find("CoordinateFrame[@name='CFrame']")
            c = np.array([float(cf.find(a).text) for a in "XYZ"]) * self.k
            R = np.array([[float(cf.find(f"R{i}{j}").text) for j in range(3)] for i in range(3)])
            sz = np.array([float(P.find("Vector3[@name='size']").find(a).text) for a in "XYZ"]) * self.k
            m = build_level.shape(o); m.apply_transform(Mw(o["name"])); lo, hi = m.bounds
            W = c + (np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]) * sz) @ R.T
            n += 1; bad += max(np.abs(lo - W.min(0)).max(), np.abs(hi - W.max(0)).max()) > 0.02
        self.assertGreater(n, 500); self.assertLessEqual(bad, 3)

    def test_scripts_embedded_byte_for_byte(self):
        want = {}
        for f in glob.glob(os.path.join(SRC, "**", "*.luau"), recursive=True):
            b = os.path.basename(f); cls = "Script" if b.endswith(".server.luau") else "LocalScript" if b.endswith(".client.luau") else "ModuleScript"
            want[b.split(".")[0]] = (cls, open(f).read())
        got = {}
        for it in self.tree.iter("Item"):
            if it.get("class") in ("Script", "LocalScript", "ModuleScript"):
                P = it.find("Properties"); got[P.find("string[@name='Name']").text] = (it.get("class"), P.find("ProtectedString[@name='Source']").text)
        self.assertEqual(set(got), set(want))
        for nm, (cls, src) in want.items(): self.assertEqual(got[nm], (cls, src), nm)

    def test_point_lights_and_streaming(self):
        lights = [it for it in self.tree.iter("Item") if it.get("class") == "PointLight"]
        self.assertEqual(len(lights), 9); self.assertEqual(self.rep["lights"], 9)  # Cafe 3 + Terrace 2 + Lounge 3 + Fountain 1 (Stage 193) - the spec's point_light effects
        for it in lights:
            P = it.find("Properties"); self.assertEqual(P.find("bool[@name='Shadows']").text, "false")
            self.assertLessEqual(float(P.find("float[@name='Range']").text), 60.0)  # Roblox's PointLight range cap
        for p in ("Brightness", "Color", "Enabled", "Shadows", "Range"): self.assertIn(p, _props("PointLight"))
        ws = [it for it in self.tree.getroot().findall("Item") if it.get("class") == "Workspace"][0]
        self.assertEqual(ws.find("Properties").find("bool[@name='StreamingEnabled']").text, "false")  # the valley is up to ~2400 studs out (default target radius 1024)

    def test_cdata_split_keeps_source(self):
        src = "local t = {a[1]]>0}\nreturn ']]>'"
        el = ET.fromstring(f"<x>{self.X.P_src('Source', src)}</x>"); self.assertEqual(el.find("ProtectedString").text, src)

    def test_services_and_lighting(self):
        root = self.tree.getroot(); top = [it.get("class") for it in root.findall("Item")]
        for svc in ("Workspace", "Lighting", "ReplicatedStorage", "ServerScriptService", "StarterPlayer"): self.assertIn(svc, top)
        lt = [it for it in root.findall("Item") if it.get("class") == "Lighting"][0]
        self.assertEqual(lt.find("Properties").find("token[@name='Technology']").text, "3")  # ShadowMap (chosen as the lighter mode for phones; not measured)
        self.assertEqual(sum(1 for it in self.tree.iter("Item") if it.get("class") == "SpawnLocation"), 1)
        ssc = [it for it in root.findall("Item") if it.get("class") == "ServerScriptService"][0]
        self.assertIn("Script", [it.get("class") for it in ssc.iter("Item")])


# ---------------------------------------------------------------------------------------------- static API check
def _chain(cls):
    while cls:
        yield cls; cls = API["classes"][cls][0] if cls in API["classes"] else None


def _props(cls):
    out = set()
    for c in _chain(cls): out |= set(API["classes"][c][2])
    return out


def api_problems(src):
    """Roblox names a Luau file uses that the reflection database does not have."""
    code = re.sub(r"--[^\n]*", "", src); probs = []
    for m in re.finditer(r'Instance\.new\("(\w+)"\)', code):
        c = API["classes"].get(m.group(1))
        if c is None or "NotCreatable" in c[1] or "Service" in c[1]: probs.append(f"Instance.new {m.group(1)}")
    for m in re.finditer(r'GetService\("(\w+)"\)', code):
        c = API["classes"].get(m.group(1))
        if c is None or "Service" not in c[1]: probs.append(f"GetService {m.group(1)}")
    for m in re.finditer(r"\bEnum\.(\w+)\.(\w+)", code):
        if m.group(2) not in API["enums"].get(m.group(1), []): probs.append(f"Enum.{m.group(1)}.{m.group(2)}")
    lines = code.split("\n")
    for i, ln in enumerate(lines):  # properties set on a variable bound to Instance.new(...), within its block
        m = re.match(r'(\s*)(?:local\s+)?(\w+)\s*=\s*Instance\.new\("(\w+)"\)', ln)
        if not m or m.group(3) not in API["classes"]: continue
        ind, var, cls = len(m.group(1)), m.group(2), m.group(3); ok = _props(cls)
        for ln2 in lines[i + 1:]:
            if ln2.strip() and len(ln2) - len(ln2.lstrip()) < ind: break  # left the block
            if re.match(rf"\s*local\s+{var}\b", ln2): break  # re-bound
            for p in re.finditer(rf"\b{var}\.(\w+)\s*=(?!=)", ln2):
                if p.group(1) not in ok: probs.append(f"{cls}.{p.group(1)}")
    return probs


class RobloxApi(unittest.TestCase):
    def test_scripts_use_real_roblox_api(self):
        files = glob.glob(os.path.join(SRC, "**", "*.luau"), recursive=True); n = 0
        for f in files:
            src = open(f).read(); n += len(re.findall(r"Instance\.new|GetService|\bEnum\.", src))
            self.assertEqual(api_problems(src), [], os.path.basename(f))
        self.assertGreater(n, 60)  # the check saw the game scripts

    def test_checker_catches_mistakes(self):
        bad = 'local p = Instance.new("Part")\np.Colour = 1\nlocal q = Instance.new("Workspace")\nlocal e = Enum.Material.Neonn\nlocal s = game:GetService("Part")'
        self.assertEqual(sorted(api_problems(bad)), sorted(["Part.Colour", "Instance.new Workspace", "Enum.Material.Neonn", "GetService Part"]))

    def test_scripts_find_level_parts_by_the_exported_names(self):
        srv = open(os.path.join(SRC, "ServerScriptService", "BobaRush.server.luau")).read()
        for token in ('"Station_" .. st.id', '"Station_Bin"', '"ServePoint"', '"QueueSpot_%02d"', '"NPCSpawn"', '"NPCExit"', '"OrderBoard_" .. i', "^Unlock_(%w+)"):
            self.assertIn(token, srv)
        self.assertIn('workspace:WaitForChild("Level")', srv)
        cli = open(os.path.join(SRC, "StarterPlayerScripts", "BobaRushUI.client.luau")).read()
        self.assertNotIn("workspace", cli)  # StreamingEnabled: the HUD never indexes level parts

    def test_assets_are_placeholders(self):
        src = open(os.path.join(MOD, "Assets.luau")).read()
        code = re.sub(r"--[^\n]*", "", src)
        self.assertNotRegex(code, r"rbxassetid://\d")  # no invented asset ids
        vals = re.findall(r'=\s*"([^"\n]*)"', code); self.assertGreaterEqual(len(vals), 8)
        self.assertEqual(set(vals), {""})  # every id empty


if __name__ == "__main__":
    unittest.main()


class UtopiaOverhaul(unittest.TestCase):
    """Stage 193 (concept image 2 overhaul): mobile palette atlas (fewer draw calls), 16-bit palette UVs, adaptive
    resolution, deterministic planting without collision."""

    @classmethod
    def setUpClass(cls):
        cls.L = level(); cls.man = json.load(open(os.path.join(LVL, "mobile", "mobile_manifest.json")))
        sys.path.insert(0, PIPE)
        from glb_tools import _read
        cls.glb = os.path.join(LVL, "mobile", "level_mobile.glb"); cls.g, _ = _read(cls.glb)

    def test_mobile_budget(self):
        self.assertTrue(self.L["mobile"].get("plain_atlas"))
        self.assertLessEqual(len(self.man["nodes"]), 80)  # was 143 before the atlas
        self.assertLessEqual(os.path.getsize(self.glb), 4000 * 1024)
        self.assertLessEqual(sum(n["triangles"] for n in self.man["nodes"]), 180000)

    def test_palette_atlas_colours_and_uvs(self):
        from export_mobile import plain_palette
        fx = json.load(open(os.path.join(LVL, "effects.json")))
        pal, atl = plain_palette(self.L, fx); self.assertGreaterEqual(len(pal), 20)
        for k in ("rock", "moss", "bark"):
            if k not in pal: continue
            ai, (u, v) = pal[k]; img = atl[ai][1]; px = img.getpixel((int(u * img.size[0]), int((1 - v) * img.size[1])))
            want = [round(c * 255) for c in self.L["materials"][k]["color"][:3]]  # srgb_plain: the spec colour IS sRGB
            self.assertTrue(all(abs(a - b) <= 1 for a, b in zip(px, want)), (k, px, want))
        for k in pal: self.assertFalse(self.L["materials"][k].get("emissive"), k)  # glow keeps its own material
        mats = [m["name"] for m in self.g["materials"]]; at = [i for i, n in enumerate(mats) if n.startswith("plain_atlas_")]
        self.assertTrue(at)
        uv = [self.g["accessors"][p["attributes"]["TEXCOORD_0"]] for me in self.g["meshes"] for p in me["primitives"] if p.get("material") in at]
        self.assertTrue(uv and all(a["componentType"] == 5123 and a.get("normalized") for a in uv))

    def test_adaptive_resolution_step(self):
        import shutil, subprocess
        if not shutil.which("node"): self.skipTest("node not installed")
        # window sequences (median ms per 1.5 s window) from dpr 1.5, cap 1.5, min 0.75
        js = ("global.window={};const s=require('fs').readFileSync(process.argv[1],'utf8');"
              "eval(s.slice(s.indexOf('window.adaptStep='),s.indexOf('const ADPR=')));const run=(seq,d)=>{let st={dpr:d};const out=[];"
              "for(const ms of seq){st=window.adaptStep(st,ms,1.5,{fps:55,min:0.75,step:0.25});out.push(st.dpr);}return [out,st.k,st.fxDrop];};"
              "const hitch=window.medianMs([16.7,16.7,250,16.7,16.7]);"
              "console.log(JSON.stringify({vsync:run(Array(12).fill(16.7),0.75),hitch,slow:run(Array(6).fill(33),1.5),"
              "probe:run([16.7,16.7,30,16.7,16.7,16.7],1.0)}))")
        r = subprocess.run(["node", "-e", js, os.path.join(PIPE, "viewer.html")], capture_output=True, text=True); o = json.loads(r.stdout)
        self.assertEqual(o["vsync"][0][-1], 1.5, r.stderr[-300:])  # a 60 Hz phone on target climbs back to the cap
        self.assertEqual(o["hitch"], 16.7)  # one 250 ms hitch doesn't move the median
        self.assertEqual(o["slow"][0][:4], [1.25, 1.0, 0.75, 0.75]); self.assertTrue(o["slow"][2])  # sustained 33 ms: floor, then effects drop
        self.assertEqual(o["probe"][0], [1.0, 1.25, 1.0, 1.0, 1.0, 1.0]); self.assertEqual(o["probe"][1], 4)  # a failed probe steps back, k 2 -> 4
        self.assertIn("adaptive_dpr", self.L["environment"]["render"])

    def test_planting_is_decor(self):
        fl = [o for o in self.L["objects"] if o["name"].startswith("Flora_")]
        self.assertGreaterEqual(len(fl), 300)
        decor = [o for o in fl if not o["name"].split("_")[1] == "Tree"]
        self.assertTrue(all(o.get("collision") is False for o in decor))
        self.assertTrue(any("_Tree_" in o["name"] and o["name"].endswith("_Trunk") and o.get("collision", True) for o in fl))


class UtopiaCafeInterior(unittest.TestCase):
    """Stage 194 (concept: the neon boba-shop interior): the café's detail is flat art on thin geometry - it must not
    move a gameplay part, put a collider in the barista's work strips, cover the order screens, or reach Roblox as
    plain white parts; and the shop art stays one atlas material."""

    @classmethod
    def setUpClass(cls):
        cls.L = level(); cls.by = {o["name"]: o for o in cls.L["objects"]}
        cls.snap = json.load(open(os.path.join(ROOT, "tests", "data", "utopia_gameplay_parts.json")))

    @staticmethod
    def _box(o):  # world AABB (rotation ignored: the horizontal extent grows to the largest side when turned)
        p, s = o["position"], o.get("size") or [0, 0, 0]; r = o.get("rotation") or [0, 0, 0]
        hx, hz = (s[0] / 2, s[2] / 2) if all(abs(v) % 180 < 1e-6 for v in r[:2]) else (max(s) / 2, max(s) / 2)
        return (p[0] - hx, p[1], p[2] - hz), (p[0] + hx, p[1] + max(s[1], 0.001), p[2] + hz)

    def test_gameplay_parts_unchanged(self):
        for nm, ref in self.snap.items():
            o = self.by.get(nm); self.assertIsNotNone(o, nm)
            for k in ("position", "size", "rotation"): np.testing.assert_allclose(o.get(k, [0, 0, 0]), ref[k], atol=1e-3, err_msg=f"{nm}.{k}")
        self.assertEqual(sorted(n for n in self.by if re.match(r"(Station_|ServePoint$|OrderBoard_|QueueSpot_|NPCSpawn$|NPCExit$)", n)), sorted(self.snap))

    def test_work_strips_have_no_new_colliders(self):
        strips = {"back bar": ((-4.8, 0.45, -29.9), (22.8, 2.4, -28.4)), "behind the counter": ((0.7, 0.45, -16.0), (21.3, 2.4, -14.5))}
        ok = re.compile(r"(Station_|ServePoint$|Cafe_BackBar$|Cafe_Counter$)")
        for nm_s, (lo, hi) in strips.items():
            for o in self.L["objects"]:
                if o.get("collision") is False or o["type"] in ("group", "panel") or ok.match(o["name"]) or not o.get("size"): continue
                a, b = self._box(o)
                if all(a[i] < hi[i] and b[i] > lo[i] for i in range(3)): self.fail(f"{o['name']} collides in the {nm_s} strip")

    def test_order_screens_unobscured(self):
        for k in (1, 2, 3):
            ob = self.by[f"OrderBoard_{k}"]; x, y, z = ob["position"]; w, h = ob["size"][:2]
            lo, hi = (x - w / 2 + 0.05, y + 0.05, z + 0.01), (x + w / 2 - 0.05, y + h - 0.05, z + 1.5)
            for o in self.L["objects"]:
                if o["name"] == ob["name"] or o["type"] == "group" or not o.get("size") or "Clad" in o["name"]: continue
                a, b = self._box(o)
                if all(a[i] < hi[i] and b[i] > lo[i] for i in range(3)): self.fail(f"{o['name']} is in front of {ob['name']}")

    def test_shop_art_is_one_atlas_with_roblox_looks(self):
        role = self.L["materials"]["cafe_atlas"]; regions = set(role["atlas"])
        art = [o for o in self.L["objects"] if o.get("material") == "cafe_atlas"]
        self.assertGreaterEqual(len(art), 30)
        for o in art:
            self.assertEqual(o["type"], "panel", o["name"]); self.assertIn(o.get("uv_region"), regions, o["name"])
            self.assertTrue(o.get("roblox_text") or o.get("roblox_color"), o["name"])  # never a plain white Roblox part
            self.assertIs(o.get("collision"), False, o["name"])
        self.assertEqual(role.get("nstr", 0.0), 0.0); self.assertEqual(self.L["materials"]["wall_checker"]["relief"], 0.0)  # flat: no normal-map relief
        self.assertEqual(self.L["mobile"]["hd_textures"]["cafe_atlas"][0], 1024)  # menu text stays legible on phones
        mats = json.load(open(os.path.join(LVL, "roblox.json")))["materials"]
        for k in ("wall_checker", "anime_mural_cafe"): self.assertIn(k, mats)  # (a checker / mural texture has no Roblox colour of its own)
        names = {o["name"] for o in art}
        for nm in ("Cafe_Art_Sign", "Cafe_Art_OrderOut", "Cafe_Art_PickupOut", "Cafe_Art_Till_Screen"): self.assertIn(nm, names)
        self.assertEqual(sum(1 for n in names if n.startswith("Cafe_Art_Pile_")), 6)  # every topping bin filled
