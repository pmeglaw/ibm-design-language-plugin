import { expect, test } from "@playwright/test";
import { fileURLToPath } from "node:url";

const assets = new URL("../../../plugins/ibm-design-language/skills/design-ui/assets/", import.meta.url);

test("a tall modal keeps its heading, fields and actions usable at 320 × 568", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 568 });
  const values = Array.from({ length: 8 }, (_, i) => `Edit ${i + 1}`);
  const fields = values.map((_, i) => `
    <div class="cds-form-item">
      <label for="field-${i}">Setting ${i + 1}</label>
      <input class="cds-text-input" id="field-${i}" name="setting">
    </div>`).join("");
  await page.setContent(`
    <div data-modal>
      <div class="cds-modal-overlay">
        <form class="cds-modal" role="dialog" aria-labelledby="title">
          <header class="cds-modal-header"><h2 id="title">Review settings</h2></header>
          <div class="cds-modal-body">${fields}</div>
          <footer class="cds-modal-footer">
            <button class="cds-btn cds-btn--secondary" type="reset">Cancel</button>
            <button class="cds-btn cds-btn--primary" type="submit">Save</button>
          </footer>
        </form>
      </div>
    </div>
    <output></output>
    <script>
      document.querySelector("form").addEventListener("submit", event => {
        event.preventDefault();
        const settings = new FormData(event.currentTarget).getAll("setting");
        document.querySelector("output").value = JSON.stringify(settings);
      });
    </script>
  `);
  await page.route("https://fonts.googleapis.com/**", route => route.fulfill({ contentType: "text/css", body: "" }));
  for (const sheet of ["carbon-tokens.css", "carbon-components.css"]) {
    await page.addStyleTag({ path: fileURLToPath(new URL(sheet, assets)) });
  }

  const dialog = page.getByRole("dialog", { name: "Review settings" });
  const heading = dialog.getByRole("heading", { name: "Review settings" });
  const inputs = dialog.getByRole("textbox");
  const cancel = dialog.getByRole("button", { name: "Cancel" });
  const save = dialog.getByRole("button", { name: "Save" });
  async function expectFrameVisible() {
    for (const element of [heading, cancel, save]) {
      await expect(element).toBeInViewport({ ratio: 1 });
    }
  }

  await expectFrameVisible();
  const body = dialog.locator(".cds-modal-body");
  await body.hover();
  await page.mouse.wheel(0, 900);
  await expect.poll(() => body.evaluate(el => el.scrollTop)).toBeGreaterThan(0);
  await expect(inputs.last()).toBeInViewport({ ratio: 1 });
  await expectFrameVisible();
  await page.mouse.wheel(0, -900);
  await expect.poll(() => body.evaluate(el => el.scrollTop)).toBe(0);

  for (const [i, value] of values.entries()) {
    await page.keyboard.press("Tab");
    const input = inputs.nth(i);
    await expect(input).toBeFocused();
    await expect(input).toBeInViewport({ ratio: 1 });
    await page.keyboard.type(value);
    await expectFrameVisible();
  }
  await page.keyboard.press("Tab");
  await expect(cancel).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(save).toBeFocused();
  await save.click();
  await expect(page.locator("output")).toHaveText(JSON.stringify(values));
  await cancel.click();
  for (const input of await inputs.all()) await expect(input).toHaveValue("");
});
