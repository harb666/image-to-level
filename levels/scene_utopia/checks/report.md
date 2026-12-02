# Checks: scene_utopia - PASSED

errors 0 · warnings 8 · info 2

| metric | dev | mobile |
|---|---|---|
| file KB | 8142 | 2584 |
| triangles | 169980 | 160631 |
| draw calls (measured) | 1812 | 111 |
| visible draw calls (estimate) | - | 57.7 |
| GPU texture MB (estimate) | 2.53 | 2.53 |

Navigation: reachable 8117.5 of 147373.6 m² standable; components 136.
Camera: - cameras, void rays -, back faces -.
Geometry: {'ERROR': 0, 'WARNING': 5, 'INTENTIONAL': 55} (checks/geometry.md)

## Issues (highest impact first)
- **warning** Valley_Cherry_52_Bloom_1 and Valley_Cherry_52_Bloom_3 share coplanar faces (0.42 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Valley_Cherry_27_Bloom_1 and Valley_Cherry_27_Bloom_6 share coplanar faces (0.12 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Valley_Cherry_07_Bloom_1 and Valley_Cherry_07_Bloom_2 share coplanar faces (0.06 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Cliffs_Lip_014 and Cliffs_Rock_014 share coplanar faces (0.08 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Mansion_CrossGable and Mansion_CrossRoof share coplanar faces (2.55 m², different materials): z-fighting flicker [auto-repairable]
- **warning** mobile draw calls 111 (> 80)
- **warning** Lounge_SofaSeat: walkable width ~2.2 m (< 3.0 m) - tight for strafing / the camera
- **warning** 170100 triangles (> budget 40000)
- **info** dev GLB 8142 KB (> 6000)
- **info** 3 m² reachable floor has < 3.2 m headroom (cramped camera): Boardwalk_Base, Mansion_Floor_Base

Estimates are not device benchmarks; renders are the browser preview, not Godot.
