// Reads a geomesh column from a Parquet file, for a web page. Copy it and change what you need.
import { asyncBufferFromUrl, parquetReadObjects } from "https://cdn.jsdelivr.net/npm/hyparquet@1.35.3/+esm";

/**
 * The rows that have a mesh, with typed arrays that WebGL viewers take as they are.
 *
 * `columns` are the other columns to read, and `filter` is hyparquet's, such as `{ year: { $gt: 1990 } }`.
 */
export async function readGeomesh(url, { mesh = "mesh", columns, filter } = {}) {
  const file = await asyncBufferFromUrl({ url });
  const rows = await parquetReadObjects({ file, columns: columns && [...columns, mesh], filter });
  return rows
    .filter((row) => row[mesh])
    .map((row) => ({ ...row, [mesh]: { ...row[mesh], primitives: row[mesh].primitives.map(typed) } }));
}

function typed({ positions, normals, indices, ...others }) {
  return {
    ...others,
    positions: Float32Array.from(positions.flat()),
    normals: normals && Float32Array.from(normals.flat()),
    indices: Uint32Array.from(indices),
  };
}
