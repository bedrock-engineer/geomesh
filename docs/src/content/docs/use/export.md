---
title: Export to glTF and 3D Tiles
description: Turn a table with a geomesh column into a .glb file or a 3D Tiles tileset.
---

Many tools read glTF or 3D Tiles, but not a geomesh. There is a script for each:

- [`to_glb.py`](https://github.com/bedrock-engineer/geomesh/blob/main/to_glb.py) writes one `.glb`, with a node per row and the textures inside.
- [`to_3dtiles.py`](https://github.com/bedrock-engineer/geomesh/blob/main/to_3dtiles.py) writes the same `.glb`, with a `tileset.json` that puts it on the earth.

```sh
uv run to_glb.py buildings.parquet buildings.glb
uv run to_3dtiles.py buildings.parquet buildings/
```

The other columns of the table, such as the year a building was built, are not in the `.glb`. Only the `id` is, as the name of the node.

`to_3dtiles.py` writes all rows into one tile. That's fine for a building or a small neighborhood, and too much for a whole city.
