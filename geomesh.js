// Reads a geomesh column from a Parquet file, for a web page. Copy it and change what you need.
import { asyncBufferFromUrl, parquetReadObjects } from "https://cdn.jsdelivr.net/npm/hyparquet@1.35.3/+esm";
import { compressors } from "https://cdn.jsdelivr.net/npm/hyparquet-compressors@1.1.5/+esm";

/**
 * The rows that have a mesh, with typed arrays that WebGL viewers take as they are.
 *
 * `columns` are the other columns to read, and `filter` is hyparquet's, such as `{ year: { $gt: 1990 } }`.
 */
export async function readGeomesh(url, { mesh = "mesh", columns, filter } = {}) {
  const file = await asyncBufferFromUrl({ url, byteLength: await sizeOf(url) });
  const rows = await parquetReadObjects({ file, compressors, columns: columns && [...columns, mesh], filter });
  return rows
    .filter((row) => row[mesh])
    .map((row) => ({ ...row, [mesh]: { ...row[mesh], primitives: row[mesh].primitives.map(typed) } }));
}

/** hyparquet's own way to get this gives the size of the zipped file on GitHub Pages, which is too small. */
async function sizeOf(url) {
  const { headers } = await fetch(url, { headers: { Range: "bytes=0-0" } });
  const size = headers.get("Content-Range")?.split("/")[1]; // such as "bytes 0-0/1927045"
  return size ? Number(size) : undefined; // hyparquet finds it when a server gives no ranges
}

function typed({ positions, normals, indices, ...others }) {
  if (!normals) {
    return { ...others, ...flat(positions, indices) };
  }
  return {
    ...others,
    positions: Float32Array.from(positions.flat()),
    normals: Float32Array.from(normals.flat()),
    indices: Uint32Array.from(indices),
  };
}

/** Without normals every triangle is flat, as in glTF. So each one gets corners of its own. */
function flat(points, indices) {
  const positions = Float32Array.from(indices.flatMap((i) => points[i]));
  const normals = new Float32Array(positions.length);
  for (let i = 0; i < positions.length; i += 9) {
    const [ax, ay, az, bx, by, bz, cx, cy, cz] = positions.subarray(i, i + 9);
    const [ux, uy, uz, vx, vy, vz] = [bx - ax, by - ay, bz - az, cx - ax, cy - ay, cz - az];
    const normal = [uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx];
    const length = Math.hypot(...normal) || 1;
    for (let k = 0; k < 9; k++) {
      normals[i + k] = normal[k % 3] / length;
    }
  }
  return { positions, normals, indices: Uint32Array.from(indices, (_, i) => i) };
}

/**
 * All rows as one mesh, because a viewer is slow with thousands of small ones.
 *
 * `toLocal` is a matrix from the CRS to axes near the rows. `rowOf` has the number of the row for every vertex.
 */
export function mergeRows(rows, toLocal, mesh = "mesh") {
  const parts = rows.flatMap((row, i) =>
    row[mesh].primitives.map((primitive) => ({ ...primitive, i, matrix: multiply(toLocal, row[mesh].matrix) })),
  );
  const size = parts.reduce((sum, { positions }) => sum + positions.length, 0);
  const merged = {
    positions: new Float32Array(size),
    normals: new Float32Array(size),
    indices: new Uint32Array(parts.reduce((sum, { indices }) => sum + indices.length, 0)),
    rowOf: new Uint32Array(size / 3),
  };
  let start = 0;
  let index = 0;
  for (const { positions, normals, indices, i, matrix: m } of parts) {
    for (const k of indices) {
      merged.indices[index++] = start / 3 + k;
    }
    merged.rowOf.fill(i, start / 3, (start + positions.length) / 3);
    for (let v = 0; v < positions.length; v += 3) {
      for (let axis = 0; axis < 3; axis++) {
        const turn = ([x, y, z]) => m[axis] * x + m[4 + axis] * y + m[8 + axis] * z;
        merged.positions[start + v + axis] = turn(positions.subarray(v, v + 3)) + m[12 + axis];
        merged.normals[start + v + axis] = turn(normals.subarray(v, v + 3));
      }
    }
    start += positions.length;
  }
  return merged;
}

/** Of two 4x4 matrices, column by column. */
export function multiply(a, b) {
  return Array.from({ length: 16 }, (_, i) =>
    [0, 1, 2, 3].reduce((sum, k) => sum + a[4 * k + (i % 4)] * b[4 * (i >> 2) + k], 0),
  );
}
