import { Marked } from '../vendor/marked.js'

export const esc = value => String(value ?? '').replace(/[&<>"']/g, c =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[c])

// The panel and the standalone page have different origins. Resolve relative
// references against an HTTP base for validation only, then keep them relative.
export function allowedUrl(value) {
  if (typeof value !== 'string' || !value.trim() || /[\u0000-\u001f\u007f\\]/.test(value)
      || value.trimStart().startsWith('//')) return false
  try {
    const { protocol } = new URL(value, 'https://dashboard.invalid/')
    return protocol === 'https:' || protocol === 'http:'
  } catch {
    return false
  }
}

// Marked provides formatted inline HTML for link labels. Attribute values
// always go through esc, including ampersands in character references.
const titleAttr = title => title ? ' title="' + esc(title) + '"' : ''
const parser = new Marked({ renderer: {
  html: esc,
  link(href, title, label) {
    return allowedUrl(href) ? '<a href="' + esc(href) + '"' + titleAttr(title) + '>' + label + '</a>' : label
  },
  image(href, title, alt) {
    return allowedUrl(href) ? '<img src="' + esc(href) + '" alt="' + esc(alt) + '"' + titleAttr(title) + '>' : esc(alt)
  },
} })

export function renderMarkdown(text) {
  return parser.parse(text)
}
