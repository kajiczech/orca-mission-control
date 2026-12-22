import { allowedUrl, esc } from './markdown.js'

// PLAN_REVIEW -> plan review
export const words = id => String(id || '').replace(/_/g, ' ').toLowerCase();
export const linkTarget = value => allowedUrl(value) ? esc(value) : '#'
export const SPIN = '<span class="spin" aria-hidden="true"></span>';
export function ago(iso){
  const s = (Date.now() - new Date(iso)) / 1000;
  const rel = s < 3600 ? `${Math.max(1, Math.round(s / 60))} min ago` : s < 86400 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} d ago`;
  return `<span title="${esc(new Date(iso).toLocaleString())}">${rel}</span>`;
}
export function readableTitle(text){
  return String(text || '').replace(/^(?:feat|fix|perf|style|test|refactor|docs|build|chore|ci|revert)(?:\([^)]*\))?!?:\s*/i, '')
    .replace(/^\[[A-Z]+-\d+\]\s*|\s*\[[A-Z]+-\d+\]$/g, '').replace(/^./, c => c.toUpperCase());
}
