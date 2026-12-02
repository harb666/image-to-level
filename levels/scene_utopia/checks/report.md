# Checks: scene_utopia - PASSED

errors 0 · warnings 11 · info 2

| metric | dev | mobile |
|---|---|---|
| file KB | 10754 | 3495 |
| triangles | 222728 | 204501 |
| draw calls (measured) | 2159 | 143 |
| visible draw calls (estimate) | - | 78.2 |
| GPU texture MB (estimate) | 7.36 | 4.36 |

Navigation: reachable 7631.2 of 176187.7 m² standable; components 743.
Camera: - cameras, void rays -, back faces -.
Geometry: {'ERROR': 0, 'WARNING': 8, 'INTENTIONAL': 89} (checks/geometry.md)

## Issues (highest impact first)
- **warning** Valley_Cherry_59_Bloom_1 and Valley_Cherry_59_Bloom_2 share coplanar faces (0.10 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Valley_Cherry_36_Bloom_4 and Valley_Cherry_36_Bloom_5 share coplanar faces (0.12 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Valley_Cherry_09_Bloom_3 and Valley_Cherry_09_Bloom_4 share coplanar faces (0.02 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Cliffs_Spur_034 and Cliffs_Strata_034 share coplanar faces (0.45 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Cliffs_Spur_020 and Cliffs_Strata_020 share coplanar faces (0.36 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Cliffs_Spur_005 and Cliffs_Strata_006 share coplanar faces (0.32 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Mansion_CrossGable and Mansion_CrossRoof share coplanar faces (2.55 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Unlock_BatPlush is not supported or attached (0.10 m above Island_Base)
- **warning** mobile draw calls 143 (> 80)
- **warning** ~78 visible draw calls (estimate, > 60)
- **warning** 222848 triangles (> budget 40000)
- **info** dev GLB 10754 KB (> 6000)
- **info** 8 m² reachable floor has < 3.2 m headroom (cramped camera): Fountain_Basin, Mansion_Floor_Base

Estimates are not device benchmarks; renders are the browser preview, not Godot.
