# Telescope dish

NASA's 34 m Deep Space Network antenna near Canberra, from [MapLibre's example](https://maplibre.org/maplibre-gl-js/docs/assets/34M_17/34M_17.gltf). NASA's models are [free and without copyright](https://github.com/nasa/NASA-3D-Resources).

```sh
curl --remote-name-all https://maplibre.org/maplibre-gl-js/docs/assets/34M_17/34M_17.{gltf,bin}
uv run convert.py 34M_17.gltf dish.parquet
uv run turn.py dish.parquet turned.parquet --azimuth 60 --elevation 35
uv run ../../to_3dtiles.py dish.parquet parked
uv run ../../to_3dtiles.py turned.parquet turned
python -m http.server
```

`dish.parquet` has a row per part, with its `parent_id`. `turn.py` moves the azimuth and elevation parts and all that is mounted on them. It changes only their matrices. `to_3dtiles.py` needs PROJ's grid for Australian heights: run `pyproj sync --file au_ga_AUSGeoid2020_20180201.tif` once.
