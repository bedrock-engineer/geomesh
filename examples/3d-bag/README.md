# 3D BAG

[![The same buildings in CesiumJS, MapLibre, deck.gl and kijkdoos, colored by the year they were built](viewers.webp)](https://bedrock-engineer.github.io/geomesh/examples/3d-bag/)

The buildings in 1 km² around Sixty5 in Eindhoven, one per row, with a footprint, a geomesh and properties. The source is the [3D BAG](https://docs.3dbag.nl/en/copyright) by 3D geoinformation research group and 3DGI (CC BY 4.0), from the national [CityParquet](https://cityparquet.open3d.city) file.

```sh
uv run convert.py bag.parquet
uv run ../../to_crs.py bag.parquet bag-web.parquet EPSG:4978
python -m http.server --directory ../..
```

`bag.parquet` is in RD New with NAP heights, and `bag-web.parquet` has the same meshes in earth-centered coordinates. For that, `to_crs.py` needs PROJ's grids for the Netherlands: run `pyproj sync --source-id nl_nsgi` once. The footprint makes both files normal GeoParquet.

Viewers are slow when they draw thousands of small meshes one by one. So every page merges the meshes of all 2,315 buildings into one large mesh. The four pages differ in which code does the merging, and in how they find the table row of the building you click:

| Viewer | Code that merges the meshes | Code that finds the clicked building |
| --- | --- | --- |
| CesiumJS | CesiumJS, in a `Primitive` | CesiumJS, with `scene.pick` |
| MapLibre | `mergeRows` in [`geomesh.js`](../../geomesh.js) | three.js, with a `Raycaster` |
| deck.gl | `mergeRows` in [`geomesh.js`](../../geomesh.js) | `rowAt` in [`deckgl.html`](deckgl.html), because deck.gl can only tell that you clicked the merged mesh |
| kijkdoos | kijkdoos, in `addModel` | kijkdoos, with its `select` event |
