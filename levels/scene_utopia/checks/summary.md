# scene_utopia: generation summary

Spec: levels/scene_utopia/scene_spec.json · 1821 objects · 59 materials · 7 effects
Checks: PASSED ({'error': 0, 'warning': 8, 'info': 2}) · refine passes: 0
Mobile (balanced): 2584 KB · 160631 tris · 111 draw calls · ~57.7 visible (estimate) · ~2.53 MB GPU textures (estimate)
Navigation: 8117.5 m² reachable of 147373.6 m² standable
Package: dist/scene_utopia/package (38 files, 12.65 MB) valid=True
Previews: dist/scene_utopia/preview.html, preview_mobile.html · renders: levels/scene_utopia/checks/views/contact_sheet.jpg

## Needs Claude's judgement
- warning: Valley_Cherry_52_Bloom_1 and Valley_Cherry_52_Bloom_3 share coplanar faces (0.42 m², different materials): z-fighting flicker [auto-repairable]
- warning: Valley_Cherry_27_Bloom_1 and Valley_Cherry_27_Bloom_6 share coplanar faces (0.12 m², different materials): z-fighting flicker [auto-repairable]
- warning: Valley_Cherry_07_Bloom_1 and Valley_Cherry_07_Bloom_2 share coplanar faces (0.06 m², different materials): z-fighting flicker [auto-repairable]
- warning: Cliffs_Lip_014 and Cliffs_Rock_014 share coplanar faces (0.08 m², different materials): z-fighting flicker [auto-repairable]
- warning: Mansion_CrossGable and Mansion_CrossRoof share coplanar faces (2.55 m², different materials): z-fighting flicker [auto-repairable]
- warning: mobile draw calls 111 (> 80)
- warning: Lounge_SofaSeat: walkable width ~2.2 m (< 3.0 m) - tight for strafing / the camera
- warning: 170100 triangles (> budget 40000)
- visual comparison of the renders with the reference image(s) (not automatic)

## Generator notes
- Queue: 24 queue spots
- Valley: valley scenery (lakes, cliffs, falls, 60 cherry trees, bridges, islands, city, arch, planet)

## Timing
- spec -> level.json: 0.3 s
- build (glb, sky, background, effects, mobile): 8.2 s
- checks (fast): 90.2 s
- previews: 0.6 s
- export package: 0.5 s
- total: 99.7 s
