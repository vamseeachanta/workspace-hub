---
name: freecad-automation
description: AI-powered automation agent for FreeCAD CAD operations including natural
  language processing, batch processing, parametric design, and marine engineering
  applications. Use for CAD automation, drawing generation, FEM preprocessing, and
  integration with offshore analysis tools.
type: reference
version: 2.1.0
updated: 2026-12-18
category: engineering
triggers:
- FreeCAD automation
- parametric modeling
- CAD batch processing
- technical drawings
- assembly management
- FEM preprocessing
- hull design
- marine CAD
- .FCStd files
- Python scripting CAD
capabilities:
- input_generation
- execution
- output_parsing
- failure_diagnosis
- validation
requires: []
tags: []
scripts_exempt: true
---

# FreeCAD Automation

## When to Use

- CAD automation and scripting
- Batch processing of FreeCAD files
- Parametric design and design tables
- Assembly management and constraint solving
- FEM preprocessing and mesh generation (CalculiX / gmsh)
- Drawing generation with automatic dimensioning
- Marine engineering hull design and hydrostatics
- NURBS hull generation from HullProfile stations
- CalculiX FEM structural analysis
- STEP import / volume mesh / INP export pipeline
- Design table batch parametric studies
- Natural language CAD commands
- Integration with OrcaFlex/AQWA workflows

## Prerequisites

- Python 3.8+
- FreeCAD 1.0+ (November 2024 release)
- `digitalmodel` package installed

## Python API

### Basic Operations

```python
from digitalmodel.agents.freecad import FreeCADAgent

agent = FreeCADAgent()
result = agent.execute_prompt("Create a box 100x50x25mm with chamfered edges")
print(f"Created: {result['object_name']}")
print(f"Volume: {result['properties']['volume']} mm3")
```

### Batch Processing

```python
results = agent.batch_process(
    pattern="*.FCStd",
    input_directory="./models",
    operation="export_step",
    parallel_workers=4
)
```

*See sub-skills for full details.*

### Parametric Design

```python
agent.parametric_study(
    base_model="hull_template.FCStd",
    parameters={
        "length": [150, 175, 200, 225],
        "beam": [25, 30, 35],
        "draft": [10, 12, 15]
    },
    output_directory="hull_variations/",
    export_formats=["STEP", "STL"]
)
```

### Bent Hollow Tubes (3-Point Arc Sweep)

Use this for roll cages, frames and other bent tube members. A bend is an arc
through three points, swept with a ring profile.

```python
import math
import FreeCAD as App
import Part

def make_bent_tube(p0, corner, p1, od, wall, clr):
    """Straight, bend, straight. Lengths in mm; clr = centreline bend radius."""
    u = (p0 - corner).normalize()
    v = (p1 - corner).normalize()
    half = u.getAngle(v) / 2                  # half the angle between the legs
    setback = clr / math.tan(half)            # corner to tangent point
    if setback >= min((p0 - corner).Length, (p1 - corner).Length):
        raise ValueError("leg is too short for this bend radius")
    t0, t1 = corner + u * setback, corner + v * setback
    bisector = (u + v).normalize()
    mid = corner + bisector * (clr / math.sin(half) - clr)
    path = Part.Wire([
        Part.makeLine(p0, t0),
        Part.Arc(t0, mid, t1).toShape(),
        Part.makeLine(t1, p1),
    ])
    solids = [
        path.makePipeShell([Part.Wire(Part.makeCircle(r, p0, t0 - p0))], True, True)
        for r in (od / 2, od / 2 - wall)
    ]
    return solids[0].cut(solids[1])

tube = make_bent_tube(App.Vector(0, 0, 0), App.Vector(0, 0, 900),
                      App.Vector(700, 0, 900), od=38.1, wall=2.4, clr=114.3)
assert tube.isValid()
tube.exportStep("bent_tube.step")
tube.exportIges("bent_tube.iges")
```

The legs must not be parallel: a straight member has no bend, so sweep one line.
The geometry is checked by hand, not yet on a FreeCAD host; keep the `isValid()` check.

**Coordinates.** Put the origin at a joint that several members share, and write
every point from there. For a vehicle frame use vehicle axes (X forward, Y left,
Z up) and state them in the model, so that mirrored members only change the sign of Y.

**Member data.** Keep the bend with the member, so that cut lists and exports can read it:

```python
member = {"name": "main_hoop_left", "od": 38.1, "wall": 2.4,
          "is_bend": True, "bend_clr": 114.3}   # mm; bend_clr is None when straight
```

**Bend radius.** "nD" means a centreline radius of n times the tube's outside diameter:

| Bend | Centreline radius | For 38.1 mm (1.5 in) tube | Outer-wall strain, OD/(2 x CLR) |
|---|---|---|---|
| 2D | 2 x OD | 76.2 mm | 25 % |
| 3D | 3 x OD | 114.3 mm | 17 % |
| 4D | 4 x OD | 152.4 mm | 12.5 % |

A tighter bend thins the outer wall more. For 4130 chromoly, take the minimum
radius from the bender's tooling and the governing code for the wall and heat
treatment in use; this table is geometry, not an approval.

### Hull Generation + Hydrostatics

```python
from digitalmodel.hydrodynamics.hull_library.profile_schema import (
    HullProfile, HullStation, HullType
)
from digitalmodel.visualization.design_tools.freecad_hull import FreeCADHullGenerator
from digitalmodel.visualization.design_tools.hull_hydrostatics import HullHydrostatics
```

*See sub-skills for full details.*

### FEM Analysis Chain (CalculiX)

```python
from digitalmodel.solvers.calculix import FEMChain, INPWriter

chain = FEMChain(work_dir=Path("/tmp/fem"))
result = chain.run_plate_validation(sigma_applied=100.0)
# result['kt'] ~ 3.0 within 5%
```

*See sub-skills for full details.*

### STEP Import / Mesh / INP Export

```python
from digitalmodel.solvers.gmsh_meshing import GMSHMeshGenerator

with GMSHMeshGenerator() as gen:
    mesh = gen.generate_mesh_from_step("hull.step", element_size=0.5)
    gen.export_mesh_inp("hull.inp", title="Hull FEM model")
```

## Related Skills

- [gmsh-meshing](../gmsh-meshing/SKILL.md) - Advanced mesh generation
- [cad-engineering](../cad-engineering/SKILL.md) - General CAD expertise
- [blender-interface](../blender/SKILL.md) - 3D visualization
- [orcaflex/modeling](../../marine-offshore/orcaflex/modeling/SKILL.md) - Hydrodynamic analysis

## References

- FreeCAD Documentation: https://wiki.freecad.org/
- FreeCAD Python API: https://wiki.freecad.org/Python_scripting_tutorial

## Version History

- **2.1.0** (2026-12-18): Bent hollow tubes, coordinate convention, bend radius table (#1299)
- **2.0.0** (2026-03-16): Hull NURBS generation, hydrostatics, CalculiX FEM, STEP/INP pipeline, design tables (WRK-1251)
- **1.1.0** (2026-02-24): Output parsing, failure diagnosis, validation (WRK-372)
- **1.0.0** (2025-01-02): Initial release

## Sub-Skills

- [Agent Settings (+1)](agent-settings/SKILL.md)
- [Version Metadata](version-metadata/SKILL.md)
- [[2.0.0] - 2026-03-16 (+1)](200-2026-03-16/SKILL.md)
- [Core Capabilities (+4)](core-capabilities/SKILL.md)
- [Command Line Interface](command-line-interface/SKILL.md)
- [Batch Processing Patterns](batch-processing-patterns/SKILL.md)
- [Output Formats](output-formats/SKILL.md)
- [Swarm Coordination (+1)](swarm-coordination/SKILL.md)
- [Performance Metrics](performance-metrics/SKILL.md)
- [FreeCAD Import Error (+1)](freecad-import-error/SKILL.md)
- [Extract Geometry Properties (+2)](extract-geometry-properties/SKILL.md)
- [Common Failures (+2)](common-failures/SKILL.md)
- [Geometry Validation Checks (+1)](geometry-validation-checks/SKILL.md)
- [Parametric Hull Workflow](parametric-hull-workflow/SKILL.md)
- [FEM Chain Workflow](fem-chain-workflow/SKILL.md)
- [Design Table Studies](design-table-studies/SKILL.md)
