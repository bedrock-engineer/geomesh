// Points the dish: only the matrices of the parts that turn change, never the triangles.

/** Calls `move` with a matrix per row, now and each time the start page sends other angles. */
export function pointDish(rows, move) {
  const turn = ({ azimuth, elevation }) => move(turned(rows, azimuth, elevation));
  addEventListener("message", ({ data }) => data.azimuth !== undefined && turn(data));
  turn({ azimuth: 60, elevation: 35 });
  parent.postMessage("ready"); // the start page may have other angles by now
}

function turned(rows, azimuth, elevation) {
  const ids = rows.map((row) => row.id);
  const matrices = rows.map((row) => row.mesh.matrix);
  const isPartOf = (i, part) =>
    i >= 0 && (ids[i] === part || isPartOf(ids.indexOf(rows[i].parent_id), part));
  const turnPart = (part, axis, degrees) => {
    // Around an axis of the part itself, so this works in every CRS
    const matrix = matrices[ids.indexOf(part)];
    const rotation = rotationAround(matrix.slice(12, 15), matrix.slice(4 * axis, 4 * axis + 3), degrees);
    matrices.forEach((m, i) => isPartOf(i, part) && (matrices[i] = multiply(rotation, m)));
  };
  turnPart("elevation", 2, 90 - elevation);
  turnPart("azimuth", 1, 180 - azimuth); // parked, its front is to the south
  return matrices;
}

/** Of two 4x4 matrices, column by column. */
export function multiply(a, b) {
  return Array.from({ length: 16 }, (_, i) =>
    [0, 1, 2, 3].reduce((sum, k) => sum + a[4 * k + (i % 4)] * b[4 * (i >> 2) + k], 0),
  );
}

function rotationAround([px, py, pz], axis, degrees) {
  const [x, y, z] = axis.map((v) => v / Math.hypot(...axis));
  const c = Math.cos((degrees * Math.PI) / 180);
  const s = Math.sin((degrees * Math.PI) / 180);
  const t = 1 - c;
  const X = [t * x * x + c, t * x * y + s * z, t * x * z - s * y];
  const Y = [t * x * y - s * z, t * y * y + c, t * y * z + s * x];
  const Z = [t * x * z + s * y, t * y * z - s * x, t * z * z + c];
  const p = [0, 1, 2].map((i) => [px, py, pz][i] - X[i] * px - Y[i] * py - Z[i] * pz);
  return [...X, 0, ...Y, 0, ...Z, 0, ...p, 1];
}
