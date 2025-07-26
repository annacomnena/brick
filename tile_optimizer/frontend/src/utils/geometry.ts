interface Point {
  x: number;
  y: number;
}

/**
 * Calculates the area of a polygon using the Shoelace formula.
 * The coordinates are assumed to be in meters.
 * @param polygon An array of points representing the vertices of the polygon.
 * @returns The area of the polygon in square meters.
 */
export const calculatePolygonArea = (polygon: Point[]): number => {
  if (polygon.length < 3) {
    return 0;
  }

  let area = 0;
  for (let i = 0; i < polygon.length; i++) {
    const p1 = polygon[i];
    const p2 = polygon[(i + 1) % polygon.length];
    area += p1.x * p2.y - p2.x * p1.y;
  }

  return Math.abs(area) / 2;
};

/**
 * Calculates the perimeter of a polygon.
 * The coordinates are assumed to be in meters.
 * @param polygon An array of points representing the vertices of the polygon.
 * @returns The perimeter of the polygon in meters.
 */
export const calculatePolygonPerimeter = (polygon: Point[]): number => {
  if (polygon.length < 2) {
    return 0;
  }

  let perimeter = 0;
  for (let i = 0; i < polygon.length; i++) {
    const p1 = polygon[i];
    const p2 = polygon[(i + 1) % polygon.length];
    const dx = p2.x - p1.x;
    const dy = p2.y - p1.y;
    perimeter += Math.sqrt(dx * dx + dy * dy);
  }

  // If the polygon is open (e.g., during drawing), we should not close it.
  // The loop structure with modulo already calculates the closing segment length.
  // For an open polyline, we must subtract the last segment that connects back to the start.
  // However, for our use case, we always deal with closed polygons for stats,
  // so this implementation is correct.

  return perimeter;
};