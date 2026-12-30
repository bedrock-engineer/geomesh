# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pyarrow"]
# ///
"""Writes a geomesh column as a .glb: a node per row, named by its id.

The nodes are in metres around a center near the meshes, because viewers draw with 32-bit numbers.
The center and the CRS are in the scene's `extras`.

    uv run to_glb.py dish.parquet dish.glb
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

Y_UP = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]])  # a CRS has z up, glTF y
FLOAT, UINT = 5126, 5125


def matrix_of(mesh):
    return np.reshape(mesh["matrix"], (4, 4)).T


def read_geomesh(path):
    """The rows as dicts with an `id` and a `mesh`, and the CRS as PROJJSON."""
    table = pq.read_table(path)
    field = next(f for f in table.schema if (f.metadata or {}).get(b"ARROW:extension:name") == b"bedrock.geomesh")
    crs = json.loads(field.metadata[b"ARROW:extension:metadata"])["crs"]
    rows = table.select(["id", field.name]).rename_columns(["id", "mesh"]).to_pylist()
    return [row for row in rows if row["mesh"]], crs


def center_of(rows):
    return np.mean([matrix_of(row["mesh"])[:3, 3] for row in rows], axis=0).round()


def to_glb(rows, crs):
    center = center_of(rows)
    to_center = np.eye(4)
    to_center[:3, 3] = -center
    data, views, accessors, materials, meshes, nodes = bytearray(), [], [], [], [], []

    def accessor(values, dtype, component, kind, **more):
        array = np.array(values, dtype)
        views.append({"buffer": 0, "byteOffset": len(data), "byteLength": array.nbytes})
        data.extend(array.tobytes())
        accessors.append({"bufferView": len(views) - 1, "componentType": component, "type": kind,
                          "count": len(array), **more})
        return len(accessors) - 1

    def material(m):
        color = m["base_color"] or [1, 1, 1, 1]
        pbr = {"baseColorFactor": color, "metallicFactor": m["metallic"] or 0,
               "roughnessFactor": 1 if m["roughness"] is None else m["roughness"]}
        made = {"name": m["name"] or "", "pbrMetallicRoughness": pbr, "doubleSided": bool(m["double_sided"]),
                "alphaMode": "BLEND" if color[3] < 1 else "OPAQUE"}
        if made not in materials:
            materials.append(made)
        return materials.index(made)

    for row in rows:
        primitives = []
        for p in row["mesh"]["primitives"]:
            corners = np.array(p["positions"], "<f4")
            bounds = {"min": corners.min(0).tolist(), "max": corners.max(0).tolist()}
            made = {"attributes": {"POSITION": accessor(corners, "<f4", FLOAT, "VEC3", **bounds)},
                    "indices": accessor(p["indices"], "<u4", UINT, "SCALAR")}
            if p["normals"]:
                made["attributes"]["NORMAL"] = accessor(p["normals"], "<f4", FLOAT, "VEC3")
            if p["material"]:
                made["material"] = material(p["material"])
            primitives.append(made)
        meshes.append({"primitives": primitives})
        matrix = Y_UP @ to_center @ matrix_of(row["mesh"])
        nodes.append({"name": row["id"], "mesh": len(meshes) - 1, "matrix": matrix.T.ravel().tolist()})

    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes))), "extras": {"center": center.tolist(), "crs": crs}}],
        "nodes": nodes, "meshes": meshes, "materials": materials, "accessors": accessors,
        "bufferViews": views, "buffers": [{"byteLength": len(data)}],
    }
    text = json.dumps(gltf).encode()
    text += b" " * (-len(text) % 4)
    return b"".join([struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(data)),
                     struct.pack("<I4s", len(text), b"JSON"), text,
                     struct.pack("<I4s", len(data), b"BIN\0"), data])


if __name__ == "__main__":
    source, target = map(Path, sys.argv[1:])
    target.write_bytes(to_glb(*read_geomesh(source)))
