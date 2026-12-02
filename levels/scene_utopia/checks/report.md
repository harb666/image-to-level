# Checks: scene_utopia - PASSED

errors 0 · warnings 9 · info 2

| metric | dev | mobile |
|---|---|---|
| file KB | 10317 | 2890 |
| triangles | 197610 | 179247 |
| draw calls (measured) | 1759 | 140 |
| visible draw calls (estimate) | - | 72.8 |
| GPU texture MB (estimate) | 2.53 | 2.53 |

Navigation: reachable 8798.3 of 176760.8 m² standable; components 769.
Camera: - cameras, void rays -, back faces -.
Geometry: {'ERROR': 0, 'WARNING': 6, 'INTENTIONAL': 65} (checks/geometry.md)

## Issues (highest impact first)
- **warning** Valley_Cherry_59_Bloom_1 and Valley_Cherry_59_Bloom_2 share coplanar faces (0.10 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Valley_Cherry_36_Bloom_4 and Valley_Cherry_36_Bloom_5 share coplanar faces (0.12 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Valley_Cherry_09_Bloom_3 and Valley_Cherry_09_Bloom_4 share coplanar faces (0.02 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Cliffs_Spur_036 and Cliffs_Strata_036 share coplanar faces (0.45 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Mansion_CrossGable and Mansion_CrossRoof share coplanar faces (2.55 m², different materials): z-fighting flicker [auto-repairable]
- **warning** Unlock_BatPlush is not supported or attached (0.10 m above Island_Base)
- **warning** mobile draw calls 140 (> 80)
- **warning** ~73 visible draw calls (estimate, > 60)
- **warning** 197730 triangles (> budget 40000)
- **info** dev GLB 10317 KB (> 6000)
- **info** 2 m² reachable floor has < 3.2 m headroom (cramped camera): Mansion_Floor_Base

Estimates are not device benchmarks; renders are the browser preview, not Godot.
