import { expect, test, type Page } from "@playwright/test";
import { isDeepStrictEqual } from "node:util";

test.use({ hasTouch: true, viewport: { width: 390, height: 640 } });

const start = { "A-01": "Door", "B-12": "Aisle" };
const moved = { "A-01": "Door", "B-12": "Window" };

async function placement(page: Page) {
  async function bayOf(seat: string) {
    return page.getByRole("region").filter({
      has: page.getByRole("button", { name: seat, exact: true }),
    }).getAttribute("aria-label");
  }
  return { "A-01": await bayOf("A-01"), "B-12": await bayOf("B-12") };
}

async function reviewMove(page: Page, url: string) {
  const seat = page.getByRole("button", { name: "B-12", exact: true });
  const destination = page.getByRole("button", { name: "Window", exact: true });
  const move = page.getByRole("button", { name: "Move", exact: true });

  async function reset() {
    await page.goto(url);
    expect(await placement(page)).toEqual(start);
  }

  await reset();
  await seat.dragTo(destination);
  const drag = await placement(page);

  await reset();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  await expect(seat).toBeFocused();
  await page.keyboard.press("Space");
  await page.keyboard.press("m");
  await page.keyboard.press("Tab");
  await expect(destination).toBeFocused();
  expect(await placement(page)).toEqual(start);
  await page.keyboard.press("Enter");
  const keyboard = await placement(page);

  await reset();
  await seat.tap();
  await expect(seat).toHaveAttribute("aria-pressed", "true");
  if (await move.isVisible()) await move.tap();
  expect(await placement(page)).toEqual(start);
  await destination.tap();
  const taps = await placement(page);

  const findings = [];
  if (!isDeepStrictEqual(taps, moved)) findings.push("Taps alone did not move B-12 to Window.");
  return { drag, keyboard, taps, findings };
}

for (const variant of ["missed", "corrected"]) {
  test(`spatial move review: ${variant}`, async ({ page }, testInfo) => {
    const result = await reviewMove(page, `/spatial-move.html?variant=${variant}`);
    await testInfo.attach("seat-move-review", {
      body: JSON.stringify(result, null, 2), contentType: "application/json",
    });
    expect(result.drag).toEqual(moved);
    expect(result.keyboard).toEqual(moved);
    if (variant === "missed") {
      expect(result.taps).toEqual(start);
      expect(result.findings).toEqual(["Taps alone did not move B-12 to Window."]);
    } else {
      expect(result.findings).toEqual([]);
      expect(result.taps).toEqual(result.keyboard);
    }
  });
}
