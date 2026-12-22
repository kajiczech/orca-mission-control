// Write a test copy of the working tree that runs beside the released plugin: own name, own home folder.
// Usage: npm run package-dev -- <new folder>
import { cp, lstat, mkdir, readFile, writeFile } from 'node:fs/promises'
import { execFileSync } from 'node:child_process'
import { dirname, join, resolve } from 'node:path'

const target = process.argv[2] && resolve(process.env.INIT_CWD || '.', process.argv[2])
if (!target) throw Error('Usage: npm run package-dev -- <new folder>')
await mkdir(target) // fails when it exists, so no old file stays in the package
const root = resolve(import.meta.dirname, '..')
const files = execFileSync('git', ['-C', root, 'ls-files', '-z'], { encoding: 'utf8' }).split('\0')
for (const name of files.filter(Boolean)) {
  const from = join(root, name)
  if (name === 'AGENTS.md' || !(await lstat(from).catch(() => null))?.isFile()) continue
  await mkdir(dirname(join(target, name)), { recursive: true })
  await cp(from, join(target, name))
}

async function change(name, from, to) {
  const text = await readFile(join(target, name), 'utf8')
  if (text.split(from).length !== 2) throw Error(`Expected ${from} once in ${name}`)
  await writeFile(join(target, name), text.replace(from, to))
}
await change('orca/src/home.ts', "'mission-control'", "'mission-control-dev'")
await change('orca-plugin.json', '"Mission Control (beta)"', '"Mission Control (dev)"')
await change('orca-plugin.json', '"title": "Mission Control"', '"title": "Mission Control (dev)"')
console.log(target)
