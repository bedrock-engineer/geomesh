# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pyarrow", "pyproj"]
# ///
"""Writes a geomesh column as 3D Tiles: one .glb, and a tileset.json that puts it on the earth.

    uv run to_3dtiles.py dish.parquet dish/
"""

import json
import sys
from pathlib import Path

import numpy as np
from pyproj import CRS, Transformer
from to_glb import center_of, matrix_of, read_geomesh, to_glb


def earth_matrix(crs, center, reach=100):
    """The matrix from metres east, north and up of the center to 3D Tiles' earth-centered axes."""
    to_earth = Transformer.from_crs(CRS.from_json_dict(crs), "EPSG:4978", always_xy=True, only_best=True)
    steps = np.vstack([np.eye(3), -np.eye(3)]) * reach
    points = np.column_stack(to_earth.transform(*(center + steps).T))
    matrix = np.eye(4)
    matrix[:3, :3] = (points[:3] - points[3:]).T / (2 * reach)
    matrix[:3, 3] = to_earth.transform(*center)
    return matrix


def region_of(rows, crs):
    """What 3D Tiles needs to know if it is in sight: west, south, east, north, bottom and top."""
    corners = np.vstack([np.array(p["positions"]) @ matrix_of(row["mesh"])[:3, :3].T + matrix_of(row["mesh"])[:3, 3]
                         for row in rows for p in row["mesh"]["primitives"]])
    to_lon_lat = Transformer.from_crs(CRS.from_json_dict(crs), "EPSG:4979", always_xy=True, only_best=True)
    lon, lat, height = to_lon_lat.transform(*corners.T)
    lon, lat = np.radians(lon), np.radians(lat)
    return [lon.min(), lat.min(), lon.max(), lat.max(), height.min(), height.max()]


source, target = map(Path, sys.argv[1:])
rows, crs = read_geomesh(source)
target.mkdir(parents=True, exist_ok=True)
(target / "model.glb").write_bytes(to_glb(rows, crs))
(target / "tileset.json").write_text(json.dumps({
    "asset": {"version": "1.1"},
    "geometricError": 1000,  # the higher, the farther away it still shows
    "root": {
        "transform": earth_matrix(crs, center_of(rows)).T.ravel().tolist(),
        "boundingVolume": {"region": region_of(rows, crs)},
        "geometricError": 0,
        "refine": "ADD",
        "content": {"uri": "model.glb"},
    },
}, indent=2))
