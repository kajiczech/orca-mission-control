type Child = 0 | Node | string | false | undefined
export function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls: string, ...children: Child[]) {
  const node = document.createElement(tag)
  node.className = cls
  for (const child of children) if (child) node.append(child)
  return node
}
export const div = (cls: string, ...children: Child[]) => el('div', cls, ...children)
export function button(text: string, handler: () => void, cls = '') {
  const b = el('button', cls, text)
  b.type = 'button'
  b.onclick = handler
  return b
}
