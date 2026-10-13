const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

async function main() {
  const jar = process.env.PLANTUML_JAR;
  const modules = process.env.DIAGRAM_NODE_MODULES;
  if (!jar || !modules) throw new Error('Set PLANTUML_JAR and DIAGRAM_NODE_MODULES.');
  const { chromium } = require(path.join(modules, 'playwright'));
  const dir = __dirname;
  const sources = fs.readdirSync(dir).filter(n => n.endsWith('.puml') && n !== 'style.puml');
  const args = ['-Djava.awt.headless=true', '-jar', jar, '-failfast2', '-tsvg', '-charset', 'UTF-8'];
  if (process.env.GRAPHVIZ_DOT) args.push('-graphvizdot', process.env.GRAPHVIZ_DOT);
  const processResult = spawnSync('java', [...args, ...sources], { cwd: dir, encoding: 'utf8' });
  if (processResult.status !== 0) throw new Error(processResult.stderr || processResult.stdout);
  const browser = await chromium.launch({ headless: true,
    ...(process.env.DIAGRAM_CHROMIUM ? { executablePath: process.env.DIAGRAM_CHROMIUM } : {}) });
  const results = [];
  try {
    const page = await browser.newPage();
    for (const source of sources) {
      const base = path.parse(source).name;
      const svg = fs.readFileSync(path.join(dir, base + '.svg'), 'utf8');
      if (svg.includes('Syntax Error')) throw new Error('Invalid diagram: ' + source);
      await page.setContent('<html><head><style>html,body{margin:0;padding:0}svg{display:block}</style></head><body>' + svg + '</body></html>');
      await page.evaluate(() => document.fonts.ready);
      const size = await page.locator('svg').evaluate(el => {
        const r = el.getBoundingClientRect();
        return { width: Math.ceil(r.width), height: Math.ceil(r.height) };
      });
      await page.pdf({ path: path.join(dir, base + '.pdf'), width: size.width + 'px', height: size.height + 'px',
        printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } });
      await page.setViewportSize(size);
      await page.screenshot({ path: path.join(dir, base + '.png'), fullPage: true });
      results.push({ diagram: base, ...size });
    }
  } finally { await browser.close(); }
  console.log(JSON.stringify(results, null, 2));
}
main().catch(error => { console.error(error); process.exitCode = 1; });
