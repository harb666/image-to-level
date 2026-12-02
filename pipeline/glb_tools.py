"""Small in-place GLB post-processing (no external tools).
dedupe_images(path): identical embedded images (e.g. the ORM map used for both metallicRoughness and occlusion,
which trimesh writes twice) become one image/texture, and the binary chunk is repacked without the duplicates."""
import hashlib, json, os, struct


def _read(path):
    data = open(path, "rb").read()
    jlen = struct.unpack("<I", data[12:16])[0]
    return json.loads(data[20:20 + jlen]), data[20 + jlen + 8:]


def _f32(v):
    """Shortest decimal that reads back as the same float32 (accessor min / max are float32 values; their double repr
    "4.960000038146973" costs 3-4x the characters of "4.96") - Stage 92, lossless for float32 readers."""
    import numpy as np
    return float(np.format_float_positional(np.float32(v), unique=True, trim="-")) if isinstance(v, float) else v


def _write(path, g, binary):
    for a in g.get("accessors", []):
        for k in ("min", "max"):
            if k in a: a[k] = [_f32(v) for v in a[k]]
    j = json.dumps(g, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4); binary += b"\0" * (-len(binary) % 4)
    total = 12 + 8 + len(j) + 8 + len(binary)
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(j), 0x4E4F534A) + j
                           + struct.pack("<II", len(binary), 0x004E4942) + binary)


def _view(binary, bv):
    o = bv.get("byteOffset", 0); return binary[o:o + bv["byteLength"]]


def dedupe_images(path):
    g, binary = _read(path)
    imgs, bvs = g.get("images", []), g["bufferViews"]
    first, img_map = {}, {}
    for i, im in enumerate(imgs):
        h = hashlib.sha1(_view(binary, bvs[im["bufferView"]])).hexdigest()
        img_map[i] = first.setdefault(h, i)
    keep = sorted(set(img_map.values())); new_img = {old: k for k, old in enumerate(keep)}
    tex_map, texs, seen = {}, [], {}
    for i, t in enumerate(g.get("textures", [])):
        t = dict(t, source=new_img[img_map[t["source"]]]); key = json.dumps(t, sort_keys=True)
        if key not in seen: seen[key] = len(texs); texs.append(t)
        tex_map[i] = seen[key]
    def fix(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k.endswith("Texture") and isinstance(v, dict) and "index" in v: v["index"] = tex_map[v["index"]]
                else: fix(v)
        elif isinstance(o, list):
            for v in o: fix(v)
    fix(g.get("materials", []))
    g["images"] = [imgs[i] for i in keep]; g["textures"] = texs
    # repack: keep only bufferViews still referenced (accessors + kept images), 4-byte aligned
    used = sorted({a["bufferView"] for a in g.get("accessors", []) if "bufferView" in a} | {im["bufferView"] for im in g["images"]})
    out, remap = bytearray(), {}
    for i in used:
        out += b"\0" * (-len(out) % 4); bv = dict(bvs[i]); chunk = _view(binary, bv)
        bv["byteOffset"] = len(out); out += chunk; remap[i] = len(remap); bvs[i] = bv
    g["bufferViews"] = [bvs[i] for i in used]
    for a in g.get("accessors", []):
        if "bufferView" in a: a["bufferView"] = remap[a["bufferView"]]
    for im in g["images"]: im["bufferView"] = remap[im["bufferView"]]
    g["buffers"] = [{"byteLength": len(out) + (-len(out) % 4)}]
    _write(path, g, bytes(out))
    return len(imgs) - len(keep)


def quantize_uv(path, prefix):
    """Stage 193: TEXCOORD_0 of the primitives whose material name starts with prefix -> normalized UNSIGNED_SHORT VEC2
    (glTF core; 4 bytes a vertex instead of 8). Made for the palette atlas, whose UVs are texel-block centres."""
    import numpy as np
    g, binary = _read(path); new, done, vu = {}, set(), {}
    for a in g.get("accessors", []): vu[a.get("bufferView")] = vu.get(a.get("bufferView"), 0) + 1
    for me in g.get("meshes", []):
        for p in me["primitives"]:
            ai = p["attributes"].get("TEXCOORD_0"); mat = g["materials"][p["material"]] if "material" in p else {}
            if ai is None or ai in done or not mat.get("name", "").startswith(prefix): continue
            a = g["accessors"][ai]; bv = g["bufferViews"][a["bufferView"]]
            if a["componentType"] != 5126 or bv.get("byteStride") or vu[a["bufferView"]] != 1: continue
            uv = np.frombuffer(_view(binary, bv), "<f4", count=a["count"] * 2, offset=a.get("byteOffset", 0))
            new[a["bufferView"]] = np.round(np.clip(uv, 0, 1) * 65535).astype("<u2").tobytes()
            a.update(componentType=5123, normalized=True); [a.pop(k, None) for k in ("byteOffset", "min", "max")]; done.add(ai)
    if new: _write(path, g, _repack(g, binary, new))
    return len(done)


def _repack(g, binary, new_views):
    """Rebuild the binary chunk; new_views: {bufferView index: replacement bytes}."""
    out, bvs = bytearray(), g["bufferViews"]
    for i, bv in enumerate(bvs):
        out += b"\0" * (-len(out) % 4); chunk = new_views.get(i, _view(binary, bv))
        bv["byteOffset"] = len(out); bv["byteLength"] = len(chunk); out += chunk
    g["buffers"] = [{"byteLength": len(out) + (-len(out) % 4)}]
    return bytes(out)


def downscale_images(path, max_px, quality=82, hd=None):
    """Cap every embedded image at max_px (keeps aspect, re-encodes JPEG). Returns number of images changed.
    Stage 178: hd {material name prefix: px} - images used by those materials get that cap instead (a hero screen)."""
    import io
    from PIL import Image
    g, binary = _read(path); new = {}; caps = {}
    if hd:
        def walk(o):
            if isinstance(o, dict):
                if isinstance(o.get("index"), int): yield o["index"]
                for v in o.values(): yield from walk(v)
        for m in g.get("materials", []):
            v = next((v for k, v in hd.items() if m.get("name", "").startswith(k)), None)
            if v is None: continue
            px, q = (int(v[0]), int(v[1])) if isinstance(v, (list, tuple)) else (int(v), None)  # [px, webp quality] or px
            for ti in walk(m):
                t = g["textures"][ti]; src = t.get("source", next(iter(t.get("extensions", {}).values()), {}).get("source"))
                if src is not None:
                    caps[src] = max(caps.get(src, 0), px)
                    if q: g["images"][src].setdefault("extras", {})["webp_q"] = q  # (slim encodes it at that quality)
    for ii, im in enumerate(g.get("images", [])):
        cap = caps.get(ii, max_px)
        bv = g["bufferViews"][im["bufferView"]]; img = Image.open(io.BytesIO(_view(binary, bv)))
        if max(img.size) <= cap: continue
        s = cap / max(img.size); img = img.convert("RGB").resize((max(1, round(img.width * s)), max(1, round(img.height * s))), Image.LANCZOS)
        b = io.BytesIO(); img.save(b, "JPEG", quality=quality); new[im["bufferView"]] = b.getvalue(); im["mimeType"] = "image/jpeg"
    if new or caps: _write(path, g, _repack(g, binary, new))
    return len(new)


def set_node_extras(path, extras):
    """glTF node "extras" (Godot can import them as node metadata): {node name: dict}."""
    g, binary = _read(path)
    for n in g.get("nodes", []):
        if n.get("name") in extras: n["extras"] = extras[n["name"]]
    _write(path, g, binary)


def restore_images(path, ref_glb):
    """Replace re-encoded images (e.g. trimesh re-saving JPEGs as PNG after a load/export round trip) with the exact
    original bytes from ref_glb, matched by decoded pixels. Lossless; returns number of images restored."""
    import hashlib, io
    import numpy as np
    from PIL import Image
    key = lambda raw: hashlib.sha1(np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA")).tobytes()).hexdigest()  # Stage 150: alpha counts (an all-black RGBA fade matched a black RGB image and lost its alpha)
    rg, rb = _read(ref_glb); orig = {}
    for im in rg.get("images", []):
        raw = _view(rb, rg["bufferViews"][im["bufferView"]]); orig[key(raw)] = (raw, im.get("mimeType", "image/jpeg"))
    g, binary = _read(path); new = {}
    for im in g.get("images", []):
        k = key(_view(binary, g["bufferViews"][im["bufferView"]]))
        if k in orig: new[im["bufferView"]] = orig[k][0]; im["mimeType"] = orig[k][1]
    if new: _write(path, g, _repack(g, binary, new))
    return len(new)


FAR_MATERIAL = dict(name="ter_far", pbrMetallicRoughness=dict(baseColorFactor=[1, 1, 1, 1], metallicFactor=0.0, roughnessFactor=0.95),
                    extras=dict(note="Stage 9 distant terrain: albedo = vertex colour (COLOR_0, linear). Godot import enables vertex_color_use_as_albedo."))


def far_material(path, prefixes=("TRM_",), suffixes=("_far",)):
    """Primitives of vertex-coloured distant terrain meshes (no material from trimesh) get one shared matte material
    (the glTF default would be fully metallic). Returns the number of primitives patched."""
    g, binary = _read(path); names = {}
    for n in g.get("nodes", []):
        if "mesh" in n and (n.get("name", "").startswith(prefixes) or n.get("name", "").endswith(suffixes)): names[n["mesh"]] = True
    if not names: return 0
    g.setdefault("materials", []).append(dict(FAR_MATERIAL)); mi = len(g["materials"]) - 1; k = 0
    for i in names:
        for pr in g["meshes"][i]["primitives"]:
            if "material" not in pr and "COLOR_0" in pr["attributes"]: pr["material"] = mi; k += 1
    _write(path, g, binary); return k


def slim(path, plain_materials=(), drop_extras=(), weld_untextured=True, webp=None, mesh_meta=True):
    """Smaller GLB, same look where it matters (Stage 16):
      - 16-bit index buffers wherever a primitive has < 65536 vertices (trimesh always writes 32-bit),
      - materials named in plain_materials (e.g. toon materials) lose their normal / occlusion / metallic-roughness maps
        (base colour + emissive kept; flat toon shading never shows them) and the images nobody uses any more,
      - node extras keys in drop_extras are removed (e.g. preview-only pick data),
      - weld_untextured (Stage 25): primitives whose material has no texture (ink outlines) lose TEXCOORD_0 and their
        vertices are welded by position (fewer vertices, same shape),
      - webp=quality (Stage 25): images re-encoded as WebP behind EXT_texture_webp (Godot 4 reads it natively,
        three.js too); alpha kept,
      - mesh extras (trimesh metadata, sometimes whole UV lists) are dropped; mesh_meta=False also drops mesh names
        (collision.glb: Godot names the shapes after the nodes),
      - the binary chunk is rebuilt from the buffer views still in use (4-byte aligned).
    Returns (bytes before, bytes after)."""
    import numpy as np
    before = os.path.getsize(path); g, binary = _read(path)
    for m in g.get("materials", []):
        if m.get("name", "").split("__")[0] in plain_materials:
            for k in ("normalTexture", "occlusionTexture"): m.pop(k, None)
            pbr = m.get("pbrMetallicRoughness", {})
            if pbr.pop("metallicRoughnessTexture", None) is not None: pbr["metallicFactor"] = 0.0; pbr.setdefault("roughnessFactor", 1.0)
    for n in g.get("nodes", []):
        if "extras" in n:
            for k in drop_extras: n["extras"].pop(k, None)
            if not n["extras"]: n.pop("extras")
    used_tex = sorted({t["index"] for m in g.get("materials", []) for t in _tex_refs(m)})  # drop unreferenced textures / images
    tmap = {o: i for i, o in enumerate(used_tex)}; g["textures"] = [g["textures"][i] for i in used_tex] if used_tex else []
    for m in g.get("materials", []):
        for t in _tex_refs(m): t["index"] = tmap[t["index"]]
    src_of = lambda t: t["source"] if "source" in t else t["extensions"]["EXT_texture_webp"]["source"]
    used_img = sorted({src_of(t) for t in g["textures"]}); imap = {o: i for i, o in enumerate(used_img)}
    g["images"] = [g["images"][i] for i in used_img] if used_img else []
    for t in g["textures"]:
        if "source" in t: t["source"] = imap[t["source"]]
        else: t["extensions"]["EXT_texture_webp"]["source"] = imap[src_of(t)]
    for k in ("textures", "images"):
        if not g[k]: g.pop(k)
    if not g.get("textures"): g.pop("samplers", None)
    views = {}  # rebuild the buffer: bufferView index -> new bytes
    for me in g.get("meshes", []):
        me.pop("extras", None)  # trimesh metadata (units, per-vertex uv copies of shapes): nothing reads it
        if not mesh_meta: me.pop("name", None)
    orphans = set()
    if weld_untextured:
        users = {}  # accessor -> primitives using it; trimesh stores identical index lists once (two mirrored arms' outlines share one)
        for me in g.get("meshes", []):
            for p in me["primitives"]:
                for ai in [*p["attributes"].values(), p.get("indices")]:
                    if ai is not None: users[ai] = users.get(ai, 0) + 1
        view_users = {}
        for a in g.get("accessors", []): view_users[a.get("bufferView")] = view_users.get(a.get("bufferView"), 0) + 1

        def own(ai):  # an accessor + view only this primitive uses: rewritten in place, else a fresh copy (rewriting shared data scrambles the others)
            a = g["accessors"][ai]
            if users[ai] == 1 and view_users[a["bufferView"]] == 1: return ai
            users[ai] -= 1
            if not users[ai]: orphans.add(ai); view_users[a["bufferView"]] -= 1  # nothing reads the original any more
            bv = dict(g["bufferViews"][a["bufferView"]]); bv.pop("byteStride", None); g["bufferViews"].append(bv)
            a = dict(a, bufferView=len(g["bufferViews"]) - 1); g["accessors"].append(a); return len(g["accessors"]) - 1
        for me in g.get("meshes", []):
            for p in me["primitives"]:
                mat = g["materials"][p["material"]] if "material" in p else {}
                if not _tex_refs(mat) and "TEXCOORD_0" in p["attributes"] and "JOINTS_0" in p["attributes"]:  # Stage 82: skinned + untextured (ink shells
                    ai = p["attributes"].pop("TEXCOORD_0"); users[ai] -= 1  # of arms / pads): the UVs are never read - dropped (not welded: joints per vertex)
                    if not users[ai]: orphans.add(ai)
                    continue
                if _tex_refs(mat) or "TEXCOORD_0" not in p["attributes"] or set(p["attributes"]) - {"POSITION", "TEXCOORD_0"} or "indices" not in p: continue
                pa, ia = g["accessors"][p["attributes"]["POSITION"]], g["accessors"][p["indices"]]
                if g["bufferViews"][pa["bufferView"]].get("byteStride") or pa["bufferView"] in views or ia["bufferView"] in views: continue
                P_ = np.frombuffer(_view(binary, g["bufferViews"][pa["bufferView"]]), dtype="<f4", count=pa["count"] * 3, offset=pa.get("byteOffset", 0)).reshape(-1, 3)
                dt = {5121: "<u1", 5123: "<u2", 5125: "<u4"}[ia["componentType"]]
                I_ = np.frombuffer(_view(binary, g["bufferViews"][ia["bufferView"]]), dtype=dt, count=ia["count"], offset=ia.get("byteOffset", 0))
                uq, inv = np.unique(P_, axis=0, return_inverse=True); inv = inv.ravel()
                p["attributes"]["POSITION"] = own(p["attributes"]["POSITION"]); p["indices"] = own(p["indices"])
                pa, ia = g["accessors"][p["attributes"]["POSITION"]], g["accessors"][p["indices"]]
                views[pa["bufferView"]] = uq.astype("<f4").tobytes(); pa["count"] = len(uq); pa.pop("byteOffset", None)
                views[ia["bufferView"]] = inv[I_].astype("<u4").tobytes(); ia["componentType"] = 5125; ia.pop("byteOffset", None)
                ai = p["attributes"].pop("TEXCOORD_0"); users[ai] -= 1  # Stage 181: its UVs are dead weight - mark them unused (they were left in the file: ~150 KB)
                if not users[ai]: orphans.add(ai)
    idx_acc = {p["indices"] for me in g.get("meshes", []) for p in me["primitives"] if "indices" in p}
    for ai in idx_acc:
        a = g["accessors"][ai]; bv = g["bufferViews"][a["bufferView"]]
        if a["componentType"] != 5125: continue
        data = np.frombuffer(views[a["bufferView"]], dtype="<u4") if a["bufferView"] in views else np.frombuffer(_view(binary, bv), dtype="<u4", count=a["count"], offset=a.get("byteOffset", 0))
        if data.size and data.max() < 65535:
            views[a["bufferView"]] = data.astype("<u2").tobytes(); a["componentType"] = 5123; a.pop("byteOffset", None)
            a.pop("max", None); a.pop("min", None)
    if webp and g.get("images"):
        from PIL import Image
        import io
        for im in g["images"]:
            if "bufferView" not in im or im.get("mimeType") == "image/webp": continue
            pic = Image.open(io.BytesIO(_view(binary, g["bufferViews"][im["bufferView"]]))); buf = io.BytesIO()
            pic = pic.convert("RGBA" if "A" in pic.getbands() or "transparency" in pic.info else "RGB")
            if pic.mode == "RGBA" and pic.getchannel("A").getextrema() == (255, 255): pic = pic.convert("RGB")
            pic.save(buf, "WEBP", quality=int((im.get("extras") or {}).get("webp_q", webp)), method=6); new = buf.getvalue()
            if len(new) < g["bufferViews"][im["bufferView"]]["byteLength"]: views[im["bufferView"]] = new; im["mimeType"] = "image/webp"
        wi = {i for i, im in enumerate(g["images"]) if im.get("mimeType") == "image/webp"}
        for t in g.get("textures", []):
            if t.get("source") in wi: t.setdefault("extensions", {})["EXT_texture_webp"] = {"source": t.pop("source")}
        if wi:
            for k in ("extensionsUsed", "extensionsRequired"): g[k] = sorted(set(g.get(k, [])) | {"EXT_texture_webp"})
    keep = sorted({a["bufferView"] for ai, a in enumerate(g.get("accessors", [])) if "bufferView" in a and ai not in orphans} | {i["bufferView"] for i in g.get("images", []) if "bufferView" in i})
    vmap, out, seen = {}, bytearray(), {}  # identical buffer views (e.g. every box collider's index list) are stored once
    for vi in keep:
        bv = dict(g["bufferViews"][vi]); data = views.get(vi, _view(binary, g["bufferViews"][vi]))
        if vi in views: bv.pop("byteStride", None)
        key = (bytes(data), bv.get("byteStride"), bv.get("target"))
        if key in seen: vmap[vi] = seen[key]; continue
        out += b"\0" * (-len(out) % 4); bv["byteOffset"] = len(out); bv["byteLength"] = len(data); bv["buffer"] = 0
        out += data; vmap[vi] = seen[key] = len(g.setdefault("_nv", [])); g["_nv"].append(bv)
    g["bufferViews"] = g.pop("_nv", [])
    for ai, a in enumerate(g.get("accessors", [])):
        if "bufferView" in a and ai not in orphans: a["bufferView"] = vmap[a["bufferView"]]
    for i in g.get("images", []):
        if "bufferView" in i: i["bufferView"] = vmap[i["bufferView"]]
    amap, uniq, akey = {}, [], {}  # ... and so are accessors that became identical
    for ai, a in enumerate(g.get("accessors", [])):
        if ai in orphans: continue
        k = json.dumps(a, sort_keys=True); amap[ai] = akey.setdefault(k, len(uniq))
        if amap[ai] == len(uniq): uniq.append(a)
    if g.get("accessors"):
        g["accessors"] = uniq
        for me in g.get("meshes", []):
            for p in me["primitives"]:
                p["attributes"] = {k: amap[v] for k, v in p["attributes"].items()}
                if "indices" in p: p["indices"] = amap[p["indices"]]
                for t in p.get("targets", []): t.update({k: amap[v] for k, v in t.items()})
        for sk in g.get("skins", []):
            if "inverseBindMatrices" in sk: sk["inverseBindMatrices"] = amap[sk["inverseBindMatrices"]]
        for an in g.get("animations", []):
            for smp in an.get("samplers", []): smp["input"], smp["output"] = amap[smp["input"]], amap[smp["output"]]
    g["buffers"] = [{"byteLength": len(out) + (-len(out) % 4)}]
    _write(path, g, bytes(out)); return before, os.path.getsize(path)


def add_skins(path, skeletons, skinned):
    """Stage 65: skeletons for moving machines (robot arms bending at every joint) - one draw call per material still.
    skeletons: {name: [{"name", "parent" (joint name | None), "pivot" [x, y, z] world}]} - joint nodes with identity rest
    rotation, so a joint's local axes are the world axes at rest (the runtime turns bone k about its rest-world axis).
    skinned: {mesh node name: (skeleton name, joints (N, 4) int, weights (N, 4) float, positions (N, 3) float)}: the node's
    vertices in order (checked against POSITION). Mesh nodes keep an identity transform (glTF ignores it once skinned)."""
    import numpy as np
    g, binary = _read(path); binary = bytearray(binary); nodes = g["nodes"]; idx = {n.get("name"): i for i, n in enumerate(nodes)}
    def put(arr, typ, ctype, target=None):
        nonlocal binary
        binary += b"\0" * (-len(binary) % 4); data = arr.tobytes(); bv = dict(buffer=0, byteOffset=len(binary), byteLength=len(data))
        if target: bv["target"] = target
        binary += data; g["bufferViews"].append(bv)
        a = dict(bufferView=len(g["bufferViews"]) - 1, componentType=ctype, count=int(arr.shape[0]), type=typ)
        g["accessors"].append(a); return len(g["accessors"]) - 1
    skin_of, roots = {}, g["scenes"][g.get("scene", 0)]["nodes"]
    for sk, joints in skeletons.items():
        jidx, piv = [], {}
        for j in joints:  # parents listed before children
            p = j.get("parent"); local = np.subtract(j["pivot"], piv[p]) if p else np.asarray(j["pivot"], float)
            nodes.append(dict(name=j["name"], translation=[round(float(v), 5) for v in local])); k = len(nodes) - 1; jidx.append(k); piv[j["name"]] = np.asarray(j["pivot"], float)
            if p: nodes[jidx[[q["name"] for q in joints].index(p)]].setdefault("children", []).append(k)
            else: roots.append(k)
        ibm = np.array([np.eye(4) for _ in joints], "<f4")
        for i, j in enumerate(joints): ibm[i][:3, 3] = -np.asarray(j["pivot"], float)
        ibm = np.ascontiguousarray(np.transpose(ibm, (0, 2, 1))).reshape(-1, 16)  # glTF matrices are column-major
        g.setdefault("skins", []).append(dict(name=sk, joints=jidx, skeleton=jidx[0], inverseBindMatrices=put(ibm.astype("<f4"), "MAT4", 5126)))
        skin_of[sk] = len(g["skins"]) - 1
    for name, (sk, J, Wt, P) in skinned.items():
        n = nodes[idx[name]]; me = g["meshes"][n["mesh"]]
        if len(me["primitives"]) != 1: raise ValueError(f"{name}: skinned node needs one primitive")
        pr = me["primitives"][0]; pa = g["accessors"][pr["attributes"]["POSITION"]]
        P0 = np.frombuffer(_view(bytes(binary), g["bufferViews"][pa["bufferView"]]), dtype="<f4", count=pa["count"] * 3, offset=pa.get("byteOffset", 0)).reshape(-1, 3)
        if len(P0) != len(J) or not np.allclose(P0, P, atol=1e-3): raise ValueError(f"{name}: vertex order changed on export - cannot skin")
        pr["attributes"]["JOINTS_0"] = put(np.asarray(J, "<u1").reshape(-1, 4), "VEC4", 5121, 34962)
        Wq = np.rint(np.asarray(Wt, float).reshape(-1, 4) * 255.0).astype(int)  # Stage 80: normalized bytes (4 B / vertex, not 16; glTF allows it)
        Wq[:, 0] += 255 - Wq.sum(1)  # each vertex's weights sum to exactly 255 (= 1.0)
        pr["attributes"]["WEIGHTS_0"] = put(Wq.astype("<u1"), "VEC4", 5121, 34962); g["accessors"][-1]["normalized"] = True
        n["skin"] = skin_of[sk]
        for k in ("translation", "rotation", "scale", "matrix"): n.pop(k, None)
    g["buffers"] = [{"byteLength": len(binary) + (-len(binary) % 4)}]
    _write(path, g, bytes(binary))


def _tex_refs(m):
    pbr = m.get("pbrMetallicRoughness", {})
    return [t for t in (pbr.get("baseColorTexture"), pbr.get("metallicRoughnessTexture"), m.get("normalTexture"), m.get("occlusionTexture"), m.get("emissiveTexture")) if t]
