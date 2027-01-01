// Stands in for @motherduck/react-sql-query: SQL goes to serve.py, which runs it on the demo database.
import { useEffect, useState } from 'react';

const cache = new Map();
const params = new URLSearchParams(location.search);

export function useSQLQuery(sql, opts) {
	const enabled = !opts || opts.enabled !== false;
	const [, bump] = useState(0);
	useEffect(() => {
		if (!enabled || cache.has(sql)) return;
		cache.set(sql, { pending: true });
		fetch('/q', { method: 'POST', body: sql }).then((r) => r.json()).then((j) => {
			cache.set(sql, j.error ? { error: j.error } : { data: j.rows });
			bump((n) => n + 1);
		});
	}, [sql, enabled]);
	const hit = cache.get(sql);
	if (hit && hit.error) console.error('SQL failed:', hit.error, sql);
	return { data: hit && hit.data, isPending: !hit || hit.pending === true, error: hit && hit.error };
}

// View, theme and filters come from the page address, for example ?view=testing&theme=dark
export function useDiveState(key, init) {
	const [v, set] = useState(params.has(key) ? JSON.parse(params.get(key)) : init);
	return [v, set];
}
