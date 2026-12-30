# Telescope dish

NASA's 34 m Deep Space Network antenna near Canberra, from [MapLibre's example](https://maplibre.org/maplibre-gl-js/docs/assets/34M_17/34M_17.gltf). NASA's models are [free and without copyright](https://github.com/nasa/NASA-3D-Resources).

```sh
curl --remote-name-all https://maplibre.org/maplibre-gl-js/docs/assets/34M_17/{34M_17.gltf,34M_17.bin,base_AO.png,frame_AO.png,stairs_plt_AO.png,truss_2_AO.png,truss_dish_AO.jpg,wheels_AO.png}
uv run convert.py 34M_17.gltf dish.parquet dish-images.parquet
uv run ../../to_crs.py dish.parquet dish-web.parquet EPSG:4978
python -m http.server --directory ../..
```

`dish.parquet` has a row per part, with its `parent_id`, in Australia's own CRS with heights. `dish-web.parquet` is the same table in earth-centered coordinates. For that, `to_crs.py` needs PROJ's grid for Australian heights: run `pyproj sync --file au_ga_AUSGeoid2020_20180201.tif` once.

`dish-images.parquet` is an [images table](../../README.md#textures-and-other-optional-fields), with the six images for the textures of the dish. `dish.parquet` and `dish-web.parquet` both refer to it, so the images are stored only once.

Every page reads a table with [`geomesh.js`](../../geomesh.js) and gives the matrices to its viewer:

| Viewer | Reads | Draws with | Matrix | Textures |
| --- | --- | --- | --- | --- |
| CesiumJS | `dish-web.parquet` | `Primitive` | as it is | yes |
| MapLibre | `dish-web.parquet` | three.js, through `maplibre-gl-three` | as it is | yes |
| deck.gl | `dish-web.parquet` | `SimpleMeshLayer` | times one matrix, to meters around a point | yes, but not multiplied by `base_color`, so the dish is lighter |
| kijkdoos | `dish.parquet` | `addModel` | as it is | no, `addModel` takes only a color |

[`dish.js`](dish.js) turns the azimuth and elevation parts and all that is mounted on them. It changes only their matrices.
