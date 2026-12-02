# Checks: scene_utopia - PASSED

errors 0 · warnings 7 · info 2

| metric | dev | mobile |
|---|---|---|
| file KB | 8358 | 2726 |
| triangles | 184574 | 174204 |
| draw calls (measured) | 1666 | 109 |
| visible draw calls (estimate) | - | 55.9 |
| GPU texture MB (estimate) | 2.53 | 2.53 |

Navigation: reachable 8163.0 of 147419.1 m² standable; components 135.
Camera: - cameras, void rays -, back faces -.
Geometry: {'ERROR': 0, 'WARNING': 5, 'INTENTIONAL': 48} (checks/geometry.md)

## Issues (highest impact first)
- **warning** Valley_Cherry_52_Bloom_1 and Valley_Cherry_52_Bloom_3 share coplanar faces (0.42 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Valley_Cherry_27_Bloom_1 and Valley_Cherry_27_Bloom_6 share coplanar faces (0.12 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Valley_Cherry_07_Bloom_1 and Valley_Cherry_07_Bloom_2 share coplanar faces (0.06 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Cliffs_Lip_014 and Cliffs_Rock_014 share coplanar faces (0.08 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Mansion_CrossGable and Mansion_CrossRoof share coplanar faces (2.55 m², different materials): z-fighting flicker [auto-repairable]
- **warning** mobile draw calls 109 (> 80)
- **warning** 184694 triangles (> budget 40000)
- **info** dev GLB 8358 KB (> 6000)
- **info** 3 m² reachable floor has < 3.2 m headroom (cramped camera): Boardwalk_Base, Mansion_Floor_Base

Estimates are not device benchmarks; renders are the browser preview, not Godot.
