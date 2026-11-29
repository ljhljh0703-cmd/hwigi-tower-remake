import { ASCENT_SAVE_KEY } from '../src/ascent-save.ts'
import { checkpoint, encounter } from './rules-six-fixtures.mjs'

export function priestBattle(extra = {}, selected = [0], meta) {
  const run = encounter('escort', 2, 7)
  return checkpoint({
    ...run,
    meta,
    unlocks: [],
    route: { ...run.route, coins: 1 },
    battle: {
      ...run.battle, turn: 1, dice: [1, 4, 4], slots: [null, null, null], fourthDieUnlocked: undefined,
      perk: { kind: 'oath', parity: 'even' },
      loot: { ...run.battle.loot, consumables: { weight: 1 } },
      ...extra,
    },
  }, undefined, selected)
}

// Playwright runs the WebKit engine without iOS browser chrome. The surrounding
// page models the address area and the floating toolbar seen in the author photo.
function safariShell(game, top) {
  return `<!doctype html><html lang="ko"><meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
      *{box-sizing:border-box}body{margin:0;background:#30302e;color:#f6f2e9;font:14px system-ui}
      header{position:absolute;inset:0 0 auto;height:${top}px;padding:14px 16px;background:#30302e}
      header>div{display:flex;justify-content:space-between}
      .address{display:block;margin-top:24px;padding:12px 16px;border:1px solid #828079;border-radius:24px;text-align:center;background:#4c4a45}
      iframe{position:absolute;inset:${top}px 0 0;width:100%;height:calc(100% - ${top}px);border:0}
      #safari-toolbar{position:absolute;inset:auto 7% 28px;height:48px;display:flex;justify-content:space-around;align-items:center;
        border:1px solid #838077;border-radius:24px;background:#57534ed9;backdrop-filter:blur(5px);font-size:23px}
      .home{position:absolute;bottom:9px;left:34%;width:32%;height:4px;border-radius:4px;background:#ddd}
    </style>
    <header><div><strong>9:00</strong><span>Safari 표시 영역 모형</span></div>
      <span class="address">⌁　 회귀탑 미리보기　 ⟳</span></header>
    <iframe id="game" title="회귀탑" src="${game}"></iframe>
    <nav id="safari-toolbar" aria-label="가상 Safari 도구 막대"><span>‹</span><span>›</span><span>↑</span><span>▤</span><span>▢</span></nav>
    <span class="home" aria-hidden="true"></span></html>`
}

export async function openPriestBattle(page, url, { chrome = false, viewportOcclusion = 0, fixture = priestBattle() } = {}) {
  if (!fixture.restored) throw new Error('The priest checkpoint did not restore')
  await page.addInitScript(({ key, json, viewportOcclusion }) => {
    if (location.pathname.endsWith('/safari-preview.html')) return
    localStorage.setItem(key, json)
    if (viewportOcclusion) {
      const viewport = window.visualViewport
      const getHeight = Object.getOwnPropertyDescriptor(VisualViewport.prototype, 'height').get
      Object.defineProperty(viewport, 'height', { get: () => getHeight.call(viewport) - viewportOcclusion })
    }
  }, { key: ASCENT_SAVE_KEY, json: fixture.json, viewportOcclusion })
  if (!chrome) {
    await page.goto(url)
    await page.locator('#continue-ascent').tap()
    await page.locator('#room-transition').waitFor({ state: 'hidden' })
    return page
  }
  const shell = new URL('safari-preview.html', url).href
  await page.route(shell, route => route.fulfill({ contentType: 'text/html; charset=utf-8', body: safariShell(url, 119) }))
  await page.goto(shell)
  const game = page.frameLocator('#game')
  await game.locator('#continue-ascent').tap()
  await game.locator('#room-transition').waitFor({ state: 'hidden' })
  return game
}
