/**
 * after-pack.cjs — electron-builder afterPack hook.
 *
 * Stamps the Emmy icon + identity onto the packed Windows Emmy.exe via
 * rcedit (delegated to set-exe-identity.cjs). This runs for EVERY packed build
 * — first install, `hermes desktop`, the installer's --update rebuild, and a
 * dev's manual `npm run pack` — so the branded exe can never silently revert
 * to the stock "Electron" icon/name (the bug when the stamp lived only in
 * install.ps1, which the update path doesn't use).
 *
 * Windows-only: rcedit edits PE resources, irrelevant on macOS/Linux where the
 * app identity comes from the bundle Info.plist / desktop entry. Best-effort:
 * a stamp failure must never fail an otherwise-good build (worst case is the
 * stock icon, not a broken app), so we log and resolve rather than throw.
 *
 * electron-builder passes a context with:
 *   - electronPlatformName: 'win32' | 'darwin' | 'linux'
 *   - appOutDir:            the unpacked app directory for this target
 *   - packager.appInfo.productFilename: the exe basename (e.g. 'Emmy')
 */

const path = require('node:path')

const { stampExeIdentity } = require('./set-exe-identity.cjs')

exports.default = async function afterPack(context) {
  // Optional private, offline build. Bind the backend hash in the signed app.
  if (context.electronPlatformName === 'darwin' && process.env.EMMY_OFFLINE_BACKEND) {
    const fs = require('node:fs')
    const crypto = require('node:crypto')
    const resources = path.join(context.appOutDir, context.packager.appInfo.productFilename + '.app', 'Contents', 'Resources')
    const target = path.join(resources, 'backend.tar.gz')
    fs.copyFileSync(process.env.EMMY_OFFLINE_BACKEND, target)
    const hash = crypto.createHash('sha256')
    for await (const block of fs.createReadStream(target)) hash.update(block)
    const stamp = path.join(resources, 'install-stamp.json')
    const metadata = JSON.parse(fs.readFileSync(stamp, 'utf8'))
    metadata.offlineBackendSha256 = hash.digest('hex')
    fs.writeFileSync(stamp, JSON.stringify(metadata, null, 2))
  }
  if (context.electronPlatformName === 'darwin') {
    const app = path.join(context.appOutDir, context.packager.appInfo.productFilename + '.app')
    console.log('[mac] signing coverage', require('./check-mac-signing.cjs')(app))
  }
  if (context.electronPlatformName !== 'win32') {
    return
  }

  const productName = context.packager?.appInfo?.productFilename || 'Emmy'
  const exe = path.join(context.appOutDir, `${productName}.exe`)
  const desktopRoot = path.resolve(__dirname, '..')

  try {
    await stampExeIdentity(exe, desktopRoot)
  } catch (err) {
    // Never fail the build over a cosmetic stamp.
    console.warn(`[after-pack] exe identity stamp failed (${err.message}); Emmy.exe keeps the stock Electron icon`)
  }
}
