import { build } from 'esbuild';
import { fileURLToPath } from 'node:url';

const here = fileURLToPath(new URL('.', import.meta.url));
await build({
	entryPoints: ['entry.jsx'], bundle: true, outfile: 'dist/app.js', jsx: 'automatic',
	alias: { '@motherduck/react-sql-query': './shim.js' },
	nodePaths: [here + 'node_modules'], // the Dive lives one folder up, so tell esbuild where react and recharts are
	define: { 'process.env.NODE_ENV': '"production"' },
});
