import { renderMarkdown } from './markdown.js'

const doc = document.getElementById('doc')
const source = doc.textContent
try {
  doc.innerHTML = renderMarkdown(source)
} catch {
  doc.style.whiteSpace = 'pre-wrap'
}
document.addEventListener('click', event => {
  const agent = event.target.closest('.agents a[href^="/agent?"]')
  if (!agent) return
  event.preventDefault()
  fetch(agent.getAttribute('href'), {method: 'POST', headers: {'X-Mission-Control': 'agent'}})
    .then(async response => { if (!response.ok) alert(await response.text()) })
    .catch(() => alert('Mission Control does not answer. Check that the dashboard runs.'))
})

// Keep the original code block readable if a diagram cannot be rendered.
const blocks = doc.querySelectorAll('pre code.language-mermaid')
if (blocks.length) {
  await new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = '/vendor/mermaid.min.js'
    script.onload = resolve
    script.onerror = reject
    document.head.append(script)
  })
  const mermaid = window.mermaid
  mermaid.initialize({startOnLoad:false, securityLevel:'sandbox',
    theme:matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'default'})
  for (const [i, block] of blocks.entries()) {
    try {
      const { svg } = await mermaid.render('diagram-' + i, block.textContent)
      const chart = document.createElement('div')
      chart.className = 'mermaid'
      chart.innerHTML = svg
      block.parentElement.replaceWith(chart)
    } catch {
      block.title = 'Could not render this diagram'
    }
  }
}
