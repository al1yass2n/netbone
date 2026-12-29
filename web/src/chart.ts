/**
 * Figures carry their colours inline so a downloaded SVG or PNG looks the same anywhere.
 * These series colours match the theme's graph colours in light mode. On screen, dark mode
 * recolours each element through its class (see "Charts" in theme.css).
 */
export const FIGURE_COLORS = ["#0f766e", "#c2410c", "#6d4fc2", "#a16207", "#1d6fa5", "#be185d"];

function seriesIndex(index: number): number {
  return ((index % FIGURE_COLORS.length) + FIGURE_COLORS.length) % FIGURE_COLORS.length;
}

export function figureColor(index: number): string {
  return FIGURE_COLORS[seriesIndex(index)] ?? "#0f766e";
}

/** The same series colours as theme variables, for page elements such as legends and the network preview. */
export const SERIES_COLORS = ["var(--accent)", "var(--second)", "var(--graph-3)", "var(--graph-4)", "var(--graph-5)", "var(--graph-6)"];

export function seriesColor(index: number): string {
  return SERIES_COLORS[seriesIndex(index)] ?? "var(--accent)";
}

/** The class that lets dark mode recolour a series on screen. */
export function seriesClass(index: number): string {
  return `figure-series-${seriesIndex(index)}`;
}

/** Height of the title and description drawn at the top of a figure. */
export const FIGURE_HEADER = 70;

/**
 * The page already names a figure in the menu above it, so on screen the frame starts below the
 * drawn title. A download goes back to the full frame, where the figure has to explain itself.
 */
export function figureFrame(width: number, height: number): { viewBox: string; "data-full-frame": string } {
  return { viewBox: `0 ${FIGURE_HEADER} ${width} ${height - FIGURE_HEADER}`, "data-full-frame": `0 0 ${width} ${height}` };
}

/**
 * The number color with the most contrast on a heatmap cell that tints white paper. Pure black is
 * deliberate: the middle shades are too dark for soft black and too light for white. Dark mode
 * recolors it through the "figure-ink" class.
 */
export function matrixInk(color: readonly number[], alpha: number): "#ffffff" | "#000000" {
  const [r = 0, g = 0, b = 0] = color.map((part) => {
    const value = (part * alpha + 255 * (1 - alpha)) / 255;
    return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  const paper = 0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05;
  return 1.05 / paper > paper / 0.05 ? "#ffffff" : "#000000";
}

/** Round axis ticks (steps of 1, 2, 2.5 or 5 × 10^k) that cover [min, max]. Counts step by whole numbers. */
export function niceTicks(min: number, max: number, target = 5, integer = false): number[] {
  if (!Number.isFinite(min) || !Number.isFinite(max)) return [0, 1];
  if (max <= min) max = min + 1;
  const raw = (max - min) / Math.max(1, target);
  const power = 10 ** Math.floor(Math.log10(raw));
  const factors = integer ? [1, 2, 5, 10] : [1, 2, 2.5, 5, 10];
  const nice = (factors.find((factor) => factor * power >= raw) ?? 10) * power;
  const step = integer ? Math.max(1, Math.round(nice)) : nice;
  const start = Math.floor(min / step + 1e-9) * step;
  const ticks: number[] = [];
  for (let value = start; value < max + step - 1e-9; value += step) ticks.push(Number(value.toPrecision(12)));
  return ticks;
}

/** Whole-number ticks for ranks, which start at 1. */
export function rankTicks(min: number, max: number): number[] {
  const ticks = niceTicks(min, max).map(Math.round).filter((tick) => tick >= Math.ceil(min) && tick <= Math.floor(max));
  return [...new Set(ticks.length ? ticks : [Math.round(min)])];
}
