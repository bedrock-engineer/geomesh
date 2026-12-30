// What the four pages share: the columns, the colors, and the building that is selected.

export const COLUMNS = ["id", "year", "roof_type", "volume"];
export const PERIODS = [
  { name: "before 1945", until: 1944, color: "#8f3f2f" },
  { name: "1945 to 1969", until: 1969, color: "#d9884f" },
  { name: "1970 to 1999", until: 1999, color: "#ecd08f" },
  { name: "from 2000", until: Infinity, color: "#7fae9c" },
];
const SELECTED = "#047efb";

export function colorOf(row, selected) {
  return row.id === selected ? SELECTED : PERIODS.find(({ until }) => row.year <= until).color;
}

/** A color from 0 to 1 per vertex of merged rows. `convert` turns a hex color into three numbers. */
export function vertexColors(rows, rowOf, selected, convert) {
  const colors = rows.map((row) => convert(colorOf(row, selected)));
  return Float32Array.from({ length: 3 * rowOf.length }, (_, i) => colors[rowOf[Math.floor(i / 3)]][i % 3]);
}

/** Tells the start page which building was clicked, and calls `show` with the one to highlight. */
export function shareSelection(show) {
  addEventListener("message", ({ data }) => data.select !== undefined && show(data.select));
  return (row) => {
    const { id, year, roof_type, volume } = row ?? { id: null };
    parent.postMessage({ select: id, row: { year, roof_type, volume } });
  };
}
