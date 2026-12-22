// Small pieces of text and HTML that every part of the page uses.
import { allowedUrl, esc } from './markdown.js'

export const SPIN = '<span class="spin" aria-hidden="true"></span>';
export const DOT = '<span class="dot"></span>';

// PLAN_REVIEW -> plan review
export const words = id => String(id || '').replace(/_/g, ' ').toLowerCase();
export const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`;
export const pill = (kind, text) => `<span class="pill ${kind}">${esc(text)}</span>`;

// `label` is HTML. A URL that is not allowed becomes a link to nowhere.
export function link(url, label, kind = 'lnk', title = ''){
  const href = allowedUrl(url) ? esc(url) : '#';
  return `<a class="${kind}" href="${href}" target="_blank"${title && ` title="${esc(title)}"`}>${label}</a>`;
}

export function ago(iso){
  const seconds = (Date.now() - new Date(iso)) / 1000;
  const text = seconds < 3600 ? `${Math.max(1, Math.round(seconds / 60))} min ago`
    : seconds < 86400 ? `${Math.round(seconds / 3600)} h ago`
    : `${Math.round(seconds / 86400)} d ago`;
  return `<span title="${esc(new Date(iso).toLocaleString())}">${text}</span>`;
}

const COMMIT_TYPE = /^(?:feat|fix|perf|style|test|refactor|docs|build|chore|ci|revert)(?:\([^)]*\))?!?:\s*/i;
const ISSUE_TAG = /^\[[A-Z]+-\d+\]\s*|\s*\[[A-Z]+-\d+\]$/g;
// "feat(cart): add totals [SHOP-1]" -> "Add totals"
export function readableTitle(text){
  return String(text || '').replace(COMMIT_TYPE, '').replace(ISSUE_TAG, '').replace(/^./, c => c.toUpperCase());
}
// "cart_page-totals" -> "Cart page totals"
export const itemTitle = id => readableTitle(id.replace(/[-_]+/g, ' '));
