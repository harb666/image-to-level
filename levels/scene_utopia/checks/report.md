# Checks: scene_utopia - PASSED

errors 0 · warnings 9 · info 2

| metric | dev | mobile |
|---|---|---|
| file KB | 7812 | 3083 |
| triangles | 165048 | 141761 |
| draw calls (measured) | 2871 | 65 |
| visible draw calls (estimate) | - | 38.5 |
| GPU texture MB (estimate) | 7.36 | 4.37 |

Navigation: reachable 7587.9 of 176144.4 m² standable; components 745.
Camera: - cameras, void rays -, back faces -.
Geometry: {'ERROR': 0, 'WARNING': 8, 'INTENTIONAL': 85} (checks/geometry.md)

## Issues (highest impact first)
- **warning** Valley_Cherry_59_Bloom_1 and Valley_Cherry_59_Bloom_2 share coplanar faces (0.83 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Valley_Cherry_46_Bloom_4 and Valley_Cherry_46_Bloom_5 share coplanar faces (0.04 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Valley_Cherry_04_Bloom_3 and Valley_Cherry_04_Bloom_4 share coplanar faces (0.03 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Cliffs_Spur_034 and Cliffs_Strata_034 share coplanar faces (0.45 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Cliffs_Spur_020 and Cliffs_Strata_020 share coplanar faces (0.36 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Cliffs_Spur_005 and Cliffs_Strata_006 share coplanar faces (0.32 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Mansion_CrossGable and Mansion_CrossRoof share coplanar faces (2.55 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Unlock_BatPlush is not supported or attached (0.10 m above Island_Base)
- **warning** 165168 triangles (> budget 40000)
- **info** dev GLB 7812 KB (> 6000)
- **info** 8 m² reachable floor has < 3.2 m headroom (cramped camera): Fountain_Basin, Mansion_Floor_Base

Estimates are not device benchmarks; renders are the browser preview, not Godot.
