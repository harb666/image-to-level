# scene_utopia: generation summary

Spec: levels/scene_utopia/scene_spec.json · 1675 objects · 58 materials · 6 effects
Checks: PASSED ({'error': 0, 'warning': 7, 'info': 2}) · refine passes: 0
Mobile (balanced): 2726 KB · 174204 tris · 109 draw calls · ~55.9 visible (estimate) · ~2.53 MB GPU textures (estimate)
Navigation: 8163.0 m² reachable of 147419.1 m² standable
Package: dist/scene_utopia/package (38 files, 12.93 MB) valid=True
Previews: dist/scene_utopia/preview.html, preview_mobile.html · renders: levels/scene_utopia/checks/views/contact_sheet.jpg

## Needs Claude's judgement
- warning: Valley_Cherry_52_Bloom_1 and Valley_Cherry_52_Bloom_3 share coplanar faces (0.42 m², different materials): z-fighting flicker [auto-repairable]
- warning: Valley_Cherry_27_Bloom_1 and Valley_Cherry_27_Bloom_6 share coplanar faces (0.12 m², different materials): z-fighting flicker [auto-repairable]
- warning: Valley_Cherry_07_Bloom_1 and Valley_Cherry_07_Bloom_2 share coplanar faces (0.06 m², different materials): z-fighting flicker [auto-repairable]
- warning: Cliffs_Lip_014 and Cliffs_Rock_014 share coplanar faces (0.08 m², different materials): z-fighting flicker [auto-repairable]
- warning: Mansion_CrossGable and Mansion_CrossRoof share coplanar faces (2.55 m², different materials): z-fighting flicker [auto-repairable]
- warning: mobile draw calls 109 (> 80)
- warning: 184694 triangles (> budget 40000)
- visual comparison of the renders with the reference image(s) (not automatic)

## Generator notes
- Queue: 24 queue spots
- Valley: valley scenery (lakes, cliffs, falls, 60 cherry trees, bridges, islands, city, arch, planet)

## Timing
- spec -> level.json: 0.2 s
- build (glb, sky, background, effects, mobile): 7.4 s
- checks (fast): 78.0 s
- previews: 0.7 s
- export package: 0.4 s
- total: 86.8 s
