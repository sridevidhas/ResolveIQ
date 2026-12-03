import { CATEGORIES, PRIORITIES, STATUSES } from './constants';

const lookup = (list, value) => list.find((i) => i.value === value)?.label ?? value ?? '';
export const statusLabel = (v) => lookup(STATUSES, v);
export const priorityLabel = (v) => lookup(PRIORITIES, v);
export const categoryLabel = (v) => lookup(CATEGORIES, v);

// Consistent date/time everywhere, in the viewer's locale and timezone.
export function formatDateTime(iso) {
  if (!iso) return '-';
  return new Date(iso).toLocaleString(undefined, {
    day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
  });
}
export function formatDate(iso) {
  if (!iso) return '-';
  return new Date(iso).toLocaleDateString(undefined, { day: '2-digit', month: 'short', year: 'numeric' });
}
export function timeAgo(iso) {
  if (!iso) return '-';
  const seconds = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
  const abs = Math.abs(seconds);
  const unit = abs < 3600 ? [Math.round(abs / 60), 'm'] : abs < 86400 ? [Math.round(abs / 3600), 'h'] : [Math.round(abs / 86400), 'd'];
  const text = `${Math.max(unit[0], 1)}${unit[1]}`;
  return seconds >= 0 ? `${text} ago` : `in ${text}`;
}
export function initials(name = '') {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join('') || '?';
}
export function pluralise(n, word) {
  return `${n} ${word}${n === 1 ? '' : 's'}`;
}
export function percent(part, total) {
  return total ? Math.round((part / total) * 100) : 0;
}
