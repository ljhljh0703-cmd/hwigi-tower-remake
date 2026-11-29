import { defineConfig, devices } from '@playwright/test'
import base from './playwright.config.mjs'

export default defineConfig({
  ...base,
  testIgnore: [],
  testMatch: ['ios-fit.spec.mjs', 'die-selection.spec.mjs'],
  projects: ['iPhone 13', 'iPhone 15'].map(name => ({
    name,
    use: { ...devices[name], browserName: 'webkit', channel: undefined, viewport: devices[name].screen },
  })),
})
