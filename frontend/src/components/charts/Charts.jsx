// Small dependency-free SVG/CSS charts. They only draw numbers they are given.
import { useState } from 'react';

export function BarList({ items, emptyText = 'No data yet.' }) {
  const max = Math.max(1, ...items.map((i) => i.value));
  if (!items.length || items.every((i) => i.value === 0)) return <p className="muted">{emptyText}</p>;
  return (
    <div>
      {items.map((i) => (
        <div className="bar-row" key={i.label}>
          <span className="muted" title={i.label} style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{i.label}</span>
          <div className="bar-track" role="img" aria-label={`${i.label}: ${i.value}`}>
            <div className="bar-fill" style={{ width: `${(i.value / max) * 100}%`, background: i.color }} />
          </div>
          <strong className="right">{i.value}</strong>
        </div>
      ))}
    </div>
  );
}

export function Donut({ segments, centerValue, centerLabel, size = 150 }) {
  const total = segments.reduce((s, x) => s + x.value, 0);
  const r = 52, c = 2 * Math.PI * r;
  let offset = 0;
  return (
    <div className="row" style={{ gap: 20, flexWrap: 'wrap' }}>
      <svg width={size} height={size} viewBox="0 0 140 140" role="img"
        aria-label={segments.map((s) => `${s.label} ${s.value}`).join(', ')}>
        <circle cx="70" cy="70" r={r} fill="none" stroke="#f1f5f9" strokeWidth="16" />
        {total > 0 && segments.filter((s) => s.value > 0).map((s) => {
          const len = (s.value / total) * c;
          const el = (
            <circle key={s.label} cx="70" cy="70" r={r} fill="none" stroke={s.color} strokeWidth="16"
              strokeDasharray={`${len} ${c - len}`} strokeDashoffset={-offset} transform="rotate(-90 70 70)">
              <title>{`${s.label}: ${s.value}`}</title>
            </circle>
          );
          offset += len;
          return el;
        })}
        <text x="70" y="68" textAnchor="middle" fontSize="22" fontWeight="700" fill="#1e293b">{centerValue ?? total}</text>
        <text x="70" y="86" textAnchor="middle" fontSize="10" fill="#64748b">{centerLabel}</text>
      </svg>
      <div className="legend" style={{ flexDirection: 'column', gap: 6 }}>
        {segments.map((s) => (
          <span key={s.label}><i style={{ background: s.color }} />{s.label} <strong style={{ color: '#1e293b' }}>{s.value}</strong></span>
        ))}
      </div>
    </div>
  );
}

// Two-series line chart (e.g. created vs resolved per day).
export function LineChart({ data, series, height = 190 }) {
  const [hover, setHover] = useState(null);
  const W = 640, H = height, pad = { l: 30, r: 10, t: 10, b: 24 };
  const max = Math.max(1, ...data.flatMap((d) => series.map((s) => d[s.key])));
  const x = (i) => pad.l + (data.length <= 1 ? 0 : (i / (data.length - 1)) * (W - pad.l - pad.r));
  const y = (v) => pad.t + (1 - v / max) * (H - pad.t - pad.b);
  const ticks = [0, Math.ceil(max / 2), max];
  const labelEvery = Math.max(1, Math.ceil(data.length / 6));
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} role="img"
        aria-label={`Line chart of ${series.map((s) => s.label).join(' and ')} over time`} onMouseLeave={() => setHover(null)}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={pad.l} x2={W - pad.r} y1={y(t)} y2={y(t)} stroke="#f1f5f9" />
            <text x={pad.l - 6} y={y(t) + 4} textAnchor="end" fontSize="10" fill="#64748b">{t}</text>
          </g>
        ))}
        {data.map((d, i) => i % labelEvery === 0 && (
          <text key={d.day} x={x(i)} y={H - 6} textAnchor="middle" fontSize="10" fill="#64748b">{d.day.slice(5)}</text>
        ))}
        {series.map((s) => (
          <polyline key={s.key} fill="none" stroke={s.color} strokeWidth="2.2" strokeLinejoin="round"
            points={data.map((d, i) => `${x(i)},${y(d[s.key])}`).join(' ')} />
        ))}
        {data.map((d, i) => (
          <rect key={d.day} x={x(i) - 8} y={0} width={16} height={H} fill="transparent" onMouseEnter={() => setHover(i)} />
        ))}
        {hover !== null && (
          <g>
            <line x1={x(hover)} x2={x(hover)} y1={pad.t} y2={H - pad.b} stroke="#cbd5e1" strokeDasharray="3 3" />
            {series.map((s) => <circle key={s.key} cx={x(hover)} cy={y(data[hover][s.key])} r="4" fill={s.color} />)}
          </g>
        )}
      </svg>
      <div className="row spread" style={{ minHeight: 22 }}>
        <div className="legend">{series.map((s) => <span key={s.key}><i style={{ background: s.color }} />{s.label}</span>)}</div>
        {hover !== null && (
          <span className="muted">{data[hover].day}: {series.map((s) => `${s.label} ${data[hover][s.key]}`).join(' · ')}</span>
        )}
      </div>
    </div>
  );
}
