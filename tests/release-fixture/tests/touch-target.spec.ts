import { expect, test } from "@playwright/test";
import { fileURLToPath } from "node:url";

const assets = new URL("../../../plugins/ibm-design-language/skills/design-ui/assets/", import.meta.url);

test("adjacent touch targets own clicks at their visible edges", async ({ page }) => {
  await page.setContent(`
    <style>
      .toolbar { display: flex; gap: 12px; margin: 40px; }
      .toolbar button { width: 12px; height: 12px; padding: 0; background: gray; }
    </style>
    <div class="toolbar">
      <button class="cds-touch-target" aria-label="First"></button>
      <button class="cds-btn cds-btn--icon cds-touch-target" aria-label="Second"></button>
    </div>
    <output></output>
    <script>
      document.querySelector(".toolbar").addEventListener("click", event => {
        if (event.target.matches("button")) {
          document.querySelector("output").textContent += event.target.getAttribute("aria-label") + " ";
        }
      });
    </script>
  `);
  await page.route("https://fonts.googleapis.com/**", route => route.fulfill({ contentType: "text/css", body: "" }));
  for (const sheet of ["carbon-tokens.css", "carbon-components.css"]) {
    await page.addStyleTag({ path: fileURLToPath(new URL(sheet, assets)) });
  }

  const expected: string[] = [];
  for (const direction of ["ltr", "rtl"]) {
    await page.locator(".toolbar").evaluate((toolbar, dir) => { toolbar.setAttribute("dir", dir); }, direction);
    for (const name of ["First", "Second"]) {
      const button = page.getByRole("button", { name, exact: true });
      const box = await button.boundingBox();
      if (!box) throw new Error(`Missing visible button: ${name}`);
      for (const x of [box.x + 1, box.x + box.width - 1]) {
        await page.mouse.click(x, box.y + box.height / 2);
        expected.push(name);
        const activations = (await page.locator("output").textContent())?.trim().split(" ");
        expect(activations, `${direction}: ${name} at x=${x}`).toEqual(expected);
      }
      expect(box.width).toBeGreaterThanOrEqual(44);
      expect(box.height).toBeGreaterThanOrEqual(44);
    }
  }
});
