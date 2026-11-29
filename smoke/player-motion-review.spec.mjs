import { createHash } from 'node:crypto'
import { mkdir, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { expect } from '@playwright/test'
import { test } from './combat-presentation.mjs'
import { ASCENT_SAVE_KEY } from '../src/ascent-save.ts'
import save from './fixtures/player-slime-save.json' with { type: 'json' }

// Sample the visible arena on animation ticks after the engine has drawn both actors.
function observe() {
  const draw = CanvasRenderingContext2D.prototype.drawImage
  const review = window.motionReview = { phase: '', samples: [], images: [] }
  let lastActor, lastPose, lastPhase, lastCapture = -Infinity, phaseStart = 0
  CanvasRenderingContext2D.prototype.drawImage = function (img, ...args) {
    const result = draw.call(this, img, ...args)
    if (this.canvas.parentElement?.id === 'arena' && img instanceof HTMLImageElement && args.length === 4) {
      const match = new URL(img.src).pathname.match(/\/hero-([\w-]+)\.png$/)
      if (match) lastActor = { canvas: this.canvas, pose: match[1], y: args[1], h: args[3], x: args[0] }
    }
    return result
  }
  const crop = document.createElement('canvas')
  function sample(now) {
    requestAnimationFrame(sample)
    if (!review.phase || !lastActor) return
    const { canvas, pose, y, h, x } = lastActor
    // The resolve button can precede the exchange by a dice/ego presentation.
    if (review.phase === 'exchange' && lastPhase !== 'exchange' && pose.startsWith('idle')) return
    if (lastPhase !== review.phase) phaseStart = now
    const changed = lastPhase !== review.phase || lastPose !== pose
    if (changed) review.samples.push({ phase: review.phase, pose, ms: Math.round(now - phaseStart), x, y })
    // Keep the stage floor fixed through viewport resizes; preserve the actor's own displacement.
    if (review.phase === 'idle') review.groundOffset = canvas.height - (y + h * 57 / 60)
    if (changed || now - lastCapture >= 64) {
      const elapsed = Math.round(now - phaseStart)
      if (elapsed <= (review.phase === 'idle' ? 1250 : 2100)) {
        const height = Math.min(148, canvas.height)
        const top = Math.max(0, Math.min(canvas.height - height, Math.round(canvas.height - review.groundOffset - height + 20)))
        crop.width = canvas.width
        crop.height = height
        draw.call(crop.getContext('2d'), canvas, 0, top, canvas.width, height, 0, 0, canvas.width, height)
        review.images.push({ phase: review.phase, ms: elapsed, pose, png: crop.toDataURL().split(',')[1] })
      }
      lastCapture = now
    }
    lastPhase = review.phase
    lastPose = pose
  }
  requestAnimationFrame(sample)
}

for (const action of ['guard', 'attack']) {
  test(`무료 기준본과 같은 슬라임전 · ${action}`, async ({ page }) => {
    const root = process.env.HWIGI_MOTION_OUTPUT
    const assets = new Map()
    page.on('response', response => {
      const name = new URL(response.url()).pathname.split('/').at(-1)
      if (/^hero-[\w-]+\.png$/.test(name)) assets.set(name, response.body().then(bytes => createHash('sha256').update(bytes).digest('hex')))
    })
    await page.emulateMedia({ reducedMotion: 'no-preference' })
    await page.addInitScript(observe)
    await page.goto(process.env.HWIGI_SMOKE_URL)
    await page.evaluate(({key, value}) => localStorage.setItem(key, JSON.stringify(value)), {key: ASCENT_SAVE_KEY, value: save})
    await page.reload()
    await page.locator('#continue-ascent').tap()
    await expect(page.locator('#room-transition')).toBeHidden()
    const skip = page.locator('#skip-first-run')
    if (await skip.isVisible()) await skip.click()
    await expect(page.locator('#pool-dice button')).toHaveCount(3)
    await expect(page.getByText('슬라임 웅덩이', { exact: true }).first()).toBeVisible()
    await page.evaluate(() => { window.motionReview.phase = 'idle' })
    await page.waitForFunction(() => window.motionReview.images.some(f => f.phase === 'idle' && f.ms >= 1160))
    await page.evaluate(() => { window.motionReview.phase = '' })
    for (let i = 0; i < 3; i++) {
      await page.locator('#pool-dice button').first().click()
      await page.locator('#assign-' + action).click()
    }
    const resolve = page.locator('#resolve')
    await expect(resolve).toBeEnabled()
    await page.evaluate(() => { window.motionReview.phase = 'exchange' })
    await resolve.tap()
    // Native RAF, Web Animations, and timers share the same real-time presentation.
    await page.waitForFunction(() => window.motionReview.images.some(f => f.phase === 'exchange' && f.ms >= 2010))
    const unlock = page.locator('#confirm-unlock')
    const health = () => page.locator('#player-hp, #enemy-hp').evaluateAll(nodes => nodes.map(node => node.value))
    let hp
    if (action === 'guard') {
      await expect(unlock).toBeVisible({ timeout: 14000 })
      hp = await health()
      expect(hp).toEqual([22,26])
      await unlock.tap()
    }
    await expect(page.locator('#turn')).toHaveAttribute('aria-label', '2턴')
    const nextTurnHp = await health()
    if (action === 'attack') {
      hp = nextTurnHp
      expect(hp).toEqual([16,20])
    }
    const { samples, images } = await page.evaluate(() => {
      window.motionReview.phase = ''
      return { samples: window.motionReview.samples, images: window.motionReview.images }
    })
    const used = new Set(samples.map(s => s.pose))
    const exchange = samples.filter(sample => sample.phase === 'exchange').map(sample => sample.pose)
    if (action === 'attack') {
      expect(exchange.slice(0, 2)).toEqual(['attack-prepare', 'attack'])
      expect(exchange.filter(pose => pose.startsWith('attack') || pose === 'step')).toEqual(['attack-prepare', 'attack'])
    }
    const captured = new Set(images.filter(image => image.phase === 'exchange').map(image => image.pose))
    const required = action === 'guard' ? ['guard', 'guard-brace'] : ['attack-prepare', 'attack', 'hit', 'recover']
    for (const pose of required) expect(captured.has(pose), pose + ' must appear in the recorded clip').toBeTruthy()
    if (root) {
      const hashes = {}
      for (const pose of used) hashes[pose] = await assets.get('hero-'+pose+'.png')
      const dest = join(root, String(page.viewportSize().width)+'-'+action)
      await mkdir(dest, { recursive: true })
      await writeFile(join(dest,'run.json'), JSON.stringify({ viewport: page.viewportSize(), seed: save.ascent.seed, dice: save.ascent.battle.dice, action, hp, nextTurnHp, samples, hashes, images }))
    }
  })
}
