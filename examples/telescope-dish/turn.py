# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pyarrow"]
# ///
"""Points the dish. Only the matrices change; the triangles stay as they are.

    uv run turn.py dish.parquet turned.parquet --azimuth 60 --elevation 35
"""

import argparse

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

parser = argparse.ArgumentParser()
parser.add_argument("source")
parser.add_argument("target")
parser.add_argument("--azimuth", type=float, default=180, help="degrees clockwise from north")
parser.add_argument("--elevation", type=float, default=90, help="degrees above the horizon")
arguments = parser.parse_args()

table = pq.read_table(arguments.source)
mesh = table["mesh"].combine_chunks()
matrices = mesh.field("matrix").flatten().to_numpy().reshape(-1, 4, 4).swapaxes(1, 2).copy()
ids, parents = table["id"].to_pylist(), table["parent_id"].to_pylist()


def is_part_of(i, part):
    return ids[i] == part or (parents[i] is not None and is_part_of(ids.index(parents[i]), part))


def turn(part, axis, degrees):
    """Turns a part, and all that is mounted on it, around an axis of the part before it was turned."""
    pivot = matrices[ids.index(part), :3, 3].copy()
    x, y, z = axis / np.linalg.norm(axis)
    cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    angle = np.radians(degrees)
    rotation = np.eye(4)
    rotation[:3, :3] = np.eye(3) + np.sin(angle) * cross + (1 - np.cos(angle)) * cross @ cross
    rotation[:3, 3] = pivot - rotation[:3, :3] @ pivot
    for i in range(len(ids)):
        if is_part_of(i, part):
            matrices[i] = rotation @ matrices[i]


turn("elevation", matrices[ids.index("elevation"), :3, 2], 90 - arguments.elevation)
turn("azimuth", np.array([0, 0, 1]), 180 - arguments.azimuth)  # its front is glTF's: south

flat = pa.array(matrices.swapaxes(1, 2).ravel())
turned = pa.StructArray.from_arrays([pa.FixedSizeListArray.from_arrays(flat, 16), mesh.field("primitives")],
                                    fields=list(mesh.type))
position = table.schema.get_field_index("mesh")
pq.write_table(table.set_column(position, table.schema.field("mesh"), turned), arguments.target)
