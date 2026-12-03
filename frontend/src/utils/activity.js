import { priorityLabel, statusLabel } from './format';

// Turns one audit-log entry into a short readable sentence (and the note text, if any).
export function describeActivity(entry) {
  const d = entry.details || {};
  switch (entry.action) {
    case 'created': return `Created with ${priorityLabel(d.priority)} priority${d.assigned_to ? `, assigned to ${d.assigned_to}` : ''}.`;
    case 'imported': return d.created ? 'Imported from a data file.' : `Updated by file import (${(d.changed_fields || []).join(', ') || 'no field changes'}).`;
    case 'updated': return `Details changed: ${Object.keys(d.changes || {}).join(', ')}.`;
    case 'status_changed': return `Status changed from ${statusLabel(d.from)} to ${statusLabel(d.to)}.${d.resolution ? ` Resolution: ${d.resolution}` : ''}`;
    case 'assigned': return `Assigned from ${d.from || 'nobody'} to ${d.to || 'nobody'}.`;
    case 'priority_changed': return `Priority recalculated from ${priorityLabel(d.from)} to ${priorityLabel(d.to)}${d.auto ? ' (automatic)' : ''}.`;
    case 'priority_overridden': return `Priority manually changed from ${priorityLabel(d.from)} to ${priorityLabel(d.to)}. Reason: ${d.reason}`;
    case 'reopened': return `Reopened. Reason: ${d.reason}`;
    case 'note_added': return 'Added an internal note.';
    case 'ai_query': return `Asked the Copilot: "${d.question}" (${d.intent}${d.external_ai_used ? ', external AI used' : ''}).`;
    default: return entry.action_label || entry.action;
  }
}
