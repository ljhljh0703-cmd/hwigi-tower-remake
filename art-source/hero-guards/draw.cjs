const { execFileSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')

const source = path.resolve(__dirname, '../hero')
const output = path.resolve(__dirname, 'art')
execFileSync(process.env.PYTHON || 'python', [
  path.join(source, 'build_actor.py'), output, '--edited', path.join(source, 'hero.aseprite'),
], { stdio: 'inherit' })
fs.cpSync(path.join(output, 'guard-parts'), path.join(output, 'layers'), { recursive: true })
fs.copyFileSync(path.join(output, 'hero.json'), path.join(output, 'sword.json'))
