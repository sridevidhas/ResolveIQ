import { Navigate, Route, Routes } from 'react-router-dom';
import AppLayout from './components/layout/AppLayout';
import { RequireAuth, RequireRole } from './components/navigation/RouteGuards';
import { EmptyState } from './components/common/ui';
import Login from './pages/Login/Login';
import Dashboard from './pages/Dashboard/Dashboard';
import IntelligenceCenter from './pages/IntelligenceCenter/IntelligenceCenter';
import TicketList from './pages/Tickets/TicketList';
import TicketCreate from './pages/Tickets/TicketCreate';
import TicketDetail from './pages/Tickets/TicketDetail';
import CustomerList from './pages/Customers/CustomerList';
import CustomerDetail from './pages/Customers/CustomerDetail';
import Copilot from './pages/Copilot/Copilot';
import KnowledgeBase from './pages/KnowledgeBase/KnowledgeBase';
import RecurringIssues from './pages/RecurringIssues/RecurringIssues';
import SLARisk from './pages/SLARisk/SLARisk';
import Workload from './pages/Workload/Workload';
import Reports from './pages/Reports/Reports';
import Activity from './pages/Activity/Activity';
import Settings from './pages/Settings/Settings';

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RequireAuth><AppLayout /></RequireAuth>}>
        <Route index element={<Dashboard />} />
        <Route path="intelligence" element={<IntelligenceCenter />} />
        <Route path="tickets" element={<TicketList />} />
        <Route path="tickets/new" element={<TicketCreate />} />
        <Route path="tickets/:id" element={<TicketDetail />} />
        <Route path="customers" element={<CustomerList />} />
        <Route path="customers/:id" element={<CustomerDetail />} />
        <Route path="copilot" element={<Copilot />} />
        <Route path="recurring" element={<RecurringIssues />} />
        <Route path="sla" element={<SLARisk />} />
        <Route path="knowledge" element={<KnowledgeBase />} />
        <Route path="workload" element={<RequireRole roles={['admin', 'manager']}><Workload /></RequireRole>} />
        <Route path="reports" element={<Reports />} />
        <Route path="activity" element={<Activity />} />
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<EmptyState title="Page not found" message="That page does not exist." />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
