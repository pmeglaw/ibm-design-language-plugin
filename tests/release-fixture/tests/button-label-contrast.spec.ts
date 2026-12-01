import { expect, test, type Locator } from "@playwright/test";
import { fileURLToPath } from "node:url";

const assets = new URL("../../../plugins/ibm-design-language/skills/design-ui/assets/", import.meta.url);

function luminance(rgb: number[]) {
  const [r, g, b] = rgb.map(channel => {
    const s = channel / 255;
    return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

async function expectLabelContrast(button: Locator, state: string) {
  const colors = await button.evaluate(async el => {
    // Flush the state change and measure the settled colors.
    getComputedStyle(el).backgroundColor;
    await Promise.all(el.getAnimations().map(animation => animation.finished));
    const style = getComputedStyle(el);
    const canvas = document.createElement("canvas");
    canvas.width = 2;
    canvas.height = 1;
    const ctx = canvas.getContext("2d")!;
    // Paint the fixture's surface, button fill and label in order so a
    // transparent button is measured against the surface visible behind it.
    ctx.fillStyle = getComputedStyle(document.body).backgroundColor;
    ctx.fillRect(0, 0, 2, 1);
    ctx.fillStyle = style.backgroundColor;
    ctx.fillRect(0, 0, 2, 1);
    ctx.fillStyle = style.color;
    ctx.fillRect(1, 0, 1, 1);
    const pixels = ctx.getImageData(0, 0, 2, 1).data;
    return {
      surface: Array.from(pixels.slice(0, 3)),
      label: Array.from(pixels.slice(4, 7)),
    };
  });
  const surface = luminance(colors.surface);
  const label = luminance(colors.label);
  const ratio = (Math.max(label, surface) + 0.05) / (Math.min(label, surface) + 0.05);
  expect.soft(ratio, `${state}: rgb(${colors.label}) on rgb(${colors.surface})`).toBeGreaterThanOrEqual(4.5);
}

const themes = [
  { name: "forced White", attribute: "white", scheme: "dark", background: "rgb(255, 255, 255)" },
  { name: "forced Gray 100", attribute: "g100", scheme: "light", background: "rgb(22, 22, 22)" },
  { name: "system light", attribute: "", scheme: "light", background: "rgb(255, 255, 255)" },
  { name: "system dark", attribute: "", scheme: "dark", background: "rgb(22, 22, 22)" },
] as const;

for (const theme of themes) {
  for (const variant of ["tertiary", "danger-ghost"]) {
    test(`${variant} label contrast in ${theme.name}`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: theme.scheme });
      await page.route("https://fonts.googleapis.com/**", route =>
        route.fulfill({ contentType: "text/css", body: "" }));
      await page.setContent(`<html ${theme.attribute ? `data-carbon-theme="${theme.attribute}"` : ""}>
        <body><main style="padding:32px"><button class="cds-btn cds-btn--${variant}">Action</button></main></body></html>`);
      for (const sheet of ["carbon-tokens.css", "carbon-components.css"]) {
        await page.addStyleTag({ path: fileURLToPath(new URL(sheet, assets)) });
      }
      await expect(page.locator("body")).toHaveCSS("background-color", theme.background);
      const button = page.getByRole("button", { name: "Action" });
      await expectLabelContrast(button, "rest");

      await page.keyboard.press("Tab");
      await expect(button).toBeFocused();
      expect(await button.evaluate(el => el.matches(":focus-visible"))).toBe(true);
      await expectLabelContrast(button, "keyboard focus");
      await page.keyboard.down("Space");
      await expect(page.locator("button:active")).toHaveCount(1);
      await expectLabelContrast(button, "keyboard press");
      await page.keyboard.up("Space");
      await page.locator("main").click({ position: { x: 4, y: 4 } });
      await expect(button).not.toBeFocused();

      await button.hover();
      await expect(page.locator("button:hover")).toHaveCount(1);
      await expectLabelContrast(button, "hover");
      await page.mouse.down();
      await expect(page.locator("button:active")).toHaveCount(1);
      await expectLabelContrast(button, "pressed");
      await page.mouse.up();
    });
  }
}
