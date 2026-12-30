# 3D BAG

[![The same buildings in CesiumJS, MapLibre, deck.gl and kijkdoos, colored by the year they were built](viewers.webp)](https://bedrock-engineer.github.io/geomesh/examples/3d-bag/)

The buildings in 1 km² around Sixty5 in Eindhoven, one per row, with a footprint, a geomesh and properties. The source is the [3D BAG](https://docs.3dbag.nl/en/copyright) by 3D geoinformation research group and 3DGI (CC BY 4.0), from the national [CityParquet](https://cityparquet.open3d.city) file.

```sh
uv run convert.py bag.parquet
uv run ../../to_crs.py bag.parquet bag-web.parquet EPSG:4978
python -m http.server --directory ../..
```

`bag.parquet` is in RD New with NAP heights, and `bag-web.parquet` has the same meshes in earth-centered coordinates. For that, `to_crs.py` needs PROJ's grids for the Netherlands: run `pyproj sync --source-id nl_nsgi` once. The footprint makes both files normal GeoParquet.

A viewer is slow with thousands of small meshes, so every page draws the buildings as one. What differs is who merges them, and how a click finds its row:

| Viewer | Merges the buildings | Finds the row of a click |
| --- | --- | --- |
| CesiumJS | itself, in a `Primitive` | itself, by the `id` of an instance |
| MapLibre | `mergeRows` in [`geomesh.js`](../../geomesh.js) | a three.js `Raycaster` |
| deck.gl | `mergeRows` in [`geomesh.js`](../../geomesh.js) | code in the page, because all buildings are one row to deck.gl |
| kijkdoos | itself, in `addModel` | itself, by the `id` of a part |
