// Inspect a staged macOS app before requesting any private-key access.
// Skip only resource files and redundant framework aliases. Walk through
// symlinks here because @electron/osx-sign also follows them.
const fs = require('node:fs')
const path = require('node:path')
const { execFileSync } = require('node:child_process')
const rules = require('../package.json').build.mac.signIgnore.map(pattern => new RegExp(pattern))

function checkSigningPaths(appPath) {
  const root = fs.realpathSync(appPath)
  const covered = new Set()
  const aliases = new Set()
  let resources = 0
  let binaries = 0
  function walk(file, parents) {
    const real = fs.realpathSync(file)
    if (!real.startsWith(root + path.sep) || parents.has(real)) throw Error('Unsafe framework link ' + file)
    const ignored = rules.some(rule => rule.test(file))
    if (fs.statSync(file).isDirectory()) {
      if (ignored && file === real && /\.(app|framework)$/.test(file)) throw Error('Ignored code bundle ' + file)
      const next = new Set(parents).add(real)
      for (const name of fs.readdirSync(file)) walk(path.join(file, name), next)
      return
    }
    if (real !== file) {
      if (ignored) aliases.add(real)
      return
    }
    const type = execFileSync('/usr/bin/file', ['-b', file], { encoding: 'utf8' })
    if (type.includes('Mach-O')) {
      if (ignored) throw Error('Signing filter excluded native code ' + file)
      binaries++
    } else if (ignored) resources++
    covered.add(real)
  }
  walk(path.join(root, 'Contents'), new Set())
  for (const target of aliases) if (!covered.has(target)) throw Error('Missing canonical target ' + target)
  if (!binaries) throw Error('Missing native executables')
  return { binaries, resources, aliasTargets: aliases.size }
}

module.exports = checkSigningPaths
if (require.main === module) console.log(checkSigningPaths(process.argv[2]))
