import { expect, test } from '@playwright/test'
import { openPriestBattle, priestBattle } from './ios-fit-fixture.mjs'

test('두 주사위를 화면 끝으로 끌어도 이미지와 눈이 남고 방어에 함께 놓인다', async ({ page }) => {
  await page.goto(new URL('?seed=10', process.env.HWIGI_SMOKE_URL).href)
  await page.locator('#new-ascent').tap()
  await page.getByRole('button', { name: /^방패의 기세,/ }).tap()
  await page.locator('#fork-options button').tap()

  await expect(page.locator('#room-transition')).toBeHidden()

  const first = page.locator('#die-0')
  await expect(first).toBeVisible()
  await first.focus()
  await page.keyboard.press('Space')
  await expect(first).toHaveAttribute('aria-pressed', 'true')
  await page.locator('#die-1').tap()
  const start = await first.boundingBox()
  const viewport = page.viewportSize()
  await page.mouse.move(start.x + start.width / 2, start.y + start.height / 2)
  await page.mouse.down()
  await page.mouse.move(viewport.width - 1, viewport.height - 1, { steps: 4 })
  const ghost = page.locator('.dice-drag-preview')
  await expect(ghost).toBeInViewport({ ratio: 1 })
  const tiles = ghost.locator('.die-face')
  await expect(tiles).toHaveText(['6', '3'])
  for (const tile of await tiles.all()) {
    await expect(tile).toHaveCSS('background-image', /bone\.png/)
  }
  const guard = await page.locator('#assign-guard').boundingBox()
  await page.mouse.move(guard.x + guard.width / 2, guard.y + guard.height / 2)
  await page.mouse.up()
  await expect(ghost).toHaveCount(0)
  await expect(page.locator('#guard-total')).toHaveText('9')
  await expect(page.locator('#guard-dice .die-face')).toHaveText(['6', '3'])
})

test('drag outlines only show permitted drop targets while holding a die', async ({ page }) => {
  const fixture = priestBattle({ dice: [6, 4, 4], perk: { kind: 'charge-roll' }, rerolled: true, metaTurn: { chargeDie: 0 } },
    [], { generation: 0, pool: [7], opened: [] })
  await openPriestBattle(page, process.env.HWIGI_SMOKE_URL, { fixture })
  const attack = page.locator('.slot[data-dice-zone="attack"]')
  const guard = page.locator('.slot[data-dice-zone="guard"]')
  const die = page.locator('#die-0')
  await die.tap()
  await expect(attack).toHaveCSS('outline-style', 'none')
  await expect(guard).toHaveCSS('outline-style', 'none')
  const { x, y, width, height } = await die.boundingBox()
  const target = await guard.boundingBox()
  await page.mouse.move(x + width / 2, y + height / 2)
  await page.mouse.down()
  await page.mouse.move(target.x + target.width / 2, target.y + target.height / 2, { steps: 4 })
  await expect(attack).toHaveCSS('outline-style', 'dashed')
  await expect(guard).toHaveCSS('outline-style', 'none')
  await page.mouse.up()
  await expect(attack).toHaveCSS('outline-style', 'none')
  await expect(page.locator('#pool-dice #die-0')).toBeVisible()
})
