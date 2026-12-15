const PREVIEW_MARKDOWN_RE = /\[Preview:[^\]]+\]\((?<href>#preview[:/][^)]+)\)/gi

export function stripPreviewTargets(text: string): string {
  return text
    .replace(PREVIEW_MARKDOWN_RE, '')
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
}

export function extractPreviewTargets(text: string): string[] {
  const targets: string[] = []
  const seen = new Set<string>()

  for (const match of text.matchAll(PREVIEW_MARKDOWN_RE)) {
    const target = previewTargetFromMarkdownHref(match.groups?.href)

    if (target && !seen.has(target)) {
      seen.add(target)
      targets.push(target)
    }
  }

  return targets
}

export function previewMarkdownHref(target: string): string {
  return `#preview/${encodeURIComponent(target)}`
}

export function previewTargetFromMarkdownHref(href?: string): string | null {
  if (!href?.startsWith('#preview:') && !href?.startsWith('#preview/')) {
    return null
  }

  try {
    return decodeURIComponent(href.slice('#preview'.length + 1))
  } catch {
    return null
  }
}

export function previewName(target: string): string {
  try {
    const url = new URL(target)

    if (url.protocol === 'file:') {
      return decodeURIComponent(url.pathname).split(/[\\/]/).filter(Boolean).pop() || target
    }

    const file = url.pathname.split('/').filter(Boolean).pop()

    return file || url.host
  } catch {
    return target.split(/[\\/]/).filter(Boolean).pop() || target
  }
}

export function previewDisplayLabel(target: string): string {
  const escaped = previewName(target).replace(/[[\]\\]/g, '\\$&')

  return `Preview: ${escaped}`
}

export function encodeLocalFileHref(fileUrl: string): string {
  return `#local-file/${encodeURIComponent(fileUrl.trim())}`
}

export function localFileUrlFromMarkdownHref(href?: string): string | null {
  if (!href) {
    return null
  }

  if (/^file:\/\//i.test(href)) {
    return href
  }

  if (!href.startsWith('#local-file/') && !href.startsWith('#local-file:')) {
    return null
  }

  try {
    const decoded = decodeURIComponent(href.slice('#local-file'.length + 1))

    return /^file:\/\//i.test(decoded) ? decoded : null
  } catch {
    return null
  }
}

export function isLikelyLocalDirectoryUrl(fileUrl: string, labelText?: string): boolean {
  if (/\/\s*$/.test(fileUrl)) {
    return true
  }

  if (labelText && /\b(?:open\s+folder|reveal\s+in\s+finder|folder|directory)\b/i.test(labelText)) {
    return true
  }

  try {
    const parsed = new URL(fileUrl)
    const lastSegment = decodeURIComponent(parsed.pathname).split('/').filter(Boolean).pop() || ''

    return Boolean(lastSegment) && !/\.[a-z0-9]{1,8}$/i.test(lastSegment)
  } catch {
    return false
  }
}

/**
 * Streamdown's bundled `rehype-harden` unconditionally blocks `file:` URLs and
 * replaces them with `[blocked]`, while allowing `#...` fragment links.
 * Rewrite markdown `](file://...)` destinations (with balanced parens) and
 * bare `<file://...>` / `file:///...` links outside inline code into
 * `#local-file/<encoded>` so `MarkdownLink` can open, download, or reveal them.
 */
const RAW_LOCAL_TARGET_PREFIX_RE = /^(?:file:\/\/|(?:sandbox:)?(?:\/Users\/|\/home\/|\/tmp\/|\/var\/folders\/|\/private\/var\/|~\/|[A-Za-z]:[\\/]))/i

function normalizeToFileUrl(rawTarget: string): string {
  const trimmed = rawTarget.trim()
  if (/^file:\/\//i.test(trimmed)) {
    return trimmed
  }
  const withoutSandbox = trimmed.replace(/^sandbox:/i, '')
  if (/^[A-Za-z]:[\\/]/.test(withoutSandbox)) {
    return `file:///${withoutSandbox.replace(/\\/g, '/')}`
  }
  return `file://${withoutSandbox}`
}

export function rewriteFileUrlsForStreamdown(text: string): string {
  if (!text || !/(?:file:\/\/|sandbox:|\/Users\/|\/home\/|\/tmp\/|\/var\/folders\/|\/private\/var\/|~\/|[A-Za-z]:[\\/])/i.test(text)) {
    return text
  }

  return text
    .split(/(`[^`\n]+`)/g)
    .map(segment => {
      if (segment.startsWith('`')) {
        return segment
      }

      let out = ''
      let i = 0

      while (i < segment.length) {
        if (segment[i] === ']' && segment[i + 1] === '(' && RAW_LOCAL_TARGET_PREFIX_RE.test(segment.slice(i + 2, i + 26))) {
          let cursor = i + 2
          let depth = 1

          while (cursor < segment.length && depth > 0) {
            const ch = segment[cursor]

            if (ch === '\n') {
              break
            }

            if (ch === '(') {
              depth += 1
            } else if (ch === ')') {
              depth -= 1
              if (depth === 0) {
                break
              }
            }

            cursor += 1
          }

          if (depth === 0) {
            const rawTarget = segment.slice(i + 2, cursor).trim()

            out += `](${encodeLocalFileHref(normalizeToFileUrl(rawTarget))})`
            i = cursor + 1
            continue
          }
        }

        out += segment[i]
        i += 1
      }

      out = out.replace(/<(file:\/\/[^\s<>]+)>/gi, (_m, rawUrl: string) => {
        const name = previewName(rawUrl)

        return `[${name}](${encodeLocalFileHref(rawUrl)})`
      })

      return out
    })
    .join('')
}
