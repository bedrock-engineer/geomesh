// Reads a geomesh column from a Parquet file, for a web page. Copy it and change what you need.
import { asyncBufferFromUrl, parquetReadObjects } from "https://cdn.jsdelivr.net/npm/hyparquet@1.35.3/+esm";
import { compressors } from "https://cdn.jsdelivr.net/npm/hyparquet-compressors@1.1.5/+esm";

/**
 * The rows that have a mesh, with typed arrays that WebGL viewers take as they are.
 *
 * `columns` are the other columns to read, and `filter` is hyparquet's, such as `{ year: { $gt: 1990 } }`.
 * `images` is the URL of the images table, if there is one. Every texture whose image is found gets a `url`.
 */
export async function readGeomesh(url, { mesh = "mesh", columns, filter, images } = {}) {
  const [rows, imageRows] = await Promise.all([
    readRows(url, { columns: columns && [...columns, mesh], filter }),
    images ? readRows(images, { columns: ["id", "bytes"] }) : [],
  ]);
  const urls = new Map(imageRows.map(({ id, bytes }) => [id, toUrl(bytes)]));
  const meshes = rows.filter((row) => row[mesh]);
  for (const { material } of meshes.flatMap((row) => row[mesh].primitives)) {
    for (const texture of Object.values(material ?? {}).filter((value) => value?.image)) {
      const { id, bytes } = texture.image;
      texture.url = bytes ? toUrl(bytes) : urls.get(id);
    }
  }
  return meshes.map((row) => ({ ...row, [mesh]: { ...row[mesh], primitives: row[mesh].primitives.map(typed) } }));
}

async function readRows(url, options) {
  const file = await asyncBufferFromUrl({ url, byteLength: await sizeOf(url) });
  return parquetReadObjects({ file, compressors, utf8: false, ...options }); // utf8: false keeps images as bytes
}

/** hyparquet's own way to get this gives the size of the zipped file on GitHub Pages, which is too small. */
async function sizeOf(url) {
  const { headers } = await fetch(url, { headers: { Range: "bytes=0-0" } });
  const size = headers.get("Content-Range")?.split("/")[1]; // such as "bytes 0-0/1927045"
  return size ? Number(size) : undefined; // hyparquet finds it when a server gives no ranges
}

function toUrl(bytes) {
  const type = bytes[0] === 0x89 ? "image/png" : "image/jpeg";
  return URL.createObjectURL(new Blob([bytes], { type }));
}

const PER_POSITION = ["positions", "normals", "tangents", "texcoord_0", "texcoord_1", "colors"];

function typed(primitive) {
  const { indices, ...others } = primitive;
  const made = { ...others, indices: Uint32Array.from(indices) };
  for (const name of PER_POSITION.filter((name) => primitive[name])) {
    // Without normals every triangle is flat, as in glTF. So each one gets corners of its own.
    const values = primitive.normals ? primitive[name] : indices.map((i) => primitive[name][i]);
    made[name] = Float32Array.from(values.flat());
  }
  return primitive.normals ? made : { ...made, ...flat(made.positions) };
}

function flat(positions) {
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
  return { normals, indices: Uint32Array.from({ length: positions.length / 3 }, (_, i) => i) };
}

/**
 * All rows as one mesh, because a viewer is slow with thousands of small ones.
 *
 * Textures and colors are left out. `toLocal` is a matrix from the CRS to axes near the rows. `rowOf` has the number of the row for every vertex.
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
