import { describe, expect, it } from 'vitest'

import { localFileUrlFromMarkdownHref, rewriteFileUrlsForStreamdown } from './preview-targets'

describe('rewriteFileUrlsForStreamdown', () => {
  it('rewrites raw absolute and sandbox local markdown links so .docx and proof folders are never [blocked]', () => {
    const md = [
      'Proof bundle: [quantum_1024_spin/](sandbox:/Users/davidjohnson/Desktop/quantum_1024_spin/)',
      'Report: [Quantum_Spectral_Gap_Certification_Report.docx](/Users/davidjohnson/Desktop/Quantum_Spectral_Gap_Certification_Report.docx)'
    ].join('\n')

    const rewritten = rewriteFileUrlsForStreamdown(md)
    expect(rewritten).toContain('#local-file/')
    expect(rewritten).not.toContain('](sandbox:')
    expect(rewritten).not.toContain('](/Users/')

    const hrefs = [...rewritten.matchAll(/\]\((#local-file\/[^)]+)\)/g)].map(m => m[1])
    expect(hrefs).toHaveLength(2)
    expect(localFileUrlFromMarkdownHref(hrefs[0])).toBe('file:///Users/davidjohnson/Desktop/quantum_1024_spin/')
    expect(localFileUrlFromMarkdownHref(hrefs[1])).toBe(
      'file:///Users/davidjohnson/Desktop/Quantum_Spectral_Gap_Certification_Report.docx'
    )
  })
})
