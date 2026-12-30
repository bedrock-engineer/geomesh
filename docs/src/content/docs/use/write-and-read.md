---
title: Write and read
description: Write a geomesh column with PyArrow, and read it back with NumPy.
---

You don't need a package for a geomesh, only a library that writes Parquet.

## Write a geomesh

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

## Read a geomesh

```python
import numpy as np, pyarrow.parquet as pq

mesh = pq.read_table("example.parquet")["mesh"][0].as_py()
M = np.reshape(mesh["matrix"], (4, 4)).T
for p in mesh["primitives"]:
    xyz = np.array(p["positions"]) @ M[:3, :3].T + M[:3, 3]  # east, north, up in the CRS
```

- **polars** keeps the type and the CRS, also when it writes the file again.
- **DuckDB** reads all the fields, but drops the CRS and the location of the images table when it writes Parquet.
