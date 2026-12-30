# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pyarrow"]
# ///
"""Writes a geomesh column as a .glb: a node per row, named by its id.

The nodes are in metres around a center near the meshes, because viewers draw with 32-bit numbers.
The center and the CRS are in the scene's `extras`. An images table has to be a local file.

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
ATTRIBUTES = {"normals": ("NORMAL", "VEC3"), "tangents": ("TANGENT", "VEC4"), "colors": ("COLOR_0", "VEC4"),
              "texcoord_0": ("TEXCOORD_0", "VEC2"), "texcoord_1": ("TEXCOORD_1", "VEC2")}
SAMPLER = {"nearest": 9728, "linear": 9729, "nearest_mipmap_nearest": 9984, "linear_mipmap_nearest": 9985,
           "nearest_mipmap_linear": 9986, "linear_mipmap_linear": 9987,
           "clamp_to_edge": 33071, "mirrored_repeat": 33648, "repeat": 10497}


def matrix_of(mesh):
    return np.reshape(mesh["matrix"], (4, 4)).T


def textures_of(material):
    return {name: texture for name, texture in (material or {}).items() if name.endswith("_texture") and texture}


def read_geomesh(path):
    """The rows as dicts with an `id` and a `mesh` with its images, and the CRS as PROJJSON."""
    table = pq.read_table(path)
    field = next(f for f in table.schema if (f.metadata or {}).get(b"ARROW:extension:name") == b"bedrock.geomesh")
    about = json.loads(field.metadata[b"ARROW:extension:metadata"])
    rows = [row for row in table.select(["id", field.name]).rename_columns(["id", "mesh"]).to_pylist() if row["mesh"]]
    if "images" in about:
        images = pq.read_table(Path(path).parent / about["images"], columns=["id", "bytes"]).to_pydict()
        images = dict(zip(images["id"], images["bytes"]))
        for texture in (t for row in rows for p in row["mesh"]["primitives"] for t in textures_of(p["material"]).values()):
            if texture["image"].get("id") is not None:
                texture["image"] = {"bytes": images[texture["image"]["id"]]}
    return rows, about["crs"]


def center_of(rows):
    return np.mean([matrix_of(row["mesh"])[:3, 3] for row in rows], axis=0).round()


def to_glb(rows, crs):
    center = center_of(rows)
    to_center = np.eye(4)
    to_center[:3, 3] = -center
    data, views, accessors, materials, meshes, nodes = bytearray(), [], [], [], [], []
    images, samplers, textures, image_numbers = [], [], [], {}

    def view(content):
        views.append({"buffer": 0, "byteOffset": len(data), "byteLength": len(content)})
        data.extend(content + b"\0" * (-len(content) % 4))
        return len(views) - 1

    def number_of(made, all_made):
        if made not in all_made:
            all_made.append(made)
        return all_made.index(made)

    def accessor(values, dtype, component, kind, **more):
        array = np.array(values, dtype)
        view(array.tobytes())
        accessors.append({"bufferView": len(views) - 1, "componentType": component, "type": kind,
                          "count": len(array), **more})
        return len(accessors) - 1

    def texture(t):
        content = t["image"]["bytes"]
        if content not in image_numbers:  # an image that several meshes use is stored once
            image_numbers[content] = len(images)
            kind = "image/png" if content.startswith(b"\x89PNG") else "image/jpeg"
            images.append({"bufferView": view(content), "mimeType": kind})
        names = {"wrap_s": "wrapS", "wrap_t": "wrapT", "mag_filter": "magFilter", "min_filter": "minFilter"}
        sampler = {gltf: SAMPLER[t[name]] for name, gltf in names.items() if t.get(name)}
        made = {"source": image_numbers[content], "sampler": number_of(sampler, samplers)}
        more = {name: t[name] for name in ("scale", "strength") if t.get(name) is not None}
        return {"index": number_of(made, textures), "texCoord": t.get("texcoord") or 0, **more}

    def material(m):
        found = {name: texture(t) for name, t in textures_of(m).items()}

        def value(name, without_texture, texture_name):
            return m[name] if m.get(name) is not None else 1 if texture_name in found else without_texture

        color = m["base_color"] or [1, 1, 1, 1]
        pbr = {"baseColorFactor": color,
               "metallicFactor": value("metallic", 0, "metallic_roughness_texture"),
               "roughnessFactor": value("roughness", 1, "metallic_roughness_texture")}
        emissive = value("emissive", 0, "emissive_texture")
        made = {"name": m["name"] or "", "pbrMetallicRoughness": pbr, "doubleSided": bool(m["double_sided"]),
                "alphaMode": (m.get("alpha_mode") or ("blend" if color[3] < 1 else "opaque")).upper(),
                "emissiveFactor": emissive if isinstance(emissive, list) else [emissive] * 3}
        if made["alphaMode"] == "MASK" and m.get("alpha_cutoff") is not None:
            made["alphaCutoff"] = m["alpha_cutoff"]
        for name, gltf, owner in [("base_color", "baseColor", pbr), ("metallic_roughness", "metallicRoughness", pbr),
                                  ("normal", "normal", made), ("occlusion", "occlusion", made),
                                  ("emissive", "emissive", made)]:
            if f"{name}_texture" in found:
                owner[f"{gltf}Texture"] = found[f"{name}_texture"]
        return number_of(made, materials)

    for row in rows:
        primitives = []
        for p in row["mesh"]["primitives"]:
            corners = np.array(p["positions"], "<f4")
            bounds = {"min": corners.min(0).tolist(), "max": corners.max(0).tolist()}
            made = {"attributes": {"POSITION": accessor(corners, "<f4", FLOAT, "VEC3", **bounds)},
                    "indices": accessor(p["indices"], "<u4", UINT, "SCALAR")}
            for name, (attribute, kind) in ATTRIBUTES.items():
                if p.get(name):
                    made["attributes"][attribute] = accessor(p[name], "<f4", FLOAT, kind)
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
        **{name: made for name, made in [("images", images), ("samplers", samplers), ("textures", textures)] if made},
    }
    text = json.dumps(gltf).encode()
    text += b" " * (-len(text) % 4)
    return b"".join([struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(data)),
                     struct.pack("<I4s", len(text), b"JSON"), text,
                     struct.pack("<I4s", len(data), b"BIN\0"), data])


if __name__ == "__main__":
    source, target = map(Path, sys.argv[1:])
    target.write_bytes(to_glb(*read_geomesh(source)))
