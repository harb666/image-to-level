# scene_utopia: generation summary

Spec: levels/scene_utopia/scene_spec.json · 1790 objects · 59 materials · 7 effects
Checks: PASSED ({'error': 0, 'warning': 9, 'info': 2}) · refine passes: 0
Mobile (balanced): 2890 KB · 179247 tris · 140 draw calls · ~72.8 visible (estimate) · ~2.53 MB GPU textures (estimate)
Navigation: 8798.3 m² reachable of 176760.8 m² standable
Package: dist/scene_utopia/package (38 files, 15.63 MB) valid=True
Previews: dist/scene_utopia/preview.html, preview_mobile.html · renders: levels/scene_utopia/checks/views/contact_sheet.jpg

## Needs Claude's judgement
- warning: Valley_Cherry_59_Bloom_1 and Valley_Cherry_59_Bloom_2 share coplanar faces (0.10 m², different materials): z-fighting flicker [auto-repairable]
- warning: Valley_Cherry_36_Bloom_4 and Valley_Cherry_36_Bloom_5 share coplanar faces (0.12 m², different materials): z-fighting flicker [auto-repairable]
- warning: Valley_Cherry_09_Bloom_3 and Valley_Cherry_09_Bloom_4 share coplanar faces (0.02 m², different materials): z-fighting flicker [auto-repairable]
- warning: Cliffs_Spur_036 and Cliffs_Strata_036 share coplanar faces (0.45 m², different materials): z-fighting flicker [auto-repairable]
- warning: Mansion_CrossGable and Mansion_CrossRoof share coplanar faces (2.55 m², different materials): z-fighting flicker [auto-repairable]
- warning: Unlock_BatPlush is not supported or attached (0.10 m above Island_Base)
- warning: mobile draw calls 140 (> 80)
- warning: ~73 visible draw calls (estimate, > 60)
- warning: 197730 triangles (> budget 40000)
- visual comparison of the renders with the reference image(s) (not automatic)

## Generator notes
- Queue: 24 queue spots
- Valley: valley scenery (lakes, cliffs, falls, 60 cherry trees, bridges, islands, city, arch, planet)

## Timing
- spec -> level.json: 0.2 s
- build (glb, sky, background, effects, mobile): 12.3 s
- checks (fast): 101.8 s
- previews: 0.7 s
- export package: 0.6 s
- total: 115.5 s
