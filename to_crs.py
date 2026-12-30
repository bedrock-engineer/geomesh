# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pyarrow", "pyproj"]
# ///
"""Moves a geomesh column to another CRS. Only the matrices change.

Web viewers can draw a table in EPSG:4978, which is earth-centered, without knowing any CRS:

    uv run to_crs.py dish.parquet dish-web.parquet EPSG:4978

Every mesh keeps one matrix, so the shape stays as it is. For the 34 m telescope dish that is within 0.03 mm.
"""

import json
import sys

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from pyproj import CRS, Transformer

source, target, crs = sys.argv[1:]
crs = CRS(crs)
table = pq.read_table(source)
position = next(i for i, f in enumerate(table.schema)
                if (f.metadata or {}).get(b"ARROW:extension:name") == b"bedrock.geomesh")
field = table.schema.field(position)
mesh = table[position].combine_chunks()
column_major = mesh.field("matrix").flatten().to_numpy()
matrices = column_major.reshape(-1, 4, 4).swapaxes(1, 2).copy()

about = json.loads(field.metadata[b"ARROW:extension:metadata"])
old = CRS.from_json_dict(about["crs"])
transformer = Transformer.from_crs(old, crs, always_xy=True, only_best=True)


def moved(points):
    result = np.stack(transformer.transform(*np.moveaxis(points, -1, 0)), axis=-1)
    if not np.isfinite(result).all():
        sys.exit("PROJ can't make this step. It probably misses a grid for the heights: see `pyproj sync --help`")
    return result


origins = matrices[:, :3, 3].copy()
steps = 10 * np.eye(3)  # 10 units each way along every axis of the old CRS
turn = np.stack([(moved(origins + s) - moved(origins - s)) / 20 for s in steps], axis=-1)
matrices[:, :3, :3] = turn @ matrices[:, :3, :3]
matrices[:, :3, 3] = moved(origins)

flat = pa.array(matrices.swapaxes(1, 2).ravel())
mesh = pa.StructArray.from_arrays([pa.FixedSizeListArray.from_arrays(flat, 16), mesh.field("primitives")],
                                  fields=list(mesh.type), mask=mesh.is_null())
metadata = {**field.metadata, b"ARROW:extension:metadata": json.dumps({**about, "crs": crs.to_json_dict()}).encode()}
pq.write_table(table.set_column(position, field.with_metadata(metadata), mesh), target)
