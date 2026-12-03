import { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { BookOpen, Bot, Database, MessageSquarePlus, RefreshCw, Send, Sparkles, Trash2, TriangleAlert } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { askCopilot, copilotStatus } from '../../api/assistantApi';
import { useFetch } from '../../hooks/useFetch';
import { Button, Card } from '../../components/common/ui';
import { PriorityBadge, SlaBadge, StatusBadge } from '../../components/common/Badges';
import { ConfirmDialog } from '../../components/modals/Modal';
import { timeAgo } from '../../utils/format';

const SUGGESTIONS = [
  'Which tickets need immediate attention?',
  'Which customers have unresolved payment complaints?',
  'Are multiple customers reporting similar problems?',
  'Summarise customer C101\'s recent complaint history.',
  'Which requests are approaching their SLA deadlines?',
  'What should the support team investigate first?',
];

const SOURCES = {
  database: { label: 'Database answer', icon: Database, cls: 'b-db', help: 'Counted and listed directly from your live ticket records.' },
  'database+tfidf': { label: 'Database + similarity search', icon: Database, cls: 'b-db', help: 'Records come from the database; grouping uses text similarity (TF-IDF).' },
  'knowledge-base': { label: 'Knowledge base', icon: BookOpen, cls: 'b-db', help: 'Matched against knowledge-base articles.' },
  'database+claude': { label: 'AI-generated summary', icon: Sparkles, cls: 'b-ai', help: 'Text written by an external AI model from masked records. Verify against the request IDs listed.' },
};

// Answers are plain text from the backend: lines starting with "- " are bullets.
// Rendered as text nodes (never as HTML), so the content cannot inject markup.
function AnswerText({ text }) {
  const blocks = [];
  let bullets = [];
  const flush = () => { if (bullets.length) { blocks.push(<ul key={`u${blocks.length}`}>{bullets.map((b, i) => <li key={i}>{b}</li>)}</ul>); bullets = []; } };
  text.split('\n').forEach((line) => {
    if (line.startsWith('- ')) bullets.push(line.slice(2));
    else { flush(); if (line.trim()) blocks.push(<p key={`p${blocks.length}`}>{line}</p>); }
  });
  flush();
  return <div className="answer">{blocks}</div>;
}

function AssistantMessage({ m, onFollowUp }) {
  const src = SOURCES[m.method] || SOURCES.database;
  const Icon = src.icon;
  return (
    <div className={`msg-ai ${m.method === 'database+claude' ? '' : 'is-db'}`}>
      <div className="bubble">
        <div className="row wrap" style={{ marginBottom: 8 }}>
          <span className={`badge ${src.cls}`} title={src.help}><Icon size={12} /> {src.label}</span>
          {m.request_codes.length > 0 && <span className="muted" style={{ fontSize: 12.5 }}>{m.request_codes.length} supporting request(s)</span>}
        </div>
        <AnswerText text={m.answer} />
        {m.ai?.note && <div className={`callout ${m.method === 'database+claude' ? 'violet' : 'amber'}`} style={{ marginTop: 10 }}>{m.ai.note}</div>}

        {m.evidence.length > 0 && (
          <div style={{ marginTop: 12 }}>
            <div className="muted" style={{ fontSize: 12, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '.05em', marginBottom: 6 }}>Evidence from your records</div>
            <div className="table-wrap" style={{ border: '1px solid var(--border)', borderRadius: 8 }}>
              <table className="table">
                <thead><tr><th>Request</th><th>Customer</th><th>Subject</th><th>Priority</th><th>Status</th><th>SLA</th><th>Updated</th></tr></thead>
                <tbody>
                  {m.evidence.map((e) => (
                    <tr key={e.request_code}>
                      <td className="mono nowrap"><Link to={`/tickets/${e.ticket_id}`}>{e.request_code}</Link></td>
                      <td className="nowrap">{e.customer_id}</td>
                      <td style={{ minWidth: 160 }}>{e.subject}</td>
                      <td><PriorityBadge priority={e.priority} /></td>
                      <td><StatusBadge status={e.status} /></td>
                      <td className="nowrap">{e.sla}</td>
                      <td className="nowrap muted" title={e.updated_at}>{timeAgo(e.updated_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {m.knowledge?.length > 0 && (
          <div style={{ marginTop: 12 }}>
            <div className="muted" style={{ fontSize: 12, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '.05em', marginBottom: 6 }}>Relevant knowledge-base articles</div>
            <div className="stack" style={{ gap: 8 }}>
              {m.knowledge.map((a) => (
                <Link key={a.id} to={`/knowledge?article=${a.id}`} className="callout violet" style={{ textDecoration: 'none' }}>
                  <strong><BookOpen size={13} style={{ verticalAlign: -2 }} /> {a.title}</strong>
                  <div style={{ marginTop: 2 }}>{a.excerpt}{a.excerpt.length >= 200 ? '...' : ''}</div>
                </Link>
              ))}
            </div>
          </div>
        )}

        {m.suggestions?.length > 0 && (
          <div style={{ marginTop: 12 }}>
            <div className="muted" style={{ marginBottom: 6 }}>Questions I can answer:</div>
            <div className="suggest">{m.suggestions.slice(0, 6).map((s) => <button key={s} className="chip" onClick={() => onFollowUp(s)}>{s}</button>)}</div>
          </div>
        )}
        <div className="muted" style={{ fontSize: 12, marginTop: 10 }} title={m.freshness?.note}>
          Data as of {new Date(m.freshness.generated_at).toLocaleTimeString()} · live database query, not cached
        </div>
      </div>
    </div>
  );
}

export default function Copilot() {
  const { user } = useAuth();
  const storageKey = `riq_copilot_${user.id}`;
  const status = useFetch(copilotStatus);
  const [conversations, setConversations] = useState(() => {
    try { return JSON.parse(sessionStorage.getItem(storageKey) || '[]'); } catch { return []; }
  });
  const [activeId, setActiveId] = useState(() => conversations[0]?.id || null);
  const [input, setInput] = useState('');
  const [inputError, setInputError] = useState('');
  const [loading, setLoading] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const scroller = useRef(null);

  const active = conversations.find((c) => c.id === activeId) || null;
  const messages = active?.messages || [];

  useEffect(() => { sessionStorage.setItem(storageKey, JSON.stringify(conversations)); }, [conversations, storageKey]);
  useEffect(() => { scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: 'smooth' }); }, [messages.length, loading]);

  const newConversation = () => { setActiveId(null); setInput(''); setInputError(''); };

  const send = async (text) => {
    const question = (text ?? input).trim();
    if (loading) return;
    if (!question) { setInputError('Type a question first.'); return; }
    if (question.length > 500) { setInputError('Please keep questions under 500 characters.'); return; }
    setInputError(''); setInput('');
    let id = activeId;
    const userMsg = { role: 'user', text: question };
    if (!id) {
      id = `c${Date.now()}`;
      setConversations((cs) => [{ id, title: question.slice(0, 40), messages: [userMsg] }, ...cs]);
      setActiveId(id);
    } else {
      setConversations((cs) => cs.map((c) => (c.id === id ? { ...c, messages: [...c.messages, userMsg] } : c)));
    }
    setLoading(true);
    let reply;
    try {
      const data = await askCopilot(question);
      reply = { role: 'assistant', ...data };
    } catch (err) {
      reply = { role: 'error', question, text: err.response ? 'The Copilot could not process that question. Please try again.' : 'The Copilot could not be reached. Check your connection and that the backend is running.' };
    }
    setConversations((cs) => cs.map((c) => (c.id === id ? { ...c, messages: [...c.messages, reply] } : c)));
    setLoading(false);
  };

  // Another page can open the Copilot with a question already filled in.
  const location = useLocation();
  const autoAsked = useRef(false);
  useEffect(() => {
    const ask = location.state?.ask;
    if (ask && !autoAsked.current) { autoAsked.current = true; window.history.replaceState({}, ''); send(ask); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const removeActive = () => {
    setConversations((cs) => cs.filter((c) => c.id !== activeId));
    setActiveId(null); setConfirmClear(false);
  };

  const aiOn = status.data?.external_ai_enabled;
  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="row"><Bot size={24} color="#7c3aed" /> AI Support Copilot</h1>
          <p>Ask questions about tickets and customers. Answers are built from your real records, with the request IDs shown as evidence.</p>
        </div>
        <span className={`badge ${aiOn ? 'b-ai' : 'b-db'}`} title="Whether answers may use an external AI model">
          {status.loading ? 'Checking AI status...' : aiOn ? 'External AI: on for customer summaries' : 'External AI: off · answers come from the database'}
        </span>
      </div>
      <div className="copilot">
        <Card className="convo-list-card" title="Conversations" flush actions={<Button size="sm" onClick={newConversation}><MessageSquarePlus size={14} /> New</Button>}>
          <div className="convo-list" style={{ padding: 8, maxHeight: 'calc(100vh - 260px)' }}>
            {conversations.length === 0 && <p className="muted" style={{ padding: 10 }}>No conversations yet.</p>}
            {conversations.map((c) => (
              <button key={c.id} className={`convo ${c.id === activeId ? 'active' : ''}`} onClick={() => setActiveId(c.id)}>
                <Bot size={14} /><span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{c.title}</span>
              </button>
            ))}
          </div>
        </Card>

        <section className="card chat" aria-label="Conversation">
          <div className="chat-scroll" ref={scroller} aria-live="polite">
            {messages.length === 0 && (
              <div style={{ margin: 'auto', textAlign: 'center', maxWidth: 560 }}>
                <div className="avatar" style={{ width: 54, height: 54, margin: '0 auto 12px', background: 'linear-gradient(135deg,#7c3aed,#2563eb)' }}><Sparkles size={24} /></div>
                <h3>What would you like to know?</h3>
                <p className="muted" style={{ margin: '6px 0 16px' }}>I only use records you are allowed to see. If I cannot find the answer in them, I will say so.</p>
                <div className="suggest" style={{ justifyContent: 'center' }}>
                  {SUGGESTIONS.map((s) => <button key={s} className="chip" onClick={() => send(s)}>{s}</button>)}
                </div>
              </div>
            )}
            {messages.map((m, i) => {
              if (m.role === 'user') return <div key={i} className="msg-user">{m.text}</div>;
              if (m.role === 'error') return (
                <div key={i} className="msg-ai"><div className="bubble" style={{ borderLeftColor: 'var(--coral)' }}>
                  <div className="row"><TriangleAlert size={16} color="#dc2626" /><strong>Copilot unavailable</strong></div>
                  <p style={{ margin: '6px 0 10px' }}>{m.text}</p>
                  <Button size="sm" onClick={() => send(m.question)}><RefreshCw size={13} /> Retry</Button>
                </div></div>
              );
              return <AssistantMessage key={i} m={m} onFollowUp={send} />;
            })}
            {loading && <div className="msg-ai"><div className="bubble"><span className="typing" aria-label="Copilot is working"><i /><i /><i /></span></div></div>}
          </div>

          {messages.length > 0 && (
            <div className="row" style={{ padding: '0 16px 8px', flexWrap: 'wrap' }}>
              {SUGGESTIONS.slice(0, 3).map((s) => <button key={s} className="chip" disabled={loading} onClick={() => send(s)}>{s}</button>)}
              <Button size="sm" variant="ghost" style={{ marginLeft: 'auto' }} onClick={() => setConfirmClear(true)}><Trash2 size={13} /> Delete conversation</Button>
            </div>
          )}
          <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send(); }} noValidate>
            <div className="field grow">
              <label htmlFor="field-question" className="sr-only">Ask the Copilot</label>
              <textarea id="field-question" name="question" rows={1} className={`input ${inputError ? 'invalid' : ''}`} value={input} maxLength={520}
                placeholder="Ask about tickets, SLAs, customers or similar issues..."
                aria-invalid={inputError ? 'true' : undefined} aria-describedby={inputError ? 'error-question' : undefined}
                onChange={(e) => { setInput(e.target.value); if (inputError) setInputError(''); }}
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }} />
              {inputError && <span className="error-text" id="error-question" role="alert">{inputError}</span>}
            </div>
            <Button type="submit" variant="violet" loading={loading} style={{ height: 42 }}><Send size={15} /> Ask</Button>
          </form>
        </section>
      </div>
      {confirmClear && <ConfirmDialog danger title="Delete this conversation?" confirmLabel="Delete" message="The conversation is removed from this browser session. Your questions stay in the audit log."
        onConfirm={removeActive} onCancel={() => setConfirmClear(false)} />}
    </>
  );
}
