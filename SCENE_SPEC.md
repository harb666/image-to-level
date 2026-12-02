# Scene spec (`levels/<name>/scene_spec.json`)

The scene spec is the explicit, reproducible hand-off from Claude's reading of the reference image(s) to the
deterministic CPU builder. Claude writes it; `pipeline/spec_to_level.py` turns it into `level.json`.

- Validate it: `python3 pipeline/scene_spec.py <spec>`
- Run the whole pipeline: `python3 pipeline/generate.py <spec>`

**Coordinates:** metres, y up, x = east, z = south (north = −z). The arena centre is usually `[0, 0]`. In a top-down
plan the image top is north.

**Provenance:** every element can carry `"source": "visible" | "inferred"`. The generated objects keep it, together
with `"gen": <element id>`.

**Ids:** element ids become the stable object names (`Platform_North` → `Platform_North_Base`, `_Floor`, ...). Use
letters, digits and `_` only.

## Top level

| key | required | meaning |
|---|---|---|
| `spec_version` | yes | `1` |
| `name` | yes | the level folder name |
| `title` | no | used in previews |
| `theme` | no | `industrial`, `toxic_industrial`, `scifi`, `medieval_town`, `ruins`, and (Stage 9) `futuristic_city`, `desert`, `alpine`, `fantasy_forest`, `alien`, `post_apocalyptic`, `cartoon`. Sets the material palette, platform and wall style, sky, ambient particles, background, terrain biome and prop style. |
| `detail` | no | `low`, `medium` or `high`. Controls ribs, glow strips, vents, wall pipes, timber framing and pinnacles. |
| `profile` | no | `performance`, `balanced` (the default) or `quality`. Used for the mobile export and the sky/background quality. |
| `references[]` | no | `{file, kind, panels[{id, bbox_px, view: top_down / elevation / perspective / detail / text, use[], notes}], notes}` |
| `interpretation` | no | `{summary, scale_basis, visible[], inferred[], assumptions[], questions[]}`. Records what was seen and what was guessed. |
| `arena` | one of the two | See [Arena](#arena). Structured levels. |
| `world` | one of the two | Stage 9 open terrain. See [World](#world-stage-9). `arena` + `world` = hybrid. |
| `platforms[]` | no | See [Platforms](#platforms-connections-structures-pipes). |
| `connections[]` | no | See [Platforms](#platforms-connections-structures-pipes). |
| `structures[]` | no | See [Platforms](#platforms-connections-structures-pipes). |
| `pipes[]` | no | See [Platforms](#platforms-connections-structures-pipes). |
| `hazards[]` | no | Extra hazard volumes: `{id, area: [x0, z0, x1, z1], y, material}`. |
| `materials` | no | `{variation: true, roles: {<role>: {type, color, tile_m, ...}}}`. Overrides the theme palette per role. |
| `atmosphere` | no | `{sky: <preset>, sky_overrides{}, fog_start, fog_end, height_fog{height, density}, fog_color, glow_color, ambient: spores / dust / embers / snow / none, clouds{}, lighting{}}` |
| `mobile` | no | per-level mobile export overrides: `{cell, tex_max, bg_tex_max, prop_range, small}` (e.g. `{"cell": 64}` = bigger merge cells, fewer draw calls) |
| `background` | no | Compact form: `{mountains: both / far / near / none, mountain_height: [lo, hi], factories: n, skyline, spires}`. Explicit form: `{layers: [...]}` using the Stage 2 layer format. |
| `effects` | no | `"auto"` (the default), `"none"`, a list of Stage 4 effects, or `{auto, extra: [...], disable: [ids]}` |
| `spawns[]` | no | `{id, on: <platform>}` or `{id, position: [x, y, z]}`, plus an optional `yaw` and `team` (player / enemy). The first entry is the main spawn. Open worlds normally use `world.spawn_regions` instead. |
| `gameplay` | no | Overrides `config/gameplay.json` for this level. |
| `refine` | no | `{max_passes: 3}` |

## Generation mode (Stage 9)

Claude picks the mode from the concept image; nothing assumes a square boundary, symmetry or a central platform.

| mode | spec | use for |
|---|---|---|
| structured | `arena` only | closed arenas, interiors, compounds with walls |
| open | `world` only | valleys, deserts, coasts, forests, cities, any landscape |
| hybrid | `arena` + `world` | a compound / arena on a terrain pad inside a landscape (platforms, bridges, roads around it) |

## World (Stage 9)

```json
"world": {"size": [256, 256], "center": [0, 0], "seed": 21, "relief": "hilly", "biome": "rocky", "style": "realistic",
          "cell": 2.0, "chunk": 32, "base_y": 0,
          "boundary": {"shape": "organic", "margin": 24, "barrier": "ridge", "height": 16},
          "features": [{"id": "River", "type": "river", "points": [[-118, -4], [0, 8], [118, 10]], "width": 9, "depth": 1.4}],
          "scatter": [{"id": "Pines", "kinds": ["conifer", {"kind": "dead_tree", "weight": 0.15}], "density": 1.1, "layers": ["grass"]}],
          "spawn_regions": [{"id": "Player_Start", "team": "player", "center": [-40, 42], "radius": 14, "count": 4},
                            {"id": "Enemy_East", "team": "enemy", "center": [60, 20], "radius": 16, "count": 5}],
          "water": {"level": -2.0}, "middle": {"radius": 450, "rise": 32}, "lod_ranges": [60, 120]}
```

| key | meaning |
|---|---|
| `size` / `extent` | Detailed (NEAR) terrain: `[w, d]` around `center`, or `[x0, z0, x1, z1]`. Playable area + room for the barrier. |
| `relief` | `flat`, `gentle`, `hilly`, `rugged`, `mountainous`: amplitude / scale / ridges of the base noise (domain-warped, non-repeating). `noise{}` overrides. |
| `biome` | Terrain material layers: `temperate`, `rocky`, `desert`, `alpine`, `urban`, `industrial`, `alien`, `wasteland`, `fantasy`, `cartoon` (default from the theme). |
| `style` | Prop look for scatter: `realistic`, `stylised_scifi`, `fantasy`, `cartoon`, `post_apocalyptic` (default from the theme). |
| `cell`, `chunk` | Grid spacing (m) and chunk size in cells (multiple of 4). 2 m / 32 = 64 m chunks; flat cities can use 4 m. |
| `boundary` | Playable polygon: `points` (Claude's) or `shape: organic / rounded` inside the extent minus `margin`. `barrier: ridge` adds a natural ridge just outside it (`height`, `offset`, `width`); `none` = no barrier (validated as intentional). Invisible colliders follow the polygon. |
| `features[]` | Named, individually editable terrain shapes (below). |
| `scatter[]` | Instanced props (below). |
| `spawn_regions[]` | `{id, team: player / enemy, center, radius, count, spacing, facing}` → safe points (flat ≤ 12°, dry, inside the boundary, clear of structures). |
| `water.level` | Sea level (with a `coast` feature). |
| `middle` | MIDDLE zone ring: `radius` (default: runs into the near mountain ring), `rise`, `enabled`. |
| `layers`, `materials` | Replace the biome's layer rules / material definitions (`ter_<material>` in level.json). |

### Terrain features

Every feature has an `id` (stable, edit it later), a `type`, and its own seed (from the terrain seed + id). Order of
application: shapes (hill … field) → carves (valley, canyon, river, lake, coast, trench) → barrier → flattening (pads,
then roads). Rivers and roads that reach the edge continue out to the horizon (gently meandering) unless `extend: false`.

| type | keys | effect |
|---|---|---|
| `hill`, `mountain` | `center`, `radius`, `height`, `stretch`, `yaw`, `irregular` | rounded hill / ridged peak, irregular outline |
| `ridge` | `points`, `width`, `height` | mountain chain along a line |
| `plateau`, `mesa` | `center`, `radius`, `height` or `y`, `edge` | flat top; mesa = stepped steep walls |
| `crater` | `center`, `radius`, `depth`, `rim` | bowl with a rim |
| `cliff` | `points`, `height`, `side`, `reach`, `transition` | raised shelf with a steep step (add `cliff_face` structures for vertical rock) |
| `dunes` | `center`, `radius`, `height`, `wavelength`, `direction` | wind ripples |
| `field` | `center`, `radius`, `strength`, `surface` | smooths to an open field (`surface: "park"` → grass in a paved city) |
| `valley`, `canyon` | `points`, `width`, `depth`, `floor` | soft valley / steep-walled canyon |
| `river` | `points`, `width`, `depth`, `bank`, `bank_slope`, `flow` | carved channel, water surface never above either bank, never flows uphill (`flow: false` for canals) |
| `lake` | `center`, `radius`, `depth`, `level` | bowl + water disc (level from the rim by default) |
| `coast` | `points`, `side`, `width`, `depth` | lowers the ground under `water.level` |
| `road`, `street`, `path` | `points`, `width`, `shoulder`, `max_grade`, `smooth` | flattened, grade-limited ribbon (road / path material layer); leaves rivers open → bridge |
| `pad` | `center`, `size` or `radius`, `y`, `yaw`, `margin`, `surface`, `mode: "lower"` | flat area (buildings get one automatically) |
| `trench` | `points`, `width`, `y` | flat cut (tunnels add one automatically) |
| `heightmap` | `image`, `area`, `height`, `mode: add / replace / max`, `feather` | heights from a grayscale image (layout from a concept image) |
| `mask` | `image`, `area`, `name` | named mask from an image, usable by layer rules / scatter `avoid` |

### Scatter

```json
{"id": "Rocks", "kinds": ["rock_small", {"kind": "boulder", "weight": 0.35, "scale": [0.8, 1.4]}], "area": "playable",
 "density": 1.6, "cluster": 0.4, "slope_max": 34, "layers": ["grass"], "avoid": ["road", "river", "pad", "objects", "spawns"]}
```

Kinds: `conifer`, `broadleaf`, `dead_tree`, `palm`, `bush`, `grass_tuft`, `rock_small`, `boulder`, `cactus`, `crystal`,
`alien_plant`, `debris`, `stump`, `log`, `flowers` (3 low-poly variants each, closed meshes). `area`: `"playable"`,
`"extent"`, `[x0, z0, x1, z1]` or a polygon. `density` = instances per 100 m²; `cluster` 0..1 clumps them. Trees and
boulders get colliders; grass, bushes and pebbles don't. Scatter stops at its view distance (grass 35 m, trees 160 m).

### Natural and urban structure kinds (Stage 9 modules, `pipeline/modules/`)

| kind | keys | what it builds |
|---|---|---|
| `rock_arch` | `position`, `size`, `yaw` | natural stone arch (walk under it; concave collision) |
| `cave` | `position`, `size`, `yaw`, `opening` | rock outcrop with a walk-in cave (ground flattened to its floor) |
| `overhang` | `position`, `size`, `yaw` | rock shelf jutting over a recess |
| `cliff_face` | `from`, `to`, `height`, `depth` | vertical rock wall segments facing the lower side |
| `rock_spire`, `boulder_field`, `crystal_cluster`, `ruins` | `position`, `size` / `radius`, `count` | hoodoo / boulders / glowing crystals / broken masonry |
| `bridge` | `from`, `to`, `width`, `style: steel / stone`, `y` or `y_from` / `y_to` | deck following the grade, rails/parapets, piers to the ground or bed, abutments |
| `walkway` | `from`, `to`, `y`, `width` | elevated grated catwalk with columns |
| `tunnel` | `from`, `to`, `width`, `height`, `y` | trench + concrete tube + portals + the original hill restored over the roof |
| `street` | `from`, `to`, `width`, `sidewalk`, `lamps` | flattened asphalt roadway, kerbed sidewalks following the grade (cut at intersections), street lamps |
| `futuristic_tower`, `office_block`, `factory` | `position`, `size`, `floors`, `count`, `lit` | setback sci-fi tower / window-grid block / sawtooth hall with chimneys |
| `container`, `barrier_line`, `wreck`, `billboard`, `antenna`, `fence` | `position` or `from`/`to` | cover and street furniture |

Footprint modules (towers, blocks, factories, houses, ruins, …) get a terrain pad + a 20 cm foundation plinth on open
ground. Add a kind by dropping a file into `pipeline/modules/` with `@structure("kind", pad=True)` - no generator edits.

## Arena

```json
"arena": {"shape": "rect|octagon|circle", "size": [72, 72], "center": [0, 0],
          "floor": {"kind": "hazard|ground|deck", "y": 1.0, "name": "HazardFluid"},
          "walls": {"height": 14, "thickness": 4, "style": "auto|industrial|stone|none",
                    "openings": [{"side": "north", "at": 0, "width": 8, "height": 7}]},
          "walkway": {"width": 4, "y": 7},
          "boundary": "walls|invisible"}
```

- **Floor `hazard`** (liquid) makes a kill volume. Platforms then rise from y = 0.
- **Floor `ground` or `deck`** gives walkable floor at `y`.
- **Walls** follow the arena outline (4, 8 or 20 segments). Openings are supported on `rect` arenas.
- **Walkway** is a deck ring along the inner side of the walls (`rect` arenas only).
- **`boundary: "invisible"`** adds invisible collider walls at the arena edge. Use it for outdoor levels enclosed by
  buildings.

## Platforms, connections, structures, pipes

```json
{"id": "Central", "shape": "octagon", "center": [0, 0], "size": [22, 22], "top": 8, "style": "industrial_pillar|stone_plinth|plain",
 "cover": 4, "lights": true, "source": "visible"}
{"id": "Bridge_North", "from": "Central", "to": "Platform_North", "kind": "auto|bridge|catwalk|ramp|stairs|jump", "width": 4.5, "rails": false}
{"id": "Central_Tower", "kind": "tower", "on": "Central", "offset": [0, 0], "size": [7, 13, 7], "decor": ["banners", "glow_strips", "vents"]}
{"id": "House_W1", "kind": "house", "position": [-18.5, 19], "facing": "east", "size": [11, 12, 9], "style": "timber", "floors": 3, "roof": "gable"}
{"id": "Pipe_NE", "wall": "ne", "y": 10, "radius": 1.5, "length": 11, "pour": true, "outlet": "circle|drain|spillway|vertical|broken", "width": 2}
{"id": "Pipe_Run_1", "kind": "run", "points": [[-30, 3, -35], [30, 3, -35]], "radius": 0.6}
```

### Connection kinds

`kind: "auto"` chooses for you:

- **bridge** when the height difference ≤ the player's `step_height`
- **ramp** when the slope ≤ min(`max_slope_deg`, 35°)
- **stairs** otherwise. Stairs may extend onto the lower platform, and the generator reports when they do.

How each kind is built:

- An elevated ramp is built as a sloped bridge: a tilted deck, beams and a support.
- A **jump** creates no geometry. The navigation check verifies the jump against the gameplay config.

### Structure kinds

All sizes are `[w, h, d]`. For buildings, `w` is the frontage. `facing` takes `center`, `north`, `south`, `east` or
`west`, or you can give `yaw` in degrees. The front of a building is its local +z side.

| kind | what it builds |
|---|---|
| `tower` | Industrial tower: bevelled body, cap, setback top, corner ribs. `decor` options: banners, glow_strips, vents. |
| `building` | Industrial hall: parapet, roof machinery or a `roof` (gable/hip), lit window strip, door. |
| `house` | Town house. `style`: timber, stone or plaster. `floors`, jettied timber framing, `roof`: gable, hip or flat; chimney, windows, door. |
| `stone_tower` | String courses, buttresses, windows. `roof`: crenellated (battlements + pinnacles), spire or hip. |
| `fountain` | Basin, water surface, column, bowl. The water gets a surface effect. |
| `gate` / `arch` | Round (`round: true`) or square arch. `opening` is the width fraction. Passable. |
| `wall` | Free-standing wall: `from` [x, z], `to` [x, z], `height`, `thickness`, `style`, `inner` [x, z]. |
| `machinery`, `tank`, `pillar`, `lamp`, `crates` (cover), `rocks`, `tree`, `banner` | Props and decor. |
| `elevator_arrival` | Stage 15: round elevator car that comes DOWN into the level and rests at the centre of its platform (`on`, `offset` [0, 0]); `radius` (default 5.0), `car_height` (4.8), `comes_from` (previous level id), `travel_s` (6 s), `shaft` (m of shaft above the roof). Open between four posts, spawn with `"at": "<id>"`. See Stage 15. |
| `elevator_shaft` | Stage 12: open shaft through the centre of its platform (`on`, `offset` [0, 0]), `radius` (default 5.5), `target` (next level id), `depth` (solid platforms, default 10). Cuts a real hole through every slab, lines the shaft (pilasters, light strips and rings, glowing floor), dresses the rim and adds a `level_exit` trigger. See below. |

To support a shape that isn't listed (for example a dome or a crane), add a file to `pipeline/modules/` that registers
it with `@structure("kind")` (Stage 9; or a function in `architecture.py` registered in `STRUCTURES`). Keep the mesh
closed, name its parts, and document it here. Don't swap in an unrelated shape.

### Terrain patches (Stage 8; open worlds use `world` instead)

```json
"terrain": [{"id": "Island", "area": [-30, 6, -12, 20], "height": [0, 4], "cell": 2.0, "seed": 3, "material": "rock", "top_material": "foliage"}]
```

Builds a heightfield that rises from the floor. Its border is tucked under the floor or liquid, so no seam shows.
Structures placed by `position` on terrain are grounded: thin things (rocks, trees, lamps, pillars) at the centre
height, buildings at the lowest point under their footprint.

### Liquid outlets (Stage 8)

Every pipe pours a `stream` that leaves its real opening. The opening is the anchor `outlet`. The stream's
cross-section matches the opening, it follows a gravity arc, and it ends submerged in the arena's hazard pool. The
generator records `emits_from` and `flows_into` relations.

| `outlet` | What you get |
|---|---|
| `circle` | Round pipe. |
| `drain` | Rectangular channel with a liquid strip and a rectangular stream. |
| `spillway` | Wide channel pouring a thin sheet. |
| `vertical` | Pipe pointing down, with a straight column. |
| `broken` | Weak gush, tilted downward. |

### Relations

The generator writes `level.json["relations"]` for connections, supports, outlets and jumps. Add your own with
`edit_level.py relate`. Declare deliberate gaps with `intentional_gap`, or with a connection of `kind: "jump"`.
These are validated as INTENTIONAL and the repair system never fills them.

## Material roles

Objects use roles, and each role resolves to a material through the theme palette. Roles shared by many objects are
shared materials, so they cost few draw calls.

`deck`, `structure`, `structure_b`, `wall`, `trim`, `grate`, `frame`, `rail`, `pipe`, `hazard`, `glow`, `accent`,
`machine`, `ground`, `rock`, `foliage`, `water`, `window`, `door`, `stone`, `plaster`, `timber`, `roof`, `roof_slate`,
`backdrop`.

With `variation: true` (the default), `wall`, `structure`, `deck` and `plaster` get one shared `_v2` variant with a
slightly different tint and wear, assigned per element. This breaks repetition without adding a unique texture per
object. Override any role with Stage 1 material keys in `materials.roles`:

```json
{"plaster": {"type": "plaster", "color": [0.9, 0.83, 0.66]}}
```

## What the generator adds without being asked

- `walkable[]` areas, one per platform, bridge and floor. The navigation and camera checks use them.
- Bounds.
- Spawn placement. On a platform, it picks the spot with the most room, away from structures and cover.
- The environment: sky preset and background layers scaled to the arena size.
- Auto effects:
  - hazard surface, bubbles and mist
  - flow, splash and steam on pours
  - glow pulse
  - trim pulse and flicker on emissive industrial materials
  - sparks at towers
  - ambient particles
  - factory smoke
  - sky drift
- Generator notes, for example a stair run that extends onto a platform.

## Regenerating keeps manual edits

Stage 9: `level.json["terrain"]` settings and every terrain feature (by `id`) follow the same rule, so an edited hill
or a moved river survives regeneration.

`gen_state.json` stores hashes of what was generated last time. When you run the generator again:

- Edited objects, materials, effects and environment entries stay as edited.
- Deleted ones stay deleted.
- Manually added ones are kept.
- Untouched generated ones are replaced.

Each regeneration is undoable with `edit_level.py undo`. A hand-made `level.json` that has no `gen_state.json` is
never overwritten unless you pass `--force`.


## Stage 10 additions (Sky Citadel refinement)

**Clouds** - `atmosphere.clouds` (auto effects, all below the playable decks so combat sightlines stay clear):
```json
"clouds": {"layers": [{"y": 12, "radius": 760, "opacity": 0.88, "coverage": 0.4, "scale": 0.008, "layers": 2, "spacing": 8}],
           "collars": {"glob": ["*_Column"], "y": [14, 30], "size": [10, 18]}, "islands": true, "distant": true,
           "horizon": [300, 470], "color": [1, 0.9, 0.84], "shade": [0.5, 0.42, 0.56], "glow": [1, 0.58, 0.3], "below": 6}
```
- `cloud_layer`: soft disc (fbm coverage, radial edge fade - never a visible plane edge), sun-side glow, depth-faded
  in Godot (`fx/godot/cloud_layer.gdshader`). One transparent draw per layer; performance preset halves the layers.
- `cloud_puffs`: billboard cumulus puffs in rings around columns (`collars`), terrain islands (`islands`), distant
  cliffs + horizon banks (`distant`, `horizon`). ONE draw call per effect (MultiMesh in Godot, instanced in the preview).
- `height_fog`: Godot `fog_height` / `fog_height_density`; the browser preview now applies the same formula.

**Lighting** - `atmosphere.lighting`: `sun_energy, sun_color, ambient_energy, exposure` (light) + `contrast,
saturation, brightness, tonemap, glow{}` (grading).

**Railings** - connectors with `"rails": true` build `rail_run` railings: vertical posts standing ON the deck surface
(sloped ramps, stairs: on tread centres), top rail / mid rail / kick plate parallel to the slope, closed corner joints.
Hand-placed: `edit_level.py prefab railing_path '{"name": "R", "points": [[x,y,z], ...]}'` (points on the floor).
`geometry_check` verifies every post (floating / sunk / over the void) and repairs with `snap_rail`.

**Tower decor kit** - `"decor": ["banners", "glow_strips", "vents", "bands", "pipes", "boxes", "hazard", "antenna"]`.
Ground-level kit parts are visual-only (`collision: false`, inside the player radius): colliders and navigation unchanged.
`sky_pylon` platforms get underside ribs + column collars (`"underside": false` to disable). Bridges get cross-beams.

**Materials** - new kinds `hull_plating` (worn tower plates: straps, vents, rain streaks, scuffed edges, roughness
breakup) and `chevron` (hazard stripes, role `stripe`); `scifi_floor` takes `gloss` and `metallic` (polished deck).

**Skyline** - background `skyline` layers take `setbacks: true` (stepped high-rises) and `masts: 0..1` (antennas).


## Art style presets (Stage 11)
`"art_style": "alien_cartoon"` applies a reusable preset (`pipeline/styles.py`). It is merged UNDER the spec: anything
the spec sets explicitly wins, so a level can tweak one colour without losing the rest. Levels without `art_style`
are unchanged (existing themes / styles keep working). `python3 pipeline/styles.py` lists presets.

`alien_cartoon` controls: material palette (purple-black inked structures, red rails / banners / lights, toxic green
fluid), toon shading, outline shells, magenta sky with angular posterised clouds, the striped pink planet (kept, drawn
over clouds), green height fog + green cloud abyss, green emissive waterfalls / sea, trees -> alien satellites
(`sat_dish`, `sat_pod`, `sat_spire`), distant hovering satellites (`hover_satellites` background layer), spiky
alien skyline, tower antennas.

Building blocks usable without the preset:
- material `"toon": true` (any kind): flat posterised colour, ink on height-map edges, matte, non-metallic
  (`toon_levels`, `toon_flatten`, `ink`, `ink_threshold`, `ink_color`).
- level.json `"style": {"toon": {"steps", "floor", "ambient"}, "outline": {"color", "width": [min, max], "rel",
  "min_size", "skip_materials", "skip_types"}}`: outline = inverted-hull shells baked into level.glb (`<name>__ol`,
  material `ink`) - real geometry, works in Godot / any engine without shaders; checks, navigation and colliders
  ignore them; mobile export merges them into a few coarse `M_ink_*` nodes. Per object `"outline": false` opts out.
- sky: `planet.stripes {strength, frequency, color}`, `planet.over_clouds`, `clouds.posterize`, `clouds.angular`,
  `clouds.stretch`.
- scatter kinds `sat_dish`, `sat_pod`, `sat_spire`; background types `hover_satellites`, skyline `spikes`.
- Godot: `fx/godot/apply_style.gd` sets StandardMaterial3D diffuse_mode TOON + specular off (Mobile renderer OK).
  The preview approximates toon with banded direct sunlight (three.js); not identical to Godot.

- background type `mothership` (part `hull` | `lights`, same `ship_id` so both layers line up): side-on alien capital
  ship hovering at `distance` / `azimuth_deg`, `length`, `elevation`, `heading_deg`. Background layers also take
  `fade_color` (haze towards the sky instead of the fog colour) and `emissive`.
- effect `flyby_ships`: small alien ships crossing the sky behind the background buildings now and then
  (`count, radius, height, azimuth_deg, arc_deg, speed, gap, size, color, glow`). Deterministic routes + ship meshes
  live in effects.json; the preview and `fx/godot/apply_effects.gd` (MultiMesh, untested in Godot) animate them with
  the same formula. Cost: one draw call per ship design, a few dozen triangles per ship.
- `flyby_ships` never pop in or out: each pass grows in from the distance and shrinks away again (size, distance and
  height follow a smoothstep envelope over the first / last 20 % of the pass; the formula is in `effects.flyby_paths`).

## Stage 12 additions (flow direction, elevator shaft, level exits)
- Liquids flow the right way: effects.json `liquid_flow` entries carry `flow_uv`, the measured downstream direction
  in the target mesh's glTF UV space (stream source -> sink, else straight down; projected through each triangle's
  position -> UV mapping). The preview and `liquid_flow.gdshader` (`flow_dir`) scroll along it, so any UV layout works.
- Material `"streaks": true` (toxic kind): long streaks along the fall instead of blotches (alien_cartoon role `fall`,
  used by `waterfall` structures without a material via the preset's `structures_material`).
- `"hole": r` on `box`, `cylinder` and `frustum` objects: a round vertical hole straight through, outline unchanged
  (`shapes.holed`, watertight). Give holed objects `"collision_mesh": true` so the collider stays concave.
- `elevator_shaft` (`pipeline/modules/transit.py`): sky_pylon platforms are cut down to where the underframe meets the
  column; solid platforms are cut `depth` m and their base is split (lower part stays solid). The shaft floor never
  goes below 0.3 m above the arena floor / hazard. Off-centre shafts are skipped with a note.
- level.json `"exits"`: `{id, type: "level_exit", target, shape: "cylinder", center, radius, height}` -> mobile
  `collision.json` `"triggers"` -> `apply_mobile.gd` builds an `Area3D` per trigger (group `level_exit`, meta
  `target`) and emits `level_exit_entered(target, body)`. Construct Error decides what loading the next level means;
  the preview only shows a toast and respawns.
- Per object `"mobile": {"static": true}`: small parts stay in the static merge cells instead of their own draw call.

## Stage 13 additions (banners, organic falls, leaks)
- Banner materials can be an atlas: `"atlas": {"banner": [u0, v0, u1, v1], "drip": [...], "puddle": [...]}` (UV
  rectangles, v up). `"panel_cut": "pennant"` cuts every panel of the material into a swallowtail banner whose middle
  band shows the emblem at a fixed aspect (`emblem_aspect`, `emblem_band`), so the emblem never stretches on long or
  short banners. `"emblem": "<path from the repo root>"` uses an image (alpha, or everything that differs from the
  border colour); without it a procedural emblem is drawn. `emblem_color`, `cloth_glow`, `slime` tune the colours.
  Towers with strap bands centre the emblem between the bands (`emblem_at` on the banner panel).
- Panels take `"cut": "pennant" | "drip" | "blob"` (shapes.cut_panel) and `"uv_region": "<atlas cell>"`.
- Terrain waterfalls (`waterfall` on a world with terrain) are curved sheets (`stream` with a `grid`): every column
  finds its own lip, the top lies on the plateau with a ragged rounded edge, bends over the edge, and every row stays
  >= 0.85 m in front of the rock reaching down to the next row (no cliff pokes through). The sheet has its own UVs
  (v along the flow). `"organic": false` or an explicit `"y"` keeps the old straight sheet.
- `"leaks": {"chance", "material", "seed", "kinds", "max_drips"}` (alien_cartoon: chance 0.4, material accent):
  slime runs down one or two faces of randomly picked structures (reproducible), sometimes pooling at the base; they
  avoid banners, are visual only (collision false, navigation and colliders unchanged) and, on an atlas material,
  add no material or draw call (`pipeline/weathering.py`).
- `elevator_shaft` `"bottom": "void"` (default) | `"glow"`: void = the lower 70 % of the shaft is wrapped in a dark
  sleeve (panel cut `"sleeve"`) whose wall fades from the wall colour into pure black, with a black bottom and the lower
  light ring / strips removed, so the shaft reads bottomless. The black comes from the banner atlas cell `"void"`
  (`void_top`, `void_black`; ambient occlusion 0 there, so no sky light or reflection) - no extra draw call; levels
  without that atlas use a plain black `void` role. The preview's toon shading now drops direct specular, like the
  Godot toon style (`specular_mode disabled`).
- Printed crates: when the accent atlas has `"crate_front"`, `"crate_side"` and `"crate_top"` cells (alien_cartoon),
  every crate (`crates` structures and platform cover crates) is a plain box: grey hull, dark corner brackets with
  glowing pink triangles, edge rails with light strips; a maroon plate with a black glyph on one pair of faces (picked
  per crate, so stacks don't repeat), a plain plate with dash marks on the other pair, a glowing square lid
  (`box` `"faces": {"front", "side", "top", "front_axis"}`, shapes.box_faces, materials.crate_face;
  `crate_body`, `crate_plate`, `crate_glow`). It does not reuse the banner emblem. Same size / position, so colliders and cover are unchanged; one
  shared material (fewer mobile draw calls than before). `"outline": true` on an object forces an outline even if
  its material is in `skip_materials`.
- `elevator_shaft` `"dressing": "minimal"` (default) | `"full"`: minimal = plain hull lip, two insignia plates placed
  off-symmetry, one continuous outer light ring, four inner light strips of uneven length (no striped lip, no ring of
  light panels, no radial strips, no segmented inner light ring); full = the earlier, busier rim.
- Outline `"max_footprint"` (m): objects wider than this (decks, platform bodies, underframes) get no outline shell -
  on big flat pieces a world-space hull reads as a heavy black slab along the edges up close. alien_cartoon: 12 m,
  width 0.03-0.08 m (rel 0.008). The ink colour is sRGB and converted to linear for the glTF factor.

## Stage 14: nothing floats
- `Terrain.mesh_height(X, Z)`: height of the RENDERED terrain (LOD0 triangles, same diagonal rule as the chunks).
  The analytic `height()` is sharper at mesa rims and cliff edges (up to a cell further out), so props and waterfalls
  placed with it could hang off the visible edge. Scatter placement and terrain waterfalls now use mesh_height.
- Scatter `"edge_clear"` (m, default 1.6): an instance is placed only if the ground on a ring of that radius round its
  base stays within 0.8 m of the base (never on a ledge).
- Alien satellite props are whole: lights sit on bar ends / antenna tips / saucer rims, cross-bars pass through the
  stem, dishes sit in the saucer (tests/test_stage14.py measures the gap of every part).
- Terrain waterfalls narrow themselves when a column finds no edge near the lip height (small islands), keep the
  plateau part on the island, and are closed slabs (visible thickness from the side).
- Terrain waterfalls CLING to the cliff: columns ~2 m apart, a row every ~2.5 m of drop, each row 0.3 m (+ half the
  slab) in front of the rendered rock at its own height and the next row's (so it steps out above a ledge, never
  through it), the first ~4 m following the water's arc off the lip. No gap behind the sheet to see through. Lips are
  found on LOD0 (what you see up close); the rock to clear is the outermost of terrain LOD 0-2 (coarse chunks shown at
  distance can bulge past LOD0). All columns run down to one common bottom (no stepped, mid-air ends).
- Connection junction plates use the floor material of the platform they meet and sit 3 cm under its surface: hidden
  where they overlap the deck, read as the deck continuing where they fill the corner gap (no visible square).


## Stage 15: indoor arenas, elevator arrivals, multi-part levels
- `arena.ceiling` `{"opening": m, "thickness": 1.0, "beam_step": 12, "beam_depth": 1.1, "lamps": true, "material": "wall"}`:
  a roof slab on the wall caps (y = walls.height + 0.5) with an optional round opening at the arena centre (a real hole,
  concave collider), girders under it (they never cross the opening) and glow lamp panels in the bays. A roofed level has
  no background layers (art-style presets add none either), no sky drift or cloud effects, and the sun casts no shadows
  (`environment.json` `indoor`, `sun.shadows.enabled` false, manifest `directional_light.shadow_enabled` false) - the
  roof would otherwise shade the whole hall in Godot. Ceiling parts are tagged `"cutaway": true`: the preview hides them
  while the camera is above the roof (orbit / top-down views look in; third person inside sees the roof).
- `elevator_arrival` (`pipeline/modules/transit.py`): car = floor disc (0.25 m step) with a hazard-stripe edge, a light
  ring and an emblem; four posts on the diagonals (walk-off openings ~4-6 m wide); top ring, cross beams, hoist hub and
  cable. Under a ceiling opening it adds a lit shaft above the roof (liner, pilasters, light strips, winch, cap); the car
  starts 0.3 m above the roof slab (`start_offset_y`) hidden inside that shaft.
- level.json `"entrances"`: `{id, type: "elevator_arrival", comes_from, car, mobile_group, rest_position,
  start_offset_y, duration_s, spawn, radius, shaft_top_y}` (also in mobile `collision.json`).
- `"mobile": {"group": G}` on an object: the mobile export merges it per material into its own nodes `G__<material>`
  (manifest `kind: "group"`, `group: G`), never into the static cells. Used for the car (movable) and the ceiling.
- spawns `{"at": "<elevator_arrival id>"}`: stand on the car floor, facing south unless `yaw` is given.
- `"campaign": {"level", "part", "parts", "previous", "next"}` is copied to level.json: where the level sits in a
  multi-part level. Level 1 = `skyforge_arena` (part 1, its elevator exit targets `slime_arena`) -> `slime_arena` (part 2).

## Stage 16: factory hall dressing, windows onto the factory, smaller files
- Wall openings (rect arenas) are placed in their side's own coordinates (several per side work). `"sill": y` keeps
  the wall below the sill (a window, out of reach when the sill is > 3 m above the walkway) and adds frame bars
  (mullions ~5 m apart, transom, ledge; `"frame": false` to skip); `"height"` is the window top (lintel above).
- `pipeline/modules/factory.py` kinds:
  | kind | keys | |
  |---|---|---|
  | `vat` | `position` [x, z], `size` [D, H, D] (8, 20, 8), `sections` (10), `banner` | slime vat standing in the slime: plinth, red-lit bands, glowing glass (the hazard material, solid collider, not a hazard area), dark body with a banner facing the hall, cap |
  | `claw` | `position`, `length` (9), `y` (top; default the ceiling) | crane claw on two chain strands: hoist block with a red light, three prongs. Visual only |
  | `gallery` | `from`, `to`, `y`, `width` (3) | upper balcony along a wall: grate deck, railing + red light strip on the hall side, struts. Visual only (out of reach) |
  | `blast_door` | `position` [x, y, z], `facing`, `size` [W, H, D] | sealed door against a wall (frame, two striped leaves, lit seam, warning light): a future exit |
  All parts carry `mobile.static` (merged into the static cells: no extra draw calls) and reuse existing material roles.
- Background layer `factory_interior` (indoor levels; the only type kept under `arena.ceiling`): tank towers with
  glowing slime sections, tiered decks, gantries with hanging claws, pillars, pipes, roof and outer walls around the
  square `inner` (m) hole for the hall, out to `outer`; `floor_y` (slime sea), `roof_y`, counts `towers`, `decks`,
  `gantries`, `pillars`, `pipes`, `roof_lamps`, `factory_id` + `seed`. `part`: `hull` | `glass` | `lights` | `shell`
  (one material each = one draw call each; give the shell layer `"cutaway": true` so the preview hides it from above).
  Long pieces always run along the ring, never into the hall.
- File size (mobile export, automatic): `glb_tools.slim` writes 16-bit index buffers where possible, drops normal /
  occlusion / metallic-roughness maps from toon materials (flat toon shading never shows them; base colour + emissive
  stay), removes unused images and repacks the binary chunk. Tap-to-identify boxes for merged nodes moved out of the
  GLB into `mobile/pick.json` (preview only). Indoor levels render a 512 px sky (only ambient light uses it). Background
  meshes share corner vertices (faces stay flat). A level without background no longer keeps a stale
  `background_mobile.glb`. `package.py --game` leaves out `level.glb`, `background.glb` and `mobile/pick.json`.

## Stage 17: the Toxic Works (annexes, zone kit, exit door, size settings)
- `"annexes": [{id, center, size, floor?, walls {height, thickness, skip: ["south"], openings}, ceiling, walkway?}]`:
  extra rect enclosures built like the arena (slime floor, walls with windows / doorways, roof with girders + lamps),
  names prefixed `<id>_`. `walls.skip` leaves out the side shared with the arena: put the annex's inner edge on the
  arena wall's OUTER face and cut the doorway into the arena wall (`openings` with a `height`); the two roof slabs then
  meet edge to edge. Platforms inside an annex are fine (the "outside the arena" warning knows annexes).
- Zone kit (`pipeline/modules/factory.py`): `conveyor` (from/to/y/width/parcels: 0.75 m bed = low cover, rollers, lit
  edges, crates riding on it), `robot_arm` (position [x, y, z], pose [shoulder, elbow] deg or from the id, scale,
  pedestal m down to the slime), `lattice` (maintenance-shaft frame: posts, rings every 4 m, braces, lit ladder, service
  cage), `conduit` (from/to/y/width/height/step: arch ribs with light bars and a spine pipe over a walkway),
  `blast_door` `"open": true` (+ `"target"`: a `level_exit` trigger in the doorway and a dark corridor panel).
- `style.bevel_min` (m): boxes whose middle dimension is below it get no bevel (a bevelled box is ~44 triangles, a
  plain one 12; under toon ink lines the bevel of a thin part never reads). `style.outline.min_thickness` (m): no ink
  shell on thin bars (chains, mullions, braces, rails). Mobile cells sit on a grid centred on the level.
- `factory_interior` background: `extent` [x0, z0, x1, z1] (filled area) and `clear` (list of rects kept empty = every
  playable room incl. walls); long pieces run along whichever axis stays out of the rooms.

## Stage 18: immersive, non-repeating dressing
- `ceiling.style: "varied"` (+ `seed`, `pods` density factor): no grid. Main beams across the short span at irregular
  spacing (8-21 m), mixed I-beams and deep trusses (chords + alternating webs), split round the shaft; stepped
  ceiling sections hanging 1.6-4.2 m (some with red light strips); 2-3 ducts at different heights on hangers; 1-2
  ventilation fan rings; clusters of caged green lamp pods of mixed size and drop (bottom >= 4.5 m over any walkable
  surface below); sagging cable runs; scattered red light pairs. Built after the platforms (dress_ceilings). All
  visual: no colliders, cutaway, mobile group "Ceiling". `ceiling.material` sets the slab (e.g. "frame": dark).
- `walls.dressing: "varied"` (+ `dress_y`: the height where machines / doors / tanks sit): each inner face is cut into
  random 5-13 m slots, each gets a module never equal to its neighbour: `Pipes` (bundle + brackets), `Machine`
  (housing on a bracket + light), `Fan` (big wall fan), `Emblem` (painted banner), `Vent` (frame + slats), `Tank`
  (glowing slime window, solid), `Door` (sealed, lit frame + sign, at most one per wall), `Plain` (light strip); plus raised
  plates in other tones and stray red lights. Object names carry the kind: `<wall>_M03Fan_Hub`.
- Window openings `"fill": "slime"`: a giant slime-tank window (glowing, solid) instead of a view out.
- `column` (position, radius, height = ceiling): reactor column, slime-glass sections at irregular heights between
  banded drums with red lights, flared capital into the roof. `rock_face` (from/to along a wall, height, depth):
  jagged cliff slabs, the raw rock the factory was cut into.
- `style.bevel_min` raised to 2.5 m for this level: only big boxes keep their bevel (cheaper dressing).

## Stage 19: spinning fans, wall textures from the fan reference, inner-face fix
- Shape `fan_rotor` (size [diameter, depth, diameter]; `blades`, `sweep` deg, `pitch_root` / `pitch_tip`, `hub`,
  `solidity`): swept, twisted blades broad at the tip, stepped hub with a domed cap; shared vertices = smooth shading.
  `fan_unit()` builds the whole fan (housing ring + 4 clamps, glow disc, open grille of bars, rotor). Wall fans (wall
  module `Fan`, at most one per wall) and the varied ceiling's fan rings use it.
- Objects with `"spin": rpm` (sign = direction) get the effect `{"type": "spin", "targets": [...]}` (category
  `transform_animation`, per-target `speeds`): Godot `apply_effects.gd` calls `rotate_object_local(Vector3.UP, ...)`, the
  preview rotates the meshes. Rotors carry `mobile.merge: false` (own node: it must move) and no outline shell.
- Material kinds `wall_works` (irregular riveted plates from a recursive split, corner rivets, louvred vents, X-braced
  insets, pairs of green light dashes - emissive, conduit pairs, grime streaks) and `wall_slimed` (same plates + glowing
  slime drips and stains). alien_cartoon roles `wall_works` (tile 16 m) / `wall_slimed` (13 m); varied walls pick their
  body texture per segment and use them for raised plates, so stretches of wall differ in texture as well as in modules.
- FIX: `wall_segment` turned its decorated side (local +z) to the OUTSIDE of the arena; it now faces the inner point.
  Pilasters, banners and Stage 18 wall modules all sit on the inner face (modules also keep clear of the corners).
- Mobile cells start at the level's min corner (fewest cells: this level 1 x 2 at 160 m).

## Stage 20: see-through tubes with rising slime blobs, less green on the walls
- Material `"alpha": a` -> glTF alphaMode BLEND, double-sided (alien_cartoon role `glass`: faint green tint, alpha 0.22).
  Vat glass and column glass sections use it (`material` overrides) and carry `"tube": true`, solid colliders, double-sided.
- Effect `tube_blobs` (particles): glowing blobs of slime rising through the tubes every few seconds; one emitter per
  structure (a column's sections are one shaft), one merged particle system per tube-height group, lifetime from the
  height so blobs fade before the top.
- `wall_slimed`: fewer leak sources (`leak_threshold`, default 0.8), thinner drips, fainter stains; used on fewer wall
  stretches / plates. `wall_works`: fewer plates with green light dashes.

## Stage 21: ceilings from the user's ceiling reference
- Material kind `ceiling_works`: dark olive riveted plates in an irregular layout, rivet rows along seams, vent grilles
  of different sizes, X-braced panels, slot vents, conduit bundles with brackets, patchy moss grime. `"seed"` (any PBR
  kind) changes the layout: alien_cartoon roles `ceiling` (seed 1, 20 m tile) and `ceiling_b` (seed 2, 18 m) give each
  room its own roof. Varied-ceiling stepped sections use the room's `ceiling.material`.
- Varied ceilings add: hazard-striped beam ends, warm pill lights (`lamp` role) under beams at irregular spacing,
  conduit bundles (3-4 pipes) resting on hung trays, green capsule tubes in banded holders along the long walls,
  square recesses round the ceiling fans. Every part is offset so no two faces share a plane (no flicker).

## Stage 22: wall monitors
- Material kind `screen_ui` (fully emissive): purple control screen - radar circle with a green wireframe robot
  schematic (original design), dials and buttons, alien glyph column with a red horned emblem, grinning icon, dots.
  Drawn for 4:3 panels; alien_cartoon roles `screen` (seed 1) / `screen_b` (seed 2).
- Wall module `Monitor` replaces `Tank`: frame, screen panel, angular red corner caps, red top lights, side box with a
  light, feed cable up the wall (max 3.5 m).

## Stage 23: monitors that read as TVs
- Shape `tv_body` (size [w, h, depth]; `border`, `chin`, `radius`, `front`, `recess`): moulded bezel with rounded
  corners, recessed screen opening above a control chin, back plate, tapered CRT-style back housing; planar front UVs.
- Material kind `tv_casing` (laid out for those UVs): dark moulded plastic, lit edge bevel, shadow lip round the screen,
  corner screws, top vent slits, chin with speaker grille, badge plate, two knobs, power LED (emissive).
- `screen_ui` now has screen glass: scanlines, vignette, glare streak, pixel grid, rounded dark corners.
- Wall `Monitor` = tv_body + recessed screen panel + mount arms + red corner caps + cable; screens get a subtle
  `flicker` effect (CRT feel).

## Stage 24: alien viewscreens instead of green slime windows
- Material kind `bigscreen` (fully emissive, `"aspect"` default 1.7): `"mode": "broadcast"` = propaganda viewscreen
  (horned one-eyed emblem with rays, glyph headline and ticker, planet crosshair panel, status bars, warning triangles);
  `"mode": "specimen"` = green containment tank with bubbles, caustics and a one-eyed tentacled specimen on feed tubes,
  glare, glyph label, hazard edge. Both are original designs, scanlines and vignette on top.
- Material kind `screen_atlas`: `"left"` / `"right"` sub-materials rendered side by side in one texture (atlas cells
  `"a"` / `"b"`), so two looks cost one draw call. alien_cartoon roles: `screen` = two `screen_ui` layouts (wall
  monitors pick a half with `uv_region`), `bigscreen` = broadcast | specimen.
- Wall openings take `"fill": "screen"` or `"specimen"` (with `"frame": false`): a solid backing box fills the hole
  (collision), the `bigscreen` panel faces the room, red caps at the top corners and a light bar along the sill.
  Both screen roles get a subtle `flicker` effect.

## Stage 25: robot viewscreens, smallest mobile / game files
- `bigscreen` is about robots now: `broadcast` = a riveted robot head (antenna bolts, visor with two glaring red eyes,
  jaw grille) in a ringed target, a cog in a crosshair, a ticker of marching robot heads; `specimen` = a half-built
  robot (open chest with a power core, dangling arms, one eye booting) hung from feed cables in a green assembly tank.
  The sill light bar sits on the front face of the window ledge (it was buried in the ledge before).
- Mobile export: faces covered by one solid, opaque, always-visible box (not cutaway, not moving, not small props) are
  culled (`mobile.cull_hidden`, default true); textures re-encoded as WebP (`EXT_texture_webp`, profile `webp` quality,
  0 = keep JPEG / PNG); untextured outline meshes lose their UVs and are welded; mesh extras and node merge lists
  (`source_objects`) leave the GLB (manifest / pick.json keep them); identical buffer views / accessors are stored once.
- `package.py --game`: minified JSON rounded to 1e-4, editor-only lists omitted (counted under `"omitted"`), no
  `scene_spec.json`. Fixed: `environment.tres` was written empty in every package (opened for writing before reading).

## Stage 26: TV static on the screens
- Effect `tv_static` (category `material_shader`) on the `screen` and `bigscreen` roles: animated snow over the
  picture (cells change `fps` times a second, line jitter), a dark bar rolling down, and every `signal_every` seconds
  the picture breaks through for `signal_len` seconds. Godot: `fx/godot/tv_static.gdshader` set by `apply_effects.gd`
  as a material_override (one ShaderMaterial per screen material; no extra draw calls); the preview runs the same maths.
- Spec `"screens": {"static": 0.85, "signal_every": 6, "signal_len": 1.4}` - `static` is the share of snow over the
  picture (1 = snow only); `0` switches it off and brings back the old CRT `flicker`.

## Stage 27: open lift
- `elevator_arrival` takes `"frame": false`: the car is only its floor disc (hazard-stripe edge, light ring, emblem) -
  no posts, top ring, cross beams, hoist hub or cable. Slime Arena uses it. The shaft above the roof stays.

## Stage 28: corrosion where the liquid meets the walls
- Spec `"corrosion": {"height": 1.2}` (opt-in; also `sink`, `offset`, `tile`): every solid crossing a hazard pool's
  surface is cut there; its near-vertical faces that face open liquid (not pressed against a neighbour) get a strip
  2.1 cm in front, from 15 cm under the surface up to `height` m above it (never above the solid's top).
- All strips are ONE object `Corrosion_Band` (type `band`, mobile group `Corrosion`): one mesh, one material, one draw
  call; no collision, ignored by navigation and the open-body check.
- Material kind `corrosion` (128 px, cut-out: glTF alphaMode MASK, so no transparency sorting): rust-black pits with
  glowing green crust rims, stained metal, drips reaching up, a ragged top edge; denser towards the liquid.
- Fixed: the band texture was upside down (trimesh UVs are bottom-up and flipped on glTF export) - the dense
  corrosion now sits at the liquid line.
- No lights in the slime: bodies whose texture has lit panels (`unlit`, default `["structure"]`) get a plain
  `skirt_material` sleeve 1 cm proud from under the surface to `skirt` m (2.2) above it; base light strips and lamp
  panels (`..._Glow_<n>L/R`, `..._Light_<n>`) that start within `light_clear` m (1.6) of the surface are removed when
  short, or start that high when tall.

## Stage 29: wall textures merge into each other
- Varied walls keep their mix of textures (per segment, and raised plates in other tones), but a plate is now a worn
  panel 1.2 cm off the wall with a ragged, eaten-away outline (`panel` with `"cut": "ragged"`), so its texture
  dissolves into the wall's along an irregular edge instead of stopping at a straight line. `walls.plate_blend: false`
  brings back the old raised box plates. No new materials or textures.
- Objects with `"uv_space": "world"` (varied wall bodies, plates) get planar UVs from world metres instead of their
  own centre, so the same texture's pattern lines up across neighbouring parts; such meshes are never instanced.
- Side-door leaf 2 cm above its frame's bottom (no shared bottom face).

## Stage 30: outlets with a real opening, nothing hung in front of a pour
- `drain` / `spillway` pipes that leave a wall get a mouth (pipe `"mouth": false` turns it off): jambs, sill and lintel
  in that wall's own texture jutting 1.4 m from its face (placed on the face even when the channel starts inside the
  wall), a dark tunnel back (accent atlas `void` cell), a `structure_b` trim and a hazard stripe on the lintel. Visual
  only, no new materials.
- Wall modules (TVs, machines, fans, vents, emblems, side doors) within 3 m of an outlet's fall and below its top + 4 m
  are removed (`generator_notes` lists them).

## Stage 31: nothing hangs from bare ceiling
- `claw`: an overhead crane - an I-beam runway (hazard band on the web) runs wall to wall of its room along world x
  (`rail_yaw` turns it), 4.9 m under the roof (`rail_drop`), hung on rods every ~11 m; claws on the same line share it.
  A trolley rides the rail and the hoist chains hang from it. `"rail": false` (or a fixed `"y"`) = the old direct chain.
- Overhead pipe runs (`pipes` with `"kind": "run"`) under a roof hang on rods with clamps every ~8 m (`"hangers": false`
  turns it off); `vertical` outlet pipes get a feed pipe up into the roof with a roof plate.
- Stage 32: varied-ceiling cage lamps hang in rows from lamp rails (I-beams 3 m under the roof on rods, kept clear of
  crane runways and the lift shaft), never straight from the ceiling panels. `ceiling.pods` scales the count per room
  (Slime Arena: 1.6 in the hall, 0.35 in the Works wing).

## Stage 33: robot arms from the user's reference, glass lamp pods
- `robot_arm`: tapered octagonal base and turret, shoulder / elbow axles with glowing red discs, tapered angular links
  with red light strips on both sides, a spike on the back of the elbow, two sagging hoses, a tapered six-sided wrist
  housing with a red diamond light and side strips, and a three-finger claw (`claw_fingers`: upper segment angled out,
  tapered tip curling in, red inlays). Ceiling `claw`s get the same head (hoist housing + collar + fingers).
- Cage lamp pods: see-through `glass` shell with a glowing core from base to cap.
- Fixes: lights on tapered parts (claw housing, wrist, turret) lie on the faces (`face_light`), link strips are as
  thick as the taper, fingers have a knuckle joint and their inlays sit on the finger faces - no floating pieces.
  Lamp pods use a clear `glass_clear` shell with nothing inside.

## Stage 34: pipes the liquid can pass through, arms clear of everything, corrosion everywhere
- `column`: drums, neck and capital are rings (`hole` 0.8 r, `hole_res` 16) - the glass pipe's bore runs on through
  them up into the roof. Cylinders / frustums take `hole_res` (default 24) for the hole's resolution.
- `robot_arm`: picks the pose closest to `pose` whose links, wrist, claw fingers and hoses keep 0.25 m clear of every
  object already placed (`generator_notes` lists changed poses); pedestals sink 1.2 m below their stated base.
- Corrosion is ON by default (`"corrosion": false` turns it off) and reaches everything in the liquid or standing on
  its surface.
- Column plinths are rings too (the pipe reaches down into the slime). Lamp pods: the glass shell's ends sit 5 cm
  inside base and cap (no flickering lids), the cage is three corner posts outside the glass (no bars through it).

## Stage 35: shaft like the previous level, real wall vents
- `elevator_arrival` roof shaft: the same look as `elevator_shaft` "minimal" (Skyforge): plain structure_b lip, thin glow
  outer ring, two insignia plates (not symmetric) on the roof's underside, short light strips of uneven length near the
  mouth.
- Wall `Vent` module: a framed opening (four frame bars), dark duct behind it (accent atlas `void`), angled louvres
  every ~0.4 m and a status light - no flat panel of wall texture. Same placement as before.

## Stage 36: crates apart, wall fittings for pipes
- Cover crates on a platform keep 0.4 m apart (no crate inside another).
- Pipes leaving a wall (`pipes` on an arena wall, and `run` ends on a wall face) get a fitting: square mounting plate
  with four bolts, a hazard stripe and a red light, plus a flange collar; corner pipes get a thick boot and the collar.
  `"fitting": false` on a pipe turns it off.

## Stage 37: clean fans and vents, real bridge piers, no red caps on screens
- Ceiling fans are placed clear of girders / steps / anything under the roof. A clean-up pass (`clear_fixtures`) removes
  thin fixtures (hangers, cables, clamps, brackets, struts) cutting into a fan or wall vent, and removes a wall Fan /
  Vent module that anything bigger (crane rail, pipe run, gallery) runs through (`generator_notes` lists them).
- Bridge supports (`pier`): flared footing sunk into the floor / liquid, hull-plated column with ribs on both broad
  faces, flared head under the deck, red light near the top - instead of a plain block.
- Wall TVs and window screens lost their red angled corner caps.
- Stage 38: a crane runway whose end would meet a window screen, TV, fan, vent, machine, emblem, gallery or outlet mouth
  on the wall is cut back: to 5 m past the last claw on its line (or 2 m clear of the obstacle), with an end-stop
  block. Runways with nothing in the way still run wall to wall.

## Stage 39: yellow ceiling-fan light
- Ceiling fans glow yellow (role `glow_yellow`, emissive) and cast a soft yellow light: effect `point_light`
  (category `light`): one light per fan, 1.2 m under it, `color`, `energy` (1.0), `range` (16 m; 12 on
  performance). Godot: `OmniLight3D` without shadows (apply_effects.gd); preview: a three.js PointLight. Wall fans stay
  green.

## Stage 40: bottomless lift shaft, dark band round it
- The roof shaft over an `elevator_arrival` fades into pure black above its lit mouth (upside-down accent `void`
  sleeve, wider than the car so it passes inside it); pilasters stop where it begins; no winch.
- A plain dark textured band (`frame`) covers the roof between the shaft mouth and the glow ring (Stage 42 replaced the
  lip and insignia plates with a collar).

## Stage 41: gloomy wall fans, machinery stays on its deck
- Wall fans glow dark and dim (role `glow_dim`: deep purple, weak emission) instead of green; ceiling fans stay yellow.
- `machinery` banks placed `on` a platform leave out any part (vent / unit / tank) that would hang over the deck edge
  (`generator_notes` says which).

## Stage 42: segmented collar round the roof shaft (user reference)
- `elevator_arrival`'s roof shaft drops the hull lip and the two insignia plates; a collar (`structure_b`, shaft radius
  to +2.6 m) rings the mouth instead: 16 seams, four clamp plates (N/E/S/W) with a red light slot and a grille, four dark
  struts on the diagonals, eight small red triangle lights in dark recesses, and four red slots on plates outside that
  cross the glow ring. Visual only (no collision), existing roles; the car's floor emblem stays.

## Stage 43: barrels shooting up the reactor columns
- Every `column` carries a train of slime-green barrels with dark hoops up its bore, exactly 7 m apart (`"barrels": false`
  turns it off). Effect `tube_travel` (category `translate_loop`) moves them all up by `(t * 9 m/s) mod 7 m`, so the train
  looks endless: the lowest barrel starts hidden in the plinth under the glass and the top one leaves inside the capital.
- At rest no barrel face is level with a column face (the train slides a few cm until clear). Visual only; one mobile
  group `Tube_Barrels` for all columns (2 draw calls, ~3.8k triangles).

## Stage 44: no flags on the slime vats
- The slime arena's vats set `"banner": false` (the flat flag on a ten-sided body sank into its corners); the vat module
  default is unchanged for other levels.

## Stage 45: sloped bridges and ramps stand on real piers
- The single support under an elevated `ramp` connection (sloped bridge) is now the Stage 37 `pier` (footing, ribbed
  hull column, flared head, red light) instead of a plain block; its head is tilted to the deck's pitch and sits 6 cm
  inside the deck. The pier stands min(1.2 m, 15 % of the run) toward the high end, clear of the low landing.

## Stage 46: finished-looking sloped bridges and ramps
- Elevated `ramp` connections get hull cladding (`structure_b`) along both deck edges, top 3 cm under the walking
  surface and deep enough to hide the girders (no V-notch where the slope meets a floor), with a red `glow` strip along
  it; hazard-stripe (`stripe`) plates mark the top of the ramp and a flat caution mat lies on the lower floor at its
  foot. All visual only (no collision); landings stay clear.

## Stage 47: free cam starts at the player (preview)
- Switching the browser preview to "free cam" puts the camera 6 m behind and 3 m above the player, looking the same
  way (it used to start wherever the previous orbit camera was - far out in a corner). Respawn re-places it too.

## Stage 48: bubbling vats, no corner pours
- The see-through tubes (vats, reactor columns) fill with rising bubbles instead of the glowing blobs: effect
  `tube_bubbles` (one mesh for the whole level, animated in the vertex shader - `fx/godot/tube_bubbles.gdshader` in Godot,
  the same maths in the preview). Bubbles stream mostly from seven nozzles, speed up, wobble and grow as they rise, fade
  in at the nozzles and pop under the hood; glassy rim + two highlights, drawn before the tinted glass. Count per tube =
  density x height x radius (12..140; ~1,000 in this level at balanced, 0.4x / 1.6x for performance / quality).
  The insides cost ~7k triangles for the 16 vats (mobile level 3.8 MB, ~117k triangles, measured).
- Vat insides: a machined diffuser drum at the bottom (perforated grate, red-lit ring, six tapered nozzles round a centre one)
  and a funnel hood hanging at the top (ribs, vent grate where the bubbles end). Glass objects may carry
  `bubble_range` [from, to] (m above the glass base).
- `Pipe_NE` and `Pipe_SW` (the last corner pours) are gone from the slime arena.

## Stage 49: rippling slime, launched pods in the columns
- `liquid_surface` ripples, procedural in the shader (no textures, no meshes, nothing allocated): rings run out from
  every pour's impact (strong) and from the plinths / pier footings standing in the liquid (gentle), plus random drop
  ripples popping across the surface (off at "performance"). Each ring is a bright crest + a darker trough so it reads
  on the bright slime, and it bends the texture a little. Points come from the level: effect key `ripples`
  ([x, z, amplitude, radius], at most 24 per surface).
- Reactor columns: no bubbles (glass `bubbles: false`); the barrel trains are replaced by ONE pod per column - the
  ceiling lamp-pod model (cap, clear shell, three cage bars, base) full of glowing slime - launched up the bore at
  28 m/s every 2.6-6.2 s, each column with its own period and phase (effect `tube_pods`, category `launch`). It waits
  hidden in the plinth and vanishes into the capital. Own mobile group per column (`<column>_Pod`): +3 draw calls each.

## Stage 50: ceiling ducts stop short of columns and vats
- After everything is placed, a ceiling duct (`<room>Ceil_Duct_<n>`) that would run through a structure standing up
  from below (column - capital included -, vat, tower, machinery) ends 0.6 m before it; the pieces either side stay as
  separate ducts (`..._Duct_<n>b`) when at least 6 m long, each re-hung with a hanger near both ends. Crane rails and
  other hanging things are not obstacles. `generator_notes` lists the trimmed ducts.

## Stage 51: wall fitting on position-placed pipes
- A round / broken outlet pipe placed with "position" whose base sits on an arena or annex wall face (within 0.3 m,
  pointing into the room) now gets the same Stage 36 wall fitting as wall-side pipes (plate, bolts, hazard stripe, red
  light, collar) instead of the plain mount block - e.g. `W_Broken` in the works wing.

## Stage 52: every screen its own, plus an easter egg
- Screens are numbered per role (`screen`, `bigscreen`) and carry the number as a whole-number u shift of their UVs
  (object key `uv_shift`; the texture repeats, so the picture is unchanged). `tv_static` reads it: each screen has its
  own signal timing and length, roll speed, a slight tint, and quick brightness flickers at its own moments.
- Role atlases may be a 2x2 `grid` ([[top-left, top-right], [bottom-left, bottom-right]] - material dicts or
  {"image": repo path}) with cells a-d in the same texture size: the slime arena's TVs cycle three layouts (screen_ui
  seeds 1-3) and its window screens alternate two broadcast and two specimen variants.
- Role key `egg`: {"cell", "screen", "every", "len"} - that one screen now and then shows the atlas cell (here TV #2:
  `references/tv_easter_egg.jpg`, the user's GIR picture, ~4 s every 40 s, breaking through the static).

## Stage 53: no hanging pods in the slime arena
- Both slime-arena ceilings set `"pods": 0`: the glass lamp pods (and the lamp rails that only carried them) are gone.
  The pod model lives on in the reactor columns (Stage 49).

## Stage 54: bare lamp rails
- Ceiling `"lamp_rails": n` places n lamp rails (I-beams on roof hangers) even when `"pods": 0`; with pods it sets the
  rail count instead of pods / 6. The slime arena keeps its rails on their own for now: 4 in the hall, 1 in the works.

## Stage 55: no maintenance scaffolding
- `Maint_Lattice` (the 24 m lattice tower of posts, rings, cross braces, ladder and lift cage in the maintenance zone)
  is removed from the slime arena spec; it was decoration only (no route used it). The `lattice` module stays.

## Stage 56: the factory dug into glowing rock (user reference)
- `rock_face` with `"industrial": true`: pointed spires in front of the slabs (`spires`, 4), slime trickling from pipe
  spouts set into the rock (`spouts` - real pours: streams, splashes, steam and pool ripples; no mount block), metal
  ledges on brackets with red light slits (`ledges`, 3), and glass tube tanks standing in the pool with bubbling slime,
  a red band, a cap and an elbow pipe back into the rock (`tanks`, 2).
- Rock material `veins`: [r, g, b] paints a few long wandering cracks that glow (emissive, kept crisp through the toon
  pass, the rock lit green round them); `vein_width`, `vein_share`. Slime arena role `rock_veined` (256 px).
- Pipes accept `"mount": false` (no mount block when the base is buried).

## Stage 57: catwalk instead of the rock face, warm capsule lights
- Stage 56's industrial rock face is reverted and the slime arena's `Rock_West` rocks are gone (the `rock_face`
  `industrial` / `veins` options stay in the code, unused). In their place: two small pillar landings
  (`West_Landing_N` / `_S`, 4 x 6 m, top 10) and catwalk connections with guardrails - one from the Purification Deck,
  one along the west wall - so the walk is reachable (kept > 5 m from the wall TV so its top is not a jump target).
- Connections (and `walkway` structures) accept `lamp_posts`: n and `lamp_side`: +1 / -1 - warm lamps on posts along
  one edge (hood + `glow_yellow` bulb), each with a soft yellow point light (effect Fan_Lights).
- Ceiling `capsule_role`: the material of the capsule tubes under the roof - the slime arena uses `glow_yellow` (like
  the ceiling fans) instead of green.
- Corrosion band: thin posts (footprint <= 1.5 m) get their strips 4.5 cm out instead of 2.1 cm (their short faces'
  strips twist when chained and came within 5 mm of the post).
- The corrosion band is double-sided from the start (the validated build's camera check saw its back past the catwalk
  legs and had to repair it).

## Stage 58: conduit spine sinks into the slime
- `conduit` `"spine_out": "to" | "from"` (+ `spine_ext`, default 6 m; `spine_drop_y`, default 0.2): the spine pipe over
  the tunnel ribs runs on past that end, out over the slime, meets a corner block and drops straight down into the
  liquid (its bottom under the surface - it vanishes; the corrosion band marks the slime line). The slime arena's
  `Conduit` uses "to" (the north end; the south end has the ramp).

## Stage 59: armoured portal + laser gate into the Works (user reference)
- `blast_door` with `"open": true, "portal": true`: a portal round the doorway drawn from the user's reference -
  pointed armour pillars (back plate, front plate, slanted red light panels, side fin with a light slit, red strip on the
  jamb), a header with angled corners, two recessed panels and an inverted red trapezoid light, a red lamp hanging under
  it, hazard-striped plates low on the wall. Built from the new convex `prism` type (`poly`: [[x, y], ...] extruded
  along z). Proportions scale with the door height; the slime arena's gate is now 12 x 6 m so the portal fits under
  the north gallery (its three struts there are removed: `clear_portals`), and `Pipe_North` is gone (it ran through
  the right pillar; moved it would pour into a vat).
- `"laser_gate": {"id", "beams", "opens_on"}`: seven red laser beams + emitter strips across the doorway (role `laser`,
  flickering; own mobile group). Visual only in the level - navigation sees the doorway open - and level.json `gates`
  (copied to mobile/collision.json) tells the game: a blocker box stands there while closed, `opens_on` names the
  encounter. Top-level spec `encounters` ([{id, waves, enemies_per_wave, spawns, opens, trigger}]) pass straight to
  level.json / collision.json: the slime arena's `Hall_Waves` = 3 waves (4 / 6 / 8 enemies) from the hall's enemy spawns,
  starting with the level; clearing it opens `Gate_Works_Laser`.
- Godot: `apply_mobile.gd` builds the blockers (StaticBody3D, group `laser_gate`) and offers `open_gate(id)` (beams
  stutter out, blocker removed, signal `gate_opened(id)`). Construct Error runs the waves and calls it. The preview has a
  "Gate" button to see it open or closed (the preview never blocks the player).

## Stage 60: conveyor rollers on the pool side
- `conveyor` `"roller_side": +1 | -1` - which local side (x) the end rollers stick out of the bed (default -1, as
  before). The slime arena's `Conv_West` uses +1, so both assembly-line conveyors show their rollers towards the slime.

## Stage 61: working assembly lines
- `conveyor` `"working": {"speed", "spacing", "machine", "stations": [{"arm", "task": "add" | "inspect", "at"}]}`: an
  intake machine over the start of the belt (housing, dark mouth with rubber curtain strips, hazard-striped frame,
  yellow lamp, hopper of glowing slime) and an output machine over its end (red lamp, vent stack with a red ring).
  Identical parcels (11 per line here) ride the belt; effect `assembly_line` slides them by (t * speed) mod spacing, so a
  new parcel pushes out of the intake curtains as the last one disappears into the output (both inside the housings).
- `robot_arm` `"reach": [x, y, z]` turns the arm to that point and solves its pose (two-link IK, elbow up) so the claw
  tips rest there; `"task"` makes the upper arm its own moving group (3 materials). An "add" arm holds a glowing
  canister between its finger tips; an "inspect" arm carries a translucent yellow scan beam (role `scan`).
- Per station, every parcel carries the station's part - a canister set into its lid (add) or yellow approval lights on
  both sides (inspect) - revealed by a world clip plane at the arm: the part appears exactly as its parcel passes under
  the arm, which dips at that moment (angle solved so the canister lands on the lid / the beam reaches it), its held
  canister vanishes at the drop and returns before the next parcel; the scan beam shows only while the arm is down.
- Godot: `apply_effects.gd` (category `assembly`) moves the `<group>__*` nodes and puts
  `fx/godot/assembly_reveal.gdshader` on the parts; the preview does the same with three.js clipping planes. Cost: ~22
  extra draw calls for both lines (moving groups), ~2.7k triangles.

## Stage 62: scarce parcels, parts placed rather than conjured
- The slime arena's lines use `"spacing": 7.0` (4 parcels per line, ~7.35 m apart, one every 7.35 s).
- Parts no longer sweep into view through a clip plane: each part's UVs carry its parcel's number (u shifted by 10 per
  parcel) and the shader shows the whole part at the instant its parcel's centre reaches the arm - the same instant the
  arm's held canister disappears at the bottom of its dip (and the scan beam lands). Reveal data: `s0`, `spacing`,
  `s_arm`, `id_step`; the slide offset is fed in every frame. Dips are slower (1.8 s add, 2.2 s inspect).

## Stage 63: wider walkway, canister bins, real scanners, rust that updates
- The assembly-line conveyors moved out to x = +-4.7 (7.4 m of walkway between them instead of 5.4); the machines are
  narrower so they stay on the deck.
- `robot_arm` "task": "add" + `bin_yaw` (deg): a small bin stands beside the arm, the same reach away, turned bin_yaw about
  its base - ring body on a post down into the slime, glowing rim, hazard band, black floor deep inside (reads
  bottomless) and canisters waiting in it. After each drop the arm turns to the bin, reaches in (canister back in the
  claw at the bottom of that dip) and turns back before the next parcel (effect keys `bin_yaw_deg`, `bin_angle_deg`,
  `turn`, `bin_window`).
- "inspect" arms: a yellow lens under the wrist, the scan beam, and a laser frame round the parcel that sweeps up and
  down twice while it scans (`ring`, `ring_travel`, `sweeps`; scan window 2.6 s).
- Repairs no longer freeze generated objects: `refine.adopt_repairs` records the repaired state in gen_state.json, so the
  next generation rebuilds them (and the repairs run again). The corrosion band had been frozen since an old camera
  repair - so the moved arm pedestals had no rust; 27 such objects were reset. Two generator-level overlaps the repairs
  had been hiding are fixed at the source: ramp / stair junction blocks are 6 cm wider than their deck, wall-pipe
  brackets stand 6 cm proud of the pipes.

## Stage 64: no black slabs on the west crane arms
- Cause: the mobile export stores identical index lists once (trimesh), and the mirrored east / west arms' outline
  shells (`Arm_N_Upper__ink`) have the same triangle list. `glb_tools.slim` welds untextured (ink) primitives; welding
  the east arm rewrote the shared list in place, so the west arm kept its own vertices with the east arm's new
  indices: scrambled triangles, some facing out = dark slabs over the moving arms (preview and Godot alike).
- Fix: `slim` gives a primitive its own accessor + buffer view before rewriting data another primitive still uses;
  originals nobody reads any more are dropped. Measured: all 121 nodes of level_mobile.glb have the same oriented
  triangles before and after `slim`, and each arm's outline matches its level.glb shells exactly.

## Stage 65: every joint of the working arms moves
- Each working arm is skinned to its own skeleton (level.json `skeletons`): turret yaw, shoulder, elbow, wrist pitch,
  claw twist and three fingers. Parts carry `mobile.joint` (rigid) or a joint pair + `blend` line (the hose cables
  bend with the arm). The mobile export welds skinned groups per part only and writes JOINTS_0 / WEIGHTS_0 + the
  skin (`glb_tools.add_skins`); same draw calls as before (121), the turret now turns with the arm.
- The effect's station `rig`: bone names, rest-world axes, IK offsets [shoulder, elbow] that lower the claw straight
  down to the parcel (`dip`) and into the bin (`bin`), and an idle seed. Runtime (apply_effects.gd = viewer.html):
  wrist = -(shoulder + elbow) so the claw always hangs; adders twist the claw a third of a turn as they set a canister
  in, open the fingers to let go and close them on the next canister; scanners twist the head to and fro over the
  parcel and flex their fingers; every arm sways a little at turret, shoulder, elbow and wrist between jobs (damped to
  nothing while placing / picking). Measured in the test: at the dip the held canister moves < 2 cm sideways.

## Stage 66: the arms move like real machines
- No more idle sway or cosine "bobbing": each arm runs a motion program (`pipeline/arm_motion.py`, one cycle per
  parcel) of servo moves with a smootherstep profile (zero speed and acceleration at both ends of every move:
  jerk-limited, nothing bounces), holds that stand dead still, and every joint angle solved by inverse kinematics
  (turret yaw faces the wrist, two-link shoulder / elbow, wrist levels the claw).
- Adders: wait upstream over the belt -> accelerate to belt speed over the incoming parcel (conveyor tracking) ->
  straight down onto it -> set the canister in with a third of a turn of the claw, fingers open -> straight up ->
  brake -> coordinated swing to the bin -> straight down in, fingers close on the next canister -> straight up ->
  swing back upstream and wait. Scanners: ride along with the parcel, the head sweeping 35 deg each way while the
  beam and the laser frame (riding with the parcel too) scan it, then return upstream.
- Belts run at 0.8 m/s so a full adder cycle (7.75 s) fits between parcels; a note warns if a program does not fit.
- The same maths in Python (reference + tests), apply_effects.gd and viewer.html. Measured in tests: the preview's
  joint angles equal the reference to 1e-9; through the exported skeleton the canister sits within 1 cm of the
  moving parcel while it is set in; no joint jumps or velocity jumps at 240 Hz sampling; waiting = no motion at all.

## Stage 67: rigid links - no more stretching
- Cause of the "compressing / uncompressing": the arm parts were all built with one shared `mobile` dict, so the joint
  written last went to every part. In Stage 65/66 that was the hose cable's blend (shoulder -> wrist), so the whole
  upper arm was skinned as a blend between shoulder and wrist and stretched like a piston as the arm moved. Each part
  now gets its own copy: links, discs, wrist, claw and fingers each sit rigidly on their own joint (weight 1).
- The hose cables are gone from the working arms (a cable spanning a moving joint has to stretch); static arms keep them.
- The arms stand 1.2 m further back (x +-8.6) and are larger (adders 1.2, scanners 1.3) so the moves come from big,
  readable shoulder / elbow / turret rotations at a comfortable reach: measured max 92 % of full stretch over the cycle
  (`arm_motion.reach`; spec_to_level notes any arm over 93 %).

## Stage 68: wall fans over the Works gate, running belts
- New structure `wall_fans` (`modules/factory.py`): big fans set into a wall face (group on the face, local +z out of
  it, "yaw"), "fans": [[x, y, radius], ...], a louvred vent under each (`architecture.louvred_vent`, now shared with the
  wall dressing's vent module). Each rotor is its own node and spins (effect `spin`). slime_arena: `Lintel_Fans`, two
  1.7 m fans in the hall-side face of the wall block above Gate_Works (+2 draw calls for the rotors).
- Working conveyors give their belt its own material `belt` (falls back to the grate look); the assembly line effect
  carries `belt: {material, scroll}` and the runtimes move that material's UV offset by scroll * t (Godot
  `uv1_offset`, preview `map.offset` on its own texture object) - the surface runs with the parcels instead of the
  parcels gliding over a still belt. scroll = -axis * speed / tile on world (x, z) UVs; measured in the preview: belt
  pattern and parcel move the same way by the same amount (5 vs 6 px in 0.06 s, top-down; the parcel top is nearer).

## Stage 69: arched slime tunnels through the north wall
- Spec `tunnels`: [{id, x, z: [z_from, z_to], width, crown, floor, liquid}] -> `architecture.bore_tunnels` (after the
  modules, before slime decals / corrosion). Every unrotated box crossing the bore is split at x +- (width / 2 + 1.2);
  boxes reaching from the floor over the crown are refilled with a `round_arch` (opening `width`, round top at
  `crown`, flagged `waterway`: the openings check accepts liquid in it) + a plain box above; boxes in the opening's
  height band are only split; boxes above the crown are untouched. A pool gap inside the bore is closed by stretching
  the nearer pool box (slime_arena: HazardFluid_2 now reaches z -56 - the two pools join through the bores).
- Dressing (visual only): each mouth - 9 voussoirs with a raised keystone (lit inlay), a glowing yellow halo round the
  stones, jambs, impost blocks, pilasters with capitals and lanterns; ribs with a lamp under each crown through the
  bore; the corrosion pass dresses the inner waterline like every other wall.
- slime_arena: Tunnel_West (x -28, under window Op1) and Tunnel_East (x 28, under Op3), 6.6 m wide, crown 4.95 m,
  9 m long (wall + hall walkway base). The walkway's floor / trim / walkable area are unchanged (measured: same
  walkable entry, same reachable area 9620 m2); the arena-side dressing stays under its trim (top 5.85 m).

## Stage 70: omit list, big domed tank in the Works pool
- Spec `omit`: names / fnmatch patterns of generated objects to leave out (children go too; a note lists patterns
  that matched nothing). slime_arena drops the red light strip of Works_Wall_East_03's plain stretch and the small red
  lamp beside its banner.
- `Tank_Slime_East`: the domed barrel tank (same model as Tank_North / Tank_South), 7 m across and 11 m tall,
  standing in the Works pool in front of that wall (corroded at the waterline like everything else in the slime).

## Stage 71: twin domed tanks with ductwork to the ceiling
- `tank` structures take `duct`: {"to": ceiling underside y, "radius", "flange_every"} -> group `<id>_Ductwork`: a
  collar seated in the dome, a round duct (pipe material, like the ceiling ducts) from the crown 30 cm into the
  ceiling, flange rings every 2.6 m (`_Duct_Rib_<k>`), a boot 2 cm into the slab and four hangers.
- slime_arena: `Tank_Slime_East_2` (7 x 11 m) beside `Tank_Slime_East` in the Works pool; both ducted up to the
  Works ceiling slab (26.5 m).

## Stage 72: the crusher - jump across, don't get flattened
- New structure `crusher` (`modules/factory.py`): a hydraulic column out of the pool (flared foot, ribs, brace) to a
  square pad (`top`, `pad` m, hazard-striped rim, side lamps; walkable), a ram housing hung from the ceiling
  (`ceiling` = underside y; mount plate, ribs, red warning lamps in group `<id>_Warn`) and the ram (press head with
  striped sides + rod, mobile group `<id>_Ram`, rest gap `travel` m over the pad).
- Effect `crusher` (same timing in apply_effects.gd and viewer.html): per `period` s - rest, `warn` s of blinking
  lamps, a 0.22 s accelerating slam, 0.45 s pressed, a 1.2 s eased climb back. Kill zone = the pad's footprint up to
  2 m above it (level.json / collision.json `crushers[].kill`); it is deadly while the head is lower than 1.8 m over
  the pad (Godot: an Area3D in the `hazard_group`, its shape enabled only then; preview: respawn + "Crushed!").
- slime_arena: the W_Cat_Pipes catwalk is gone; `Crusher_A` stands between Assembly_Line (7 m) and Pipe_Junction_A
  (9 m): pad top 7.8 m (the deck's trim lip is 6.67 m: a 1.13 m jump up, then 1.2 m up to the junction - the nav
  check finds both jumps both ways), every 4.5 s, 1.9 s of safe time per cycle before the warning.

## Stage 73: purifiers spaced out, green down to the deck
- `vat` takes `base` (plinth height, default 3 m); a lower plinth hands its height to the glass (same overall height).
- slime_arena: Purifier_1 / Purifier_2 moved apart (centres 7.3 m, plinths 2.8 m clear) and given a 0.8 m collar - the
  green glass with its bubbles now starts 1.7 m over the deck instead of a 3 m dark plinth.

## Stage 74: background tank towers reach their bases, none overlap
- `backdrop.factory_interior` towers: the dark base stands from the slime sea to 6 m over it, but the first glowing
  section started at y 6 - an 8 m gap (the tubes floated over their bases). A glowing section + band now fill it, so
  the green runs down onto the base. Towers that would overlap an earlier one are pushed straight away from it (or to
  its other side if that spot is not free). Both changes draw no extra random numbers: the rest of the backdrop
  (decks, gantries, pillars, pipes, lamps) keeps its layout. slime_arena: the overlapping pair east of the Works
  (bases 1.8 m into each other) now stands 3.5 m apart.

## Stage 75: room to move on Pipe_Junction_A
- The crusher records a landing on every deck within a jump of its pad (cover crates keep out of it).
- Pipe_Junction_A: Valve_A (machine unit + tank) pushed into the corner along the north edge; the platform's cover crate
  replaced by one `crates` crate tucked into the far (south-east) corner; the deck is open from the crusher landing to
  the catwalk to Pipe_Junction_B (nothing within 1 m of that line), the crate is there to jump on.

## Stage 76: the pipe leaves through the window; no dome on the junction
- W_Run_North no longer stops at a plate in window Op1 of the Works' west wall: it runs out through the opening
  (y 16: between the sill at 13.5 and the transom at 19; z -112: between the opening edge and the first mullion),
  turns down outside the building and ends in the background slime sea (y -9), below the window line - out of view.
  Pipe runs no longer hang rods outside the arena / annex footprints (no roof there).
- Valve_A_Tank (the domed barrel on Pipe_Junction_A) is omitted (spec `omit`).

## Stage 77: exit hallway, raised bigscreen
- Structure `exit_hall` {id, position (on the wall's room face, floor y), yaw (local +z into the room), wall (thickness, 4),
  length (14), width (6), height (7), target}: an arched doorway is CUT through the wall (`ctx.cuts` ->
  `architecture.cut_doorways`: y-turned boxes crossing it are split beside / under / over it, small dressing in it is
  removed) and framed by a round arch + the tunnel-mouth dressing (`architecture.arch_dressing`: voussoirs, lit
  keystone, glowing halo, jambs, imposts, pilasters, lanterns). Behind it a short floored hallway fades to pure black
  like the elevator shafts: "void"-region fade panels on the floor, walls and ceiling (wall colour at the door end ->
  black at the far end) and a black end wall; ribs with lamps in the lit part only. Walking into the dark end is the
  `level_exit` trigger. Panels take `cut: "rect"` (plain rectangle with its own UVs) where the material cuts panels.
- Objects may set `bevel: false` (no bevel whatever the material says).
- slime_arena: `Exit_Hall` replaces the old Exit_Door (-> level1_part3); the Works' east bigscreen opening sits 2 m
  higher (sill 16) so the screen clears the wall decals.

## Stage 78: conduit arches removed, its pipe into the ceiling
- slime_arena: the `Conduit` arches over Conduit_Walk are gone; their spine is now the pipe run `W_Conduit_Pipe` at the
  same height (y 15.6), hung from the ceiling, rising straight up into the roof slab at both ends (nothing drops into
  the slime). Doorway cuts take an optional `floor` y: floor decks reaching the wall are not split by the cut.

## Stage 79: walk check on every connector, shaft ramp, stale pieces dropped
- `pipeline/traverse_check.py` (run by checks.py, report kinds `traverse_*`, output `checks/traverse.json`): walks every
  connector (ramp, stairs, bridge, catwalk) with the player capsule in 0.1 m steps, up AND down, on
  `mobile/collision.glb`: blocked (edge / lip above step height), steep (> max_slope_deg for 0.2 m), fall (gap), head
  (headroom), scrape (side contact). Centre lane problems are errors, edge lanes (hugging the rail) warnings.
  Measured on slime_arena: all 25 connectors pass both ways (PLACEHOLDER player values from gameplay.json).
- slime_arena: `W_Stairs_Shaft` (between the maintenance towers) is a ramp (35 deg). Elevated ramps that start ON the
  lower floor put their girders under the open span only (none inside the floor / in its landing).
- Regeneration merge: a generated object the generator no longer makes, changed only by an automatic repair
  (`autofix`), is dropped instead of kept as a hand edit (stale banners left by older wall layouts - incl. the one
  beside the Works bigscreen - are gone).

## Stage 80: pads rising out of the slime, control terminal, gated exit
- Structure `rising_pads` {id, position, from / to ([x, z], the two floor edges), y (pad tops), count (10), pad_size (2.8),
  zigzag (1.2), steps (height offsets), liquid (surface y), trigger ([x, y, z]), trigger_radius, stagger, rise_s}:
  stepping-stone pads (hex column, octagonal deck cap, glowing rim, a slime surge disc at the surface). ALL pads are
  one skinned mesh per material (skeleton `L.skeletons[id]`: one bone per pad + one per surge disc) - the memory and
  draw calls of a single prop. They start under the liquid; a player entering the trigger sphere makes them surge up
  one after another (effect `emerge`, data `L.risers`: same timing in apply_effects.gd and viewer.html), each pad's
  collider is enabled once it is up. collision.glb / the checks see the raised pads.
- Structure `control_terminal` {id, position, yaw (front = local +z), activates [gate ids], radius}: console with a
  monitor (own screen id), button, beacon; `L.terminals` -> collision.json; apply_mobile.gd `activate_terminal(id)`
  opens its gates (signal `terminal_activated`). The preview uses it when the player walks up to it.
- `exit_hall` takes `laser_gate` {id, beams, opens_on} (beams across the arch, closed at start).
- Skin weights are stored as normalized bytes (4 B / vertex instead of 16; glTF-valid) - every skinned mesh.
- slime_arena: the long west catwalk is gone; `Pads_West` rise from the Works pool between West_Landing_N and
  West_Landing_S (gaps <= 2.6 m, steps <= 0.6 m), `Works_Terminal` at West_Landing_S opens `Exit_Hall_Laser`.

## Stage 81: easier pad route
- `rising_pads` spaces pads with EQUAL gaps (between pads and to both floors) instead of evenly spaced centres.
- slime_arena `Pads_West`: 11 pads, 3.4 m across, all at y 10, zig-zag 0.7 m: every hop is ~1.4 m edge to edge
  (floors -> first / last pad 1.2 m) - was up to ~2.7 m with 0.6 m height steps.

## Stage 82: turbine fan under the Works bigscreen
- Structure `turbine_fan` {id, position (wall face, floor y), yaw (local +z into the room), diameter (5.2), depth (1.4),
  length / spread (wind cone), push (m/s), lift (m/s^2 while airborne), ramp / blast / calm (s), phase, rpm, blades}:
  hazard-framed plate, deep housing with clamps and a solid plinth, red furnace glow, broad rotor (own node), guard bars;
  wall dressing in its footprint is cleared. `L.winds` / effect `wind` (apply_effects.gd `_wind`, viewer.html): the
  blast cycles (spin-up, blast, spin-down, calm); in the cone a CharacterBody3D is moved along the wind faster than it
  walks and lifted while airborne (a jump / double jump only carries it further out); streak particles while it blows.
- slime_arena `Turbine_East`: under the east bigscreen over Conduit_Walk (z -125.5), 18 m cone, 9 m/s, 3 s blasts and
  2.5 s calms - time the dash past it to the exit. (A preview-only fan another session had put in the main arena's
  south wall is replaced by this pipeline one.)
- Mobile: skinned untextured primitives (ink shells of arms / pads) drop their unused UVs.

## Stage 83: ducts stop short of crane runways
- `clear_ducts`: a crane runway beam crossing within 5 m of a ceiling duct's end shortens the duct to stop 1.2 m
  before it (mid-span crossings stay). slime_arena: Works_Ceil_Duct_2 no longer runs into CraneRail_06 (and the
  arena's Ceil_Duct_1 ends 1.2 m before CraneRail_02).

## Stage 84: duct ends finish at a beam
- `clear_ducts`: a ceiling duct end sticking out 0.3 - 3.5 m past the last ceiling beam it passes under is cut back to
  end at that beam (no short stub hanging in the air). slime_arena: Works_Ceil_Duct_1 (-1.7 m) and the arena's
  Ceil_Duct_1 / 2 / 3 ends (-2.7 / -1.7 / -2.4 m).

## Stage 85: turbine = mouth of an endless duct; blows until the pads are crossed
- `turbine_fan`: the wall ("wall" m) is cut behind it and lined with a `sleeve12` void panel (wall colour at the mouth
  -> pure black): the fan reads as the end of a huge endless duct. Plain dark steel frame + corner plates instead of
  the hazard stripes and back plate; no red furnace glow (two small red warning lamps stay).
- `stop_at` [x, y, z] (+ `stop_radius`, `spin_down`): full force until a player enters that sphere, then it spins down
  for good (apply_effects.gd also has `stop_wind(id)`). slime_arena: Turbine_East stops when a player reaches
  West_Landing_S (the rising pads crossed) - until then the walkway past the screen is blown clear.
- Panel cut `sleeve<n>`: n-sided sleeve; `fan_rotor` `detail: "low"`: coarser blades for big fast rotors (memory).

## Stage 86: exit doorway stands out
- `arch_dressing(look=...)`: stone / pilaster material, voussoir depth, halo width. The exit doorway uses machinery-panel
  stones, jambs and pilasters, a dark metal frame and a 0.24 m halo - in the wall's own hull plating the stones read as
  a see-through outline. Jambs keep 2 cm off the frame's faces (no flicker). Red guide strips along the hall walls
  replace the floor-edge strips; the doorway hazard mat and the turbine's red lamps are gone (mobile budget).

## Stage 87: round turbine, sculpted terminal
- `turbine_fan`: no wall cut, frame or corner plates - just the round housing (lined inside with the `sleeve12` void
  fade, black at the back: the end of an endless duct), clamps from the wall to the rim and a narrow pedestal.
- `control_terminal`: one sculpted body - side profile (pedestal tapering forward, sloped desk with a nose, a screen
  tower leaning in) as three convex machinery-panel prisms over the full width; screen set into the tower, glowing edge
  lines, lit hand plate in the desk slope, a light bar crown, an octagonal floor plate with a glowing rim.

## Stage 88: domed vat tops, invisible window barriers
- Shape `dome` (faceted spherical cap, `sections`, 3 rings). `vat` tops: a dark `frame` rim under a dome (no striped
  trim lid seen from above) - every vat, purifier and processing tower.
- Every plain arena window (`sill`, no `fill`) gets an invisible `boundary` collider filling the opening
  (`<wall>_Op<k>_Barrier`, in collision.json); the preview's player collides with level.json `boundary` objects.

## Stage 89: rising shotgun platform
- Structure `rising_platform` (`position`, `y` deck top, `diameter`, `liquid`, `trigger` [x, y, z], `trigger_radius`,
  `rise_s`, `pickup` {id, item, radius}, `drip_count`, `strands`): one round platform on the `emerge` rig (one bone + a
  surge ring) - 16-sided deck, a heavy lip with a glowing band, a rounded bowl underneath on a column, a pedestal with a
  lit top in the middle, slime drips (accent atlas `drip`) on the lip's flats and goo strands pouring into the pool.
  Its riser pad lists `drips` (rim points: falling drops once it is up) and `pickup`. level.json / collision.json
  `pickups`: [{id, item, center, radius, riser}].
- `Shotgun_Platform` (8.4 m) with `Shotgun_Pickup` (shotgun) over its pedestal - placed in Stage 90 (below). The preview drops goo and shows a yellow marker
  where the item goes (the marker is preview-only).
- Mobile budget: small wall / ceiling fan rotors use `detail: "low"` (lighter blades and hub).

## Stage 90: conveyor -> shotgun platform -> crusher -> Pipe_Junction_A
- `Shotgun_Platform` rises at the south end of Assembly_Line (deck 7.5 m, 1.8 m jump off the conveyor platform's
  edge) when the player walks to the end of it (trigger [0, 7, -102], r 6).
- `Crusher_A` moved to [-5.2, -121] (pad 8 m, 1.6 m from the platform), hanging from the roof slab (ceiling 26.5)
  clear of the W_Run_High pipe and the ceiling conduits; `Pipe_Junction_A` moved to [-13.6, -124.5] (1.8 m hop
  west of the pad, > 5 m from the platform: the crusher can't be skipped); its catwalk to Junction B follows.
- The pedestal's base plate is visual only (12 cm, no collider): not a narrow ledge for the nav check.

## Stage 91: the platform's goo drains away, red band set back
- `rising_platform`: the drips and strands hang on their own bones (`<id>_GD`, `<id>_GS`, children of the platform
  bone); riser pad `goo` {drips, strands, hold, fade}: `hold` s (4) after the platform is up the goo drains away over
  `fade` s (2.5, smoothstep) - drips shrink up off the lip while sliding 0.6 m down, strands fall into the pool (shrink
  to their bottom) and thin out; the falling drops stop (preview: they fade). Spec `goo_hold`, `goo_fade`.
- The glowing band runs round the deck edge above the lip (diameter D + 0.06, inside the lip's D + 0.36): it no longer
  sticks out in front of the slime.

## Stage 92: GIR in cryostasis (external models), plain materials
- Object type `model` (`file`: a parts GLB, `part`: its mesh name; height = size[1]) and structure `specimen`
  (`model`, `parts` {part: material role}, `height`, `position` = feet, `yaw`, `amp`, `period`, `sway`): a model
  floating in a tank; its parts are one mobile group `<id>_Float` the `bob` effect drifts (up / down + slow sway round
  its middle; apply_effects.gd and the preview). Visual only, `intentional: ["floating"]`; the shell checks skip `model`.
- `pipeline/model_asset.py`: source GLB -> static parts GLB (rest pose, feet at 0, unit height, parts grouped by source
  material, decimated per part). For a skinned source bake the pose first (the skin is ignored).
- `Gir_Specimen` in the middle of Core_Vat (3.6 m, red eyes): `levels/slime_arena/assets/gir_parts.glb` (~3.7k tris,
  credits in `assets/CREDITS.md`).
- Material roles with `"plain": true`: a flat colour (+ emissive), no textures - the mobile slim then drops their UVs
  and welds the vertices.
- Mobile budget: ceiling conduit trays every other one (same random draws); GLB accessor min / max written as the
  shortest decimal of the float32 value (lossless).
- Stage 92b: GIR's lights are red like his eyes (parts body / dark / eye; teal joints, antenna and chest panel on the
  eye material), no tongue; model_asset.py decimates each source piece on its own ("keep": pieces this small stay as
  they are, the rest share the budget by surface area, "agg" 4) - no more melted chest panel or torn shells.

## Stage 93: GIR schematic monitor
- `control_terminal` options: `screen` (a material role whose whole texture fills the screen - no TV static),
  `interactive: false` (display only, no use area), `cables_to` [x, z] (two cables along the floor from its back).
- Material roles can ask for a soft `flicker` {rate, amount} (flicker effect on that material).
- `Gir_Monitor`: a small console 3 m in front of Core_Vat, screen facing the ramp arrival with GIR floating behind it;
  role `schematic` = `references/gir_schematic.png` - wireframe vector views of GIR (three-quarter, front, side, a
  head close-up), dimension lines, readout bars, a trace and alien glyphs (no human text), rendered from the GIR model.
- Mobile budget: ceiling conduit trays every fourth one.
- Stage 94: `Gir_Monitor` is built onto Core_Vat - its back flush with a flat of the 12-sided base (yaw -15, still
  facing the ramp arrival); no floor cables.

## Stage 95: background drone swarm
- `flyby_ships` effect options: `designs` (ship meshes to use; new `drone` - the reference drone, ~270 triangles: pink
  body, yellow eye disc on a black rim, yellow / pink wing blades, antennas, a spike, a side gun), `accent` (colour for
  glow flag 2), `routes` - groups of `lanes` [[x0, z0, x1, z1], ...] (near-straight patrols both ways, `spread`, fading in
  / out at the ends, `recede` m) or `spots` [[x, z, r], ...] (orbited for good: `loop`), each with count / height /
  speed / gap / size. Ships carry cx / cz / loop / recede; the preview and apply_effects.gd share the formula.
- `Drone_Swarm` (spec effects.extra): 28 drones at balanced (performance ~6, quality ~60) patrolling between the outer
  walls and the factory hall (west / east lanes, beyond the north and south ends) and circling 7 spots outside the
  windows - one MultiMesh, unshaded vertex colours, nothing in the level GLB.
- Stage 96: the swarm is far away and duller - lanes and orbit spots out by the factory hall's walls (|x| 128-145,
  z -300..-310 / 130-140: ~75-90 m beyond the windows), drones 2-3.4 m, muted colours (glow [0.42, 0.48, 0.14],
  accent [0.46, 0.13, 0.3]).

## Stage 97: Assembly Ascent (Construct Error map 3)
- `levels/assembly_ascent` from the level 3 concept (`references/concept_level3.png`): one 100 x 130 m purple hall
  over green slime. Route: entrance doorway (west wall, out of the black hallway from Toxic Works) -> Start_Deck (gear
  emblem) -> Yard_Bridge ramp chopped by two saw arms -> Robot_Ring (robots, crates, laser gate Yard_Laser opens when
  Yard_Waves is cleared) -> 7 striped truss pillars with the spiked press on the 4th step -> Belt_Landing -> two
  conveyor ramps running downhill over spike pits -> Upper_Deck (Deck_Waves) -> stairs -> Exit_Deck -> exit hallway
  (Exit_Laser opens on Deck_Waves) -> `level2_part1`. Campaign: level 1, part 3 of 3, previous `slime_arena`.
- New structures (pipeline/modules/assembly.py):
  - `saw_arm`: pedestal in the slime, a yellow arm hinged at `pivot_height` about a horizontal axis along the walkway
    (`axis_yaw`), a spinning `saw_blade` (`blade` m) whose centre is over `aim` at `height` at angle 0; it chops
    `amp` degrees each way every `period` s (`phase`, `rpm`). level.json `saws`; effect `saw`.
  - `pillar_path`: `points` [[x, z, top], ...], `pillar_size`: square caps with yellow / black striped bands on
    cross-braced truss legs.
  - `belt_ramp`: `foot` / `head` [x, y, z], `width`, `speed` (negative: runs downhill, against the climb), `spacing`
    (sliding chevrons), `pit` / `pit_len` (spike pit in front of the foot: static kill box). level.json `belts`,
    `kills`; effect `belt`. The deck is a connector with `approach: jump_foot` (the walk check starts on the belt).
  - `laser_gate`: free-standing posts + beams (`width`, `height`, `gate_id`, `opens_on`).
  - `sign`: `cell` grin / exit / arrow / gear from the `signs` atlas (`references/signs_atlas.png`, drawn by
    `references/make_signs.py`); `mount` wall / hanging (`chain_to`) / floor (a decal).
- `crusher` `spikes: true` (`spike_len`): a spiked head; `travel` is shortened so the tips reach the pad.
- `exit_hall` `entrance: true` (`comes_from`): the way in - no exit trigger, level.json `entrances` gets a doorway
  spawn.
- Look: roles `stripe` and `trim` are yellow / black chevrons (striped rims), `rail` pink, `arm_yellow`, plain
  `blade` / `spike`, `signs` (screen atlas, no TV static). Mobile GLB ~1.3 MB.

## Stage 98: the spinner deck (Assembly Ascent)
- Structure `spinner` (on an octagonal platform, position y = deck top; `radius`, `rpm`, `arms` [deg], `bar_y`,
  `bar_half`, `ball`, `pads`, `bridge`, `ramp_yaw`): a central tower (base with a glowing ring, a glowing core in a glass
  shell, a cap with four pipes curling out and down) and a rotor of hazard-striped arms at shin height ending in spiked
  balls (`spike_ball` shape). The bars can be jumped, the balls must be dodged. Four hovering pads with pink thrusters
  on the diagonals, each on a grate catwalk; lamp posts round the rim. level.json `sweepers`; effect `sweeper`.
- `Spinner_Deck` (22 m octagon, deck 7.5 m) east of Start_Deck, reached by `Spinner_Ramp`. The control terminal
  `Spinner_Terminal` on the far (north-east) pad opens `Yard_Laser`: the player crosses the spinner before the yard
  gate unlocks. Yard_Waves now starts when the player enters the yard and gates nothing.

## Stage 99: saw slots through the yard ramp
- `saw_arm` cuts a slot (`slot` m, 0.3) through any walkway it chops across: the blade's plane splits the walkway's
  long boxes (deck, girders, side cladding, light strips) and the blade swings through the opening instead of the
  deck. The near piece keeps the name and `end_a`, the far piece (`<name>_b`) takes `end_b` and the support resting
  under it, so the connection checks still see the real ends. 0.3 m is narrower than the player: walked over.
- Stage 100: the slots are 0.9 m (jumped, timing the blade) and the yellow / black caution stripes sit on both lips of
  each opening instead of at the bridge's ends (`<deck>_SlotEdge_*`; the slotted walkway's `_Threshold_*` are removed).
  traverse_check treats a saw slot as a jump (level.json `saws[].slot`): the walk keeps its height across it.

## Stage 101: jointed saw arms
- `saw_arm` is three moving links - upper arm (`<id>_Arm`), forearm + elbow (`<id>_Fore`), wrist hub + blade
  (`<id>_Blade`) - each pivoting about the hinge axis at its own joint (shoulder, elbow, wrist): joint k turns its link
  and every later one by `amp_k sin(2 pi (t + phase) / period - lag_k)`; `amp` (shoulder, 38), `elbow_amp` (0.7 amp),
  `wrist_amp` (0.55 amp), `elbow_lag` (0.9), `wrist_lag` (1.7) - the outer joints follow through, so the arm whips
  instead of swinging stiff. All hinges are parallel, so the blade stays in its slot's plane. level.json
  `saws[].joints`. The yard saws use amp 34.

## Stage 102: ceiling-mounted saw arms
- `saw_arm` hangs from the ceiling (`ceiling`: the underside above its mount; `shoulder_height`, `side` of the walkway,
  `mount_offset`, `bend`): a ceiling plate and a three-part drop column with striped bands and a glowing ring carry
  the shoulder housing between yoke cheeks; the upper arm and forearm carry hydraulic pistons on both sides; the
  wrist holds a motor, a bracket and arbor, and a curved guard with a striped lip over the blade. The blade is its own
  spin group (`saws[].spin`): disc, flange, glowing rings, six bolts and a hex nut, all concentric - the motor and
  guard ride the wrist and do not spin. Joints: `<id>_Arm` (shoulder), `<id>_Fore` (elbow), `<id>_Wrist`. Each
  moving link keeps to 2-3 materials. The yard saws mount under the ceiling steps (32.36 / 31.83 m), amp 30.

## Stage 103: the spinner's ceiling press
- `spinner` `press` (`ceiling`, `period`, `slam`, `hold`, `rise`, `spin_up`, `spin_down`, `turns`, `warn`, `phase`, `shake`):
  a giant telescoping hydraulic press hangs from the ceiling over the tower - plate, octagonal crown (glowing ring,
  hazard band), barrel with gusset braces and hydraulic lines, a middle stage (half the stroke) and an inner stage
  carrying the head (tapered octagon, hazard skirt, four sleeves on four guide columns, warning lamps, a striker with a
  glowing ring). The tower gets a lower cap with a hazard rim and a red strike plate; its pipes leave the cap's sides.
- Each `period`: the head slams down in `slam` s onto the strike plate, holds `hold` s, rises over `rise` s; the rotor
  spins up over `spin_up` s from the impact to its peak, then coasts to a stop over `spin_down` s from the release - a
  whole number of `turns` per cycle, so it always stops in the same pose - and stays still until the next slam
  (`still` s: the gap to cross). The head's glow blinks for `warn` s before each slam; the camera shakes on impact
  within `shake` m. level.json `sweepers[].drive`; `assembly.press_profile()` is the reference the runtimes copy.
- Assembly Ascent: period 9.5 s, peak 64 rpm, still 3.75 s (18.7 m at walking speed: ramp -> pad 8 m, pad -> pad 14.9 m).

## Stage 104: concept maces, painted press, synced steam
- Spinner arms are round hazard-striped poles out of sockets in the hub; each ends in a flanged coupling into a mace
  (shapes `mace` - gunmetal ball with eleven tapered spikes, none near the pole - and `mace_tips`, the glowing tips),
  with a band and a glowing seam round it. The mace sits on the pole's axis (`ball_y` = `bar_y` = 0.72, `ball` 1.36:
  bar top 0.94 m - jumpable; mace 0.04-1.40 m - not). Material role `mace` (gunmetal). `post_r` puts the rim lamp
  posts out on the deck's corners, clear of the maces' sweep.
- The press's rings (plate rim, crown band, head skirt) are worn yellow paint (`arm_yellow`) instead of chevrons; the
  skirt no longer forms the head's underside.
- Effect `steam_burst`: one-shot puffs from several vents, fired when the cycle time u = (t + phase) mod period crosses
  each `sync.at` (one particle system per effect). The spinner adds `<id>_ImpactSteam` (eight vents round the
  pressed head, at the impact and 0.5 s later) and `<id>_ReleaseSteam` (four vents under the gland as the press lets go).

## Stage 105: scraped spinner deck, steam jets
- `spinner` `floor` + `floor_material`: the named platform's `_Floor` takes that role. Material type `scrape_rings`
  (`tile_m` = the deck's width, `rings` [[r_in, r_out, strength], ...] m, `bare`): a plain deck scored by concentric
  scrape arcs (bright bare metal and ~30 % dark gouges) over a soft polished band per ring, centred on the deck's
  axis (a cylinder top's UVs are local metres / tile_m from its axis). Assembly Ascent: `deck_scraped`, heaviest wear
  at 8.55-10.25 m under the mace heads.
- Effect `steam_jet`: `jets` [[pos, dir], ...] - fast narrow streams out of nozzles (`speed`, `spread` 6 deg), slowed by
  `damping` m/s^2 so they billow, emitted over `emit_time` s when the cycle crosses each `sync.at`. The press has
  four gland nozzles (fire on impact and release), four nozzles on the head (impact) and four crown vents (release);
  replaces the Stage 104 `steam_burst` puffs on the spinner.

## Stage 106: wound pole stripes, connected bridge rails
- Shape `pole`: a round pole like `cylinder` with its own wrap-around UVs (u = length / `uv_len` m, v once round, seam
  underneath). Material type `hazard_wrap` (`turns`, `dark`, `wear`): diagonal hazard bands that wind round a pole
  and join up across the seam, a dark bevel line between bands, chips and grime underneath. The spinner's arms use it
  (`pole_material`: `pole_stripe`) instead of the planar-projected chevrons.
- The spinner's pad bridges: the side rails run from the deck's edge (`deck_apothem`: the octagon's flat on that
  bearing) to the pad's facing flat, with a post at each end (`_BridgePost0/1_L/R`).

## Stage 108: corner overlook, lift pads
- `spinner` `lift_pad` {`pad`, `top`, `duration`, `wait`, `call_radius`}: that hover pad becomes a lift - its parts ride
  one mobile group (`<id>_Pad_<k>_Lift`, objects flagged `lift`: no static colliders exported; the runtimes carry the
  deck collider). Standing on it `wait` s sends it to the other end (smoothstep over `duration` s); a call zone at
  either end (the bridge / the gantry) brings it when empty. level.json + collision.json `lifts`; effect `lift`;
  gameplay.py links the floors at its two stops (`links` [{bottom, top}], kind "lift", both ways). The pads are
  turned 22.5 deg so octagon flats face the bridges and the four bearings.
- Structure `overlook`: a corner balcony (`rect` [x0, z0, x1, z1] against two walls, `top`) on `columns` (footing,
  hazard band, glowing collar under the girders) and wall `braces`, railings (top rail 1.25 m: above a jump) with a
  gap for the `gantry` {`lift`, `width`, `supports`, `call_radius`}: a grate catwalk from the deck to where the lift
  pad stops at the top, with a call post and a hazard threshold at its end; coin-op `viewers` [[x, z, yaw]].
- Assembly Ascent: the overlook fills the north-east corner at 15.5 m (8 m above the spinner deck); pad 1 lifts to it.
- viewer.html test hooks: `window.__teleport(x, y, z)` (feet position) and `window.__feet()`.

## Stage 109: rising battle arena
- Structure `rising_arena` (the "emerge" rig of `rising_pads`: one bone per platform + one per surge ring; runtimes
  already in viewer.html / apply_effects.gd): a big octagonal deck (`center`, `diameter`, `top`) on a column and bowl
  with a glowing band and rim, barricades for cover (`cover` [[dx, dz, yaw], ...]), and `satellites`
  [[bearing, diameter], ...] against its flats, each with a hazard-banded pylon and a glowing crown. They surge up in
  order (`stagger`, `rise_s`) when a player comes within `trigger_radius` of `trigger`; each platform sinks deep
  enough that its tallest part is under the liquid before the rise. Walkable "<id>_Deck" for encounters.
- `overlook` `open_edges` ["N"]: no railing on that edge. Assembly Ascent: the overlook's north edge is open; walking
  to it raises the Arena (15 m deck + 3 platforms, same height, docked against it); encounter `Arena_Waves` (3 waves,
  enemy spawn `enemy_arena` on the deck) starts when the player steps onto `Arena_Deck`.

## Stage 110: square, goofy arena platforms
- `rising_arena` platforms are square (box column, rectangular tapered bowl and band, box cap and rim): a `deck_size`
  m deck and `satellites` [[bearing, size, slide], ...] against its sides; nothing stands on them yet.
- `style` "goofy" (default): every platform gets a personality (assembly.GOOFS: peek time, wiggle, sway) and rises by
  `assembly.goofy_pose` - emerges until its top peeks out, looks around (wiggles about its vertical axis), ducks,
  pops up past its height, then squashes wide, jiggles, bobs and sways into place (bone position + rotation + xz
  scale; viewer.html and apply_effects.gd `goofy_pose` copy it); colliders go live near the end of the pop.

## Stage 111: symmetric gladiator floor
- `rising_arena` `grid` {`n`, `tile`, `gap`, `ring_delay`, `accent`}: instead of a deck + satellites, an n x n grid of
  equal square tiles with even seams (their glowing rims show in the seams). Each tile rises after its ring's delay
  (Chebyshev ring from the centre: centre, inner ring, outer ring; +0.12 s on odd-parity tiles) - riser pads carry
  `delay` (runtimes use it instead of index x stagger). Personalities by ring and parity (symmetric under quarter
  turns and mirrors), sway radial. `accent`: the centre and corner tiles are hull-plated (a symmetric floor pattern).
- Assembly Ascent: 5 x 5 tiles of 4 m, 0.2 m seams (20.8 m across), docked against the overlook's open edge.

## Stage 112: round supports, creeping rust
- Arena tiles stand on round (12-sided) columns. Goofy risers get a corrosion sleeve at the slime line (`rust`,
  `rust_height` 1.8 m, `rust_delay`, `rust_grow`, `rust_tile`): its own bone, a child of the tile's, scaled up from the
  slime `rust_delay` s after the tile starts to settle, over `rust_grow` s (`assembly.rust_grow`; viewer.html /
  apply_effects.gd copy it) - the green rust creeps up the column. Riser pads carry `rust` {bone, delay, grow}.
- Shape `pole` `uv_mode` "band": u wraps round it in whole tiles of `uv_len` m, v runs bottom-up over its height -
  the corrosion band texture wrapped onto a cylinder.

## Stage 117: screens on the overlook
- `overlook` `move_units` [wall unit names]: their TV parts (Body, Screen, Arm, Cable) leave the walls; `screens`
  [[x, z, yaw, width], ...]: the same moulded TV (tv_casing body, screen glass with its own picture slot) on a
  two-legged stand on the deck (feet, lamps, hazard-capped crossbeam), raised `screen_lift` (2.3 m) so heads clear it,
  turned to face the arena. Assembly Ascent: the East M12 and South M01 wall TVs now stand on the overlook.
- Stage 118: `screens` (angled stands) replaced by `wall_screens` [[x, z, yaw, width], ...]: built into the wall at
  (x, z) on its face, facing straight out (yaw = the wall's outward bearing) - the TV flush in a heavy machine surround
  with a glowing inner trim, a hazard ledge, a header with status lamps, speaker columns with glow strips and conduits
  up the wall; parts placed by their back face (boxes are centred in depth, tv_body starts at its back).

## Stage 119: jetpack screen with a big red button
- Structure `jet_screen` (position = its centre, `size`, `cell`): the grin screen on a jetpack - back plate, frame,
  twin thrusters with hazard bands, flaring nozzles and flickering flames, fins - bobbing in the air (no chains). When
  a player reaches `trigger_area` (a walkable name, e.g. "Arena_Deck") it flies to `arrive` [x, z] over
  `arrive_floor` (facing `arrive_yaw`): a double take, a swooping bezier flight with a barrel roll and a wobble, an
  overshoot that springs back; then a drawer slides out of its belly with a BIG RED BUTTON at `button_height` (1.35 m)
  over the floor. The button is a control terminal (`<id>_Button`, `requires`: the screen - live only once it has
  arrived) opening `activates`; used, it presses in, the screen spins and jets home. level.json / collision.json
  `jets`; effect `jet`; `assembly.jet_pose` is the reference (viewer.html, apply_effects.gd copy it). Never solid.
- Assembly Ascent: Sign_Grin_Big became Jet_Screen; the Spinner_Terminal is gone - the yard's laser gate opens from the
  jet screen's button on the rising arena (still reached through the spinner, via the lift pad and overlook).
- viewer.html: opening a gate also takes its beams out of the solid set (invisible meshes still stop rays).

## Stage 120: wall module overrides
- `arena.walls.module_overrides` {"<wall>_M<nn>": "fan" | "vent" | "plain"}: that slot of the varied wall dressing is
  built as usual (so the seeded random stream - every later slot - is unchanged), then replaced: a big wall fan
  (`override_fan_radius`, default 3 m, the same height for every override fan; its rotor spins), a tall louvred vent
  (`override_vent_height`), or a plain light strip. Assembly Ascent: South M03 / M05 (banners) -> fans, M04 (sealed
  door) -> vent.
- Stage 121: `jet_screen` `arrive_pitch` (deg, tilted down at the players; blended in while it settles and out on the
  way home) and `slide` (drawer reach; > 1.9 m adds telescoping rails into the garage). Assembly Ascent: it arrives off
  the arena's south-west corner (over the slime, facing into the arena, pitched 15 deg), the drawer reaching 2.8 m in
  over the corner tile with the button 2.3 m up; nothing of it comes within 1 m of the arena floor at any time.

## Stage 122: cut-out decals
- Material type `image_decal` (`image` RGBA, `cutout`, `glow`): colour from the image, its alpha cut out. `sign`
  (mount floor) `decal_material`: the decal uses that material instead of the signs atlas cell. Assembly Ascent: the
  grinning gear on the start deck (`gear_decal`, references/gear_decal.png from make_signs.py) has no background tile.

## Stage 123: floating pads
- `spinner` `float_pads` {`amp`, `period`, `tilt`, `yaw`}: the hover pads float like the jet screen - each bobs
  (amp, its own period and phase), sways (yaw) and tilts (tilt, about its deck centre) and its jet flickers. The plain
  pads are ONE skinned rig (`<id>_FloatRig`: a bone per pad + a flame bone each; level.json / collision.json
  `floaters`, effect `floater`); the lift pad bobs on top of its travel (its lift record carries the same fields).
  Their parts are flagged `floater` / `lift`: no static colliders - apply_effects.gd moves an AnimatableBody3D deck
  collider with each pad. viewer.html refreshes the rig's ray bounds every frame, so the pads stay solid.
- Stage 124: with `float_pads` the bridges (and their rails) stop `gap` (0.15 m) short of each pad's facing flat
  instead of tucking under it, and the overlook gantry leaves the same gap for a floating lift pad, so nothing pokes
  through a bobbing / swaying pad (checked over a whole cycle, the lift docked at both ends); a 0.15 m step stays easy.
- Stage 125: a spiked `crusher` (`spikes: true`) now has sockets in its pad: the pad's top 0.3 m is split into
  `<id>_PadTop_NN` pieces leaving a 0.64 m square hole (dark `<id>_Socket_NN` floor) under every tooth, and `travel`
  is the full drop (head lands on the pad, teeth sink into the holes). `spike_holes: false` keeps the old solid pad
  (travel shortened so the tips stop on it). Godot plays the same crusher data (untested in Godot).
- Stage 126: `arena.ceiling.dome` `{"at": [x, z], "radius", "rise", "ribs", "rings", "collar", "shafts", "shaft_tilt"}`
  (roles `dome_glass`, `dome_sky`, `sunbeam`): a big glass dome anywhere in the roof. The slab becomes a square with a
  round hole (`Ceiling_Slab`) plus four strips (`Ceiling_Slab_W/E/N/S`); over the hole a curb ring with a glowing trim,
  an open glass shell (shape `dome_shell`, double-sided), meridian ribs + latitude rings and a hub, and behind it a
  larger glowing shell (soft yellow sky). Faint slanted light shafts (own mobile group `Sunbeams`) run down to the
  floor and effect `Dome_Light` (point lights, the fan-light yellow) lights the hall under it. The varied ceiling
  dressing keeps clear of the dome (rails stop either side, no cables / pods / fans across it). Visual only.
- Stage 127: the dome shows a real sky: clear glass (`dome_glass` alpha 0.09) and behind it a sky shell mapped flat
  from below (`dome_shell` `"uv": "planar"`, material kind `sky_dome`: blue zenith, golden rim, warm-lit tileable clouds,
  sun glow; `sky_margin` / `sky_height` keep it under the background's roof). The light shafts are open `beam_cone`
  tubes with a `beam_fade` alpha ramp (`fade_in`, `fade_out` [start, end] along the shaft): they fade in from nothing
  below the roof, so their start never shows. Blended materials with an alpha map now embed it (RGBA). The glass has
  no collider (anything can be flown through it later).
- Stage 128: dome `"glazed": false` leaves the frame open (no glass shell: fully clear) and `"light_color"` sets the
  `Dome_Light` colour; Assembly Ascent now has a purple dusk sky (`sky_dome` `sun_color`), lilac light shafts and lilac
  lights under the dome, all matching.
- Stage 129: the dome is a skylight onto the level's REAL sky: `"sky_shell": false` drops the painted sky shell,
  `environment.indoor.skylight` (set automatically for a dome) renders the sky panorama at `sky_width` (4096) instead of
  the 512 px ambient-only one of roofed levels (sharp clouds), and a `factory_interior` background layer takes
  `"roof_hole": [x0, z0, x1, z1]` (shell + lights parts) to open its roof above the dome. Shafts / lights tinted to the
  sky's magenta-purple.
- Stage 130: fuller god rays - `"haze"` (radius fractions, default [0.94, 0.68, 0.42]) nested soft cones under the dome
  (role `sunbeam_haze`), `"shafts"` (10) parallel rays whose tops sit in the gaps between the ribs, all leaning one
  light direction; `beam_fade` `"streaks"` / `"streak_amount"` give rays within each beam; a `pool_fade` disc
  (`Dome_Pool`, role `light_pool`, faint rib spokes) where the light lands on the liquid; effects `Dome_Motes` (dust
  drifting in the light, the light colour) and `Dome_Breath_*` (pulse_light: the beams breathe slowly).
- Stage 131: Assembly Ascent uses `"shafts": 0` - only the soft haze volume, pool and motes (the separate ray tubes read as thick columns).
- Stage 132: `saw_arm` `"hub_material"` (role, default `saw_hub`): the spinning blade hub (flange + nut) no longer uses the machine panel (its white light slots spun round); Assembly Ascent: plain dark metal.
- Stage 133: `pillar_path` `"float": {"amp", "period", "tilt", "yaw"}` turns the stepping pillars into floating
  platforms: no truss legs; under each striped deck a tapered hull, a glowing band, a thruster and a flickering flame,
  all on one skinned float rig (level.json `floaters`, same runtime as the spinner's hover pads). Square decks carry
  `deck_size` / `deck_yaw` so Godot gives them a box collider (apply_effects.gd `_floater`).
- Stage 134: `saw_arm` `"arm_offset"` (-1.0 m along the hinge axis): the whole arm runs behind the blade's plane and
  the wrist pivot is the blade's centre (motor housing on its axle, a back strut up to the guard hood) - the blade no
  longer hangs from a joint above its rim. Assembly Ascent: the robot ring's red ring marking is the grinning gear
  decal (`Yard_Emblem`, like `Gear_Emblem`).
- Stage 135: structure kind `showcase` (`deck`, `stage` platform ids, `wall_z`, `dais_at`, `dais_r`, `pits`
  [[x0, z0, x1, z1], ...]): a Construct Error showcase from the user's concept image - a round dais ringed with hazard
  stripes and pink light segments with the mascot logo painted on it, ramps up to a raised stage, a specimen tank
  (glass, glowing green liquid, the mascot's silhouette, lit cap, pipes into the wall), yellow railings, and on the wall
  the CONSTRUCT ERROR_ banner, X banners, logo monitors and pink light bars (atlas `ce_signs`, art from
  `references/make_showcase_art.py`), slime pits with grates at the plaza front (kill boxes). Its lights come from
  `ctx.extra_lights` (point_light effects). Assembly Ascent: in the north-west pool, a bridge from the robot ring.
- Stage 136: `saw_arm` `"mirror"` (default: `"side": -1`): the saw is its partner's mirror image - its blade spins
  the other way (negative `rpm` in level.json `saws`) and is flipped so its hooked teeth face the other way. Either way
  the tooth tips now lead the spin (on both saws they trailed before).
- Stage 137: `saw_arm` - the two rings on each blade face (`_BladeGlow_L/R`) use the hub's plain material too (the
  `glow` texture's bright stripe spun round and read lopsided); Assembly Ascent `saw_hub` is near-black. `showcase`
  `"rim_material"` (default `structure_b`: the dais rim lost its hazard stripes) and `"logo_material"`: Assembly Ascent
  paints the mini boss's chest face (X eyes, frown; `references/make_showcase_art.py` `frown_face`) on the dais.
- Stage 138: `showcase` `"overflow": true` (`"bridge_x"`: the pits' sides facing it stay dry): each pit brims over -
  slime 6 cm above the striped rims (no grate), a glowing roll of slime over the spill edges, and `stream` curtains
  (rect sheets, arcing out) pouring off the front, the outer side and the corner into the pool. They join `ctx.pours`
  (effects Pour_Flow / Pour_Splash / Pour_Steam) and `flows_into` the pool; the pit tops churn (`<pit>_Slime_Surface`,
  `_Bubbles`) and a green light glows over each.
- Stage 139: the pits spill off the FRONT only, as a waterfall: a thick curtain (`<pit>_FrontFall`) under a faster,
  brighter see-through veil (`_FrontVeil`, role `fall_veil`, its own flow effect `Pit_Veil_Flow`), a glowing roll over
  the lip, a soft `pool_fade` splash pool where it lands (`_SplashPool`), a row of splash bursts + spray along its
  foot (`Pit_Splash` / `Pit_Spray`) and a green glow there. geometry_check: a pour landing on a non-colliding overlay
  (glow / splash disc) no longer counts as landing on a floor.
- Stage 140 (user concept image): with `"overflow"` each pit is a closed pump tank - a solid block (its top 2 cm under
  the plaza: walkable, no kill box), two front corner pillars with droplet emblems (atlas cell `drop`), grilles and
  hazard trim, a pink light bar on yellow brackets over a slot in the front, the waterfall (curtain + veil) pouring out
  of that slot over a glowing channel, two pink pumps on top (`pump_material`, droplet emblem, a fan grille on the side)
  fed by glowing arch pipes, glowing corner pipes over the front edge down the pillars, a pink strip on the outer side.
  New closed shape `pipe_path` (a tube along a 2D path with rounded bends). Assembly Ascent: the two pits are mirror
  images (8.6 m wide each, 4.6 m either side of the bridge).
- Stage 141: `showcase` dais - the pink light segments became a solid steel ring (role `ring_material`, default
  `lift_ring`: a wide collar, a bevelled band, 24 bolt heads, four guide clamps with amber lamps) round a dark
  shaft gap (`seam_material`): it frames the platform that will become the boss lift. The stage ramps' hazard boards are
  replaced by railings (posts + top / mid rails) that follow the ramp slope.
- Stage 142 (concept): the pump-tank pipes are glass tubing - `pipe_path` `"part"` (`all` / `straight` / `bend`,
  `"sleeve"`) and per-corner UVs (v = arc length / `"tile"`): a glowing core (material kind `bubble_flow`: streaks +
  wrapping bubbles, 128 px) scrolled along the pipe by effect `Pipe_Bubbles` (liquid_flow with a given `flow_uv`), a
  glass sleeve (`glass_clear`) on the straight runs and plain steel elbows (`lift_ring`) on the bends.
- Stage 143: material kind `turned_plate` - one machined steel disc (lathe rings, anisotropic sheen, polished wear,
  grime and a darker band at the rim, scratches, a faint magenta oil sheen; `tile_m` = the disc's diameter on a
  cylinder top so it maps once, no tiling). `showcase` `"dais_material"`: Assembly Ascent's dais is `dais_plate`.
- Stage 144: `arena.ceiling.hatches` `[{"id", "at": [x, z], "radius", "collar", "height", "car"}]` (with a dome): round
  lift shafts through the roof - each cuts its holed square out of the roof strip it lies in, and `roof_shaft` adds a
  stepped steel rim (hazard band, amber warning lamps), the shaft tube, four guide rails on the diagonals, a cap and
  (`"car"`) the lift car parked at the top (plate, amber light ring underneath, clamps). Ceiling dressing over a
  shaft is removed afterwards (whole beams / ducts / rails), so the layout elsewhere is unchanged. Assembly Ascent:
  `BossShaft` (r 10 m) right over the showcase dais - where the boss lift will come down.
- Stage 145: structure kinds `duct_fans` (`length`, `fans`, `radius`, `fan_y`, `duct_top`, `rpm`: massive spinning
  wall fans deep in square duct housings with hazard lips and amber lamps, ribbed ducts rising into the wall with
  louvred vents, vent banks under each fan and a vent stack between) and `wall_monitor` (`width`, `cell`: the wall
  modules' TV as a placeable piece). Assembly Ascent: `West_DuctFans` replaces the west wall's two monitors (slots
  M08-M11 overridden `plain`); `Deck_Monitor_L/R` hang either side of the grin sign over the upper deck.
- Stage 146: the showcase pump tanks mirror each other about `bridge_x` (pipes / side fans flipped on the far tank);
  `crates` `"mirror": true` mirrors a stack (pair with yaw -> -yaw). Assembly Ascent: the showcase (plaza, stage, pits,
  boss shaft) moved 3 m west onto the bridge's line (x = -30), so the bridge runs straight in and both sides match.
- Stage 147: `arena.ceiling.extra_fans` `[[x, z, r], ...]`: more yellow ceiling fans at given spots (added without
  random draws, so the rest of the dressing is unchanged; pick spots clear of beams / lamps). `fan_unit` `glow` (wall
  fans' light role) and `duct_fans` `"glow"`, `"rays"` (`ray_length`, `ray_spread`, `ray_material`: a soft fading
  `beam_cone` of light blowing out of each fan, plus a point light in front). Assembly Ascent: 4 extra ceiling fans;
  the west duct fans glow `glow_yellow` with `fan_rays` light rays.
- Stage 148: material kind `monitor_back` (`w`, `h`, `mount`; `tile_m` = the box width so it maps once): a moulded
  monitor back - shell gradient + grain, bevel, raised inner panel, slotted vents, screws, a mount plate, a serial
  sticker, a cable port with a pink LED (drawn mirrored: seen from behind). `jet_screen` `back_material`,
  `bezel_material`, `pack_material`, `thruster_material`. Assembly Ascent: `monitor_back`, plain `monitor_bezel` bezel
  and jetpack box, `lift_ring` thrusters (were the tiled machine panel).
- Stage 149: structure kind `slime_tunnel` (`width`, `height`, `depth`, `wall`, `veils`, `end`, `dark`): an arched
  tunnel through an arena wall - the wall is cut with `ctx.cuts` (split round it; the rest of the wall and its dressing
  unchanged), a round-arch portal (`waterway`) with a hazard band and lamps, ribbed lining, a slime channel flowing
  out (effect `Tunnel_Flow`) and pouring into the pool, black alpha veils (`tunnel_dark`) stacked down it and a void
  back wall so it fades to pitch black, a kill box on the channel and a green glow at the mouth. Assembly Ascent:
  `East_SlimeTunnel` under the east wall's machine unit.
- Stage 150: smooth tunnel darkness - `slime_tunnel` `"veils": []` with `"wall_fade"` / `"roof_fade"` (material kind
  `fade_ramp`: brightness ramps along one UV axis, tile = the lining length) and `"liquid_fade"` (one black `beam_fade`
  panel over the slime, clear at the mouth, opaque at the back) - no stepped bands; `"ribs"` count; the pour starts
  inside the channel, flush with it. glb_tools.restore_images now matches images by RGBA (an all-black alpha fade was
  swapped for a black RGB image and lost its alpha in the mobile GLB).
- Stage 151: Assembly Ascent gets three Toxic Works pod transport tubes (`column` structures `Pod_Tube_1..3`: glass
  sections, banded drums, capitals into the roof, capsule pods launched up the bore - effect `Tube_Pods`) in the slime
  strip by the east wall; the east wall monitor there (`OuterWall_East_M03`) is overridden `plain`. Ceiling lamp-rail
  hangers now sink 3 cm into the rail (an embedded contact the support check always finds).
- Stage 152: `showcase` `"specimen": {"asset", "trigger_radius", "fade", "float"}` puts an animated character in the
  specimen tank instead of the painted silhouette: level.json `characters` (asset / preview / texture paths, position =
  the vat + the asset's `vat.offset`, clips idle / alert, trigger, float), effect type `character`, collision.json
  `characters`; the package copies the GLB to `characters/`. The asset is built by `pipeline/specimen.py`
  (`python3 pipeline/specimen.py <source.glb> <out_prefix>`): Assembly Ascent's cyber girl
  (`assets/characters/source/cyber_girl_source.glb` -> `assets/characters/specimen/cyber_girl.*`) - hair split into
  its own primitive on two 5-bone chains + Head, body / hair decimated (30.5k -> 18k tris), FloatRoot + WireAnchor +
  three cables, clips `panic` (6 s, palms on the glass) and `bang` (2 s, hammer fists), authored with FK + two-bone IK
  against the vat glass and checked every frame (inside the glass; elbow / knee / wrist / pronation / head-yaw ranges:
  tests/test_stage152.py). Runtimes: viewer.html `charAnim`, apply_effects.gd `_characters` (untested in Godot).
- Stage 153: the tunnel's pour starts 1 cm over the channel's surface (its start face looks into the tunnel) and the
  `liquid_fade` overlay runs on behind the back wall, fading clear again (`liquid_fade_span`): both its edges are clear, so
  the wrapping texture no longer bleeds a dark line across the slime at the mouth.
- Stage 154: `column` `"band_material"` (role, default `trim`): Assembly Ascent's pod tubes use `tube_band` (Toxic Works' plum `trim_light` with a red light strip) instead of this level's yellow hazard `trim`.
- Stage 155: the `spinner` tower (concept art): a foot ringed with red slits, glowing rings set into the deck
  (`<id>_DeckRing_1/2`, holed cylinders, no collision), two solid glass chambers (`<id>_Glass_1/2`) each holding two
  plasma layers (`pole`, `uv_mode` band, the same `plasma_tiles` round each), a hazard-striped clamp collar with four
  bracket arms (red strips) riding four piston rods, an armoured crown with alternating red / `glow_green` lamps and a
  yellow rim under the strike plate (top still T + 6). Material type `plasma_arc` (RGBA, tileable both ways: a dark-red
  swirl and forking lightning winding round; `bolts`). With a `press`: `drive.stages` gains `<id>_Clamp` (`clamp_drop`,
  default 0.22 m: pressed, the collar sits on `Band_2`) and `drive.plasma` / `plasma_tiles` / `plasma_rise`: the runtimes scroll the plasma's UV
  round with the rotor angle and up with time, and scale its emission with the ram (pressed fraction + a flash decaying
  after the impact). Options `plasma_material`, `lamp_green`, `plasma_tiles` (2), `plasma_rise` (0.35).
- Stage 157: the spinner's plasma is deep red (`smoke` > 1: a denser swirl, so it still reads as plasma when the texture
  minifies) with four bolts and a `halo`; each chamber gets a white-hot electrode (`spinner_plasma_core`, surging with
  the plasma) and a bolts-only `spinner_arcs` layer (`plasma_arc` `smoke` 0) that crackles for 1.6 s after every slam -
  shown with a decaying, flickering alpha, its UV jumping 24 times a second (`drive.arcs`). `drive.sparks` (chamber
  centres) -> effect `<id>_Sparks` (synced spark bursts at the impact and 0.18 / 0.42 / 0.8 s after it);
  `drive.light`: a red light low on the tower that flashes with the arcs (dark otherwise: lit at rest it washed the
  chambers out). The viewer's module script is checked with `node --check` (tests/test_stage155.py).
- Stage 191 (scene_rave experiment): art_style `scene_rave` (styles.py preset: neon roles, near-white sun, toon + outline render). Texture kernels `neon_checker` (accent / grout / cells / tile_glow), `zebra`, `leopard` (accent / spot), `psy_spiral`, `sticker_wall` (tileable die-cut sticker collage, `words`), `holo`, `rainbow_trail`, `glitch_screen`, `neon_text`; `screen_atlas` grids may be 3 x 3. Shapes `sticker3d` (`icon` heart / star / bolt / wing / diamond2d), `gem`, `ribbon` (open strip along `path`, UV u along). Platform style `scene` (`side`, `material`, `edge`). Structures (modules/scene.py) `dj_stage`, `float_decor`, `butterflies`, `kandi_rail`, `ribbons`, `skull_statue`, `studded_column`, `glitch_tv`. Effect `swing` (group turns about axis through pivot: spin * t + amp sin; bob; an optional `pre` hinge swing first) in viewer.html + apply_effects.gd. Role name `ink` is reserved for outline shells.
- Stage 192 (scene_utopia, a Roblox world): platform style `deck` (slab on posts you can walk under, `rails` "nesw"). Structures (modules/utopia.py) `cliff_plateau`, `edge_rail`, `scene_mansion`, `boba_cafe` (Station_<id> / ServePoint / Station_Bin / OrderBoard_N), `queue_lane` (QueueSpot_NN, NPCSpawn, NPCExit), `scene_lounge` (Unlock_<id>_* decorations), `utopia_terrace`, `island_garden`, `cliff_waterfall`, `fantasy_valley`, `stair_flight`. Shape `ball` (ellipsoid). Objects may carry `roblox_text` {text, color, font} (a SurfaceGui label on export). `pipeline/export_roblox.py <level>` writes `roblox/<name>.rbxlx` (+ scripts from `roblox/src`, Rojo layout); settings in `levels/<name>/roblox.json` (materials per role, lighting incl. `technology`, streaming, void_y). See levels/scene_utopia/ROBLOX_IMPORT.md.
- Stage 190: `belt_ramp` `"mechanical": true` - a link belt (material type `belt_links`, its `tile_m` = cleat spacing * cos(pitch)), yellow cleats running under steel comb plates at both ends (their wrap hidden), drum sprockets on the `outer` (+1 / -1) side turned by the belt (`rollers`: sign * travel / radius), a drive motor, steel side channels. Belt travel p accumulates speed * k; `stops_on` {"type": "boss_defeated"}: k eases to 0 over `stop_time` once the game calls `boss_defeated()` (apply_effects.gd; the preview's Boss button). The level's belts run at 15 m/s (faster than a sprint up them).
- Stage 189: `pillar_path` `float.sink` {hold, sink, under, rise, under_by, liquid}: a player standing on a floating deck loads it (`assembly.sink_step`; stepping off drains it 2x); at `hold` s it gives way - shudders, thruster sputters and dies, sinks (`sink_profile` x pad `sink_depth`) until the deck is `under_by` m under the slime, stays `under` s, rises back with the thruster relit. FX (viewer + apply_effects.gd): steam as the nozzle hits / leaves the slime, ring splash as the deck goes under / surfaces, the slime boils over it, drips off the rim. Godot: an Area3D on each pad body detects the player.
- Stage 188: `gear` `"part"`: `"machined"` (toothed rim, hub, ribs, bolts, crank) / `"cast"` (recessed web disc) - two objects in two tones spinning together (`cog_machined` counter-tinted against the hall's pink light, `cog_steel` dark cast iron); the rim's inner circle has one vertex per tooth (ear-clipped faces). Showcase `"logo_monitors": false` drops the mascot monitors (atlas cell `screen` blanked).
- Stage 187: the cog towers work a pump - `gear` `"crank"` [radius, world angle rad, length] adds a crank pin (+ washer) to the gear mesh; a Scotch-yoke crosshead (mobile group `<id>_Yoke`, `bob` effect with sway 0: d = rc sin(w t + phi0), keyed to the cog's spin) in guide rails drives a piston through a glass pump barrel; `Cog_Pump_Steam` (steam_jet at bottom dead centre) and `Cog_Pump_Glow` (pulse_light on `pump_glow`) fire with each stroke. The viewer's `spin` is now absolute (rest * turn(rpm t)) so time-keyed linkages stay in step. `atmosphere.ambient_count` overrides the ambient particle count.
- Stage 186: `pod_export` pods ride ONE path per tube (`pod_path` effect + skeleton kind `pod_path`, one bone per pod; `factory.pod_pose`: up `rise`, a quarter bend of `radius` toward +x, then +x) through a GLASS `pipe_elbow` (`"open": true`); first pod appears in the roof collar, the last vanishes inside the tower; `pod_spacing` (9), `speed` (8). New material type `drum_plate` (role `tube_drum`): one plated drum per `pole` face (`uv_mode` band) - flanged bolted lips, riveted seam, louvred panel, one red status lamp, ID plate - on every transport tube's band drums (`band` / `band_material` / reactor `tube_band`); `pole` `"open": true` = a sleeve (the hall columns' hollow drums).
- Stage 185 (superseded by 186: glass bend, one pod path): `pod_export` risers bend into the runs through a drum-clad `pipe_elbow` (bend radius 2 x drum radius + 0.3; opaque inlet / outlet drums). The pod lines move by `fmod(t v, spacing)`, so the LAST pod vanishes one spacing past its start: the riser pods (`riser_pods` of them) vanish in the inlet drum, the run pods start in the outlet drum and vanish 1.4 m inside the transfer tower.
- Stage 184: `gear` `"spokes"` (> 0: a toothed rim on spokes from a thick hub with hex bolt heads; `rim`, `hub`, `spoke_w`, `bolts`) - one mesh, spins as one. The cog towers: spoked gunmetal cogs (`cog_steel`, plain), bearing housings, axle end nuts, a riveted steel frame round the plate, cooling fins and a glowing pressure gauge on the gearbox.
- Stage 183: `pod_export` in the hall tubes' own look (user): "tubes" [[x, z, radius]]; the same tube (glass sections between banded drums, red lights - `_tube_run`) climbs out of a roof collar to a drum-clad elbow housing and runs east on the pipe bridge to the transfer tower; the hall's capsule pods (base, glass shell, slime, cap) ride the two lines (`spacing` 6, `run_spacing` fitted so the last pod ends inside the tower).
- Stage 182: `style.ramp_thresholds` (default true) / a connection's `"thresholds"`: false leaves the hazard-stripe mats off the ramps' ends (Assembly Ascent: off).
- Stage 181: shape `gear` (spur gear: `teeth`, `depth`, `phase`, spun about local y). `showcase` `cog_towers`: the X
  banners become gear trains - three steel cogs (16 / 11 / 8 teeth, module 0.2) meshing up the wall, phased so teeth
  interlock and spun at the tooth ratios (level `spin` -> Fan_Spin), black axles with yellow caps (`cog_paint`, plain),
  a black backplate, a gearbox under the big cog with a drive pipe down into the stage. The sign atlas blanks its unused
  cells. glb_tools.slim: welded untextured primitives now mark their dropped UVs unused (they stayed in the file: the
  level mobile GLB lost ~157 KB of dead data).
- Stage 180: goofy `rising_arena` risers get `splash` (level.json risers[].splash + pads[].splash = [surfacing tk, launch tk], from goofy_pose): a ring of glossy slime droplets bursts from the liquid round each platform as it breaks the surface and again as it launches, then drips rain off its rim for a few seconds as it climbs. viewer.html (one points pool) / apply_effects.gd `_riser_splash` (a one-shot ring + a drip emitter per pad; untested in Godot). `"splash": false` turns it off.
- Stage 179: connections take `"max_slope"` (deg, default 35): a gentler ramp is longer, starting further back on the lower floor. Assembly Ascent's Exit_Stairs is now a 24 deg ramp (was stairs; its old right-lane lip warning is gone).
- Stage 178: the showcase scan redrawn for legibility (twice the type size, bolder; wires from a simplified copy of her
  mesh plus bright part outlines; no scanlines) and split (`showcase` `scan_split`): two panels side by side, the picture's
  halves stacked in one `screen_atlas` (cells l / r) - twice the pixels across. `mobile.hd_textures` {material prefix: px
  or [px, webp quality]}: those textures keep more pixels in the mobile export (glb_tools.downscale_images `hd`; slim
  reads the per-image `webp_q`). `screen_atlas` `blank`: unused atlas cells go flat black (ce_signs' old banner: -10 KB).
- Stage 177: `boss_lift` `car_d` (car diameter; a boss car's clamps tuck under its deck) and `emblem` / `emblem_size` (a decal on its deck, riding down with it). Assembly Ascent: the 17.6 m car drops into the dais's steel ring, its deck flush where the dais top was (land_y 6.63 -> deck 7.33), the cog face (`gear_decal`) on it.
- Stage 176: `column` with pods: a black core (`<id>_Abyss`, role `void`) fills the plinth's bore to 3.95 m (over the first glass section's bottom face, 5 cm under the rim); the pod waits inside it (`tube_pod` `rest_top` 3.55) and rises out of the dark. Material options `ao_mul` (0: no ambient / reflections) and `rough_min`; Assembly Ascent's `void` uses both (a black that stays black).
- Stage 175: structure `pod_export` ({"tubes": [[x, z], ...], "riser_pods", "spacing", "run_spacing", "to_x", "bridges",
  "speed"}): the pod tubes carry on outside over the hall roof - a glass riser out of a roof collar to a junction box,
  a run east on a pipe bridge (trestles to the roof / the outer factory's floor) to a transfer tower; one-part glowing
  pods stream up and along (`claw_lines` entries with an "axis" -> assembly_line effects `<id>_Up_Run` / `<id>_East_Run`),
  every line starting and ending inside an opaque box. All `cutaway` (own mobile groups). Seen through the glass dome.
  Mobile budget: the level GLB is now ~3997 KB of 4000 - the next visual addition needs a trimming pass first.
- Stage 174: `clear_ducts` - a ceiling duct never runs through a rail: crane runways crossing mid-span, lamp rails and ceiling beams hanging into it now split it like a standing column does (each piece stops 1.2 m short; pieces under 6 m go). Assembly Ascent's two long ducts become four runs between the rails.
- Stage 173: the boss lift. A roof `hatches` entry with `"boss_lift"` {`land_y` (car slab bottom when down), `trigger_area`
  (a walkable), `delay`, `warn`, `duration`, `shake`} gives the parked car its own mobile group and a level.json
  `boss_lifts` record (also in mobile/collision.json): the first time a player enters the trigger (or the game calls
  `start_boss_lift(id)`) it waits, flashes its amber lamps, descends `travel` m (smoothstep) and stays down; its deck
  (`deck_y`) is a floor; anyone under it is shoved out past its rim; camera shake on landing; Godot signal
  `boss_lift_landed(id, boss_spawn)` - spawn the mini boss there. Assembly Ascent: BossShaft comes 34 m down onto the
  showcase dais, its clamp arms docking on the floor ring's clamps (land_y 8.04, deck 1.44 m over the dais).
- Stage 172: Assembly Ascent's Yard_Gate moved in to x -22.5 and 11 m wide: both pylon feet sit flush inside the round deck's edge (the deck curves away behind them, so there is no way round); the security gate has no floor strips.
- Stage 171: `laser_gate` `"style": "security"` (the user's concept): armoured pylons (foot with red lamps, tower with an
  X-braced panel, hazard bands, laser warning plates, red strips, vents, cap with a flashing `beacon_red` dome), a header
  carrying the RESTRICTED AREA / LASER SECURITY GATE sign on both faces (`gate_atlas`: pipeline/make_gate_art.py ->
  references/laser_gate_atlas.png, cells "sign" / "warn"), a top light box, black cables over the top and down the
  sides, an emitter node per beam, red floor strips; `laser_gate.beam_dia`. `screen_pulses` entries may be dicts
  ({material, speed, amount}). Assembly Ascent's Yard_Gate: 9.2 m wide (its pylons stand on the round deck), 9 beams.
- Stage 170: jet screens fly a collision-free show. After every structure exists, `assembly.plan_jets` builds a voxel
  occupancy grid of the level (0.5 m, 3-D prefix sums; moving things as their swept volumes - the claw lane, risers
  below their stored pose, lifts over their travel, the spinner's rotor disc, press stages over their stroke, saw arms
  grown) and tests the screen's rotated box (thrusters, flames, open drawer) at every sample of home / fly / wait / press
  / back. A colliding arrival moves to the nearest clear spot round the trigger deck's edge (button over the deck); the
  flight's `ctrl1/2` and the return's new `back1/2` (runtimes: viewer.html, apply_effects.gd) come from a global random
  search + local refinement (fewest hits, then shortest). level.json `jets[].clearance`: colliding samples per phase.
- Stage 169: structure `claw_line` ({"position": [x, z], "count", "spacing", "x0", "speed", "length"}): `count` identical
  crane claws on the room's runway (along world x), each holding a small green canister (`claw` `"canister"`), all in
  ONE mobile group moved by an `assembly_line` effect with no stations (offset = fmod(t * speed, spacing): when it wraps
  each claw takes its neighbour's place, the first starting and the last ending hidden inside the end walls); a dark
  hatch (`void` panel, frame, pink lamp) in each end wall where they come out / go in. `claw` gains `"mobile_group"`
  and `"rail_x"` / `"rail_z"` (a point of the room the rail spans). Assembly Ascent's parked Claw_Hang became Claw_Line.
- Stage 168: `showcase` `"scan_screen"`: the CONSTRUCT ERROR banner becomes a wall monitor (deep housing, bezel, status
  lamps, grille, wall mounts; `scan_w` x `scan_h`, default 15.4 x 7) showing `specimen_scan` - an exploded wireframe
  "dissection scan" of the vat specimen drawn from her mesh by pipeline/make_specimen_schematic.py (parts by skin bone,
  pushed apart, cyan wire on a blueprint grid, callouts, one limb flagged pink) -> references/specimen_schematic.png; the
  picture breathes a little (`Screen_Pulse_<material>`).
- Stage 167: the reactor's catwalks end at pod transport tubes instead of square piers - `factory.column` (`<cn>_Tube`,
  `tube_r` 1.7, `tube_band` trim) with its capsule pod launching up the bore (`Tube_Pods`), a frame collar where the
  catwalk meets the plinth; the north catwalk is 9 m so its tube's capital clears the ceiling fans and the lamp rail.
- Stage 166: the reactor's pipes meet the ceiling at industrial junctions (`_ceiling_junction`: bolted plate, reducer with
  gusset fins, double flange with through-bolts and a glowing pink seal, valve box with lamp and hand wheel, a clamp
  below). `pipe_path` `"wraps"`: the texture wraps that many times round the tube (`_glass_pipe` sets ~1 m per wrap: round
  bubbles on thick pipes). `bubble_flow` redone: luminous swirls, bubble trains of falling size and a fizz of tiny ones,
  lens-shaded (dark refraction edge, Fresnel rim, glint, caustic); `pipe_liquid` res 256. The preview avatar
  (assets/characters/grinch_preview, preview only) is simplified to ~40% of its faces with a 768 px texture
  (player_preview.slim): the page is ~2.9 MB lighter.
- Stage 165: the reactor's bubbles stream out of seven nozzles on a diffuser (drum, glowing ring, perforated grate; dark
  bores) and into seven bell-mouthed intake tubes under the cap - at the tube_bubbles shader's own spots (centre + 0.44 r
  (cos 60n, sin 60n) and the centre), the bubble column running from the nozzle tips to the intake mouths. `Tube_Bubbles`
  `nozzles` 0.85 (`bubble_nozzles`; was 0.7); the showcase vat's nozzles moved onto the same 0.44 r ring.
- Stage 164: structure `reactor` (the user's concept, without its drawing; Assembly Ascent `Reactor` at (31, 8) in the
  east pool): a base drum in the slime on eight legs (`_Plinth` / `_Support_Footing`: ripples), a grated ring deck
  (`deck`, `deck_r`) with railings and a pink rim light, a glowing slime-glass vat (`vat_r`, `vat_top`; `tube` bubbles to a
  grate under the cap) framed by struts with pink strips and plum `tube_band` trim (no hazard stripes), an armoured cap
  with pink lamps and four vent boxes (two steam: `extra_steam` -> effect `<id>_Steam`), thick glass bubble pipes to the
  ceiling (`_glass_pipe`: one straight up, two arching off on `pipe_bearings` - east, clear of the jet screen's flight and
  the crane runway), `catwalks` [[bearing, length]] out to piers, and two spouts (`falls`: bearings) pouring past the
  deck's edge (pours with splash pools). Only roles the level already has (preview size).
- Stage 163: `slime_tunnel` has no striped kerb across its mouth: the channel's slime runs on to where the pour starts (no mark at the edge).
- Stage 162: the preview (viewer.html) player is invincible by default - a `God: on/off` button next to Respawn; with it
  on, slime, spikes, sweeper bars / maces, saws and crushers show "God mode - would have died: ..." instead of respawning
  (all through `kill()`; `window.setGod(bool)` for scripts). Falling out of the world still respawns. Game logic unchanged.
- Stage 161: the specimen's cables end in plug sockets under the vat's hood: specimen.py `socket_y` (4.3 m above the vat
  floor) sets where the cables stop and writes their ends to the asset meta (`vat.sockets`: x, height, z from the vat
  centre); the showcase hangs a socket (`<id>_TankSocket_k`, up into the hood grate) with a red-lit collar on each.
- Stage 160: the spinner's plasma follows `plasma_energy(D, u)` (assembly.py, same in both runtimes): dark until the ram
  smashes down, fully charged while it is down, then fading smoothly over `spin_down` - as the ram lifts and the maces
  coast to a stop (it reaches 0 exactly when they stop). Its opacity is the energy (the opaque electrode only dims); the
  arcs crackle hard on impact, then on and off at 0.55 x energy; sparks also burst at 1.3 / 1.9 / 2.6 s after the impact.
- Stage 159: Assembly Ascent's fourth extra ceiling fan moved off the pod tubes to (29.5, -2.9), beside the third: a twin fan unit between the same beams.
- Stage 158: `showcase` `"tank_band"` (role, default `tube_band`): the ring round the vat's plinth is Toxic Works' plum trim with a red light strip, not hazard stripes.
- Stage 156: the showcase vat is built like Toxic Works' vats - one see-through slime-glass layer (`tank_green`, alpha 0.3;
  no separate blended liquid shell) with its ends sunk 10 cm into the base and the cap (the coplanar end faces flickered),
  a diffuser on the floor (glowing ring, grate, seven bubble nozzles) and a vent hood under the cap the cables run into;
  `tube` + `bubble_range` give it `Tube_Bubbles`. The specimen's `bang` clip (pipeline/specimen.py) is now 4 s: a flurry
  of alternating hammer fists, then two wound-up double-fisted slams (`BANG_HITS`, `BANG_DOUBLE`, `BANG_BIG`), the body
  lunging and recoiling, head thrashing, the fist turning back towards neutral as it winds up (forearm twist <= 75 deg).

