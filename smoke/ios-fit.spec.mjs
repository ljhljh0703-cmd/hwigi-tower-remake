import { expect, test } from '@playwright/test'
import { openPriestBattle } from './ios-fit-fixture.mjs'

const intersects = (a, b) =>
  a.x < b.x + b.width && a.x + a.width > b.x && a.y < b.y + b.height && a.y + a.height > b.y

for (const [label, viewportOcclusion] of [['overlays the reported viewport', 0], ['shortens the visual viewport', 76]]) {
  test(`Safari toolbar ${label}`, async ({ page }) => {
    const game = await openPriestBattle(page, process.env.HWIGI_SMOKE_URL, { chrome: true, viewportOcclusion })
    const selectors = ['#reroll', '#extra-reroll', '#resolve']
    const bar = await page.locator('#safari-toolbar').boundingBox()
    for (const selector of selectors) {
      const box = await game.locator(selector).boundingBox()
      expect(box.height).toBeGreaterThanOrEqual(44)
      expect(box.y + box.height).toBeLessThanOrEqual(bar.y - 6)
    }
    const chip = game.locator('#locked-die .unlock-chip')
    await expect(chip).toContainText('하나 더')
    const chipBox = await chip.boundingBox()
    for (const indicator of await game.locator('#pool-dice .die-indicators .icon').all()) {
      expect(intersects(chipBox, await indicator.boundingBox())).toBe(false)
    }
    const item = await game.locator('#thumb-items button').boundingBox()
    const dice = await game.locator('#pool-dice').boundingBox()
    expect(Math.abs(item.y + item.height / 2 - dice.y - dice.height / 2)).toBeLessThanOrEqual(3)
    expect(item.x + item.width).toBeLessThanOrEqual(dice.x)
    await expect(game.locator('#active-perk')).toHaveAccessibleName(/짝/)
    await expect(game.locator('#active-perk .active-perk-name')).toBeHidden()
    await expect(game.locator('.slot[data-dice-zone="attack"]')).toHaveCSS('outline-style', 'none')
    await expect(game.locator('.slot[data-dice-zone="guard"]')).toHaveCSS('outline-style', 'none')

    // Verify an actual tap goes to a game control rather than the overlay.
    await expect(game.locator('#reroll')).toBeEnabled()
    await game.locator('#extra-reroll').tap()
    await expect(game.locator('#unlock-conditions')).toBeVisible()
    await game.locator('#unlock-conditions button').tap()
    await game.locator('#reroll').tap()
    await expect(game.locator('#die-0')).toHaveAttribute('aria-pressed', 'false')
    for (const die of await game.locator('#pool-dice button.die').all()) await die.tap()
    await game.locator('#assign-guard').tap()
    await game.locator('#resolve').tap()
    await expect(game.locator('#turn')).toHaveAttribute('aria-label', '2턴')
  })
}
