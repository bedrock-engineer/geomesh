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

These fields are always there. For the look of a mesh, there are also [optional fields](#textures-and-other-optional-fields).

The names and meanings come from [glTF](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html): `matrix` is that of a node, and `primitives` are those of a mesh, with one per material. glTF has no CRS, and that's what geomesh adds.

There is one important difference with glTF. In a glTF file, nodes can be nested. The node of an antenna's dish can be a child of the node of its mount, for example, and then the matrix of the dish gives its position relative to the mount. To find out where the dish is, you need the matrix of the mount too.

In a geomesh column, meshes are never nested. Each row of the table holds one mesh, and the `matrix` of that mesh gives its position in the CRS directly. If you filter the table and keep only the row with the dish, you can still draw the dish in the right place. To store which mesh belongs to which, add a separate column to the table, such as a `parent_id` column with the `id` of the mount in the row of the dish.

The CRS is in the extension metadata, for the whole column, as in [GeoArrow](https://geoarrow.org/extension-types.html):

```json
{"crs": { "type": "CompoundCRS", "name": "Amersfoort / RD New + NAP height", "...": "..." }}
```

## Textures and other optional fields

A geomesh can have everything that glTF has for the look of one mesh. All fields below are optional: a value may be null, and a table that doesn't use a field can leave it out of the type.

```
primitives
  tangents                    list<fixed_size_list<float32>[4]>
  texcoord_0                  list<fixed_size_list<float32>[2]>
  texcoord_1                  list<fixed_size_list<float32>[2]>
  colors                      list<fixed_size_list<float32>[4]>
  material
    emissive                    fixed_size_list<float32>[3]
    alpha_mode                  string        opaque, mask or blend
    alpha_cutoff                float32       for mask, 0.5 when null
    base_color_texture          texture
    metallic_roughness_texture  texture
    normal_texture              texture, also with scale     float32
    occlusion_texture           texture, also with strength  float32
    emissive_texture            texture
```

Each `texture` is a struct:

```
texture
  image       struct        exactly one of bytes and id is filled in
    bytes       binary        the PNG or JPEG file itself
    id          string        the id of a row in an images table
  texcoord    int32         0 for texcoord_0, 1 for texcoord_1; 0 when null
  wrap_s      string        repeat, mirrored_repeat or clamp_to_edge; repeat when null
  wrap_t      string        the same
  mag_filter  string        nearest or linear
  min_filter  string        nearest, linear, or one of glTF's four with mipmaps, such as linear_mipmap_linear
```

**Where the images are**

- **In the mesh.** `bytes` holds the image. Every row is complete, so this is the simplest choice when each image belongs to one mesh.
- **In an images table.** `id` refers to a row of a second table, with a string column `id` and a binary column `bytes`. Choose this when several meshes use the same image, because it is stored only once. The location of the images table goes in the metadata of the geomesh column, as a URL or as a path relative to the file with the geomesh column:

  ```json
  {"crs": { "...": "..." }, "images": "dish-images.parquet"}
  ```

**What the fields mean**

- `tangents`, `texcoord_0`, `texcoord_1` and `colors` have one value per position. `colors` are linear, as `base_color` is.
- A texture coordinate of 0, 0 is the top left corner of the image, and 1, 1 the bottom right corner.
- `base_color_texture` is multiplied by `base_color`, and by `colors` if the mesh has them.
- `metallic_roughness_texture` holds the roughness in its green channel and the metallic value in its blue channel. They are multiplied by `roughness` and `metallic`.
- `emissive_texture` is multiplied by `emissive`.
- If a material has one of these textures and the field that it's multiplied by is null, that field counts as 1. So the texture is used as it is.
- As in glTF, the images of `base_color_texture` and `emissive_texture` are in sRGB, and the other three hold plain numbers.
- When `alpha_mode` is null, it counts as `blend` if the alpha of `base_color` is below 1, and as `opaque` otherwise.

**What geomesh leaves out of glTF**

- Nodes, scenes and cameras. The table and the CRS replace nodes and scenes, and a camera isn't part of a mesh.
- Animations and skins, because they connect a mesh to other nodes, and a row is one mesh.
- Morph targets, which are extra positions for the same mesh, to move between two shapes. They may come later.
- Points and lines. Use a geometry column for those, such as [GeoArrow](https://geoarrow.org)'s.
- glTF's extensions.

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

- Look up the fields of the geomesh struct by name, not by position. Ignore fields that you don't recognize instead of raising an error, because a later version of this spec may add fields.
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
- **DuckDB** reads all the fields, but drops the CRS and the location of the images table when it writes Parquet.

## Show one

A web page can read the table itself. Copy these two files:

- [`to_crs.py`](https://github.com/bedrock-engineer/geomesh/blob/main/to_crs.py) moves the table to EPSG:4978, which is earth-centered. The page then needs no CRS library.
- [`geomesh.js`](https://github.com/bedrock-engineer/geomesh/blob/main/geomesh.js) reads the rows into arrays that CesiumJS, MapLibre, deck.gl and kijkdoos can draw.

For other tools, export it:

- [`to_glb.py`](https://github.com/bedrock-engineer/geomesh/blob/main/to_glb.py) writes one `.glb`, with a node per row and the textures inside.
- [`to_3dtiles.py`](https://github.com/bedrock-engineer/geomesh/blob/main/to_3dtiles.py) adds a `tileset.json` that puts it on the earth.

## Examples

- [Telescope dish](https://bedrock-engineer.github.io/geomesh/examples/telescope-dish/): parts with textures, that turn by changing only their matrices ([source](https://github.com/bedrock-engineer/geomesh/tree/main/examples/telescope-dish))
- [3D BAG](https://bedrock-engineer.github.io/geomesh/examples/3d-bag/): 2,315 buildings with a footprint, a geomesh and properties, to color and click ([source](https://github.com/bedrock-engineer/geomesh/tree/main/examples/3d-bag))

## Inspiration

- [glTF](https://www.khronos.org/gltf/), for the shape, the matrix and the material
- [GeoArrow](https://geoarrow.org), for the CRS in the metadata of the type

---

Made by [Bedrock.engineer](https://bedrock.engineer). Questions or ideas? [Open an issue](https://github.com/bedrock-engineer/geomesh/issues). Licensed under [Apache-2.0](LICENSE).
