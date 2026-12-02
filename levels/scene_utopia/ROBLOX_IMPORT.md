# Scene Utopia: Roblox import guide

Scene Utopia is a Roblox world: a scene-kid cliffside mansion over a fantasy valley, with **Boba Tea Rush** as its main
attraction. Boba Tea Rush is a co-op time-attack café game.

> **Status: untested in Roblox Studio.** This was built and checked offline, in a Linux container with no Roblox Studio.
> The checks that were run are listed under "What was checked" below. Open the place in Studio and play-test it before
> you publish.

## Files

| File | What it is |
|---|---|
| `roblox/scene_utopia.rbxlx` | The whole place: the level as Parts, lighting, and every script. Open this. |
| `roblox/src/` | The same scripts in Rojo layout (`*.server.luau` = Script, `*.client.luau` = LocalScript, other `.luau` = ModuleScript). |
| `roblox/default.project.json` | A Rojo project for syncing `src/` into Studio. Optional and not tried here. |
| `roblox/export_report.json` | Part and instance counts of the export. |
| `roblox.json` | Exporter settings: Roblox materials per colour role, lighting, streaming. Edit it, then re-run `python3 pipeline/export_roblox.py levels/scene_utopia`. |

## Open it

1. On a Windows or macOS desktop, open Roblox Studio and choose **File → Open from File…**, then pick `scene_utopia.rbxlx`.
2. To test saving, turn on **Game Settings → Security → Enable Studio Access to API Services**. Without it, the game still
   runs but warns that the DataStore is unavailable, and progress isn't saved.
3. Press **Play**, or use **Test → Clients and Servers** with 2–3 players to try co-op.
4. Optional: paste your own uploaded asset ids into `ReplicatedStorage/BobaRush/Assets`. That covers music, sounds and
   particle sprites. Every id ships empty on purpose, so the game falls back to Roblox's defaults.

## How Boba Tea Rush plays

- **Start a shift.** Go to the café counter and use the **Start Boba Rush** prompt, or the HUD button. Anyone else can
  join a running shift the same way. With more players, the café gets busier.
- **Read the ticket fast.** Customers walk the neon queue to the service window. When a customer reaches the counter,
  their ticket shows the full recipe for a few seconds: 16 s at level 1, falling to 4 s at the top levels. After that
  only the drink's name stays visible, so you have to **remember the order**. Using an order board to peek shows the
  tickets again, but it breaks the shared combo.
- **Build the drink** at the back-bar stations, each with its own prompt:
  - **Cup**
  - **Tea:** Strawberry, Taro, Matcha, Mango or Brown Sugar
  - **Milk:** Whole or Oat
  - **Toppings:** up to 4
  - **Ice:** none, less or regular
  - **Sweetness:** 0, 50 or 100 %
  - **Seal**

  The stations enforce sensible rules: the cup comes first, tea goes in before milk, and nothing can be added once the
  cup is sealed. **Bin** throws the drink away.
- **Serve it** at the counter. The drink goes to whichever counter customer it matches best.
  - Perfect drinks build a **combo** (up to ×3 points).
  - Faster serves score up to +50 %.
  - Every 5 perfect drinks in a row earn bonus stars.
  - **VIP** customers (gold crown) are less patient but worth double.
  - A customer who waits too long walks out, and the combo is lost.
- **Levels.** Each level needs a number of perfect serves (3 + 2 × level) to level up. Higher levels bring:
  - new menu drinks
  - custom ice and sweetness
  - extra toppings
  - less patient customers who arrive faster
  - more VIPs
- **Rewards.** A shift lasts 3 minutes. Everyone who worked it banks the shift's stars, plus 1 per 100 points. Stars buy
  **decorations** for the mansion's lounge in the HUD's **Decor** shop:
  - Neon Heart Lamp
  - Checkerboard Rug
  - Star String Lights
  - Fluffy Bean Bag
  - Boba Bat Plushie (it sits on the floating island)
  - Holo Disco Ball
  - Golden Boba Cup

  Decorations are shared: one appears in the world while anyone in the server owns it. Progress saves to a DataStore.

## Where things are, and the names the scripts look for

The scripts find parts by name anywhere under `Workspace.Level`. Rename or move parts freely, but keep these names:

| Name | Purpose |
|---|---|
| `Station_<id>` | The 21 back-bar stations. The ids are listed in `BobaRush/Recipes`. |
| `ServePoint` | The counter prompt: start, join or serve. |
| `Station_Bin` | Bin the drink. |
| `OrderBoard_1..3` | Peek at the orders. |
| `QueueSpot_01..24` | Where customers stand, numbered from the service window. |
| `NPCSpawn`, `NPCExit` | Where customers arrive and leave. |
| `Unlock_<id>` / `Unlock_<id>_*` | The parts of each unlockable decoration. |
| `*_Foam_N`, `Terrace*_Bloom_1` | Where the waterfall mist and petal particles are added at runtime. |

## Scale and mobile performance

- **Scale:** 1 stud = 0.28 m (`gameplay.json`), so the 1.4 m avatar the level was designed around is about 5 studs,
  and Roblox's default walk speed and jump work. This scale is not verified in Studio. If it feels off, change
  `metres_per_stud` and re-export.
- **Measured export:**
  - 3,747 Parts (including 9 invisible light holders) and 5,044 instances, against our own target of 5,000 parts or
    fewer (not a Roblox limit). The café interior added about 800 of them.
  - 1,126 Neon parts and 109 transparent parts.
  - 25 SurfaceGui labels and 9 PointLights (café 3, lounge 3, terrace 2, star fountain 1; no shadows).
  - No textures or meshes: everything is flat-colour Parts.
  - The `.rbxlx` file is 3.8 MB.
- **Lighting:** ShadowMap, chosen as the lighter mode for phones. It was not measured against Future. Set
  `lighting.technology` in `roblox.json` to change it.
- **Other mobile choices:**
  - StreamingEnabled is off. The place is small (under 4,000 parts), and the valley backdrop reaches about 2,400 studs
    from the café, beyond the default 1,024-stud streaming radius, so streaming would hide the vista.
  - Every part is anchored.
  - Decor has collision turned off.
  - There are at most 8 mist emitters and 10 petal emitters.
  - Customers are 8 or 9 simple parts each, with no physics.
- **Browser preview:** these budgets apply to the web preview, not to Roblox. The pipeline's checks count 178k
  triangles in `level.glb` and 76 mobile draw calls (143 before the palette atlas below), against budgets of 40k and 80.
  The mobile GLB is 3,633 KiB and has 154.5k triangles.

## What was checked, and what was not

The Roblox Luau toolchain could not be run here (running the downloaded `luau` binary was blocked), so the checks are:

- **Syntax:** every script is written in the Lua 5.1-compatible subset of Luau and parses with a Lua parser.
  Luau-only syntax such as `+=`, `continue` and type annotations is kept out.
- **Game logic:** the game logic (`Recipes`, `Orders`, `Difficulty`, `Scoring`, `Progress`, `Shift`) runs in an
  embedded Lua (lupa). The tests:
  - simulate a full co-op shift with two bot workers, reading tickets, building drinks and serving;
  - simulate an idle café where customers walk out;
  - check that tickets hide after the memorise time;
  - check the station rules and saves.
- **Roblox API names:** every `Instance.new` class, `GetService` name, `Enum` value, and property set on a created
  instance is checked against the rbx-dom reflection database (`tests/data/roblox_api.json`). Method calls and
  runtime behaviour are not checked.
- **Export round-trip:** the `.rbxlx` is parsed back and checked:
  - part positions and sizes match the level;
  - every part is anchored;
  - non-colliding and invisible parts are set correctly;
  - each script's source is embedded byte for byte.

**Not verified:**
- The place opening in Studio.
- How the ProximityPrompts feel with 21 stations close together. Each station prompt reaches 8 studs (the high order boards 16), and with the default
  `OnePerButton` exclusivity Roblox shows only the nearest one per key.
- NPC walking along the switchback queue.
- DataStore saving.
- Phone frame rate.
- That the Cylinder axis is local X (the export is built that way and the round-trip check agrees, but no Studio check
  was run).

The browser preview looks richer than the raw place. The level data is shared: every structure (cliffs, valley, falls,
fountain, plaza, planting) is generated once and both engines read it. Objects can be tagged `"engines": ["glb"]` or
`["roblox"]` when one engine needs its own version. These parts are **preview-only** (Roblox gets the simpler
equivalent shown):
- **Cosmic sky:** the gas giant with rings, the moon, the nebula and the star field are a painted sky texture plus a
  sky-body sprite. Roblox keeps its default sky with tinted lighting.
- **Layered cliffs, mesas and islands:** these are faceted strata meshes. Roblox gets simpler stand-ins: stacked
  rock blocks for the cliffs (`Cliffs_Rock_*`), and the island keeps its earlier rock cylinders.
- **Valley:** the valley floor is a heightfield with carved lakes and channels, under one shared water plane. Roblox
  gets the earlier flat floor, lake and river parts.
- **Rainbow waterfalls:** the scrolling, glowing rainbow texture, the lake shimmer, the falls mist and splash particles,
  and the fountain spray are all preview-only. In Roblox the falls are plain cyan Neon parts
  (`roblox.json`).
- **Textures:** the BOBA TEA UTOPIA sign, the anime mural, the tiled roofs, the lavender plaza tiles and the glitch
  screens are generated textures. In Roblox they are flat colours plus SurfaceGui text.
- **Café interior art:** in the preview the menus, the BOBA UTOPIA sign, the ORDER and PICK UP signs, the dripping
  counter fronts, the topping surfaces, the till screen, the booth tufting and the gable mural are drawn in one texture
  atlas. In Roblox each is a flat-colour panel (`roblox_color`). The menus and signs also get SurfaceGui text: the menu
  title and its five drinks. The checker walls are plain pale pink (`roblox.json`). The chandelier stars and the wall hearts are solid icon meshes in the preview; in Roblox
  they are small blocks (counted as "approximated").
- **Preview-only animation and backdrop:** the mountain-ring background, the drifting petal cloud, the neon and
  lantern pulse, and the star-fountain pulse. In Roblox the server adds a few petal and mist emitters instead.
- **Mobile preview performance features:**
  - a palette atlas: the flat colours share one textured material, giving fewer draw calls;
  - adaptive render resolution: each 1.5 s the median frame time moves the pixel ratio between 0.75 and the
    chosen quality's cap to hold about 55 FPS. It steps down when slow, probes back up after on-target windows,
    and backs off after a failed probe. At the floor and still slow, effects drop to the performance tier.
  Roblox does its own batching and resolution scaling.
- **Unlockables:** the preview always shows every unlockable decoration. In Roblox they appear only while someone
  present owns them.

## Original content

The concept image's mascot character was replaced with an original **Boba Bat**, a round black bat with big eyes, pink
cheeks and its own boba cup. The graffiti mural is an original design ("XOXO * STAY SCENE"). No third-party characters, logos or
asset ids are included.
