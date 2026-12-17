const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
const os = require('node:os')
const test = require('node:test')
const crypto = require('node:crypto')
const source = fs.readFileSync(path.join(__dirname, '../electron/main.cjs'), 'utf8')
const version = require('../package.json').version
function load(name, scope) {
  const expression = new RegExp('^(?:async )?function ' + name + '\\([\\s\\S]*?^}', 'm')
  return vm.runInNewContext('(' + source.match(expression)[0] + ')', { fs, path, crypto, ...scope })
}
function home(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'emmy-update-'))
  t.after(() => fs.rmSync(root, {recursive:true, force:true}))
  return root
}
test('only an explicitly provisioned matching version selects a private installation', t => {
  const resolve = load('resolveInstalledRoot')
  const base = home(t)
  const normal = path.join(base, 'hermes-agent')
  const local = path.join(base, 'private-backends', version, 'hermes-agent')
  assert.equal(resolve(base, version, true), normal)
  fs.mkdirSync(local, {recursive:true})
  const stamp = path.join(local, '.hermes-bootstrap-complete')
  fs.writeFileSync(stamp, JSON.stringify({schemaVersion:1, source:'private', pinnedCommit:'a'.repeat(40), desktopVersion:version}))
  assert.throws(() => resolve(base, version, true), /Incomplete private/)
  for (const file of ['robin/main.py','venv/bin/python']) {
    fs.mkdirSync(path.dirname(path.join(local, file)), {recursive:true})
    fs.writeFileSync(path.join(local, file), '')
  }
  assert.equal(resolve(base, version, true), local)
  assert.equal(resolve(base, version, false), normal)
  assert.equal(resolve(base, 'other', true), normal)
})
test('bad public digest stops before extraction and preserves the installed backend', async t => {
  const base = home(t)
  const old = path.join(base,'hermes-agent')
  fs.mkdirSync(old)
  fs.writeFileSync(path.join(old,'keep'), 'original')
  const install = load('installBundledBackend', {
    HERMES_HOME:base, ACTIVE_HERMES_ROOT:old, IS_PACKAGED:true,
    app:{getVersion:()=>version}, process:{platform:'darwin',arch:'arm64'},
    INSTALL_STAMP:{downloadSha256:'0'.repeat(64)}, rememberLog:()=>{},
    readBootstrapMarker:()=>null, isRobinSourceRoot:()=>false,
    spawnAwait:async (cmd, args) => {
      assert.equal(cmd,'curl')
      fs.writeFileSync(args[args.indexOf('-o')+1], 'untrusted')
    }
  })
  await assert.rejects(install(), /checksum mismatch/)
  assert.equal(fs.readFileSync(path.join(old,'keep'),'utf8'), 'original')
})
