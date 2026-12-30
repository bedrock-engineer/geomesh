# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pyarrow", "pyproj"]
# ///
"""Turns MapLibre's telescope dish, a glTF file, into a geomesh file with a row per part, and an images table."""

import json
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from pyproj import CRS, Transformer

LON, LAT = 148.9819, -35.39847  # where MapLibre's example puts it
GROUND = 655.4  # metres above sea level, from Mapterhorn's terrain
MGA_AHD = CRS("EPSG:7855+5711")  # Australia's map grid, zone 55, and height datum

xyz = pa.list_(pa.float32(), 3)
texture = pa.struct({"image": pa.struct({"id": pa.string()})})
material = pa.struct({"name": pa.string(), "base_color": pa.list_(pa.float32(), 4),
                      "metallic": pa.float32(), "roughness": pa.float32(), "double_sided": pa.bool_(),
                      "base_color_texture": texture})
primitive = pa.struct({"positions": pa.list_(xyz), "normals": pa.list_(xyz), "texcoord_0": pa.list_(pa.list_(pa.float32(), 2)),
                       "indices": pa.list_(pa.uint32()), "material": material})
geomesh = pa.struct({"matrix": pa.list_(pa.float64(), 16), "primitives": pa.list_(primitive)})

DTYPES = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}


def placement():
    """The matrix from glTF's axes (x east, y up, z south) to the map grid."""
    to_grid = Transformer.from_crs("EPSG:4326", MGA_AHD.sub_crs_list[0], always_xy=True)
    x, y = to_grid.transform(LON, LAT)
    x2, y2 = to_grid.transform(LON, LAT + 1e-4)
    north = np.array([x2 - x, y2 - y]) / np.hypot(x2 - x, y2 - y)  # the grid is 1.1° off true north
    return np.array([[north[1], 0, -north[0], x], [-north[0], 0, -north[1], y], [0, 1, 0, GROUND], [0, 0, 0, 1]])


def local_matrix(node):
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    rotation = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    matrix = np.eye(4)
    matrix[:3, :3] = rotation * node.get("scale", [1, 1, 1])
    matrix[:3, 3] = node.get("translation", [0, 0, 0])
    return matrix


def read(gltf, data):
    def values(i):
        a = gltf["accessors"][i]
        start = gltf["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)
        width = WIDTHS[a["type"]]
        numbers = np.frombuffer(data, DTYPES[a["componentType"]], a["count"] * width, start)
        return numbers.reshape(-1, width).tolist() if width > 1 else numbers.tolist()

    def primitive_of(p):
        made = {"positions": values(p["attributes"]["POSITION"]), "normals": values(p["attributes"]["NORMAL"]),
                "indices": values(p["indices"])}
        if "TEXCOORD_0" in p["attributes"]:
            made["texcoord_0"] = values(p["attributes"]["TEXCOORD_0"])
        if "material" in p:
            m = gltf["materials"][p["material"]]
            pbr = m["pbrMetallicRoughness"]
            made["material"] = {
                "name": m["name"], "base_color": pbr["baseColorFactor"], "metallic": pbr["metallicFactor"],
                "roughness": pbr.get("roughnessFactor", 1), "double_sided": m.get("doubleSided", False)}
            if "baseColorTexture" in pbr:
                image = gltf["images"][gltf["textures"][pbr["baseColorTexture"]["index"]]["source"]]
                made["material"]["base_color_texture"] = {"image": {"id": image["name"]}}
        return made

    def rows(i, parent, parent_matrix):
        node = gltf["nodes"][i]
        matrix = parent_matrix @ local_matrix(node)
        if "mesh" in node:
            primitives = [primitive_of(p) for p in gltf["meshes"][node["mesh"]]["primitives"]]
            mesh = {"matrix": matrix.T.ravel().tolist(), "primitives": primitives}
            yield {"id": node["name"], "parent_id": parent, "mesh": mesh}
        for child in node.get("children", []):
            yield from rows(child, node["name"], matrix)

    return [row for i in gltf["scenes"][0]["nodes"] for row in rows(i, None, placement())]


source, target, images = map(Path, sys.argv[1:])
gltf = json.loads(source.read_text())
data = (source.parent / gltf["buffers"][0]["uri"]).read_bytes()
schema = pa.schema([
    ("id", pa.string()),
    ("parent_id", pa.string()),
    pa.field("mesh", geomesh, metadata={
        "ARROW:extension:name": "bedrock.geomesh",
        "ARROW:extension:metadata": json.dumps({"crs": MGA_AHD.to_json_dict(), "images": images.name}),
    }),
])
pq.write_table(pa.Table.from_pylist(read(gltf, data), schema=schema), target)
pq.write_table(pa.table({
    "id": [image["name"] for image in gltf["images"]],
    "bytes": [(source.parent / image["uri"]).read_bytes() for image in gltf["images"]],
}), images)
