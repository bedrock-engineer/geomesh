---
title: Show in a web page
description: Draw a table with a geomesh column in CesiumJS, MapLibre, deck.gl or kijkdoos.
---

A web page can read the Parquet file itself. You need two files from the geomesh repository:

- [`to_crs.py`](https://github.com/bedrock-engineer/geomesh/blob/main/to_crs.py) moves your table to EPSG:4978. That is an earth-centered CRS, which CesiumJS and MapLibre draw in. The page then needs no CRS library.
- [`geomesh.js`](https://github.com/bedrock-engineer/geomesh/blob/main/geomesh.js) reads the rows into arrays that the viewers can draw. Copy it and change what you need.

```sh
uv run to_crs.py buildings.parquet buildings-web.parquet EPSG:4978
```

In the page:

```js
import { readGeomesh } from "./geomesh.js";

const rows = await readGeomesh("buildings-web.parquet", { columns: ["id", "year"] });
for (const { id, year, mesh } of rows) {
  // mesh.matrix places the mesh on the earth
  // mesh.primitives has the positions, normals, indices and material to draw
}
```

How you draw them depends on the viewer. The pages of the [3D BAG buildings](../examples/3d-bag.mdx) and the [telescope dish](../examples/telescope-dish.mdx) show the code for all four.
