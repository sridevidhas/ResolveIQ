// Single source of truth for labels and navigation. Values match the Django choices.
export const STATUSES = [
  { value: 'new', label: 'New' },
  { value: 'open', label: 'Open' },
  { value: 'in_progress', label: 'In Progress' },
  { value: 'waiting_customer', label: 'Waiting for Customer' },
  { value: 'resolved', label: 'Resolved' },
  { value: 'closed', label: 'Closed' },
];
export const PRIORITIES = [
  { value: 'critical', label: 'Critical' },
  { value: 'high', label: 'High' },
  { value: 'medium', label: 'Medium' },
  { value: 'low', label: 'Low' },
];
export const CATEGORIES = [
  { value: 'payment', label: 'Payment' },
  { value: 'login', label: 'Login and authentication' },
  { value: 'technical', label: 'Technical issue' },
  { value: 'billing', label: 'Billing' },
  { value: 'account_access', label: 'Account access' },
  { value: 'outage', label: 'Service outage' },
  { value: 'general', label: 'General enquiry' },
];
export const SEVERITIES = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
  { value: 'critical', label: 'Critical' },
];
export const IMPACTS = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
];
export const SLA_FILTERS = [
  { value: 'breached', label: 'SLA breached' },
  { value: 'at_risk', label: 'Approaching SLA' },
  { value: 'on_track', label: 'Within SLA' },
];
export const AUDIT_ACTIONS = [
  { value: 'created', label: 'Created' },
  { value: 'imported', label: 'Imported' },
  { value: 'updated', label: 'Details updated' },
  { value: 'status_changed', label: 'Status changed' },
  { value: 'assigned', label: 'Assigned' },
  { value: 'priority_changed', label: 'Priority recalculated' },
  { value: 'priority_overridden', label: 'Priority overridden' },
  { value: 'note_added', label: 'Internal note' },
  { value: 'reopened', label: 'Reopened' },
  { value: 'ai_query', label: 'Copilot query' },
];

export const PRIORITY_COLORS = { critical: '#dc2626', high: '#ea580c', medium: '#d97706', low: '#94a3b8' };
export const STATUS_COLORS = {
  new: '#7c3aed', open: '#3b82f6', in_progress: '#2563eb',
  waiting_customer: '#d97706', resolved: '#16a34a', closed: '#94a3b8',
};
export const CATEGORY_COLORS = ['#2563eb', '#7c3aed', '#3b82f6', '#ea580c', '#d97706', '#dc2626', '#64748b'];

export const ROLE_LABELS = { admin: 'Admin', manager: 'Support Manager', agent: 'Support Agent' };

// Sidebar structure. `roles` limits who sees an item (the backend enforces it regardless).
export const NAV = [
  { section: 'Main', items: [
    { to: '/', label: 'Overview', icon: 'LayoutDashboard', end: true },
    { to: '/intelligence', label: 'Intelligence Center', icon: 'Sparkles' },
    { to: '/tickets', label: 'Tickets', icon: 'Ticket' },
    { to: '/customers', label: 'Customers', icon: 'Users' },
  ] },
  { section: 'Intelligence', items: [
    { to: '/recurring', label: 'Recurring Issues', icon: 'Repeat' },
    { to: '/sla', label: 'SLA Risk Radar', icon: 'Radar' },
    { to: '/knowledge', label: 'Knowledge Base', icon: 'BookOpen' },
  ] },
  { section: 'Operations', items: [
    { to: '/workload', label: 'Agent Workload', icon: 'Gauge', roles: ['admin', 'manager'] },
    { to: '/reports', label: 'Reports & Analytics', icon: 'BarChart3' },
    { to: '/activity', label: 'Activity History', icon: 'History' },
  ] },
  { section: 'Account', items: [
    { to: '/settings', label: 'Profile & Settings', icon: 'Settings' },
  ] },
];
