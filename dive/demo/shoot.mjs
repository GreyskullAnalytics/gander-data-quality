// node shoot.mjs demo.duckdb outdir [browser path]  - serves the Dive on the demo database and saves a screenshot of each view
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync } from 'node:fs';
import { chromium } from 'playwright-core';

const [db, out = '../../docs/images/dive', exe = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', '/usr/bin/google-chrome'].find(existsSync)] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const server = spawn('python', ['serve.py', db, '8765'], { stdio: 'inherit' });
await new Promise((r) => setTimeout(r, 1500));
const browser = await chromium.launch({ executablePath: exe });
const shots = [
	['overall', 'view="overall"&theme="light"'],
	['overall-critical', 'view="overall"&theme="light"&cde=true'],
	['overall-dark', 'view="overall"&theme="dark"'],
	['profiling', 'view="profiling"&theme="light"'],
	['testing', 'view="testing"&theme="light"'],
	['monitors', 'view="monitors"&theme="light"'],
	['monitor', 'view="monitor"&theme="light"&tbl={"g":"sales_raw","sc":"main","t":"payments"}'],
	['catalog', 'view="catalog"&theme="light"'],
	['catalog-table', 'view="cattable"&theme="light"&tbl={"g":"sales_raw","sc":"main","t":"customers"}'],
	['catalog-column', 'view="column"&theme="light"&tbl={"g":"sales_raw","sc":"main","t":"orders"}&col="status"'],
	['tests', 'view="tests"&theme="light"'],
	['issues', 'view="issues"&theme="light"'],
	['overall-tagged', 'view="overall"&theme="light"&domain="Finance"'],
	['table', 'view="table"&theme="light"&tbl={"g":"sales_raw","sc":"main","t":"orders"}'],
];
try {
	for (const [name, qs] of shots) {
		const page = await browser.newPage({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 1.5 });
		page.on('console', (m) => m.type() === 'error' && console.log(name, m.text().slice(0, 300)));
		await page.goto('http://127.0.0.1:8765/?' + qs.replace(/&/g, '&').split('&').map((p) => { const [k, v] = p.split('='); return k + '=' + encodeURIComponent(v); }).join('&'));
		await page.waitForLoadState("networkidle"); await page.waitForTimeout(1500);
		await page.screenshot({ path: `${out}/${name}.png`, fullPage: true });
		console.log('saved', name);
		await page.close();
	}
} finally {
	await browser.close();
	server.kill();
}
