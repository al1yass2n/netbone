import assert from "node:assert/strict";
import test from "node:test";
import { loadSource } from "./sourceModule.mjs";

const { matrixInk } = await loadSource("/src/chart.ts");
const { shortCitation } = await loadSource("/src/utils.ts");

function luminance(color) {
  const [r, g, b] = color.map((part) => {
    const value = part / 255;
    return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

for (const [name, color] of [["teal", [15, 118, 110]], ["orange", [194, 65, 12]]]) {
  test(`numbers stay readable on every ${name} heatmap shade`, () => {
    for (let step = 0; step <= 100; step += 1) {
      const alpha = step / 100;
      const cell = luminance(color.map((part) => part * alpha + 255 * (1 - alpha)));
      const ink = matrixInk(color, alpha) === "#ffffff" ? 1 : 0;
      const contrast = (Math.max(cell, ink) + 0.05) / (Math.min(cell, ink) + 0.05);
      assert.ok(contrast >= 4.5, `${name} at ${alpha}: ${contrast.toFixed(2)}`);
    }
  });
}

test("a paper link names its authors and year", () => {
  assert.equal(shortCitation("Yassin, A., Cherifi, H., Seba, H., & Togni, O. (2026). A title."), "Yassin et al. 2026");
  assert.equal(shortCitation("Coscia, M., & Neffke, F. M. H. (2017). A title."), "Coscia & Neffke 2017");
  assert.equal(shortCitation("Freeman, L. C. (1977). A title."), "Freeman 1977");
  assert.equal(shortCitation("No date here"), "Paper");
});
