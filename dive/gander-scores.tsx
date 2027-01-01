import { useEffect, useState } from 'react';
import { useDiveState, useSQLQuery } from '@motherduck/react-sql-query';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

export const REQUIRED_DATABASES = [
	{ type: 'database', path: 'md:gander', alias: 'gander' },
];

const GANDER_VERSION = '0.1.0';
const REPO = 'https://github.com/GreyskullAnalytics/gander-data-quality';
const N = (v: unknown): number => (v == null ? 0 : Number(v));
const num = (v: unknown) => Number(v).toLocaleString('en-US');
const pct = (v: number) => `${(v * 100).toFixed(2)}%`;
const esc = (s: string) => s.replace(/'/g, "''");
const dash = (v: unknown) => (v == null || v === '' ? '—' : String(v));

// MotherDuck website look: warm paper background, charcoal ink, hard 2px outlines, square corners,
// light uppercase mono-style headings, sky-blue action, orange accent.
// The colours are CSS variables so the page can switch between light and dark; THEMES holds the values.
const THEMES: Record<string, Record<string, string>> = {
	light: { '--g-paper': '#F4EFEA', '--g-ink': '#383838', '--g-muted': '#6f6a65', '--g-line': '#d9d2ca', '--g-stripe': '#EBE4DC', '--g-skel': '#e7e0d8',
		'--g-good': '#3f9b6e', '--g-bad': '#b5483a', '--g-tint-good': '#cfe6da', '--g-tint-warn': '#ffe0c2', '--g-tint-bad': '#f0c9c3' },
	dark: { '--g-paper': '#1d1b19', '--g-ink': '#ece6df', '--g-muted': '#a8a29b', '--g-line': '#3b3733', '--g-stripe': '#282522', '--g-skel': '#34302c',
		'--g-good': '#5cc08f', '--g-bad': '#e0705f', '--g-tint-good': '#1f3a2e', '--g-tint-warn': '#4a3219', '--g-tint-bad': '#4a2723' },
};
const PAPER = 'var(--g-paper)';
const INK = 'var(--g-ink)';
const MUTED = 'var(--g-muted)';
const ON_LILAC = '#383838'; // text on the lilac accent stays dark in both themes
const SKY = '#6FC2FF';
const LILAC = '#a89bf7'; // the accent: MotherDuck's lilac, also the logo background
const ORANGE = '#FF9538';
const LINE = 'var(--g-line)';
const STRIPE = 'var(--g-stripe)';
const GOOD = 'var(--g-good)';
const WARN = ORANGE;
const BAD = 'var(--g-bad)';
// Score bands. The number is always printed beside the colour, so colour is never the only signal.
const band = (v: number) => (v >= 0.99 ? GOOD : v >= 0.95 ? WARN : BAD);
const SERIES = [INK, ORANGE, '#2f8fd8', '#8a6fbf', GOOD, BAD];
const MONO = "ui-monospace, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace";

const label = { fontFamily: MONO, textTransform: 'uppercase' as const, letterSpacing: '0.04em', fontWeight: 400, color: INK };
const th = { ...label, textAlign: 'left' as const, fontSize: 11, color: MUTED, padding: '6px 12px', whiteSpace: 'nowrap' as const, borderBottom: `2px solid ${INK}` };
const td = { padding: '8px 12px', fontSize: 13, color: INK, whiteSpace: 'nowrap' as const };
const grid = (min: number, gap = 16) => ({ display: 'grid', gap, gridTemplateColumns: `repeat(auto-fit, minmax(${min}px, 1fr))` });
const PAD = 'clamp(12px, 4vw, 24px)';

type View = 'overall' | 'profiling' | 'testing' | 'issues' | 'issue' | 'table' | 'monitors' | 'monitor' | 'catalog' | 'cattable' | 'column' | 'tests';
type Tbl = { g: string; sc: string; t: string };
type Mode = 'overall' | 'profiling' | 'testing';
type Ref = { s: string; g: string; sc: string; t: string; c: string; k: string; r: string; n: string; d: string; p: number; rc: number; ik: number; ck: number; rk: number; tk: number; it: number };
type Ctx = {
	inList: string; selected: string[]; multi: boolean; cde: boolean; domain: string; owner: string; tagged: boolean; setDomain: (s: string) => void; setOwner: (s: string) => void;
	go: (v: View) => void; open: (r: Ref) => void; focus: (id: string) => void;
	src: string; setSrc: (s: string) => void; dim: string; setDim: (s: string) => void;
	issue: Ref | null; tbl: Tbl | null; openTable: (t: Tbl) => void; openMonitor: (t: Tbl) => void;
	col: string; find: string; setFind: (s: string) => void; openCatalog: (t: Tbl) => void; openColumn: (col: string, t?: Tbl) => void; run: number; setRun: (k: number) => void;
};

const NAV: { v: View; text: string }[] = [
	{ v: 'overall', text: 'Overall' },
	{ v: 'profiling', text: 'Profiling' },
	{ v: 'testing', text: 'Testing' },
	{ v: 'issues', text: 'Issues' },
	{ v: 'monitors', text: 'Monitors' },
	{ v: 'catalog', text: 'Catalog' },
];

// Consolidated scores: record-weighted average of column good-data share across the selected groups,
// per source (profiling / testing). Overall = profiling x testing, the same rule used per group.
const WP = `sum(CASE WHEN source='profiling' THEN record_ct*good_data_pct END) / nullif(sum(CASE WHEN source='profiling' THEN record_ct END), 0)`;
const WT = `sum(CASE WHEN source='testing' THEN record_ct*good_data_pct END) / nullif(sum(CASE WHEN source='testing' THEN record_ct END), 0)`;
// With the Critical columns toggle on, only columns listed in core.critical_data_elements count.
// `c` in these filters is the query's dim.column. Tags narrow to the tables with that business domain and owner.
const tagged = (c: Ctx) => (c.domain || c.owner
	? ` AND EXISTS (SELECT 1 FROM "gander"."report"."table_tag" tg WHERE tg."DatabaseName" = c."DatabaseName" AND tg."SchemaName" = c."SchemaName" AND tg."TableName" = c."TableName"${c.domain ? ` AND tg."BusinessDomain" = '${esc(c.domain)}'` : ''}${c.owner ? ` AND tg."Owner" = '${esc(c.owner)}'` : ''})`
	: '');
const filters = (c: Ctx) => (c.cde ? ` AND c."IsCriticalDataElement"` : '') + tagged(c);
// One row per column, quality dimension and source, from the latest run of each kind. Scores are derived in report.column_score.
const scoreRows = (c: Ctx) => `(
	SELECT lower(r."RunType") AS source, c."TableGroupId" AS table_group_id, c."SchemaName" AS schema_name, c."TableName" AS table_name,
		c."DatabaseName" AS database_name, c."ColumnName" AS column_name, s."QualityDimensionName" AS dq_dimension, s."RecordCount" AS record_ct, s."GoodShare" AS good_data_pct
	FROM "gander"."report"."column_score" s
	JOIN "gander"."dim"."run" r ON r."RunKey" = s."RunKey"
	JOIN "gander"."dim"."column" c ON c."ColumnKey" = s."ColumnKey"
	WHERE r."IsLatest" AND c."TableGroupId" IN (${c.inList})${filters(c)}) AS cs`;
const colBase = (c: Ctx) => `FROM ${scoreRows(c)} WHERE true`;
// Issues raised by the latest run of each kind.
const issueRows = (c: Ctx) => `(
	SELECT lower(r."RunType") AS source, it."IssueTypeId" AS issue_key, it."IssueTypeName" AS issue_name, r."RunId" AS run_id,
		c."TableGroupId" AS table_group_id, c."SchemaName" AS schema_name, c."TableName" AS table_name, c."ColumnName" AS column_name,
		it."QualityDimensionName" AS dq_dimension, i."RecordCount" AS record_ct, i."Prevalence" AS prevalence,
		i."IssueKey" AS issue_id, i."ColumnKey" AS column_id, i."RunKey" AS run_key, i."TestKey" AS test_id, i."IssueTypeKey" AS type_id
	FROM "gander"."report"."issue" i
	JOIN "gander"."dim"."run" r ON r."RunKey" = i."RunKey"
	JOIN "gander"."dim"."column" c ON c."ColumnKey" = i."ColumnKey"
	JOIN "gander"."dim"."issue_type" it ON it."IssueTypeKey" = i."IssueTypeKey"
	WHERE r."IsLatest" AND c."TableGroupId" IN (${c.inList})${filters(c)}) AS iss`;
const rowsOf = (q: { data?: unknown }): any[] => (Array.isArray(q.data) ? q.data : []);
const useQ = (c: Ctx, sql: string, enabled = true) => useSQLQuery(sql, { enabled });

const modeHead = (m: Mode) => (m === 'overall' ? ['Profiling', 'Testing', 'Overall'] : m === 'profiling' ? ['Profiling'] : ['Testing']);
const sc = (v: number) => <ScoreCell v={v} />;
const modeCells = (p: number, t: number, m: Mode) => (m === 'overall' ? [sc(p), sc(t), sc(p * t)] : m === 'profiling' ? [sc(p)] : [sc(t)]);
const modeSort = (p: number, t: number, m: Mode) => (m === 'overall' ? p * t : m === 'profiling' ? p : t);
const modeOrderSql = (m: Mode) => (m === 'overall' ? `coalesce(${WP}, 1) * coalesce(${WT}, 1)` : m === 'profiling' ? `coalesce(${WP}, 1)` : `coalesce(${WT}, 1)`);

// A thin bar anchored at the left. value/max sets its length.
function Bar({ value, max, color = INK, text, w = 90 }: { value: number; max: number; color?: string; text?: string; w?: number }) {
	const f = max > 0 ? Math.max(0, Math.min(1, value / max)) : 0;
	return (
		<span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
			<span style={{ width: w, height: 8, background: LINE, display: 'inline-block' }}>
				<span style={{ display: 'block', width: `${f * 100}%`, height: 8, background: color, borderRadius: '0 4px 4px 0' }} />
			</span>
			{text != null && <span>{text}</span>}
		</span>
	);
}

// A score as a bar on the full 0-100% scale, coloured by band, with the figure beside it.
function ScoreCell({ v }: { v: number }) {
	return <Bar value={v} max={1} color={band(v)} text={pct(v)} w={80} />;
}

// One 100%-stacked bar of outcomes with a 2px gap between segments.
function Stack({ parts, w = 140 }: { parts: { n: number; color: string; name: string }[]; w?: number }) {
	const tot = parts.reduce((a, x) => a + x.n, 0);
	if (tot === 0) return <span style={{ color: MUTED }}>—</span>;
	return (
		<span style={{ display: 'inline-flex', width: w, height: 10, gap: 2 }} title={parts.filter((x) => x.n).map((x) => `${x.name}: ${num(x.n)}`).join(', ')}>
			{parts.filter((x) => x.n > 0).map((x) => (<span key={x.name} style={{ flex: x.n, background: x.color, minWidth: 3 }} />))}
		</span>
	);
}
const OUTCOME = (p: number, f: number, w: number, e: number) => [
	{ n: p, color: GOOD, name: 'Passed' }, { n: w, color: WARN, name: 'Warning' }, { n: f, color: BAD, name: 'Failed' }, { n: e, color: INK, name: 'Error' },
];
function Legend({ items }: { items: { color: string; name: string }[] }) {
	return (
		<p style={{ fontSize: 12, color: MUTED, marginBottom: 8 }}>
			{items.map((x) => (<span key={x.name} style={{ marginRight: 14 }}><span style={{ display: 'inline-block', width: 10, height: 10, background: x.color, marginRight: 5 }} />{x.name}</span>))}
		</p>
	);
}

// Half-circle gauge on the full 0-100% scale. The arc colour follows the score band.
function Gauge({ v, name, hint }: { v: number | null; name: string; hint?: string }) {
	const R = 70; const cx = 90; const cy = 84;
	const pt = (f: number) => [cx - R * Math.cos(Math.PI * f), cy - R * Math.sin(Math.PI * f)];
	const arc = (f: number) => { const [x, y] = pt(f); return `M ${cx - R} ${cy} A ${R} ${R} 0 0 1 ${x} ${y}`; };
	return (
		<div style={{ border: `2px solid ${INK}`, borderTop: `6px solid ${LILAC}`, padding: '10px 14px 12px', background: PAPER, minWidth: 0 }}>
			<p style={{ ...label, fontSize: 11, color: MUTED, marginBottom: 2 }}>{name}</p>
			{v == null ? <Skeleton h={90} /> : (
				<svg viewBox="0 0 180 104" role="img" aria-label={`${name} ${pct(v)}`} style={{ width: '100%', maxWidth: 240, display: 'block', margin: '0 auto', fontFamily: 'Arial, Helvetica, sans-serif' }}>
					<path d={arc(1)} fill="none" stroke={LINE} strokeWidth={14} />
					<path d={arc(Math.max(0.004, v))} fill="none" stroke={band(v)} strokeWidth={14} strokeLinecap="round" />
					<text x={cx} y={cy - 8} textAnchor="middle" style={{ fontSize: 26, fill: INK }}>{pct(v)}</text>
					<text x={cx - R} y={cy + 18} textAnchor="middle" style={{ fontSize: 9, fill: MUTED }}>0</text>
					<text x={cx + R} y={cy + 18} textAnchor="middle" style={{ fontSize: 9, fill: MUTED }}>100%</text>
				</svg>
			)}
			{hint && <p style={{ ...label, fontSize: 10, color: MUTED, marginTop: 2 }}>{hint}</p>}
		</div>
	);
}

// Databases down the side, quality dimensions across the top, each cell the overall score for that pair.
function Heatmap({ c }: { c: Ctx }) {
	const ORDER = ['Completeness', 'Uniqueness', 'Validity', 'Accuracy', 'Consistency', 'Timeliness', 'Recency'];
	const q = useQ(c, `SELECT table_group_id, dq_dimension, coalesce(${WP}, 1) * coalesce(${WT}, 1) AS v ${colBase(c)} AND dq_dimension <> 'All' GROUP BY table_group_id, dq_dimension`);
	if (q.isPending) return <Skeleton h={120} />;
	const cell = new Map<string, number>(); const dbs = new Set<string>();
	for (const r of rowsOf(q)) { cell.set(`${r.table_group_id}|${r.dq_dimension}`, N(r.v)); dbs.add(String(r.table_group_id)); }
	const names = Array.from(dbs).sort();
	const seen = new Set(Array.from(cell.keys()).map((k) => k.split('|')[1]));
	// Known dimensions first, in a fixed order; any others the model reports follow alphabetically.
	const DIMS = [...ORDER.filter((d) => seen.has(d)), ...Array.from(seen).filter((d) => !ORDER.includes(d)).sort()];
	if (names.length === 0) return <Empty text="No scores yet." />;
	const tint = (v: number) => (v >= 0.99 ? 'var(--g-tint-good)' : v >= 0.95 ? 'var(--g-tint-warn)' : 'var(--g-tint-bad)');
	return (
		<div style={{ overflowX: 'auto' }}>
			<div style={{ display: 'grid', gridTemplateColumns: `minmax(90px, auto) repeat(${DIMS.length}, minmax(64px, 1fr))`, gap: 2, minWidth: 520 }}>
				<span />
				{DIMS.map((d) => (<span key={d} style={{ ...label, fontSize: 10, color: MUTED, padding: '2px 4px' }}>{d}</span>))}
				{names.flatMap((g) => [
					<span key={g} style={{ fontSize: 12, padding: '8px 8px 8px 0', alignSelf: 'center' }}>{g}</span>,
					...DIMS.map((d) => {
						const v = cell.get(`${g}|${d}`);
						return v == null ? (
							<span key={g + d} style={{ background: STRIPE, color: MUTED, fontSize: 12, padding: '8px 4px', textAlign: 'center' }}>—</span>
						) : (
							<button key={g + d} title={`${g} · ${d}: ${pct(v)}`} onClick={() => { c.setDim(d); c.setSrc('all'); c.go('issues'); }}
								style={{ background: tint(v), border: 'none', borderLeftWidth: 4, borderLeftStyle: 'solid', borderLeftColor: band(v), fontSize: 12, color: INK, padding: '8px 4px', cursor: 'pointer' }}>
								{(v * 100).toFixed(1)}%
							</button>
						);
					}),
				])}
			</div>
		</div>
	);
}

// The Gander mark: a lowercase g whose bowl is a goose head wearing a monocle.
function Logo({ size }: { size: number }) {
	return (
		<svg viewBox="0 0 128 128" width={size} height={size} role="img" aria-label="Gander logo" style={{ flex: 'none' }}>
			<rect width="128" height="128" rx="26" fill={LILAC} />
			<g transform="translate(23.2 2.1) scale(0.86)">
				<path d="M80 50 L80 86 C80 104 68 112 50 112 C40 112 32 109 26 103" fill="none" stroke={'#FFFFFF'} strokeWidth="20" strokeLinecap="round" />
				<circle cx="62" cy="50" r="28" fill={'#FFFFFF'} />
				<path d="M54 77 Q70 78 70 90 L70 74 Z" fill={'#FFFFFF'} />
				<path d="M40 38 L8 49 Q5 51 8 53 L40 62 Z" fill={ORANGE} />
				<path d="M68 55 Q84 66 72 86" fill="none" stroke={'#383838'} strokeWidth="1.8" strokeLinecap="round" />
				<circle cx="58" cy="44" r="15" fill="#d6ecff" fillOpacity="0.6" stroke={'#383838'} strokeWidth="1.6" />
				<circle cx="58" cy="44" r="13.2" fill="none" stroke={SKY} strokeWidth="3.2" />
				<circle cx="58" cy="44" r="6" fill={'#383838'} />
				<circle cx="56" cy="42" r="2" fill={'#FFFFFF'} />
			</g>
		</svg>
	);
}

function Skeleton({ h }: { h: number }) {
	return <div className="animate-pulse" style={{ height: h, background: 'var(--g-skel)' }} />;
}

function Section({ title, children, note }: { title: string; children: React.ReactNode; note?: string }) {
	return (
		<section style={{ minWidth: 0 }}>
			<h2 style={{ ...label, fontSize: 13, marginBottom: note ? 2 : 10 }}>{title}</h2>
			{note && <p style={{ fontSize: 12, color: MUTED, marginBottom: 10 }}>{note}</p>}
			{children}
		</section>
	);
}

function Table({ head, rows, onRow }: { head: string[]; rows: React.ReactNode[][]; onRow?: (i: number) => void }) {
	return (
		<div style={{ overflowX: 'auto' }}>
			<table style={{ width: '100%', borderCollapse: 'collapse' }}>
				<thead><tr>{head.map((h) => (<th key={h} style={th}>{h}</th>))}{onRow && <th style={th}></th>}</tr></thead>
				<tbody>
					{rows.map((r, i) => (
						<tr key={i} onClick={onRow ? () => onRow(i) : undefined} className={onRow ? 'hover:brightness-95' : undefined} style={{ cursor: onRow ? 'pointer' : 'default', background: i % 2 ? STRIPE : 'transparent' }}>
							{r.map((cell, j) => (<td key={j} style={td}>{typeof cell === 'number' ? num(cell) : cell}</td>))}
							{onRow && <td style={{ ...td, color: MUTED }}>→</td>}
						</tr>
					))}
				</tbody>
			</table>
		</div>
	);
}

function Empty({ text }: { text: string }) {
	return <p style={{ fontSize: 13, color: MUTED }}>{text}</p>;
}

function PageTitle({ title, blurb, back }: { title: string; blurb: string; back?: { text: string; onClick: () => void } }) {
	return (
		<div style={{ marginBottom: 18 }}>
			{back && (
				<button onClick={back.onClick} style={{ ...label, fontSize: 11, color: MUTED, background: 'none', border: 'none', padding: 0, marginBottom: 8, cursor: 'pointer' }}>
					← {back.text}
				</button>
			)}
			<h2 style={{ ...label, fontSize: 'clamp(18px, 5vw, 24px)', lineHeight: 1.15 }}>{title}</h2>
			<p style={{ fontSize: 13, color: MUTED, marginTop: 4, lineHeight: 1.45 }}>{blurb}</p>
		</div>
	);
}

function Stat({ name, value, onClick, hint }: { name: string; value: string | null; onClick?: () => void; hint?: string }) {
	const inner = (
		<>
			<p style={{ ...label, fontSize: 11, color: MUTED, marginBottom: 6 }}>{name}</p>
			{value == null ? <Skeleton h={36} /> : (
				<p style={{ fontSize: 'clamp(24px, 7vw, 36px)', fontWeight: 400, color: INK, lineHeight: 1.1, overflowWrap: 'anywhere' }}>{value}</p>
			)}
			{hint && <p style={{ ...label, fontSize: 10, color: MUTED, marginTop: 6 }}>{hint}</p>}
		</>
	);
	const box = { border: `2px solid ${INK}`, borderTop: `6px solid ${LILAC}`, padding: '10px 14px 12px', minWidth: 0, background: PAPER, textAlign: 'left' as const, width: '100%', display: 'block', boxSizing: 'border-box' as const };
	return onClick ? <button onClick={onClick} style={{ ...box, cursor: 'pointer' }}>{inner}</button> : <div style={box}>{inner}</div>;
}

function useSummary(c: Ctx) {
	const q = useQ(c, `SELECT ${WP} AS p, ${WT} AS t ${colBase(c)} AND dq_dimension = 'All'`);
	const s = rowsOf(q)[0];
	return { pending: q.isPending, prof: s?.p == null ? 1 : N(s.p), test: s?.t == null ? 1 : N(s.t) };
}

function HistoryChart({ c }: { c: Ctx }) {
	// At each run time, score each group from its latest profile run and the latest run of each test suite so far.
	const q = useQ(c, `WITH scope AS (
			SELECT cp."RunKey", max(c."TableGroupId") AS g, '' AS suite
			FROM "gander"."fact"."column_profile" cp JOIN "gander"."dim"."column" c ON c."ColumnKey" = cp."ColumnKey" WHERE true${filters(c)} GROUP BY cp."RunKey"
			UNION ALL
			SELECT tr."RunKey", max(c."TableGroupId"), max(t."SuiteName")
			FROM "gander"."fact"."test_result" tr JOIN "gander"."dim"."column" c ON c."ColumnKey" = tr."ColumnKey"
			JOIN "gander"."dim"."test" t ON t."TestKey" = tr."TestKey" WHERE true${filters(c)} GROUP BY tr."RunKey"),
		runs AS (
			SELECT s.RunKey, r."RunType", r."StartedAt", s.g, s.suite FROM scope s JOIN "gander"."dim"."run" r ON r."RunKey" = s.RunKey
			WHERE s.g IN (${c.inList}) AND r."StartedAt" IS NOT NULL),
		pts AS (SELECT DISTINCT "StartedAt" AS ts FROM runs),
		sel AS (
			SELECT p.ts, r.* FROM pts p JOIN runs r ON r."StartedAt" <= p.ts
			QUALIFY row_number() OVER (PARTITION BY p.ts, r.g, r."RunType", r.suite ORDER BY r."StartedAt" DESC) = 1),
		sc AS (
			SELECT sel.ts, sel.g, sel."RunType", s."RecordCount" AS rc, s."GoodShare" AS good
			FROM sel JOIN "gander"."report"."column_score" s ON s."RunKey" = sel.RunKey WHERE s."QualityDimensionName" = 'All')
		SELECT strftime(ts, '%m-%d %H:%M') AS at, g AS table_group_id,
			coalesce(sum(CASE WHEN "RunType" = 'Profiling' THEN rc * good END) / nullif(sum(CASE WHEN "RunType" = 'Profiling' THEN rc END), 0), 1)
			* coalesce(sum(CASE WHEN "RunType" = 'Testing' THEN rc * good END) / nullif(sum(CASE WHEN "RunType" = 'Testing' THEN rc END), 0), 1) AS overall_score
		FROM sc GROUP BY ts, g ORDER BY ts`);
	if (q.isPending) return <Skeleton h={200} />;
	const byAt = new Map<string, Record<string, string | number>>();
	for (const r of rowsOf(q)) {
		const at = String(r.at);
		const row = byAt.get(at) ?? { at };
		row[String(r.table_group_id)] = N(r.overall_score) * 100;
		byAt.set(at, row);
	}
	const chart = Array.from(byAt.values());
	const lows = rowsOf(q).map((r) => N(r.overall_score) * 100);
	const yMin = lows.length ? Math.max(0, Math.floor(Math.min(...lows) - 1)) : 90;
	return (
		<>
			<ResponsiveContainer width="100%" height={200}>
				<LineChart data={chart} margin={{ left: -10, right: 8, top: 4 }}>
					<CartesianGrid strokeDasharray="3 3" stroke={LINE} />
					<XAxis dataKey="at" fontSize={11} minTickGap={36} stroke={MUTED} />
					<YAxis domain={[yMin, 100]} fontSize={11} stroke={MUTED} />
					<Tooltip formatter={(v: number) => `${Number(v).toFixed(2)}%`} contentStyle={{ borderRadius: 0, border: `2px solid ${INK}`, background: PAPER, fontSize: 12 }} />
					{c.selected.map((id, i) => (
						<Line key={id} type="linear" dataKey={id} connectNulls stroke={SERIES[i % SERIES.length]} strokeWidth={2} dot={false} activeDot={{ r: 4, fill: ORANGE, stroke: INK }} />
					))}
				</LineChart>
			</ResponsiveContainer>
			{c.multi && (
				<p style={{ fontSize: 12, color: MUTED, marginTop: 6 }}>
					{c.selected.map((id, i) => (<span key={id} style={{ marginRight: 12 }}><span style={{ color: SERIES[i % SERIES.length] }}>■</span> {id}</span>))}
				</p>
			)}
		</>
	);
}

function ScoreByDb({ c, mode }: { c: Ctx; mode: Mode }) {
	const q = useQ(c, `SELECT table_group_id, ${WP} AS p, ${WT} AS t, count(DISTINCT table_name) AS tbls ${colBase(c)} AND dq_dimension = 'All' GROUP BY table_group_id`);
	if (q.isPending) return <Skeleton h={120} />;
	const data = rowsOf(q)
		.map((r) => ({ id: String(r.table_group_id), p: r.p == null ? 1 : N(r.p), t: r.t == null ? 1 : N(r.t), n: N(r.tbls) }))
		.sort((a, b) => modeSort(a.p, a.t, mode) - modeSort(b.p, b.t, mode));
	return (
		<Table head={['Database', ...modeHead(mode), 'Tables']}
			rows={data.map((x) => [x.id, ...modeCells(x.p, x.t, mode), x.n])}
			onRow={c.multi ? (i) => c.focus(data[i].id) : undefined} />
	);
}

function ScoreByDim({ c, mode }: { c: Ctx; mode: Mode }) {
	const q = useQ(c, `SELECT dq_dimension, ${WP} AS p, ${WT} AS t ${colBase(c)} AND dq_dimension <> 'All' GROUP BY dq_dimension`);
	if (q.isPending) return <Skeleton h={140} />;
	const data = rowsOf(q)
		.map((r) => ({ d: String(r.dq_dimension), p: r.p == null ? 1 : N(r.p), t: r.t == null ? 1 : N(r.t) }))
		.sort((a, b) => modeSort(a.p, a.t, mode) - modeSort(b.p, b.t, mode) || a.d.localeCompare(b.d));
	return (
		<Table head={['Dimension', ...modeHead(mode)]}
			rows={data.map((x) => [x.d, ...modeCells(x.p, x.t, mode)])}
			onRow={(i) => { c.setDim(data[i].d); c.setSrc(mode === 'overall' ? 'all' : mode); c.go('issues'); }} />
	);
}

// Tables (or one table's columns) ranked by impact: how far the score would rise if their affected records were fixed.
function Breakdown({ c, mode, limit, table }: { c: Ctx; mode: Mode; limit: number; table?: Tbl }) {
	const keys = table ? ['column_name'] : ['table_group_id', 'schema_name', 'table_name'];
	const k = keys.join(', ');
	const only = table ? ` AND x.table_group_id = '${esc(table.g)}' AND x.schema_name = '${esc(table.sc)}' AND x.table_name = '${esc(table.t)}'` : '';
	const srcOnly = mode === 'overall' ? '' : ` AND source = '${mode}'`;
	// share of good records for one source, optionally leaving out the affected records of one row
	const share = (s: string, less: boolean) => `coalesce(1 - (tot.${s}_bad${less ? ` - g.${s}_bad` : ''}) / nullif(tot.${s}_rc, 0), 1)`;
	const score = (less: boolean) => (mode === 'overall' ? `${share('p', less)} * ${share('t', less)}` : share(mode === 'profiling' ? 'p' : 't', less));
	const sums = `coalesce(sum(CASE WHEN source='profiling' THEN record_ct END), 0) AS p_rc, coalesce(sum(CASE WHEN source='testing' THEN record_ct END), 0) AS t_rc,
		coalesce(sum(CASE WHEN source='profiling' THEN record_ct*(1-good_data_pct) END), 0) AS p_bad, coalesce(sum(CASE WHEN source='testing' THEN record_ct*(1-good_data_pct) END), 0) AS t_bad`;
	const q = useQ(c, `WITH x AS (SELECT * ${colBase(c)} AND dq_dimension = 'All'),
		tot AS (SELECT ${sums} FROM x),
		g AS (SELECT ${k}, ${sums}, ${WP} AS p, ${WT} AS t FROM x WHERE true${only} GROUP BY ${k}),
		n AS (SELECT ${k}, count(*) AS n FROM ${issueRows(c)} WHERE true${srcOnly} GROUP BY ${k})
		SELECT ${keys.map((x) => `g.${x}`).join(', ')}, g.p, g.t, coalesce(n.n, 0) AS issues, (${score(true)}) - (${score(false)}) AS impact
		FROM g CROSS JOIN tot LEFT JOIN n ON ${keys.map((x) => `n.${x} IS NOT DISTINCT FROM g.${x}`).join(' AND ')}
		ORDER BY impact DESC, issues DESC, ${keys.map((x) => `g.${x}`).join(', ')} LIMIT ${limit}`);
	if (q.isPending) return <Skeleton h={140} />;
	const data = rowsOf(q);
	if (data.length === 0) return <Empty text="No scores yet." />;
	const mx = Math.max(...data.map((r) => N(r.impact)), 1e-9);
	const name = (r: any) => (table ? String(r.column_name) : `${c.multi ? `${r.table_group_id} / ` : ''}${r.schema_name}.${r.table_name}`);
	return (
		<Table head={[table ? 'Column' : 'Table', ...modeHead(mode), 'Impact (points)', 'Issues']}
			rows={data.map((r) => [name(r), ...modeCells(r.p == null ? 1 : N(r.p), r.t == null ? 1 : N(r.t), mode),
				<Bar value={N(r.impact)} max={mx} color={BAD} w={70} text={(N(r.impact) * 100).toFixed(2)} />, N(r.issues)])}
			onRow={table ? undefined : (i) => c.openTable({ g: String(data[i].table_group_id), sc: String(data[i].schema_name), t: String(data[i].table_name) })} />
	);
}

const IMPACT_NOTE = 'Biggest impact first: the points the score would gain if this were fixed. Tap a table for its columns.';

function TablePage({ c }: { c: Ctx }) {
	const tbl = c.tbl;
	if (!tbl) return <Empty text="No table selected. Head back and pick one." />;
	return (
		<>
			<PageTitle title={`${tbl.sc}.${tbl.t}`} blurb={`In ${tbl.g}. Columns with the most to gain come first.`} back={{ text: 'Overall', onClick: () => c.go('overall') }} />
			<TagPanel c={c} tbl={tbl} />
			<Section title="Columns" note="Impact is the points the overall score would gain if the column were fixed. (Table) covers checks on the table as a whole.">
				<Breakdown c={c} mode="overall" limit={200} table={tbl} />
			</Section>
			<div style={{ marginTop: 28 }}>
				<Section title="Issues in this table" note="Tap one for the evidence."><IssueList c={c} src="all" dim="all" limit={50} table={tbl} /></Section>
			</div>
		</>
	);
}

function IssueList({ c, src, dim, limit, table, column }: { c: Ctx; src: string; dim: string; limit: number; table?: Tbl; column?: string }) {
	const where = ['true'];
	if (table) where.push(`table_group_id = '${esc(table.g)}' AND schema_name = '${esc(table.sc)}' AND table_name = '${esc(table.t)}'`);
	if (column) where.push(`column_name = '${esc(column)}'`);
	if (src !== 'all') where.push(`source = '${esc(src)}'`);
	if (dim !== 'all') where.push(`dq_dimension = '${esc(dim)}'`);
	const q = useQ(c, `SELECT source, issue_key, issue_name, run_id, table_group_id, schema_name, table_name, column_name, dq_dimension, record_ct, prevalence,
			issue_id, column_id, run_key, test_id, type_id
		FROM ${issueRows(c)} WHERE ${where.join(' AND ')}
		ORDER BY prevalence DESC, issue_name, table_name LIMIT ${limit}`);
	if (q.isPending) return <Skeleton h={140} />;
	const data = rowsOf(q);
	if (data.length === 0) return <Empty text="Nothing to see here. Either it's spotless or Gander has been fooled." />;
	const refs: Ref[] = data.map((r) => ({
		s: String(r.source), g: String(r.table_group_id), sc: String(r.schema_name ?? ''), t: String(r.table_name ?? ''), c: String(r.column_name ?? ''),
		k: String(r.issue_key), r: String(r.run_id), n: String(r.issue_name), d: String(r.dq_dimension ?? ''), p: N(r.prevalence), rc: N(r.record_ct),
		ik: N(r.issue_id), ck: N(r.column_id), rk: N(r.run_key), tk: N(r.test_id), it: N(r.type_id),
	}));
	const mx = Math.max(...refs.map((x) => x.p), 0.0001);
	return (
		<Table
			head={['Issue', 'Source', ...(c.multi ? ['Database'] : []), 'Table', 'Column', 'Dimension', 'Records affected']}
			rows={refs.map((x) => [x.n, x.s, ...(c.multi ? [x.g] : []), x.t, x.c, x.d, <Bar value={x.p} max={mx} color={BAD} text={pct(x.p)} />])}
			onRow={(i) => c.open(refs[i])} />
	);
}

function ScoreByTag({ c, field, name, onPick }: { c: Ctx; field: 'BusinessDomain' | 'Owner'; name: string; onPick: (v: string) => void }) {
	const q = useQ(c, `SELECT coalesce(tg."${field}", '') AS tag, ${WP} AS p, ${WT} AS t, count(DISTINCT cs.database_name || '.' || cs.schema_name || '.' || cs.table_name) AS tbls
		FROM ${scoreRows(c)} LEFT JOIN "gander"."report"."table_tag" tg ON tg."DatabaseName" = cs.database_name AND tg."SchemaName" = cs.schema_name AND tg."TableName" = cs.table_name
		WHERE dq_dimension = 'All' GROUP BY 1`);
	if (q.isPending) return <Skeleton h={120} />;
	const data = rowsOf(q)
		.map((r) => ({ tag: String(r.tag), p: r.p == null ? 1 : N(r.p), t: r.t == null ? 1 : N(r.t), n: N(r.tbls) }))
		.sort((a, b) => a.p * a.t - b.p * b.t);
	return <Table head={[name, ...modeHead('overall'), 'Tables']} rows={data.map((x) => [x.tag || 'Not tagged', ...modeCells(x.p, x.t, 'overall'), x.n])}
		onRow={(i) => data[i].tag && onPick(data[i].tag)} />;
}

const tagSql = (db: string, sc: string, t: string, domain: string, owner: string) => `INSERT OR REPLACE INTO gander.core.table_tags (database_name, schema_name, table_name, business_domain, owner)
VALUES ('${esc(db)}', '${esc(sc)}', '${esc(t)}', '${esc(domain)}', '${esc(owner)}');`;

function TagPanel({ c, tbl }: { c: Ctx; tbl: Tbl }) {
	const q = useQ(c, `SELECT c."DatabaseName" AS db, tg."BusinessDomain" AS domain, tg."Owner" AS owner
		FROM "gander"."dim"."column" c LEFT JOIN "gander"."report"."table_tag" tg ON tg."DatabaseName" = c."DatabaseName" AND tg."SchemaName" = c."SchemaName" AND tg."TableName" = c."TableName"
		WHERE ${onTable('c.', tbl)} LIMIT 1`);
	const r = rowsOf(q)[0];
	if (!r) return null;
	return (
		<div style={{ marginBottom: 24 }}>
			<p style={{ fontSize: 13, marginBottom: 4 }}>Business domain: <strong>{dash(r.domain)}</strong> · Owner: <strong>{dash(r.owner)}</strong></p>
			<details>
				<summary style={{ ...label, fontSize: 11, cursor: 'pointer' }}>SQL to set them</summary>
				<pre style={{ ...sqlBox, marginTop: 8 }}>{tagSql(String(r.db), tbl.sc, tbl.t, String(r.domain ?? '<domain>'), String(r.owner ?? '<owner>'))}</pre>
			</details>
		</div>
	);
}

const dismissKey = (x: { db: string; sc: string; t: string; c: string; k: string }) =>
	`database_name = '${esc(x.db)}' AND schema_name = '${esc(x.sc)}' AND table_name = '${esc(x.t)}' AND column_name = '${esc(x.c)}' AND issue_type_id = '${esc(x.k)}'`;

// What to do about an issue that is not a problem: dismiss a profiling issue, or change the test that raised a testing one.
function Expected({ c, r }: { c: Ctx; r: Ref }) {
	const isProf = r.s === 'profiling';
	const q = useQ(c, isProf
		? `SELECT "DatabaseName" AS v FROM "gander"."dim"."column" WHERE "ColumnKey" = ${Number(r.ck)}`
		: `SELECT "TestDefinitionId" AS v FROM "gander"."dim"."test" WHERE "TestKey" = ${Number(r.tk)}`, isProf || r.tk > 0);
	const v = rowsOf(q)[0]?.v;
	if (v == null) return null;
	const sql = isProf
		? `INSERT OR REPLACE INTO gander.core.dismissed_issues (database_name, schema_name, table_name, column_name, issue_type_id, reason)
VALUES ('${esc(String(v))}', '${esc(r.sc)}', '${esc(r.t)}', '${esc(r.c)}', '${esc(r.k)}', '<why this is expected>');`
		: editSql(String(v));
	return (
		<div style={{ marginTop: 28 }}>
			<Section title="Expected?" note={isProf ? 'If this is how the data should be, run this to dismiss it. It leaves the issue list and the score at once, past runs included.' : 'If the test is wrong for this data, change its threshold or switch it off. It applies from the next run.'}>
				<pre style={sqlBox}>{sql}</pre>
			</Section>
		</div>
	);
}

function Dismissed({ c }: { c: Ctx }) {
	const q = useQ(c, `SELECT DISTINCT d."DatabaseName" AS db, d."SchemaName" AS sc, d."TableName" AS t, d."ColumnName" AS c, d."IssueTypeId" AS k, d."IssueTypeName" AS name, d."Reason" AS reason
		FROM "gander"."report"."dismissed_issue" d
		JOIN "gander"."dim"."column" c ON c."DatabaseName" = d."DatabaseName" AND c."SchemaName" = d."SchemaName" AND c."TableName" = d."TableName" AND c."ColumnName" = d."ColumnName"
		WHERE c."TableGroupId" IN (${c.inList})${filters(c)} ORDER BY 1, 2, 3, 4, 6`);
	const data = rowsOf(q);
	if (data.length === 0) return null;
	return (
		<div style={{ marginTop: 28 }}>
			<Section title={`Dismissed (${data.length})`} note="Marked as expected. They do not count against the score.">
				<Table head={['Issue', 'Table', 'Column', 'Reason']} rows={data.map((r) => [String(r.name), `${r.db}.${r.sc}.${r.t}`, String(r.c), dash(r.reason)])} />
				<details>
					<summary style={{ ...label, fontSize: 11, cursor: 'pointer', marginTop: 10 }}>SQL to restore one</summary>
					<pre style={{ ...sqlBox, marginTop: 8 }}>{data.map((r) => `DELETE FROM gander.core.dismissed_issues WHERE ${dismissKey({ db: String(r.db), sc: String(r.sc), t: String(r.t), c: String(r.c), k: String(r.k) })};`).join('\n')}</pre>
				</details>
			</Section>
		</div>
	);
}

function Overall({ c }: { c: Ctx }) {
	const sum = useSummary(c);
	const ic = useQ(c, `SELECT count(*) AS n FROM ${issueRows(c)}`);
	return (
		<>
			<div style={{ border: `2px dashed ${INK}`, padding: '12px 14px', marginBottom: 20 }}>
				<p style={{ ...label, fontSize: 12, marginBottom: 6 }}>What am I looking at?</p>
				<p style={{ fontSize: 13, lineHeight: 1.5, color: INK }}>
					Gander has a good nose around your tables, works out what normal looks like, writes tests to hold you to it, then scores the lot.
					Each score is the share of records free of known issues: profiling × testing = overall. Tests are generated from today's data,
					so early testing scores are flattering. Treat a day-one 100% as politeness, not praise. Tap any tile or row to dig in.
				</p>
			</div>
			<div style={{ ...grid(140), marginBottom: 28 }}>
				<Gauge name="Overall" v={sum.pending ? null : sum.prof * sum.test} hint="Profiling × testing" />
				<Stat name="Profiling" value={sum.pending ? null : pct(sum.prof)} onClick={() => c.go('profiling')} hint="Drill in →" />
				<Stat name="Testing" value={sum.pending ? null : pct(sum.test)} onClick={() => c.go('testing')} hint="Drill in →" />
				<Stat name="Issues found" value={ic.isPending ? null : num(N(rowsOf(ic)[0]?.n))} onClick={() => c.go('issues')} hint="Drill in →" />
			</div>
			<Section title={c.multi ? 'Overall score over time by database (%)' : 'Overall score over time (%)'}><HistoryChart c={c} /></Section>
			<div style={{ marginTop: 28 }}>
				<Section title="Where the damage is" note="Overall score for each database and quality dimension. Tap a cell to see its issues."><Heatmap c={c} /></Section>
			</div>
			<div style={{ ...grid(300, 28), marginTop: 28 }}>
				<Section title="By database" note={c.multi ? 'Tap a database to focus on it.' : undefined}><ScoreByDb c={c} mode="overall" /></Section>
				<Section title="By dimension" note="Tap a dimension to see its issues."><ScoreByDim c={c} mode="overall" /></Section>
			</div>
			{c.tagged && (
				<div style={{ ...grid(300, 28), marginTop: 28 }}>
					<Section title="By business domain" note="Tap one to show only its tables."><ScoreByTag c={c} field="BusinessDomain" name="Domain" onPick={c.setDomain} /></Section>
					<Section title="By owner" note="Tap one to show only their tables."><ScoreByTag c={c} field="Owner" name="Owner" onPick={c.setOwner} /></Section>
				</div>
			)}
			<div style={{ marginTop: 28 }}>
				<Section title="Where to fix first" note={IMPACT_NOTE}><Breakdown c={c} mode="overall" limit={10} /></Section>
			</div>
			<div style={{ marginTop: 28 }}>
				<Section title="Largest issues by share of records affected" note="Tap an issue for the evidence.">
					<IssueList c={c} src="all" dim="all" limit={7} />
				</Section>
				<button onClick={() => { c.setSrc('all'); c.setDim('all'); c.go('issues'); }} style={{ ...label, fontSize: 11, background: 'none', border: 'none', padding: '10px 0 0', cursor: 'pointer' }}>See all issues →</button>
			</div>
		</>
	);
}

function MetricPage({ c, mode }: { c: Ctx; mode: 'profiling' }) {
	const sum = useSummary(c);
	const copy = {
		profiling: { title: 'Profiling score', blurb: 'What the data looks like on its own: blanks, odd patterns, duplicates and wrong types. No tests required, just a hard stare.' },
		testing: { title: 'Testing score', blurb: 'How the data fares when held to account by generated tests. Early on this flatters you, because the tests learn from today.' },
	}[mode];
	const value = sum.prof;
	return (
		<>
			<PageTitle title={copy.title} blurb={copy.blurb} back={{ text: 'Overall', onClick: () => c.go('overall') }} />
			<div style={{ ...grid(140), marginBottom: 28 }}>
				<Stat name={copy.title} value={sum.pending ? null : pct(value)} />
			</div>
			<div style={grid(300, 28)}>
				<Section title="By database" note={c.multi ? 'Tap a database to focus on it.' : undefined}><ScoreByDb c={c} mode={mode} /></Section>
				<Section title="By dimension" note="Tap a dimension to see its issues."><ScoreByDim c={c} mode={mode} /></Section>
			</div>
			<div style={{ marginTop: 28 }}>
				<Section title="Where to fix first" note={IMPACT_NOTE}><Breakdown c={c} mode={mode} limit={25} /></Section>
			</div>
			{mode === 'profiling' && <ProfilingIssues c={c} />}
			<div style={{ marginTop: 28 }}>
				<Section title="Run history" note="The latest 20."><ProfileRunHistory c={c} /></Section>
			</div>
		</>
	);
}

function ProfilingIssues({ c }: { c: Ctx }) {
	const types = useQ(c, `SELECT issue_name, dq_dimension, count(*) AS n, max(prevalence) AS mx FROM ${issueRows(c)}
		WHERE source = 'profiling' GROUP BY issue_name, dq_dimension ORDER BY n DESC, issue_name`);
	return (
		<>
			<div style={{ marginTop: 28 }}>
				<Section title="Issue types found" note="What kinds of mess profiling spotted, and how many columns each one touches.">
					{types.isPending ? <Skeleton h={120} /> : rowsOf(types).length === 0 ? <Empty text="No profiling issues. Suspiciously tidy." /> : (
						<Table head={['Issue type', 'Dimension', 'Columns', 'Worst records affected']}
							rows={rowsOf(types).map((r) => [String(r.issue_name), String(r.dq_dimension ?? ''), <Bar value={N(r.n)} max={Math.max(...rowsOf(types).map((x) => N(x.n)))} text={num(N(r.n))} />, pct(N(r.mx))])} />
					)}
				</Section>
			</div>
			<div style={{ marginTop: 28 }}>
				<Section title="Worst profiling issues" note="Tap one for the evidence.">
					<IssueList c={c} src="profiling" dim="all" limit={10} />
				</Section>
				<button onClick={() => { c.setSrc('profiling'); c.setDim('all'); c.go('issues'); }} style={{ ...label, fontSize: 11, background: 'none', border: 'none', padding: '10px 0 0', cursor: 'pointer' }}>See all profiling issues →</button>
			</div>
		</>
	);
}

// Test results of the latest run of each suite.
const LATEST_TESTS = (c: Ctx) => `latest AS (
	SELECT tr."RunKey", r."RunId" AS run_id, t."SuiteName" AS suite_id, r."StartedAt" AS started_at, r."Status" AS status, c."TableGroupId" AS table_group_id,
		c."SchemaName" AS schema_name, c."TableName" AS table_name, c."ColumnName" AS column_name, st."ResultStatusName" AS result_status, it."IssueTypeName" AS test_type,
		tr."ResultMeasure" AS result_measure, t."ThresholdValue" AS threshold_value, tr."ResultMessage" AS result_message
	FROM "gander"."fact"."test_result" tr
	JOIN "gander"."dim"."run" r ON r."RunKey" = tr."RunKey"
	JOIN "gander"."dim"."column" c ON c."ColumnKey" = tr."ColumnKey"
	JOIN "gander"."dim"."test" t ON t."TestKey" = tr."TestKey"
	JOIN "gander"."dim"."issue_type" it ON it."IssueTypeKey" = tr."IssueTypeKey"
	JOIN "gander"."dim"."result_status" st ON st."ResultStatusKey" = tr."ResultStatusKey"
	WHERE r."IsLatest" AND r."RunType" = 'Testing' AND c."TableGroupId" IN (${c.inList})${filters(c)})`;

function TestingPage({ c }: { c: Ctx }) {
	const sum = useSummary(c);
	const runs = useQ(c, `WITH ${LATEST_TESTS(c)}
		SELECT run_id, suite_id, table_group_id, any_value(started_at) AS started_at, any_value(status) AS status, count(*) AS test_ct,
			sum((result_status = 'Passed')::INT) AS passed_ct, sum((result_status = 'Failed')::INT) AS failed_ct,
			sum((result_status = 'Warning')::INT) AS warning_ct, sum((result_status = 'Error')::INT) AS error_ct
		FROM latest GROUP BY run_id, suite_id, table_group_id ORDER BY table_group_id, suite_id`);
	const types = useQ(c, `WITH ${LATEST_TESTS(c)}
		SELECT test_type, count(*) AS n, sum((result_status = 'Passed')::INT) AS passed, sum((result_status = 'Failed')::INT) AS failed,
			sum((result_status = 'Warning')::INT) AS warned, sum((result_status = 'Error')::INT) AS errored
		FROM latest
		GROUP BY test_type ORDER BY failed DESC, warned DESC, errored DESC, n DESC`);
	const rr = rowsOf(runs);
	const tot = (k: string) => rr.reduce((a, r) => a + N(r[k]), 0);
	return (
		<>
			<PageTitle title="Testing score" blurb="How the data fares when held to account by generated tests. Early on this flatters you, because the tests learn from today." back={{ text: 'Overall', onClick: () => c.go('overall') }} />
			<div style={{ ...grid(140), marginBottom: 28 }}>
				<Stat name="Testing score" value={sum.pending ? null : pct(sum.test)} />
				<Stat name="Tests run" value={runs.isPending ? null : num(tot('test_ct'))} />
				<Stat name="Passed" value={runs.isPending ? null : num(tot('passed_ct'))} />
				<Stat name="Failed + warned" value={runs.isPending ? null : num(tot('failed_ct') + tot('warning_ct') + tot('error_ct'))} />
			</div>
			<div style={grid(300, 28)}>
				<Section title="By database"><ScoreByDb c={c} mode="testing" /></Section>
				<Section title="By dimension" note="Tap a dimension to see its issues."><ScoreByDim c={c} mode="testing" /></Section>
			</div>
			<div style={{ marginTop: 28 }}>
				<Section title="Where to fix first" note={IMPACT_NOTE}><Breakdown c={c} mode="testing" limit={25} /></Section>
			</div>
			<div style={{ marginTop: 28 }}>
				<button onClick={() => c.go('tests')} style={{ ...linkButton, padding: '0 0 16px' }}>See every test, and how to change one →</button>
				<Section title="Latest run per suite">
					{runs.isPending ? <Skeleton h={120} /> : (<>
						<Legend items={[{ color: GOOD, name: 'Passed' }, { color: WARN, name: 'Warning' }, { color: BAD, name: 'Failed' }, { color: INK, name: 'Error' }]} />
						<Table head={['Suite', 'Started (UTC)', 'Status', 'Tests', 'Outcome', 'Failed', 'Warning', 'Error']}
							rows={rr.map((r) => [String(r.suite_id), String(r.started_at).slice(0, 16).replace('T', ' '), String(r.status), N(r.test_ct), <Stack parts={OUTCOME(N(r.passed_ct), N(r.failed_ct), N(r.warning_ct), N(r.error_ct))} />, N(r.failed_ct), N(r.warning_ct), N(r.error_ct)])} />
					</>)}
				</Section>
			</div>
			<div style={{ marginTop: 28 }}>
				<Section title="Results by test type" note="Worst offenders first.">
					{types.isPending ? <Skeleton h={140} /> : (<>
						<Legend items={[{ color: GOOD, name: 'Passed' }, { color: WARN, name: 'Warning' }, { color: BAD, name: 'Failed' }, { color: INK, name: 'Error' }]} />
						<Table head={['Test type', 'Tests', 'Outcome', 'Failed', 'Warning', 'Error']}
							rows={rowsOf(types).map((r) => [String(r.test_type), N(r.n), <Stack parts={OUTCOME(N(r.passed), N(r.failed), N(r.warned), N(r.errored))} />, N(r.failed), N(r.warned), N(r.errored)])} />
					</>)}
				</Section>
			</div>
			<div style={{ marginTop: 28 }}>
				<TestResults c={c} />
				<button onClick={() => { c.setSrc('testing'); c.setDim('all'); c.go('issues'); }} style={linkButton}>See testing issues in the scorecard →</button>
			</div>
			<div style={{ marginTop: 28 }}>
				<Section title="Run history" note="The latest 20 test runs. Tap one to see its results above."><TestRunHistory c={c} /></Section>
			</div>
		</>
	);
}

const linkButton = { ...label, fontSize: 11, background: 'none', border: 'none', padding: '10px 0 0', cursor: 'pointer' };
const inputStyle = { width: '100%', maxWidth: 480, boxSizing: 'border-box' as const, border: `2px solid ${INK}`, background: PAPER, color: INK, fontSize: 13, padding: '7px 10px', marginBottom: 12, borderRadius: 0 };
function Chips({ options, value, onPick }: { options: string[]; value: string; onPick: (v: string) => void }) {
	return (
		<div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 12 }}>
			{options.map((o) => (
				<button key={o} onClick={() => onPick(o)} style={{ ...label, fontSize: 11, border: `2px solid ${INK}`, background: value === o ? LILAC : PAPER, color: value === o ? ON_LILAC : INK, padding: '5px 9px', borderRadius: 0, cursor: 'pointer' }}>{o}</button>
			))}
		</div>
	);
}

const RESULT_FILTERS = ['Not passed', 'Failed', 'Warning', 'Error', 'Passed', 'All'];

function TestResults({ c }: { c: Ctx }) {
	const [filter, setFilter] = useState('Not passed');
	const status = filter === 'All' ? 'true' : filter === 'Not passed' ? `st."ResultStatusName" <> 'Passed'` : `st."ResultStatusName" = '${filter}'`;
	const q = useQ(c, `SELECT st."ResultStatusName" AS result_status, it."IssueTypeName" AS test_type, c."TableGroupId" AS g, c."SchemaName" AS sc, c."TableName" AS t,
			c."ColumnName" AS col, tr."ResultMeasure" AS measured, x."ThresholdValue" AS threshold, left(tr."ResultMessage", 140) AS msg
		FROM "gander"."fact"."test_result" tr
		JOIN "gander"."dim"."run" r ON r."RunKey" = tr."RunKey"
		JOIN "gander"."dim"."column" c ON c."ColumnKey" = tr."ColumnKey"
		JOIN "gander"."dim"."test" x ON x."TestKey" = tr."TestKey"
		JOIN "gander"."dim"."issue_type" it ON it."IssueTypeKey" = tr."IssueTypeKey"
		JOIN "gander"."dim"."result_status" st ON st."ResultStatusKey" = tr."ResultStatusKey"
		WHERE ${c.run ? `tr."RunKey" = ${Number(c.run)}` : 'r."IsLatest"'} AND c."TableGroupId" IN (${c.inList})${filters(c)} AND ${status}
		ORDER BY CASE st."ResultStatusName" WHEN 'Failed' THEN 0 WHEN 'Error' THEN 1 WHEN 'Warning' THEN 2 ELSE 3 END, t, col LIMIT 200`);
	const data = rowsOf(q);
	return (
		<Section title="Results" note={c.run ? 'From the run picked in the history below (first 200).' : "From each suite's latest run (first 200). Tap one for the column."}>
			<Chips options={RESULT_FILTERS} value={filter} onPick={setFilter} />
			{!!c.run && <button onClick={() => c.setRun(0)} style={{ ...linkButton, padding: '0 0 12px' }}>← Back to the latest runs</button>}
			{q.isPending ? <Skeleton h={140} /> : data.length === 0 ? <Empty text={filter === 'Not passed' ? 'Every test passed. Enjoy it while it lasts.' : 'No results match.'} /> : (
				<Table head={['Status', 'Test', ...(c.multi ? ['Database'] : []), 'Table', 'Column', 'Measured', 'Threshold', 'Message']}
					rows={data.map((r) => [<Status status={String(r.result_status)} text={String(r.result_status)} />, String(r.test_type), ...(c.multi ? [String(r.g)] : []), String(r.t), String(r.col), dash(r.measured), dash(r.threshold), dash(r.msg)])}
					onRow={(i) => {
						const r = data[i]; const t = { g: String(r.g), sc: String(r.sc), t: String(r.t) };
						if (r.col !== '(Table)') c.openColumn(String(r.col), t);
						else if (r.t !== '(Schema)') c.openCatalog(t);
					}} />
			)}
		</Section>
	);
}

function TestRunHistory({ c }: { c: Ctx }) {
	const q = useQ(c, `SELECT tr."RunKey" AS k, strftime(r."StartedAt", '%Y-%m-%d %H:%M') AS at, x."SuiteName" AS suite, count(*) AS n,
			sum((st."ResultStatusName" = 'Passed')::INT) AS passed, sum((st."ResultStatusName" = 'Failed')::INT) AS failed,
			sum((st."ResultStatusName" = 'Warning')::INT) AS warned, sum((st."ResultStatusName" = 'Error')::INT) AS errored
		FROM "gander"."fact"."test_result" tr
		JOIN "gander"."dim"."run" r ON r."RunKey" = tr."RunKey"
		JOIN "gander"."dim"."column" c ON c."ColumnKey" = tr."ColumnKey"
		JOIN "gander"."dim"."test" x ON x."TestKey" = tr."TestKey"
		JOIN "gander"."dim"."result_status" st ON st."ResultStatusKey" = tr."ResultStatusKey"
		WHERE c."TableGroupId" IN (${c.inList})${filters(c)}
		GROUP BY tr."RunKey", r."StartedAt", x."SuiteName" ORDER BY r."StartedAt" DESC, suite LIMIT 20`);
	if (q.isPending) return <Skeleton h={120} />;
	const data = rowsOf(q);
	if (data.length === 0) return <Empty text="No test runs yet." />;
	return (
		<Table head={['Started (UTC)', 'Suite', 'Tests', 'Outcome', 'Failed', 'Warning', 'Error']}
			rows={data.map((r) => [String(r.at), String(r.suite), N(r.n), <Stack parts={OUTCOME(N(r.passed), N(r.failed), N(r.warned), N(r.errored))} />, N(r.failed), N(r.warned), N(r.errored)])}
			onRow={(i) => c.setRun(N(data[i].k))} />
	);
}

function ProfileRunHistory({ c }: { c: Ctx }) {
	const q = useQ(c, `SELECT strftime(r."StartedAt", '%Y-%m-%d %H:%M') AS at, c."TableGroupId" AS g, count(DISTINCT (c."SchemaName", c."TableName")) AS tables, count(*) AS columns
		FROM "gander"."fact"."column_profile" cp
		JOIN "gander"."dim"."run" r ON r."RunKey" = cp."RunKey"
		JOIN "gander"."dim"."column" c ON c."ColumnKey" = cp."ColumnKey"
		WHERE r."RunType" = 'Profiling' AND c."ColumnName" <> '(Table)' AND c."TableGroupId" IN (${c.inList})${filters(c)}
		GROUP BY r."StartedAt", g ORDER BY r."StartedAt" DESC, g LIMIT 20`);
	if (q.isPending) return <Skeleton h={120} />;
	return <Table head={['Started (UTC)', 'Database', 'Tables', 'Columns']} rows={rowsOf(q).map((r) => [String(r.at), String(r.g), N(r.tables), N(r.columns)])} />;
}

// SQL to paste into MotherDuck: the Dive only reads, so tests are changed there.
const sqlBox = { fontFamily: MONO, fontSize: 12, border: `1px solid ${INK}`, padding: 10, overflowX: 'auto' as const, whiteSpace: 'pre-wrap' as const, wordBreak: 'break-word' as const };
const editSql = (id: string) => `-- change a threshold, and stop regeneration replacing the test
UPDATE gander.core.test_definitions SET threshold_value = '0', lock_refresh = 'Y' WHERE id = '${esc(id)}';

-- or switch it off
UPDATE gander.core.test_definitions SET test_active = false, lock_refresh = 'Y' WHERE id = '${esc(id)}';`;
const ADD_SQL = `INSERT INTO gander.core.test_suites (suite_id, suite_name, description, table_group_id)
VALUES ('my_rules', 'My rules', 'Hand-written rules', '<database>');

-- Custom Condition: custom_query is TRUE for a bad row; threshold_value is how many bad rows are allowed
INSERT INTO gander.core.test_definitions
  (id, suite_id, test_type, database_name, schema_name, table_name, threshold_value, custom_query, severity)
VALUES (uuid()::VARCHAR, 'my_rules', 'Condition_Flag', '<database>', '<schema>', '<table>', '0', 'order_total < 0', 'Fail');`;
const TEST_FILTERS = ['All', 'Active', 'Switched off', 'Locked', 'Hand-written'];

function TestsPage({ c }: { c: Ctx }) {
	const [filter, setFilter] = useState('All');
	const [find, setFind] = useState('');
	const [picked, setPicked] = useState('');
	const q = useQ(c, `SELECT "TestDefinitionId" AS id, "TableGroupId" AS g, "SchemaName" AS sc, "TableName" AS t, "ColumnName" AS col, "TestName" AS test, "SuiteName" AS suite,
			"Severity" AS severity, "ThresholdValue" AS threshold, "IsActive" AS active, "IsLocked" AS locked, "IsHandWritten" AS hand
		FROM "gander"."report"."test_definition" WHERE "TableGroupId" IN (${c.inList}) ORDER BY g, sc, t, col, test`);
	const needle = find.trim().toLowerCase();
	const all = rowsOf(q);
	const data = all.filter((r) => (filter === 'All' || (filter === 'Active' ? r.active : filter === 'Switched off' ? !r.active : filter === 'Locked' ? r.locked : r.hand))
		&& (!needle || `${r.test} ${r.suite} ${r.g}.${r.sc}.${r.t}.${r.col}`.toLowerCase().includes(needle)));
	const shown = data.slice(0, 200);
	return (
		<>
			<PageTitle title="Tests" blurb="Every test as it stands now. Locked tests survive regeneration. Tap one for the SQL to change it; the Dive itself only reads. The critical columns filter doesn't apply here." back={{ text: 'Testing', onClick: () => c.go('testing') }} />
			<input value={find} onChange={(e) => setFind(e.target.value)} placeholder="Search tests, tables and columns" aria-label="Search tests" style={inputStyle} />
			<Chips options={TEST_FILTERS} value={filter} onPick={setFilter} />
			{picked && (
				<div style={{ marginBottom: 16 }}>
					<pre style={sqlBox}>{editSql(picked)}</pre>
					<button onClick={() => setPicked('')} style={linkButton}>Close</button>
				</div>
			)}
			{q.isPending ? <Skeleton h={200} /> : data.length === 0 ? <Empty text={all.length ? 'No tests match.' : 'No tests yet. Run the pipeline first.'} /> : (<>
				<p style={{ fontSize: 12, color: MUTED, marginBottom: 8 }}>{num(data.length)} tests{data.length > shown.length ? `, showing the first ${shown.length}` : ''}.</p>
				<Table head={['Test', 'Table', 'Column', 'Suite', 'Threshold', 'Severity', 'State']}
					rows={shown.map((r) => [String(r.test), `${c.multi ? `${r.g} / ` : ''}${r.sc}.${r.t}`, String(r.col), String(r.suite), dash(r.threshold), dash(r.severity),
						[r.active ? 'Active' : 'Off', r.locked ? 'locked' : '', r.hand ? 'hand-written' : ''].filter(Boolean).join(', ')])}
					onRow={(i) => { setPicked(String(shown[i].id)); try { window.scrollTo(0, 0); } catch (e) { /* not scrollable here */ } }} />
			</>)}
			<div style={{ marginTop: 28 }}>
				<Section title="Add your own test" note="Try it on a suite of its own first. Regeneration never touches hand-written tests."><pre style={sqlBox}>{ADD_SQL}</pre></Section>
			</div>
		</>
	);
}

function IssuesPage({ c }: { c: Ctx }) {
	const DIMS = ['all', 'Accuracy', 'Completeness', 'Consistency', 'Timeliness', 'Uniqueness', 'Validity'];
	const chip = (text: string, on: boolean, onClick: () => void) => (
		<button key={text} onClick={onClick} style={{ ...label, fontSize: 11, border: `2px solid ${INK}`, background: on ? LILAC : PAPER, color: on ? ON_LILAC : INK, padding: '5px 9px', borderRadius: 0, cursor: 'pointer' }}>{text}</button>
	);
	return (
		<>
			<PageTitle title="Issues" blurb="Everything Gander squinted at and didn't like, worst first. Tap a row to see the evidence." back={{ text: 'Overall', onClick: () => c.go('overall') }} />
			<div style={{ marginBottom: 10 }}>
				<p style={{ ...label, fontSize: 11, color: MUTED, marginBottom: 6 }}>Source</p>
				<div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
					{['all', 'profiling', 'testing'].map((s) => chip(s, c.src === s, () => c.setSrc(s)))}
				</div>
			</div>
			<div style={{ marginBottom: 18 }}>
				<p style={{ ...label, fontSize: 11, color: MUTED, marginBottom: 6 }}>Dimension</p>
				<div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
					{DIMS.map((d) => chip(d, c.dim === d, () => c.setDim(d)))}
				</div>
			</div>
			<IssueList c={c} src={c.src} dim={c.dim} limit={200} />
			<p style={{ fontSize: 12, color: MUTED, marginTop: 10 }}>Showing up to 200 issues.</p>
			<Dismissed c={c} />
		</>
	);
}

// A measure over successive runs. Dots are coloured by the result, and the table or text beside it names the status.
function TrendChart({ points, name, min = 'auto' }: { points: { at: string; status: string; measured: number | null; threshold?: number | null }[]; name: string; min?: number | 'auto' }) {
	return (
		<ResponsiveContainer width="100%" height={200}>
			<LineChart data={points} margin={{ left: 0, right: 8, top: 4 }}>
				<CartesianGrid strokeDasharray="3 3" stroke={LINE} />
				<XAxis dataKey="at" fontSize={11} minTickGap={36} stroke={MUTED} />
				<YAxis fontSize={11} stroke={MUTED} domain={[min, 'auto']} />
				<Tooltip contentStyle={{ borderRadius: 0, border: `2px solid ${INK}`, background: PAPER, fontSize: 12 }} />
				{points.some((x) => x.threshold != null) && <Line type="linear" dataKey="threshold" name="Threshold" stroke={MUTED} strokeDasharray="4 4" dot={false} isAnimationActive={false} />}
				<Line type="linear" dataKey="measured" name={name} stroke={INK} strokeWidth={2} isAnimationActive={false}
					dot={({ cx, cy, payload, index }: any) => (cy == null ? <g key={index} /> : <circle key={index} cx={cx} cy={cy} r={4}
						fill={payload.status === 'Passed' ? GOOD : payload.status === 'Warning' ? WARN : payload.status ? BAD : INK} />)} />
			</LineChart>
		</ResponsiveContainer>
	);
}

// Column profile figures, from one row of fact.column_profile joined to dim.column.
function ProfileTiles({ p }: { p: any }) {
	return (
		<div style={grid(180, 12)}>
				{([
					['Data type', p.db_data_type], ['Detected as', p.functional_data_type], ['Records', p.record_ct == null ? null : num(p.record_ct)],
					['Nulls', p.null_value_ct == null ? null : num(p.null_value_ct)], ['Distinct values', p.distinct_value_ct == null ? null : num(p.distinct_value_ct)],
					['Min', p.min_v], ['Max', p.max_v], ['Avg length', p.avg_length == null ? null : Number(p.avg_length).toFixed(1)], ['PII flag', p.pii_flag],
				] as [string, unknown][]).map(([k, v]) => (
					<div key={k} style={{ border: `1px solid ${INK}`, padding: '8px 12px', minWidth: 0 }}>
						<p style={{ ...label, fontSize: 10, color: MUTED, marginBottom: 4 }}>{k}</p>
						<p style={{ fontSize: 13, overflowWrap: 'anywhere' }}>{dash(v)}</p>
					</div>
				))}
				{p.freq && (
					<div style={{ border: `1px solid ${INK}`, padding: '8px 12px', gridColumn: '1 / -1' }}>
						<p style={{ ...label, fontSize: 10, color: MUTED, marginBottom: 4 }}>Most frequent values</p>
						<p style={{ fontSize: 12, fontFamily: MONO, overflowWrap: 'anywhere' }}>{String(p.freq)}</p>
					</div>
				)}
			</div>
	);
}

function IssueDetail({ c }: { c: Ctx }) {
	const r = c.issue;
	if (!r) return <Empty text="No issue selected. Head back to the list and pick one." />;
	const isProf = r.s === 'profiling';
	const anomalies = useQ(c, `SELECT it."IssueTypeName" AS anomaly_type, it."IssueLikelihood" AS issue_likelihood, c."DataType" AS db_data_type, i."Detail" AS detail
		FROM "gander"."fact"."issue" i
		JOIN "gander"."dim"."issue_type" it ON it."IssueTypeKey" = i."IssueTypeKey"
		JOIN "gander"."dim"."column" c ON c."ColumnKey" = i."ColumnKey"
		WHERE i."IssueKey" = ${Number(r.ik)}`, isProf);
	const tests = useQ(c, `SELECT st."ResultStatusName" AS result_status, tr."ResultMeasure" AS result_measure, t."ThresholdValue" AS threshold_value, t."Severity" AS severity,
			tr."ResultMessage" AS result_message, tr."MeasureSql" AS measure_sql, strftime(tr."TestedDate" + tr."TestedTime", '%Y-%m-%d %H:%M') AS tested_at
		FROM "gander"."fact"."test_result" tr
		JOIN "gander"."dim"."result_status" st ON st."ResultStatusKey" = tr."ResultStatusKey"
		JOIN "gander"."dim"."test" t ON t."TestKey" = tr."TestKey"
		WHERE tr."ColumnKey" = ${Number(r.ck)} AND tr."RunKey" = ${Number(r.rk)} AND tr."IssueTypeKey" = ${Number(r.it)}${r.tk > 0 ? ` AND tr."TestKey" = ${Number(r.tk)}` : ''}
		ORDER BY tr."TestResultKey" LIMIT 10`, !isProf);
	const prof = useQ(c, `SELECT c."DataType" AS db_data_type, c."FunctionalDataType" AS functional_data_type, cp."RecordCount" AS record_ct,
			cp."NullValueCount" AS null_value_ct, cp."DistinctValueCount" AS distinct_value_ct, cp."AvgLength" AS avg_length,
			CASE WHEN c."IsPii" THEN 'Yes' END AS pii_flag, cp."MinValue" AS min_v, cp."MaxValue" AS max_v, cp."FrequentValues" AS freq
		FROM "gander"."fact"."column_profile" cp
		JOIN "gander"."dim"."column" c ON c."ColumnKey" = cp."ColumnKey"
		JOIN "gander"."dim"."run" r ON r."RunKey" = cp."RunKey"
		WHERE cp."ColumnKey" = ${Number(r.ck)} ORDER BY r."StartedAt" DESC LIMIT 1`,
		r.c !== '(Table)');
	const about = useQ(c, `SELECT "Description" AS description, "IssueLikelihood" AS likelihood, "SuggestedAction" AS action
		FROM "gander"."dim"."issue_type" WHERE "IssueTypeKey" = ${Number(r.it)}`);
	// one point per run of this test, oldest first
	const history = useQ(c, `SELECT strftime(r."StartedAt", '%m-%d %H:%M') AS at, st."ResultStatusName" AS result_status,
			try_cast(tr."ResultMeasure" AS DOUBLE) AS measured, try_cast(t."ThresholdValue" AS DOUBLE) AS threshold
		FROM "gander"."fact"."test_result" tr
		JOIN "gander"."dim"."run" r ON r."RunKey" = tr."RunKey"
		JOIN "gander"."dim"."result_status" st ON st."ResultStatusKey" = tr."ResultStatusKey"
		JOIN "gander"."dim"."test" t ON t."TestKey" = tr."TestKey"
		WHERE tr."TestKey" = ${Number(r.tk)}
		QUALIFY row_number() OVER (ORDER BY r."StartedAt" DESC) <= 60 ORDER BY r."StartedAt"`, !isProf && r.tk > 0);
	const why = rowsOf(about)[0];
	const points = rowsOf(history).map((h) => ({ at: String(h.at), status: String(h.result_status),
		measured: h.measured == null ? null : N(h.measured), threshold: h.threshold == null ? null : N(h.threshold) }));
	const p = rowsOf(prof)[0];
	const facts: [string, string][] = [
		['Source', r.s], ['Database', r.g], ['Schema', dash(r.sc)], ['Table', r.t], ['Column', r.c], ['Dimension', dash(r.d)],
		['Records in scope', num(r.rc)], ['Share affected', pct(r.p)], ['Records affected', num(Math.round(r.rc * r.p))],
	];
	return (
		<>
			<PageTitle title={r.n} blurb={`${r.t}${r.c === '(Table)' ? ' (whole table)' : `.${r.c}`} in ${r.g}. ${isProf ? 'Spotted while profiling, no test required.' : 'Caught by a generated test.'}`}
				back={{ text: 'Issues', onClick: () => c.go('issues') }} />
			<div style={{ ...grid(180, 12), marginBottom: 28 }}>
				{facts.map(([k, v]) => (
					<div key={k} style={{ border: `2px solid ${INK}`, padding: '8px 12px', minWidth: 0 }}>
						<p style={{ ...label, fontSize: 10, color: MUTED, marginBottom: 4 }}>{k}</p>
						<p style={{ fontSize: 14, overflowWrap: 'anywhere' }}>{v}</p>
					</div>
				))}
			</div>

			{why && (
				<div style={{ marginBottom: 28 }}>
					<Section title="What it means">
						<p style={{ fontSize: 13, lineHeight: 1.5 }}>{String(why.description)}</p>
						{why.likelihood !== 'Unknown' && why.likelihood !== 'Not applicable' && <p style={{ fontSize: 12, color: MUTED, marginTop: 4 }}>Likelihood of a real problem: {String(why.likelihood)}</p>}
						{why.action && <p style={{ fontSize: 13, lineHeight: 1.5, marginTop: 8 }}><strong>Suggested action:</strong> {String(why.action)}</p>}
					</Section>
				</div>
			)}

			{isProf ? (
				<Section title="The finding" note="What the profiler saw in this column.">
					{anomalies.isPending ? <Skeleton h={80} /> : rowsOf(anomalies).length === 0 ? <Empty text="The profile detail for this run is gone. The next run will refresh it." /> : (
						<Table head={['Issue', 'Likelihood', 'Data type', 'Detail']}
							rows={rowsOf(anomalies).map((a) => [String(a.anomaly_type), dash(a.issue_likelihood), dash(a.db_data_type), dash(a.detail)])} />
					)}
				</Section>
			) : (
				<Section title="The test" note="What the test measured against what it expected.">
					{tests.isPending ? <Skeleton h={80} /> : rowsOf(tests).length === 0 ? <Empty text="No result rows found for this test in that run." /> : (
						<>
							<Table head={['Status', 'Measured', 'Threshold', 'Severity', 'Message']}
								rows={rowsOf(tests).map((t) => [String(t.result_status), dash(t.result_measure), dash(t.threshold_value), dash(t.severity), dash(t.result_message)])} />
							{rowsOf(tests)[0]?.measure_sql && (
								<>
									<p style={{ ...label, fontSize: 11, color: MUTED, margin: '14px 0 6px' }}>Query that measured it</p>
									<pre style={{ fontFamily: MONO, fontSize: 12, border: `1px solid ${INK}`, padding: 10, overflowX: 'auto', whiteSpace: 'pre-wrap', wordBreak: 'break-word', maxHeight: 220, overflowY: 'auto' }}>{String(rowsOf(tests)[0].measure_sql)}</pre>
								</>
							)}
						</>
					)}
				</Section>
			)}

			{points.length > 1 && (
				<div style={{ marginTop: 28 }}>
					<Section title="Test history" note="Each run of this test. Orange dots are warnings, red dots failures.">
						{points.some((x) => x.measured != null) && <TrendChart points={points} name="Measured" />}
						<Table head={['Run (UTC)', 'Status', 'Measured', 'Threshold']}
							rows={points.slice(-10).reverse().map((x) => [x.at, x.status, dash(x.measured), dash(x.threshold)])} />
					</Section>
				</div>
			)}

			<Expected c={c} r={r} />

			{r.c !== '(Table)' && (
				<div style={{ marginTop: 28 }}>
					<Section title="Column profile" note="From the latest profiling run for this database. Values are hidden for columns flagged as PII.">
						{prof.isPending ? <Skeleton h={100} /> : !p ? <Empty text="No profile row found for this column." /> : (
							<ProfileTiles p={p} />
						)}
					</Section>
				</div>
			)}
		</>
	);
}

// Monitors watch whole tables: freshness and volume are tests, schema changes come from comparing profiles.
const STATUS_RANK: Record<string, number> = { Failed: 3, Error: 3, Warning: 2 };
const statusColour = (s: string) => (s === 'Passed' ? GOOD : s === 'Warning' ? WARN : STATUS_RANK[s] ? BAD : MUTED);
const since = (mins: number) => (mins >= 2880 ? `${Math.round(mins / 1440)} days` : mins >= 120 ? `${Math.round(mins / 60)} hours` : `${Math.round(mins)} min`);
const monitorText = (type: string, m: unknown) => (m == null ? 'Learning' : type === 'Volume_Trend' ? `${num(m)} rows` : N(m) === 0 ? 'Updated' : `No change for ${since(N(m))}`);
function Status({ status, text }: { status: string | null; text: string }) {
	if (!status) return <span style={{ color: MUTED }}>—</span>;
	return <span title={status}><span style={{ color: statusColour(status) }}>■</span> {text}{status === 'Passed' || text === status ? '' : ` (${status.toLowerCase()})`}</span>;
}
const onTable = (alias: string, t: Tbl) => `${alias}"SchemaName" = '${esc(t.sc)}' AND ${alias}"TableName" = '${esc(t.t)}' AND ${alias}"TableGroupId" = '${esc(t.g)}'`;
const monitorRows = (where: string) => `SELECT c."TableGroupId" AS g, c."SchemaName" AS sc, c."TableName" AS t, x."TestType" AS type, st."ResultStatusName" AS status,
		tr."ResultMeasure" AS measured, r."StartedAt" AS started_at, r."IsLatest" AS latest
	FROM "gander"."fact"."test_result" tr
	JOIN "gander"."dim"."run" r ON r."RunKey" = tr."RunKey"
	JOIN "gander"."dim"."column" c ON c."ColumnKey" = tr."ColumnKey"
	JOIN "gander"."dim"."test" x ON x."TestKey" = tr."TestKey"
	JOIN "gander"."dim"."result_status" st ON st."ResultStatusKey" = tr."ResultStatusKey"
	WHERE x."TestType" IN ('Volume_Trend', 'Freshness_Trend') AND ${where}`;

function SchemaChanges({ c, table }: { c: Ctx; table?: Tbl }) {
	const q = useQ(c, `SELECT strftime("ProfiledAt", '%Y-%m-%d %H:%M') AS at, "TableGroupId" AS g, "SchemaName" AS sc, "TableName" AS t, "ColumnName" AS col,
			"Change" AS change, "OldType" AS old_type, "NewType" AS new_type
		FROM "gander"."report"."schema_change" WHERE ${table ? onTable('', table) : `"TableGroupId" IN (${c.inList})`}
		ORDER BY "ProfiledAt" DESC, t, col LIMIT 50`);
	if (q.isPending) return <Skeleton h={100} />;
	const data = rowsOf(q);
	if (data.length === 0) return <Empty text="No columns added, dropped or retyped between profiles." />;
	return (
		<Table head={['Noticed (UTC)', ...(table ? [] : ['Table']), 'Column', 'Change', 'Was', 'Now']}
			rows={data.map((r) => [String(r.at), ...(table ? [] : [`${c.multi ? `${r.g} / ` : ''}${r.sc}.${r.t}`]), String(r.col), String(r.change), dash(r.old_type), dash(r.new_type)])}
			onRow={table ? undefined : (i) => c.openMonitor({ g: String(data[i].g), sc: String(data[i].sc), t: String(data[i].t) })} />
	);
}

function MonitorsPage({ c }: { c: Ctx }) {
	const checks = useQ(c, monitorRows(`r."IsLatest" AND c."TableGroupId" IN (${c.inList})`));
	const changed = useQ(c, `SELECT "TableGroupId" AS g, "SchemaName" AS sc, "TableName" AS t, count(*) AS n
		FROM "gander"."report"."schema_change" WHERE "IsLatest" AND "TableGroupId" IN (${c.inList}) GROUP BY 1, 2, 3`);
	const byTable = new Map<string, { tbl: Tbl; fresh?: any; vol?: any; schema: number }>();
	const row = (r: any) => {
		const key = `${r.g}|${r.sc}|${r.t}`;
		const v = byTable.get(key) ?? { tbl: { g: String(r.g), sc: String(r.sc), t: String(r.t) }, schema: 0 };
		byTable.set(key, v);
		return v;
	};
	for (const r of rowsOf(checks)) row(r)[r.type === 'Volume_Trend' ? 'vol' : 'fresh'] = r;
	for (const r of rowsOf(changed)) row(r).schema = N(r.n);
	const rank = (v: { fresh?: any; vol?: any; schema: number }) => Math.max(STATUS_RANK[v.fresh?.status] ?? 0, STATUS_RANK[v.vol?.status] ?? 0, v.schema ? 1 : 0);
	const data = Array.from(byTable.values()).sort((a, b) => rank(b) - rank(a) || `${a.tbl.g}.${a.tbl.sc}.${a.tbl.t}`.localeCompare(`${b.tbl.g}.${b.tbl.sc}.${b.tbl.t}`));
	const pending = checks.isPending || changed.isPending;
	const alerts = (k: 'fresh' | 'vol') => data.filter((v) => STATUS_RANK[v[k]?.status]).length;
	const cell = (x: any) => <Status status={x ? String(x.status) : null} text={x ? monitorText(String(x.type), x.measured) : ''} />;
	return (
		<>
			<PageTitle title="Monitors" blurb="Is each table still arriving, the usual size and the same shape? Problems come first. These watch whole tables, so the critical columns filter doesn't apply." back={{ text: 'Overall', onClick: () => c.go('overall') }} />
			<div style={{ ...grid(140), marginBottom: 28 }}>
				<Stat name="Tables monitored" value={pending ? null : num(data.length)} />
				<Stat name="Freshness alerts" value={pending ? null : num(alerts('fresh'))} />
				<Stat name="Volume alerts" value={pending ? null : num(alerts('vol'))} />
				<Stat name="Tables reshaped" value={pending ? null : num(data.filter((v) => v.schema).length)} hint="Since the previous profile" />
			</div>
			<Section title="Status by table" note="From each suite's latest test run. Tap a table for its history.">
				{pending ? <Skeleton h={160} /> : data.length === 0 ? <Empty text="No monitor results yet. They appear after the first test run." /> : (
					<Table head={['Table', 'Freshness', 'Volume', 'Schema']}
						rows={data.map((v) => [`${c.multi ? `${v.tbl.g} / ` : ''}${v.tbl.sc}.${v.tbl.t}`, cell(v.fresh), cell(v.vol),
							v.schema ? <span><span style={{ color: WARN }}>■</span> {v.schema} column{v.schema > 1 ? 's' : ''} changed</span> : <span style={{ color: MUTED }}>Unchanged</span>])}
						onRow={(i) => c.openMonitor(data[i].tbl)} />
				)}
			</Section>
			<div style={{ marginTop: 28 }}>
				<Section title="Schema changes" note="The latest 50, newest first."><SchemaChanges c={c} /></Section>
			</div>
		</>
	);
}

function MonitorPage({ c }: { c: Ctx }) {
	const tbl = c.tbl;
	const q = useQ(c, `WITH m AS (${monitorRows(tbl ? onTable('c.', tbl) : 'false')})
		SELECT type, status, measured, strftime(started_at, '%m-%d %H:%M') AS at FROM m
		QUALIFY row_number() OVER (PARTITION BY type ORDER BY started_at DESC) <= 90 ORDER BY started_at`, !!tbl);
	if (!tbl) return <Empty text="No table selected. Head back and pick one." />;
	const series = (type: string, scale: number) => rowsOf(q).filter((r) => r.type === type).map((r) => ({
		at: String(r.at), status: String(r.status), measured: r.measured == null ? null : Math.round((N(r.measured) / scale) * 10) / 10 }));
	const chart = (title: string, note: string, type: string, name: string, scale: number) => {
		const points = series(type, scale);
		const last = rowsOf(q).filter((r) => r.type === type).pop();
		return (
			<div style={{ marginBottom: 28 }}>
				<Section title={title} note={note}>
					{q.isPending ? <Skeleton h={200} /> : points.length === 0 ? <Empty text="No results for this table yet." /> : (<>
						<p style={{ fontSize: 13, marginBottom: 8 }}>Latest: <Status status={String(last.status)} text={monitorText(type, last.measured)} /></p>
						<TrendChart points={points} name={name} />
					</>)}
				</Section>
			</div>
		);
	};
	return (
		<>
			<PageTitle title={`${tbl.sc}.${tbl.t}`} blurb={`Monitors for this table in ${tbl.g}.`} back={{ text: 'Monitors', onClick: () => c.go('monitors') }} />
			{chart('Volume', 'Rows at each run. Warns when the count leaves its recent range.', 'Volume_Trend', 'Rows', 1)}
			{chart('Freshness', 'Hours since the data last changed, at each run. Zero means it had changed.', 'Freshness_Trend', 'Hours unchanged', 60)}
			<Section title="Schema changes"><SchemaChanges c={c} table={tbl} /></Section>
		</>
	);
}

// The catalog lists what the latest profile of each database found, so dropped tables and columns fall away.
const latestProfile = (c: Ctx) => `FROM "gander"."fact"."column_profile" cp
	JOIN "gander"."dim"."run" r ON r."RunKey" = cp."RunKey"
	JOIN "gander"."dim"."column" c ON c."ColumnKey" = cp."ColumnKey"
	WHERE r."IsLatest" AND r."RunType" = 'Profiling' AND c."ColumnName" <> '(Table)' AND c."TableGroupId" IN (${c.inList})${filters(c)}`;
const flags = (pii: unknown, cde: unknown) => [N(pii) ? 'PII' : '', N(cde) ? 'Critical' : ''].filter(Boolean).join(', ') || '—';
const overall = (x: any) => (x ? <ScoreCell v={(x.p == null ? 1 : N(x.p)) * (x.t == null ? 1 : N(x.t))} /> : '—');

function CatalogPage({ c }: { c: Ctx }) {
	const tables = useQ(c, `SELECT c."TableGroupId" AS g, c."SchemaName" AS sc, c."TableName" AS t, count(*) AS cols, max(cp."RecordCount") AS records,
			sum(c."IsPii"::INT) AS pii, sum(c."IsCriticalDataElement"::INT) AS cde, string_agg(lower(c."ColumnName"), '|') AS names
		${latestProfile(c)} GROUP BY 1, 2, 3 ORDER BY 1, 2, 3`);
	const scores = useQ(c, `SELECT table_group_id AS g, schema_name AS sc, table_name AS t, ${WP} AS p, ${WT} AS t_score ${colBase(c)} AND dq_dimension = 'All' GROUP BY 1, 2, 3`);
	const issues = useQ(c, `SELECT table_group_id AS g, schema_name AS sc, table_name AS t, count(*) AS n FROM ${issueRows(c)} GROUP BY 1, 2, 3`);
	const key = (r: any) => `${r.g}|${r.sc}|${r.t}`;
	const sm = new Map(rowsOf(scores).map((r) => [key(r), { p: r.p, t: r.t_score }]));
	const im = new Map(rowsOf(issues).map((r) => [key(r), N(r.n)]));
	const needle = c.find.trim().toLowerCase();
	const data = rowsOf(tables)
		.map((r) => ({ ...r, hits: needle ? String(r.names).split('|').filter((x) => x.includes(needle)) : [] }))
		.filter((r) => !needle || r.hits.length > 0 || `${r.g}.${r.sc}.${r.t}`.toLowerCase().includes(needle));
	return (
		<>
			<PageTitle title="Catalog" blurb="Every table Gander profiled, and what is in it. Search by database, schema, table or column name." back={{ text: 'Overall', onClick: () => c.go('overall') }} />
			<input value={c.find} onChange={(e) => c.setFind(e.target.value)} placeholder="Search tables and columns" aria-label="Search tables and columns"
				style={{ width: '100%', maxWidth: 480, boxSizing: 'border-box', border: `2px solid ${INK}`, background: PAPER, color: INK, fontSize: 13, padding: '7px 10px', marginBottom: 16, borderRadius: 0 }} />
			{tables.isPending ? <Skeleton h={200} /> : data.length === 0 ? <Empty text={needle ? 'Nothing matches that search.' : 'No profiled tables yet.'} /> : (
				<Table head={['Table', 'Rows', 'Columns', 'Flags', 'Score', 'Issues', ...(needle ? ['Matching columns'] : [])]}
					rows={data.map((r: any) => [`${r.g} / ${r.sc}.${r.t}`, N(r.records), N(r.cols), flags(r.pii, r.cde), overall(sm.get(key(r))), im.get(key(r)) ?? 0,
						...(needle ? [r.hits.slice(0, 4).join(', ') + (r.hits.length > 4 ? ` +${r.hits.length - 4}` : '') || '—'] : [])])}
					onRow={(i) => c.openCatalog({ g: String((data[i] as any).g), sc: String((data[i] as any).sc), t: String((data[i] as any).t) })} />
			)}
		</>
	);
}

function CatalogTable({ c }: { c: Ctx }) {
	const tbl = c.tbl;
	const where = tbl ? ` AND ${onTable('c.', tbl)}` : ' AND false';
	const cols = useQ(c, `SELECT c."ColumnName" AS col, c."DataType" AS type, c."FunctionalDataType" AS kind, c."IsPii" AS pii, c."IsCriticalDataElement" AS cde,
			cp."RecordCount" AS records, cp."NullValueCount" AS nulls, cp."DistinctValueCount" AS uniques ${latestProfile(c)}${where} ORDER BY col`, !!tbl);
	const only = tbl ? `table_group_id = '${esc(tbl.g)}' AND schema_name = '${esc(tbl.sc)}' AND table_name = '${esc(tbl.t)}'` : 'false';
	const scores = useQ(c, `SELECT column_name AS col, ${WP} AS p, ${WT} AS t ${colBase(c)} AND dq_dimension = 'All' AND ${only} GROUP BY 1`, !!tbl);
	const issues = useQ(c, `SELECT column_name AS col, count(*) AS n FROM ${issueRows(c)} WHERE ${only} GROUP BY 1`, !!tbl);
	if (!tbl) return <Empty text="No table selected. Head back and pick one." />;
	const sm = new Map(rowsOf(scores).map((r) => [String(r.col), r]));
	const im = new Map(rowsOf(issues).map((r) => [String(r.col), N(r.n)]));
	const data = rowsOf(cols);
	return (
		<>
			<PageTitle title={`${tbl.sc}.${tbl.t}`} blurb={`In ${tbl.g}. ${data.length ? `${num(N(data[0].records))} rows, ${data.length} columns.` : ''} Tap a column for its profile, tests and issues.`}
				back={{ text: 'Catalog', onClick: () => c.go('catalog') }} />
			<TagPanel c={c} tbl={tbl} />
			{cols.isPending ? <Skeleton h={200} /> : data.length === 0 ? <Empty text="No profile for this table." /> : (
				<Table head={['Column', 'Data type', 'Detected as', 'Null', 'Distinct', 'Flags', 'Score', 'Issues']}
					rows={data.map((r) => [String(r.col), dash(r.type), dash(r.kind), N(r.records) ? pct(N(r.nulls) / N(r.records)) : '—', r.uniques == null ? '—' : N(r.uniques),
						flags(r.pii, r.cde), overall(sm.get(String(r.col))), im.get(String(r.col)) ?? 0])}
					onRow={(i) => c.openColumn(String(data[i].col))} />
			)}
		</>
	);
}

function ColumnPage({ c }: { c: Ctx }) {
	const tbl = c.tbl;
	const where = tbl ? `${onTable('c.', tbl)} AND c."ColumnName" = '${esc(c.col)}'` : 'false';
	const history = useQ(c, `SELECT strftime(r."StartedAt", '%m-%d %H:%M') AS at, c."DataType" AS db_data_type, c."FunctionalDataType" AS functional_data_type,
			cp."RecordCount" AS record_ct, cp."NullValueCount" AS null_value_ct, cp."DistinctValueCount" AS distinct_value_ct, cp."AvgLength" AS avg_length,
			CASE WHEN c."IsPii" THEN 'Yes' END AS pii_flag, cp."MinValue" AS min_v, cp."MaxValue" AS max_v, cp."FrequentValues" AS freq
		FROM "gander"."fact"."column_profile" cp
		JOIN "gander"."dim"."column" c ON c."ColumnKey" = cp."ColumnKey"
		JOIN "gander"."dim"."run" r ON r."RunKey" = cp."RunKey"
		WHERE ${where} ORDER BY r."StartedAt"`, !!tbl);
	const tests = useQ(c, `SELECT it."IssueTypeName" AS test, st."ResultStatusName" AS status, tr."ResultMeasure" AS measured, x."ThresholdValue" AS threshold
		FROM "gander"."fact"."test_result" tr
		JOIN "gander"."dim"."run" r ON r."RunKey" = tr."RunKey"
		JOIN "gander"."dim"."column" c ON c."ColumnKey" = tr."ColumnKey"
		JOIN "gander"."dim"."test" x ON x."TestKey" = tr."TestKey"
		JOIN "gander"."dim"."issue_type" it ON it."IssueTypeKey" = tr."IssueTypeKey"
		JOIN "gander"."dim"."result_status" st ON st."ResultStatusKey" = tr."ResultStatusKey"
		WHERE r."IsLatest" AND ${where} ORDER BY test`, !!tbl);
	if (!tbl || !c.col) return <Empty text="No column selected. Head back and pick one." />;
	const runs = rowsOf(history);
	const p = runs[runs.length - 1];
	const points = runs.map((r) => ({ at: String(r.at), status: '', measured: N(r.record_ct) ? Math.round((N(r.null_value_ct) / N(r.record_ct)) * 10000) / 100 : null }));
	return (
		<>
			<PageTitle title={c.col} blurb={`${tbl.sc}.${tbl.t} in ${tbl.g}.`} back={{ text: 'Columns', onClick: () => c.go('cattable') }} />
			<Section title="Profile" note="From the latest profiling run. Values are hidden for columns flagged as PII.">
				{history.isPending ? <Skeleton h={100} /> : !p ? <Empty text="No profile row found for this column." /> : <ProfileTiles p={p} />}
			</Section>
			{points.length > 1 && (
				<div style={{ marginTop: 28 }}>
					<Section title="Nulls over time (%)" note="Share of rows with no value at each profiling run."><TrendChart points={points} name="Null %" min={0} /></Section>
				</div>
			)}
			<div style={{ marginTop: 28 }}>
				<Section title="Tests on this column" note="Results from the latest run.">
					{tests.isPending ? <Skeleton h={80} /> : rowsOf(tests).length === 0 ? <Empty text="No tests cover this column." /> : (
						<Table head={['Test', 'Result', 'Measured', 'Threshold']}
							rows={rowsOf(tests).map((t) => [String(t.test), <Status status={String(t.status)} text={String(t.status)} />, dash(t.measured), dash(t.threshold)])} />
					)}
				</Section>
			</div>
			<div style={{ marginTop: 28 }}>
				<Section title="Issues" note="Tap one for the evidence."><IssueList c={c} src="all" dim="all" limit={50} table={tbl} column={c.col} /></Section>
			</div>
		</>
	);
}

export default function GanderScores() {
	const groups = useSQLQuery(`SELECT DISTINCT c."TableGroupId" AS table_group_id FROM "gander"."report"."column_score" s
		JOIN "gander"."dim"."run" r ON r."RunKey" = s."RunKey" JOIN "gander"."dim"."column" c ON c."ColumnKey" = s."ColumnKey"
		WHERE r."IsLatest" AND c."TableGroupId" <> 'Unknown' ORDER BY 1`);
	const groupIds = rowsOf(groups).map((r) => String(r.table_group_id));
	const [chosen, setChosen] = useDiveState<string[]>('groups', []);
	const [viewRaw, setView] = useDiveState<View>('view', 'overall');
	const view: View = (viewRaw as string) === 'overview' ? 'overall' : viewRaw;
	const [issue, setIssue] = useDiveState<Ref | null>('issue', null);
	const [tbl, setTbl] = useDiveState<Tbl | null>('tbl', null);
	const [col, setCol] = useDiveState<string>('col', '');
	const [run, setRun] = useDiveState<number>('run', 0);
	const [find, setFind] = useDiveState<string>('find', '');
	const [src, setSrc] = useDiveState<string>('src', 'all');
	const [dim, setDim] = useDiveState<string>('dim', 'all');
	const [theme, setTheme] = useDiveState<string>('theme', typeof window !== 'undefined' && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
	const [cde, setCde] = useDiveState<boolean>('cde', false);
	const [domain, setDomain] = useDiveState<string>('domain', '');
	const [owner, setOwner] = useDiveState<string>('owner', '');
	const [open, setOpen] = useState(false);

	const valid = chosen.filter((id) => groupIds.includes(id));
	const selected = valid.length > 0 ? valid : groupIds;
	const ready = selected.length > 0;
	const inList = selected.map((id) => `'${esc(id)}'`).join(',');
	const multi = selected.length > 1;
	const allOn = selected.length === groupIds.length;

	const toggle = (id: string) => {
		const has = selected.includes(id);
		if (has && selected.length === 1) return;
		setChosen(has ? selected.filter((x) => x !== id) : [...selected, id]);
	};

	useEffect(() => {
		try { window.scrollTo(0, 0); } catch (e) { /* not scrollable here */ }
	}, [view]);

	const lastRun = useSQLQuery(
		`SELECT strftime(max("StartedAt"), '%d %b %Y %H:%M') AS at FROM "gander"."dim"."run"`,
		{ enabled: ready },
	);

	const critical = useSQLQuery(`SELECT count(*) AS n FROM "gander"."dim"."column" WHERE "IsCriticalDataElement"`, { enabled: ready });
	const hasCritical = N(rowsOf(critical)[0]?.n) > 0;

	const tags = useSQLQuery(`SELECT "BusinessDomain" AS domain, "Owner" AS owner FROM "gander"."report"."table_tag"`, { enabled: ready });
	const tagValues = (k: 'domain' | 'owner', chosenNow: string) => Array.from(new Set([...rowsOf(tags).map((r) => String(r[k] ?? '')), chosenNow].filter(Boolean))).sort();
	const domains = tagValues('domain', domain);
	const owners = tagValues('owner', owner);

	const ctx: Ctx = {
		inList, selected, multi, cde, domain, owner, setDomain, setOwner, tagged: domains.length + owners.length > 0, src, setSrc, dim, setDim, issue: issue ?? null, tbl: tbl ?? null,
		openTable: (t) => { setTbl(t); setView('table'); },
		openMonitor: (t) => { setTbl(t); setView('monitor'); },
		col, find, setFind,
		openCatalog: (t) => { setTbl(t); setView('cattable'); },
		openColumn: (name, t) => { if (t) setTbl(t); setCol(name); setView('column'); },
		run, setRun,
		go: (v) => setView(v),
		open: (r) => { setIssue(r); setView('issue'); },
		focus: (id) => setChosen([id]),
	};

	const lastRunAt = rowsOf(lastRun)[0]?.at;
	const selectionLabel = allOn ? `All databases (${groupIds.length})` : selected.join(', ');
	const activeTab: View = view === 'issue' ? 'issues' : view === 'table' ? 'overall' : view === 'monitor' ? 'monitors' : view === 'cattable' || view === 'column' ? 'catalog' : view === 'tests' ? 'testing' : view;

	let page: React.ReactNode = <Skeleton h={300} />;
	if (ready) {
		page = view === 'profiling' ? <MetricPage c={ctx} mode="profiling" />
			: view === 'testing' ? <TestingPage c={ctx} />
			: view === 'issues' ? <IssuesPage c={ctx} />
			: view === 'issue' ? <IssueDetail c={ctx} />
			: view === 'table' ? <TablePage c={ctx} />
			: view === 'monitors' ? <MonitorsPage c={ctx} />
			: view === 'monitor' ? <MonitorPage c={ctx} />
			: view === 'catalog' ? <CatalogPage c={ctx} />
			: view === 'cattable' ? <CatalogTable c={ctx} />
			: view === 'column' ? <ColumnPage c={ctx} />
			: view === 'tests' ? <TestsPage c={ctx} />
			: <Overall c={ctx} />;
	}

	return (
		<div style={{ ...(THEMES[theme] ?? THEMES.light), background: PAPER, color: INK, minHeight: 600, boxSizing: 'border-box' } as React.CSSProperties}>
			<header style={{ position: 'sticky', top: 0, zIndex: 20, background: PAPER, borderBottom: `2px solid ${INK}`, padding: `10px ${PAD} 0` }}>
				<div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, justifyContent: 'space-between', alignItems: 'center' }}>
					<div style={{ minWidth: 0, display: 'flex', alignItems: 'center', gap: 12 }}>
						<Logo size={44} />
						<div style={{ minWidth: 0 }}>
						<div style={{ display: 'flex', alignItems: 'baseline', gap: 10, flexWrap: 'wrap' }}>
							<h1 style={{ ...label, fontSize: 'clamp(20px, 5.5vw, 26px)', lineHeight: 1.1 }}>Gander</h1>
							<span style={{ ...label, fontSize: 11, color: MUTED, border: `1px solid ${INK}`, padding: '1px 6px' }}>v{GANDER_VERSION}</span>
						</div>
						<p style={{ fontSize: 12, color: MUTED, marginTop: 2 }}>Giz a gander at your data, before your stakeholders do.</p>
						</div>
					</div>
					<div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
					<button onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} aria-label="Switch between light and dark" title="Switch between light and dark"
						style={{ ...label, fontSize: 12, border: `2px solid ${INK}`, background: PAPER, padding: '8px 12px', borderRadius: 0, cursor: 'pointer' }}>
						{theme === 'dark' ? '☀ Light' : '☾ Dark'}
					</button>
					</div>
				</div>

				<div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center', marginTop: 10 }}>
					<div style={{ position: 'relative', minWidth: 0, flex: '1 1 220px', maxWidth: 480 }}>
						<button
							onClick={() => setOpen(!open)}
							style={{ ...label, fontSize: 12, width: '100%', display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'center', border: `2px solid ${INK}`, background: PAPER, padding: '7px 10px', borderRadius: 0, cursor: 'pointer', textAlign: 'left' }}
						>
							<span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', minWidth: 0 }}>{selectionLabel}</span>
							<span>{open ? '▲' : '▼'}</span>
						</button>
						{open && (
							<>
								<div onClick={() => setOpen(false)} style={{ position: 'fixed', inset: 0, zIndex: 10 }} />
								<div style={{ position: 'absolute', top: '100%', left: 0, right: 0, zIndex: 30, background: PAPER, border: `2px solid ${INK}`, borderTop: 'none', maxHeight: 280, overflowY: 'auto' }}>
									<label style={{ ...label, fontSize: 12, display: 'flex', gap: 8, alignItems: 'center', padding: '8px 10px', borderBottom: `1px solid ${LINE}`, cursor: 'pointer' }}>
										<input type="checkbox" checked={allOn} style={{ accentColor: INK }} onChange={() => setChosen(allOn ? [groupIds[0]] : groupIds)} />
										All databases
									</label>
									{groupIds.map((id) => (
										<label key={id} style={{ ...label, fontSize: 12, display: 'flex', gap: 8, alignItems: 'center', padding: '8px 10px', cursor: 'pointer', wordBreak: 'break-all' }}>
											<input type="checkbox" checked={selected.includes(id)} style={{ accentColor: INK }} onChange={() => toggle(id)} />
											{id}
										</label>
									))}
								</div>
							</>
						)}
					</div>
					{(hasCritical || cde) && (
						<button onClick={() => setCde(!cde)} title="Score only the columns listed in core.critical_data_elements"
							style={{ ...label, fontSize: 12, border: `2px solid ${INK}`, background: cde ? LILAC : PAPER, color: cde ? ON_LILAC : INK, padding: '7px 10px', borderRadius: 0, cursor: 'pointer' }}>
							{cde ? '✓ ' : ''}Critical columns only
						</button>
					)}
					{([['All domains', 'Business domain', domain, setDomain, domains], ['All owners', 'Owner', owner, setOwner, owners]] as const).map(([all, name, value, set, options]) => options.length > 0 && (
						<select key={name} aria-label={name} value={value} onChange={(e) => set(e.target.value)}
							style={{ ...label, fontSize: 12, border: `2px solid ${INK}`, background: value ? LILAC : PAPER, color: value ? ON_LILAC : INK, padding: '7px 8px', borderRadius: 0, cursor: 'pointer', maxWidth: '100%' }}>
							<option value="">{all}</option>
							{options.map((o) => <option key={o} value={o}>{o}</option>)}
						</select>
					))}
					<p style={{ fontSize: 12, color: MUTED }}>Last run: {lastRunAt ? `${String(lastRunAt)} UTC` : '…'}</p>
				</div>
				{!allOn && (
					<p style={{ fontSize: 12, color: MUTED, marginTop: 6, overflowWrap: 'anywhere' }}>Showing: {selected.join(', ')}</p>
				)}

				<nav style={{ display: 'flex', gap: 0, marginTop: 10, overflowX: 'auto' }}>
					{NAV.map((n) => (
						<button key={n.v} onClick={() => setView(n.v)}
							style={{ ...label, fontSize: 12, whiteSpace: 'nowrap', background: 'transparent', color: INK, boxShadow: activeTab === n.v ? `inset 0 -3px 0 ${INK}` : 'none', border: 'none', padding: '8px 14px', borderRadius: 0, cursor: 'pointer' }}>
							{n.text}
						</button>
					))}
				</nav>
			</header>

			<div style={{ padding: PAD }}>
				{page}
			</div>

			<footer style={{ padding: `10px ${PAD}`, borderTop: `2px solid ${INK}`, fontSize: 12, color: MUTED }}>
				Gander by Greyskull Analytics · <a href={REPO} target="_blank" rel="noopener noreferrer" style={{ color: INK }}>{REPO.replace('https://', '')}</a>
			</footer>
		</div>
	);
}
