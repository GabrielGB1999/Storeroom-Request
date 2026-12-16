// Usage: node render.mjs stills t1 t2 ...   |   node render.mjs frames
const { chromium } = require('playwright');
const { mkdirSync } = require('fs');
const [mode, ...ts] = process.argv.slice(2);
(async () => {
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
await page.goto('file://' + process.cwd() + '/' + (process.env.PAGE || 'video.html'), { waitUntil: 'networkidle' });
await page.evaluate(async () => { for (const w of [300,400,500,700,900]) await document.fonts.load(w + ' 40px Roboto'); await document.fonts.load('500 40px "Roboto Mono"'); await document.fonts.ready; });
const ok = await page.evaluate(() => document.fonts.check('700 40px Roboto'));
if (!ok) throw new Error('Roboto did not load');
const shot = async (t, path) => { await page.evaluate(t => window.render(t), t); await page.screenshot({ path, type: 'jpeg', quality: 95 }); };
if (mode === 'stills') { mkdirSync(process.env.STILLS || 'stills', { recursive: true }); for (const t of ts) await shot(+t, `${process.env.STILLS || 'stills'}/t${(+t).toFixed(2)}.jpg`); }
else { mkdirSync(process.env.FRAMES || 'frames', { recursive: true }); const N = 22 * 30; for (let i = 0; i < N; i++) await shot(i / 30, `${process.env.FRAMES || 'frames'}/f${String(i).padStart(4, '0')}.jpg`); }
await browser.close();

})();