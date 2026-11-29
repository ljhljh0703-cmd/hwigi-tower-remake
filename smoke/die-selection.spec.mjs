import { expect, test } from '@playwright/test'
import { observeDice } from './dice-sound-probe.mjs'
import { openPriestBattle, priestBattle } from './ios-fit-fixture.mjs'

test.use({ reducedMotion: 'no-preference' })

function faceShape(button) {
  const face = button.querySelector('.die-face')
  const rect = (face ?? button).getBoundingClientRect()
  const { backgroundPosition, backgroundImage } = getComputedStyle(face ?? button)
  return {
    width: Math.round(rect.width * 100) / 100, height: Math.round(rect.height * 100) / 100,
    backgroundPosition, backgroundImage,
    indicators: button.querySelector('.die-indicators')?.innerHTML,
  }
}

async function openBattle(page, settings) {
  await page.addInitScript(`if (typeof BaseAudioContext !== 'undefined' && typeof AudioBufferSourceNode !== 'undefined') {
    (${observeDice.toString()})()
  }`)
  await page.addInitScript(({ settings, measure }) => {
    localStorage.setItem('hwigi-tower.settings', JSON.stringify({ music: false, ...settings }))
    window.selectionProbe = { haptics: [], presses: {}, nudges: [] }
    Object.defineProperty(navigator, 'vibrate', { value: duration => window.selectionProbe.haptics.push(duration) })
    const animate = Element.prototype.animate
    Element.prototype.animate = function (frames, options) {
      if (options?.id === 'die-selection') window.selectionProbe.nudges.push({ frames, duration: options.duration })
      return animate.call(this, frames, options)
    }
    const shape = new Function('return (' + measure + ')')()
    document.addEventListener('pointerdown', event => {
      const button = event.target.closest('button')
      if (button) window.selectionProbe.presses[button.id] = shape(button)
    })
  }, { settings, measure: faceShape.toString() })
  await openPriestBattle(page, process.env.HWIGI_SMOKE_URL, { fixture: priestBattle({}, []) })
}

test('picking two dice preserves their artwork and marks both with a gold ring', async ({ page }) => {
  await openBattle(page, { speed: 'fast' })
  const first = page.locator('#die-0')
  const second = page.locator('#die-1')
  const reroll = page.locator('#reroll')
  const idle = await first.evaluate(faceShape)
  const startSounds = await page.evaluate(() => window.diceProbe?.sounds.length)
  await first.tap()
  await expect(first).toHaveAttribute('aria-pressed', 'true')
  const [nudge] = await page.evaluate(() => window.selectionProbe.nudges)
  expect(nudge.duration).toBe(150)
  expect(nudge.frames.map(frame => frame.transform)).toEqual([
    'translateX(0)', 'translateX(2.5px)', 'translateX(-2.5px)', 'translateX(1.5px)', 'translateX(0)',
  ])
  expect(await page.evaluate(() => window.selectionProbe.presses['die-0'])).toEqual(idle)
  expect(await first.evaluate(faceShape)).toEqual(idle)
  expect(await page.evaluate(() => window.selectionProbe.haptics)).toEqual([12])
  if (startSounds !== undefined) {
    await expect.poll(() => page.evaluate(start => window.diceProbe.sounds.slice(start)
      .filter(sound => sound.name === 'tap.wav' && Math.abs(sound.rate - 1.28) < .01).length, startSounds)).toBe(1)
  }

  await second.focus()
  await page.keyboard.press('Space')
  await expect(second).toHaveAttribute('aria-pressed', 'true')
  expect(await page.evaluate(() => window.selectionProbe.haptics)).toEqual([12])
  for (const die of [first, second]) {
    const ring = await die.evaluate(button => {
      const style = getComputedStyle(button, '::before')
      return { thickness: style.borderTopWidth, edge: style.top, motion: style.animationName, shadow: style.boxShadow }
    })
    expect(ring).toMatchObject({ thickness: '2px', edge: '-6px', motion: 'die-selection-glow' })
    expect(ring.shadow).not.toBe('none')
  }
  await expect.poll(async () => {
    const a = await first.boundingBox()
    const b = await second.boundingBox()
    return b.x - a.x - a.width
  }).toBeGreaterThanOrEqual(12)
  await first.tap()
  await expect(first).toHaveAttribute('aria-pressed', 'false')
  await expect(second).toHaveAttribute('aria-pressed', 'true')
  expect(await first.evaluate(button => getComputedStyle(button, '::before').content)).toBe('none')
  const idleReroll = await reroll.evaluate(faceShape)
  await reroll.tap()
  expect(await page.evaluate(() => window.selectionProbe.presses.reroll)).toEqual(idleReroll)
})

for (const [name, settings] of [
  ['reduced motion', { reducedMotion: true }],
  ['vibration off', { vibration: false }],
]) {
  test(`${name} keeps the ring and respects the feedback setting`, async ({ page }) => {
    await openBattle(page, settings)
    const die = page.locator('#die-0')
    await die.tap()
    await expect(die).toHaveAttribute('aria-pressed', 'true')
    const { haptics, nudges } = await page.evaluate(() => window.selectionProbe)
    expect(haptics).toEqual([])
    expect(nudges).toHaveLength(settings.reducedMotion ? 0 : 1)
    const ring = await die.evaluate(button => {
      const style = getComputedStyle(button, '::before')
      return { thickness: style.borderTopWidth, motion: style.animationName }
    })
    expect(ring).toEqual({ thickness: '2px', motion: settings.reducedMotion ? 'none' : 'die-selection-glow' })
  })
}
