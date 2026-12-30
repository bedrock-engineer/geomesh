// Terrain for deck.gl that also works in Brave. deck.gl reads the heights from a canvas, and Brave changes
// some pixels of every canvas, against tracking. One step of red is 256 m, so that gives spikes.

const CELLS = 128; // per side of a tile

/** For the `fetch` of deck.gl's TerrainLayer: a mesh of the heights in one tile. */
export async function fetchTerrain(url, { loadOptions, signal }) {
  const response = await fetch(url, { signal });
  if (!response.ok) return null;
  const { data, width, height } = await pixelsOf(await response.blob());
  const { bounds, elevationDecoder, skirtHeight } = loadOptions.terrain;
  const { rScaler, gScaler, bScaler, offset } = elevationDecoder;
  const [west, south, east, north] = bounds;

  const side = CELLS + 3; // the points at the edge are there twice, the second time lower, to hide gaps between tiles
  const positions = new Float32Array(3 * side * side);
  const texCoords = new Float32Array(2 * side * side);
  const indices = [];
  let [lowest, highest] = [Infinity, -Infinity];
  for (let i = 0; i < side * side; i++) {
    const [column, row] = [(i % side) - 1, Math.floor(i / side) - 1];
    const [u, v] = [column, row].map((k) => Math.min(Math.max(k, 0), CELLS) / CELLS);
    const pixel = 4 * (Math.round(v * (height - 1)) * width + Math.round(u * (width - 1)));
    const isEdge = Math.min(column, row) < 0 || Math.max(column, row) > CELLS;
    const z = data[pixel] * rScaler + data[pixel + 1] * gScaler + data[pixel + 2] * bScaler + offset;
    positions.set([west + u * (east - west), north - v * (north - south), isEdge ? z - skirtHeight : z], 3 * i);
    texCoords.set([u, v], 2 * i);
    [lowest, highest] = [Math.min(lowest, z), Math.max(highest, z)];
    if (column <= CELLS && row <= CELLS) {
      indices.push(i, i + side, i + 1, i + 1, i + side, i + side + 1);
    }
  }
  return {
    header: { vertexCount: side * side, boundingBox: [[west, south, lowest], [east, north, highest]] },
    mode: 4, // triangles
    indices: { value: Uint32Array.from(indices), size: 1 },
    attributes: { POSITION: { value: positions, size: 3 }, TEXCOORD_0: { value: texCoords, size: 2 } },
  };
}

/** The exact colors of an image. A VideoFrame isn't a canvas, so Brave leaves it alone. */
async function pixelsOf(blob) {
  const image = await createImageBitmap(blob, { colorSpaceConversion: "none", premultiplyAlpha: "none" });
  const { width, height } = image;
  if (typeof VideoFrame === "undefined") {
    const context = new OffscreenCanvas(width, height).getContext("2d");
    context.drawImage(image, 0, 0);
    return context.getImageData(0, 0, width, height);
  }
  const frame = new VideoFrame(image, { timestamp: 0 });
  const data = new Uint8Array(4 * width * height);
  await frame.copyTo(data, { format: "RGBA", layout: [{ offset: 0, stride: 4 * width }] });
  frame.close();
  return { data, width, height };
}
