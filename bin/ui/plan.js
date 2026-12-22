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
