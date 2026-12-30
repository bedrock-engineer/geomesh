# geomesh

A 3D mesh with a CRS, as a column type for Arrow and Parquet. One row holds one mesh: a building, a beam, a pile or a soil layer, next to its other properties.

[![The same telescope dish in CesiumJS, MapLibre, deck.gl and kijkdoos](examples/telescope-dish/viewers.webp)](https://bedrock-engineer.github.io/geomesh/examples/telescope-dish/)

_One geomesh file in [four viewers](https://bedrock-engineer.github.io/geomesh/examples/telescope-dish/). Map © OpenStreetMap contributors, terrain by Mapterhorn and Re:Earth._

**Version 0.1, a draft.** It can still change.

## The type

The extension name is `bedrock.geomesh`. A mesh is a shape and a matrix that puts the shape in its place:

```
struct
  matrix        fixed_size_list<float64>[16]
  primitives    list<struct>
    positions     list<fixed_size_list<float32>[3]>
    normals       list<fixed_size_list<float32>[3]>     may be null
    indices       list<uint32>
    material      struct                                may be null
      name          string                              may be null
      base_color    fixed_size_list<float32>[4]         may be null
      metallic      float32                             may be null
      roughness     float32                             may be null
      double_sided  bool                                may be null
```

The names and meanings come from [glTF](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html): `matrix` is that of a node, and `primitives` are those of a mesh, with one per material. glTF has no CRS, and that's what geomesh adds.

There is one important difference with glTF. In a glTF file, nodes can be nested. The node of an antenna's dish can be a child of the node of its mount, for example, and then the matrix of the dish gives its position relative to the mount. To find out where the dish is, you need the matrix of the mount too.

In a geomesh column, meshes are never nested. Each row of the table holds one mesh, and the `matrix` of that mesh gives its position in the CRS directly. If you filter the table and keep only the row with the dish, you can still draw the dish in the right place. To store which mesh belongs to which, add a separate column to the table, such as a `parent_id` column with the `id` of the mount in the row of the dish.

The CRS is in the extension metadata, for the whole column, as in [GeoArrow](https://geoarrow.org/extension-types.html):

```json
{"crs": { "type": "CompoundCRS", "name": "Amersfoort / RD New + NAP height", "...": "..." }}
```

## Rules

**Place**

- `matrix` goes from the mesh's own coordinates to the CRS. Its 16 numbers are column by column, and the last row is 0, 0, 0, 1.
- The result is always in the order east, north, up, also when the CRS officially starts with north. In a geocentric CRS it's X, Y, Z.
- The mesh's own axes and unit are free, because the matrix handles them. Meters with y up are recommended, as in glTF.
- Positions should stay close to zero, with the large numbers in the matrix. Up to 128 m from zero, a 32-bit number is precise to 0.01 mm. At 436 km, it's 3 cm.

**CRS**

- Write it as [PROJJSON](https://proj.org/en/stable/specifications/projjson.html).
- It has three axes, and all three are lengths. A map grid with heights, a geocentric CRS and an engineering CRS are all fine. Longitude and latitude are not.
- Something that isn't on earth, such as a machine part, gets an engineering CRS.
- Without `crs`, the CRS is unknown.

**Shape**

- Every three `indices` make a triangle, counterclockwise when seen from outside. As in glTF, that flips when the matrix mirrors the mesh.
- `normals` has one normal per position, or is null.
- `base_color` is red, green, blue and alpha from 0 to 1, in linear color, not sRGB.
- A row without a mesh is null.
- Two equal shapes should have exactly the same `primitives`. Then a viewer can draw them from one copy.

**Your own data**

- Don't add fields of your own to the geomesh struct. Put your own data about a mesh, such as the year a building was built, in another column of the same table.

**Reading**

- Look up the fields of the geomesh struct by name, not by position. Ignore fields that you don't recognize instead of raising an error, because a later version of this spec may add fields, such as texture coordinates.
- Accept every Arrow list type, such as `large_list`.

## Write one

A triangle in Rotterdam, with nothing but PyArrow and pyproj:

```python
import json, pyarrow as pa, pyarrow.parquet as pq
from pyproj import CRS

xyz = pa.list_(pa.float32(), 3)
material = pa.struct({"name": pa.string(), "base_color": pa.list_(pa.float32(), 4),
                      "metallic": pa.float32(), "roughness": pa.float32(), "double_sided": pa.bool_()})
primitive = pa.struct({"positions": pa.list_(xyz), "normals": pa.list_(xyz),
                       "indices": pa.list_(pa.uint32()), "material": material})
geomesh = pa.struct({"matrix": pa.list_(pa.float64(), 16), "primitives": pa.list_(primitive)})

field = pa.field("mesh", geomesh, metadata={
    "ARROW:extension:name": "bedrock.geomesh",
    "ARROW:extension:metadata": json.dumps({"crs": CRS("EPSG:7415").to_json_dict()}),
})
mesh = {
    "matrix": [1, 0, 0, 0,  0, 0, 1, 0,  0, -1, 0, 0,  93000, 436000, 5, 1],
    "primitives": [{"positions": [[0, 0, 0], [10, 0, 0], [0, 10, 0]], "indices": [0, 1, 2],
                    "material": {"name": "brick", "base_color": [0.4, 0.1, 0.05, 1]}}],
}
schema = pa.schema([("id", pa.string()), field])
pq.write_table(pa.table({"id": ["a"], "mesh": pa.array([mesh], geomesh)}, schema=schema), "example.parquet")
```

## Read one

```python
import numpy as np, pyarrow.parquet as pq

mesh = pq.read_table("example.parquet")["mesh"][0].as_py()
M = np.reshape(mesh["matrix"], (4, 4)).T
for p in mesh["primitives"]:
    xyz = np.array(p["positions"]) @ M[:3, :3].T + M[:3, 3]  # east, north, up in the CRS
```

- **polars** keeps the type and the CRS, also when it writes the file again.
- **DuckDB** reads all the fields, but drops the CRS when it writes Parquet.

## Show one

A web page can read the table itself. Copy these two files:

- [`to_crs.py`](https://github.com/bedrock-engineer/geomesh/blob/main/to_crs.py) moves the table to EPSG:4978, which is earth-centered. The page then needs no CRS library.
- [`geomesh.js`](https://github.com/bedrock-engineer/geomesh/blob/main/geomesh.js) reads the rows into arrays that CesiumJS, MapLibre, deck.gl and kijkdoos can draw.

For other tools, export it:

- [`to_glb.py`](https://github.com/bedrock-engineer/geomesh/blob/main/to_glb.py) writes one `.glb`, with a node per row.
- [`to_3dtiles.py`](https://github.com/bedrock-engineer/geomesh/blob/main/to_3dtiles.py) adds a `tileset.json` that puts it on the earth.

## Examples

- [Telescope dish](https://bedrock-engineer.github.io/geomesh/examples/telescope-dish/): parts that turn by changing only their matrices ([source](https://github.com/bedrock-engineer/geomesh/tree/main/examples/telescope-dish))
- [3D BAG](https://bedrock-engineer.github.io/geomesh/examples/3d-bag/): 2,315 buildings with a footprint, a geomesh and properties, to color and click ([source](https://github.com/bedrock-engineer/geomesh/tree/main/examples/3d-bag))

## Inspiration

- [glTF](https://www.khronos.org/gltf/), for the shape, the matrix and the material
- [GeoArrow](https://geoarrow.org), for the CRS in the metadata of the type

---

Made by [Bedrock.engineer](https://bedrock.engineer). Questions or ideas? [Open an issue](https://github.com/bedrock-engineer/geomesh/issues). Licensed under [Apache-2.0](LICENSE).
