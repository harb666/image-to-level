# scene_utopia: generation summary

Spec: levels/scene_utopia/scene_spec.json · 2897 objects · 66 materials · 15 effects
Checks: PASSED ({'error': 0, 'warning': 9, 'info': 2}) · refine passes: 0
Mobile (balanced): 3083 KB · 141761 tris · 65 draw calls · ~38.5 visible (estimate) · ~4.37 MB GPU textures (estimate)
Navigation: 7587.9 m² reachable of 176144.4 m² standable
Package: dist/scene_utopia/package (38 files, 14.02 MB) valid=True
Previews: dist/scene_utopia/preview.html, preview_mobile.html · renders: levels/scene_utopia/checks/views/contact_sheet.jpg

## Needs Claude's judgement
- warning: Valley_Cherry_59_Bloom_1 and Valley_Cherry_59_Bloom_2 share coplanar faces (0.83 m², different materials): z-fighting flicker [auto-repairable]
- warning: Valley_Cherry_46_Bloom_4 and Valley_Cherry_46_Bloom_5 share coplanar faces (0.04 m², different materials): z-fighting flicker [auto-repairable]
- warning: Valley_Cherry_04_Bloom_3 and Valley_Cherry_04_Bloom_4 share coplanar faces (0.03 m², different materials): z-fighting flicker [auto-repairable]
- warning: Cliffs_Spur_034 and Cliffs_Strata_034 share coplanar faces (0.45 m², different materials): z-fighting flicker [auto-repairable]
- warning: Cliffs_Spur_020 and Cliffs_Strata_020 share coplanar faces (0.36 m², different materials): z-fighting flicker [auto-repairable]
- warning: Cliffs_Spur_005 and Cliffs_Strata_006 share coplanar faces (0.32 m², different materials): z-fighting flicker [auto-repairable]
- warning: Mansion_CrossGable and Mansion_CrossRoof share coplanar faces (2.55 m², different materials): z-fighting flicker [auto-repairable]
- warning: Unlock_BatPlush is not supported or attached (0.10 m above Island_Base)
- warning: 165168 triangles (> budget 40000)
- visual comparison of the renders with the reference image(s) (not automatic)

## Generator notes
- Queue: 24 queue spots
- Valley: valley scenery (lakes, cliffs, falls, 60 cherry trees, bridges, islands, city, arch, planet)

## Timing
- spec -> level.json: 0.5 s
- build (glb, sky, background, effects, mobile): 17.7 s
- checks (fast): 116.1 s
- previews: 0.9 s
- export package: 0.5 s
- total: 135.6 s
