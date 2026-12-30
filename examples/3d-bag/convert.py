# /// script
# requires-python = ">=3.11"
# dependencies = ["aiohttp", "fsspec", "mapbox-earcut", "numpy", "pyarrow", "pyproj"]
# ///
"""Turns the 3D BAG buildings in a square around Sixty5 into a table with a footprint and a geomesh per building.

It reads only that part of the national CityParquet file, about 30 MB.
"""

import json
import struct
import sys
from collections import defaultdict

import fsspec
import mapbox_earcut as earcut
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from pyproj import CRS

SOURCE = "https://cityparquet.open3d.city/data/3dbag/building.parquet"
WEST, SOUTH, EAST, NORTH = 159_572, 383_657, 160_572, 384_657  # meters in RD New
RD_NAP = CRS("EPSG:7415")
PROPERTIES = {"oorspronkelijkbouwjaar": "year", "b3_dak_type": "roof_type", "b3_volume_lod22": "volume"}
COLORS = {"RoofSurface": (0.48, 0.09, 0.05, 1), "WallSurface": (0.75, 0.67, 0.54, 1), "GroundSurface": (0.17, 0.17, 0.17, 1)}

xyz = pa.list_(pa.float32(), 3)
material = pa.struct({"name": pa.string(), "base_color": pa.list_(pa.float32(), 4),
                      "metallic": pa.float32(), "roughness": pa.float32(), "double_sided": pa.bool_()})
primitive = pa.struct({"positions": pa.list_(xyz), "normals": pa.list_(xyz),
                       "indices": pa.list_(pa.uint32()), "material": material})
geomesh = pa.struct({"matrix": pa.list_(pa.float64(), 16), "primitives": pa.list_(primitive)})


def faces_of(wkb):
    """The faces of a PolyhedralSurface Z, each a list of rings without their closing point."""
    at, faces = 9, []
    for _ in range(struct.unpack_from("<I", wkb, 5)[0]):
        ring_count = struct.unpack_from("<I", wkb, at + 5)[0]
        at += 9
        rings = []
        for _ in range(ring_count):
            n = struct.unpack_from("<I", wkb, at)[0]
            rings.append(np.frombuffer(wkb, "<f8", 3 * n, at + 4).reshape(-1, 3)[:-1])
            at += 4 + 24 * n
        faces.append(rings)
    return faces


def triangles_of(rings):
    """The triangles of a flat face, as an (n, 3, 3) array of points in the order of the face."""
    points = np.concatenate(rings)
    outer = rings[0] - rings[0][0]
    normal = np.cross(outer, np.roll(outer, -1, axis=0)).sum(axis=0)
    drop = np.abs(normal).argmax()  # look at the face along its steepest axis
    flat = np.delete(points - points[0], drop, axis=1)
    triangles = points[earcut.triangulate_float64(flat, np.cumsum([len(r) for r in rings])).reshape(-1, 3)]
    turned = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]).sum(axis=0) @ normal < 0
    return triangles[:, ::-1] if turned else triangles


def mesh_of(solids):
    """A geomesh with a primitive for the roof, the walls and the ground."""
    triangles = defaultdict(list)
    for wkb, properties in solids:
        surfaces = json.loads(properties["surfaces"])
        for rings, surface in zip(faces_of(wkb), properties["face_semantics"], strict=True):
            triangles[surfaces[surface]["type"]].append(triangles_of(rings))
    triangles = {name: np.concatenate(group) for name, group in triangles.items()}
    everything = np.concatenate(list(triangles.values())).reshape(-1, 3)
    origin = ((everything.min(axis=0) + everything.max(axis=0)) / 2).round()
    primitives = []
    for name, group in triangles.items():
        x, y, z = (group.reshape(-1, 3) - origin).T
        positions, indices = np.unique(np.stack([x, z, -y], axis=1), axis=0, return_inverse=True)  # y up, as in glTF
        primitives.append({"positions": positions.tolist(), "indices": indices.ravel().tolist(),
                           "material": {"name": name, "base_color": COLORS[name], "double_sided": False}})
    matrix = [1, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, 0, *origin, 1]
    return {"matrix": matrix, "primitives": primitives}


box = pc.field("bbox", "xmin"), pc.field("bbox", "xmax"), pc.field("bbox", "ymin"), pc.field("bbox", "ymax")
inside = (box[0] < EAST) & (box[1] > WEST) & (box[2] < NORTH) & (box[3] > SOUTH)
columns = ["id", "feature_id", "object_type", *PROPERTIES,
           "geometry_lod0_0", "geometry_lod2_2", "geometry_properties_lod2_2"]
with fsspec.open(SOURCE) as file:
    source = pq.read_table(file, columns=columns, filters=inside, pre_buffer=True)

solids = defaultdict(list)  # a building has a row of its own, and one per part with the solid
buildings = []
for row in source.to_pylist():
    if row["geometry_lod2_2"]:
        solids[row["feature_id"]].append((row["geometry_lod2_2"], row["geometry_properties_lod2_2"]))
    if row["object_type"] == "Building":
        buildings.append(row)
rows = [{"id": b["id"], **{name: b[key] for key, name in PROPERTIES.items()},
         "footprint": b["geometry_lod0_0"], "mesh": mesh_of(solids[b["id"]])}
        for b in buildings if b["id"] in solids]

crs = RD_NAP.to_json_dict()
extension = {"ARROW:extension:name": "bedrock.geomesh", "ARROW:extension:metadata": json.dumps({"crs": crs})}
footprint = {"encoding": "WKB", "geometry_types": [], "crs": crs}
geoparquet = {"version": "1.1.0", "primary_column": "footprint", "columns": {"footprint": footprint}}
schema = pa.schema([("id", pa.string()), ("year", pa.int32()), ("roof_type", pa.string()), ("volume", pa.float32()),
                    ("footprint", pa.binary()), pa.field("mesh", geomesh, metadata=extension)],
                   metadata={"geo": json.dumps(geoparquet)})
pq.write_table(pa.Table.from_pylist(rows, schema=schema), sys.argv[1], compression="zstd")
print(len(rows), "buildings")
