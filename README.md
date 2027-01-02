# geomesh

A geomesh is a 3D mesh with a coordinate reference system (CRS), as a column type for Arrow and Parquet. One row of a table holds one mesh, next to its other properties: a building with its address, a tree with its species, or a machine part with its serial number.

**Why?** A glTF file stores what a 3D object looks like, but not where on earth it is. GeoParquet and GeoArrow do store where things are, but only as points, lines and polygons. A geomesh stores both: the look of the object and its place. You can filter it and join it with other tables in tools such as DuckDB and Polars, and show the result in a 3D viewer.

[![The same telescope dish in CesiumJS, MapLibre, deck.gl and kijkdoos](examples/telescope-dish/viewers.webp)](https://bedrock-engineer.github.io/geomesh/examples/telescope-dish/)

_One geomesh file in [four viewers](https://bedrock-engineer.github.io/geomesh/examples/telescope-dish/). Map © OpenStreetMap contributors, terrain by Mapterhorn and Re:Earth._

**Version 0.1, a draft.** It can still change.

- [**Specification**](https://bedrock-engineer.github.io/geomesh/spec/): the fields of the type, and the rules for them
- [**3D BAG buildings**](https://bedrock-engineer.github.io/geomesh/examples/3d-bag/): 2,315 buildings to color and click, in CesiumJS, MapLibre, deck.gl and kijkdoos
- [**Telescope dish**](https://bedrock-engineer.github.io/geomesh/examples/telescope-dish/): textures, and parts that turn
- [**Write and read**](https://bedrock-engineer.github.io/geomesh/use/write-and-read/) a geomesh with only PyArrow and pyproj
- [**Show in a web page**](https://bedrock-engineer.github.io/geomesh/use/show-in-a-web-page/), or [**export**](https://bedrock-engineer.github.io/geomesh/use/export/) to glTF and 3D Tiles

There is no package. The spec is in [`spec.md`](docs/src/content/docs/spec.md), and the scripts here are for you to copy.

---

Started by [Bedrock.engineer](https://bedrock.engineer). Questions or ideas? [Open an issue](https://github.com/bedrock-engineer/geomesh/issues). Licensed under [Apache-2.0](LICENSE).
