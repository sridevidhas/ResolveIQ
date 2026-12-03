import { Link } from 'react-router-dom';
import { AlertOctagon, Clock, Gauge, Repeat, Sparkles, UserX } from 'lucide-react';
import { ErrorState, Skeleton } from '../common/ui';
import { timeAgo } from '../../utils/format';

const ICONS = { urgent: AlertOctagon, sla: Clock, recurring: Repeat, workload: Gauge, action: UserX };

// Shows the backend's briefing. The backend builds it from live queries and rules
// and states whether an AI model wrote it (currently never), so the label below is
// driven by `ai_generated`, not hard-coded.
export default function BriefingPanel({ state, ticketLinks }) {
  const { data, loading, error, reload } = state;
  return (
    <section className="card briefing">
      <div className="card-head">
        <h3 className="row"><Sparkles size={17} color="#c4b5fd" /> Daily briefing</h3>
        {data && <span className="badge" style={{ background: 'rgba(255,255,255,.12)', color: '#ddd6fe' }}>
          {data.ai_generated ? 'AI-generated' : 'Rule-based · live data'}
        </span>}
      </div>
      {loading && !data && <div className="stack" style={{ padding: 18 }}><Skeleton height={44} /><Skeleton height={44} /><Skeleton height={44} /></div>}
      {error && !data && <div style={{ color: '#fff' }}><ErrorState message={error} onRetry={reload} /></div>}
      {data && data.items.length === 0 && (
        <div className="item"><div className="item-title">Nothing needs attention right now.</div>
          <div className="item-detail">No critical or breached requests, no similar-issue groups, and no workload concerns.</div></div>
      )}
      {data?.items.map((item, i) => {
        const Icon = ICONS[item.kind] || Sparkles;
        return (
          <div className="item" key={i}>
            <div className="row" style={{ alignItems: 'flex-start' }}>
              <Icon size={17} color="#c4b5fd" style={{ marginTop: 3, flexShrink: 0 }} />
              <div>
                <div className="item-title">{item.title}</div>
                <div className="item-detail">{item.detail}</div>
                {ticketLinks && item.request_codes?.length > 0 && (
                  <div className="item-detail" style={{ marginTop: 4 }}>
                    <Link to={`/tickets?search=${item.request_codes[0]}`}>View {item.request_codes[0]}</Link>
                  </div>
                )}
              </div>
            </div>
          </div>
        );
      })}
      {data && <div className="item item-detail" style={{ fontSize: 12 }}>{data.note} Updated {timeAgo(data.generated_at)}.</div>}
    </section>
  );
}
