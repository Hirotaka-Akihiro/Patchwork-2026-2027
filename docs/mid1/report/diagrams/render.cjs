const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { createHash } = require('node:crypto');

async function main() {
  const jar = process.env.PLANTUML_JAR;
  const modules = process.env.DIAGRAM_NODE_MODULES;
  if (!jar || !modules) throw new Error('Set PLANTUML_JAR and DIAGRAM_NODE_MODULES.');
  const { chromium } = require(path.join(modules, 'playwright'));
  const dir = __dirname;
  const sources = fs.readdirSync(dir).filter(n => n.endsWith('.puml') && n !== 'style.puml');
  const args = ['-Djava.awt.headless=true', '-jar', jar, '-failfast2', '-tsvg', '-charset', 'UTF-8'];
  if (process.env.GRAPHVIZ_DOT) args.push('-graphvizdot', process.env.GRAPHVIZ_DOT);
  const browser = await chromium.launch({ headless: true,
    ...(process.env.DIAGRAM_CHROMIUM ? { executablePath: process.env.DIAGRAM_CHROMIUM } : {}) });
  const results = [];
  try {
    const page = await browser.newPage();
    for (const source of sources) {
      const base = path.parse(source).name;
      const dotSource = base + '.dot';
      const fixedLayout = fs.existsSync(path.join(dir, dotSource));
      // Render the current source through stdin, never reuse an existing SVG.
      const processResult = fixedLayout ? spawnSync(process.env.GRAPHVIZ_DOT, ['-Kneato', '-n2', '-Tsvg', dotSource], {
        cwd: dir, encoding: 'utf8', maxBuffer: 16 * 1024 * 1024,
      }) : spawnSync('java', [...args, '-pipe', '-filedir', dir], {
        cwd: dir, encoding: 'utf8', maxBuffer: 16 * 1024 * 1024,
        input: fs.readFileSync(path.join(dir, source), 'utf8'),
      });
      if (processResult.status !== 0) throw new Error(processResult.stderr || processResult.stdout);
      let svg = processResult.stdout;
      if (!svg.includes('<svg')) throw new Error('Missing rendered SVG: ' + source);
      if (svg.includes('Syntax Error')) throw new Error('Invalid diagram: ' + source);
      if (fixedLayout && base === 'use-cases') {
        const actorData = 'data:image/svg+xml;base64,' + fs.readFileSync(path.join(dir, 'actor.svg')).toString('base64');
        svg = svg.replace(/(?:xlink:)?href="actor\.svg"/g, 'href="' + actorData + '"');
      }
      await page.setContent('<html><head><style>html,body{margin:0;padding:0}svg{display:block}</style></head><body>' + svg + '</body></html>');
      if (fixedLayout && base === 'use-cases') {
        await page.locator('body > svg').evaluate((svg, actorSource) => {
          const ns = 'http://www.w3.org/2000/svg';
          const graph = svg.querySelector('g.graph');
          for (const id of ['actor_operator', 'actor_client']) {
            const group = svg.querySelector('#' + id);
            const box = group.getBBox();
            const actor = new DOMParser().parseFromString(actorSource, 'image/svg+xml').documentElement;
            actor.setAttribute('x', box.x + box.width / 2 - 24);
            actor.setAttribute('y', box.y - 76);
            group.prepend(document.importNode(actor, true));
          }
          const boxes = [...svg.querySelectorAll('g[id^="goal_"]')].map(node => node.getBBox());
          const left = Math.min(...boxes.map(b => b.x)) - 24;
          const top = Math.min(...boxes.map(b => b.y)) - 44;
          const right = Math.max(...boxes.map(b => b.x + b.width)) + 24;
          const bottom = Math.max(...boxes.map(b => b.y + b.height)) + 16;
          const boundary = document.createElementNS(ns, 'rect');
          Object.entries({ id: 'system_boundary', x: left, y: top, width: right-left,
            height: bottom-top, fill: 'none', stroke: '#555555', 'stroke-width': '1.2' })
            .forEach(([key, value]) => boundary.setAttribute(key, value));
          graph.appendChild(boundary);
          const title = document.createElementNS(ns, 'text');
          Object.entries({ x: (left+right)/2, y: top+19, 'text-anchor': 'middle',
            'font-family': 'Arial', 'font-size': '14', 'font-weight': 'bold' })
            .forEach(([key, value]) => title.setAttribute(key, value));
          title.textContent = 'Patchwork: implemented M1 / M2';
          graph.appendChild(title);
          const box = graph.getBBox();
          graph.setAttribute('transform', `translate(${12-box.x} ${12-box.y})`);
          svg.setAttribute('viewBox', `0 0 ${box.width+24} ${box.height+24}`);
          svg.setAttribute('width', `${box.width+24}px`);
          svg.setAttribute('height', `${box.height+24}px`);
        }, fs.readFileSync(path.join(dir, 'actor.svg'), 'utf8'));
      }
      // Dependency arrows need open heads; retain normal flow/sequence heads.
      if (fixedLayout && base === 'use-cases') {
        await page.locator('svg g.edge').evaluateAll(groups => {
          for (const group of groups) {
            const path = group.querySelector('path');
            const length = path.getTotalLength();
            const end = path.getPointAtLength(length);
            const before = path.getPointAtLength(Math.max(0, length - 8));
            const dx = end.x - before.x, dy = end.y - before.y;
            const norm = Math.hypot(dx, dy);
            const ux = dx / norm, uy = dy / norm;
            const head = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
            head.setAttribute('points', `${end.x - 8*ux + 4*uy},${end.y - 8*uy - 4*ux} ${end.x},${end.y} ${end.x - 8*ux - 4*uy},${end.y - 8*uy + 4*ux}`);
            head.setAttribute('fill', 'none'); head.setAttribute('stroke', '#333333'); head.setAttribute('stroke-width', '1.2');
            group.appendChild(head);
          }
        });
      } else await page.locator('svg g[id^="link_"]').evaluateAll((groups, useCaseAssociations) => {
        for (const group of groups) {
          if (!useCaseAssociations && !group.querySelector('path[style*="stroke-dasharray"]')) continue;
          for (const polygon of group.querySelectorAll('polygon')) {
            const vertices = [...polygon.points];
            if (vertices.length !== 5) throw new Error('Unexpected dependency arrowhead');
            const points = [vertices[1], vertices[0], vertices[3]].map(p => `${p.x},${p.y}`);
            const head = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
            head.setAttribute('points', points.join(' '));
            head.setAttribute('style', polygon.getAttribute('style'));
            head.setAttribute('fill', 'none');
            polygon.replaceWith(head);
          }
        }
      }, base === 'use-cases');
      if (fixedLayout) {
        await page.locator('svg g.edge').evaluateAll(groups => {
          for (const group of groups) {
            const text = group.querySelector('text');
            if (!text) continue;
            if (group.id === 'link_evaluate_retrieve') {
              const path = group.querySelector('path');
              const mid = path.getPointAtLength(path.getTotalLength()/2);
              text.setAttribute('x', mid.x + 12);
              text.setAttribute('y', mid.y + 4);
              text.setAttribute('text-anchor', 'start');
            }
            const box = text.getBBox();
            const background = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
            Object.entries({ x: box.x-2, y: box.y-1, width: box.width+4, height: box.height+2, fill: 'white' })
              .forEach(([key, value]) => background.setAttribute(key, value));
            group.insertBefore(background, text);
          }
        });
      }
      svg = await page.locator('body > svg').evaluate(el => el.outerHTML);
      const svgTarget = path.join(dir, base + '.svg');
      const svgTemporary = svgTarget + '.' + process.pid + '.tmp';
      fs.writeFileSync(svgTemporary, svg);
      fs.renameSync(svgTemporary, svgTarget);
      await page.evaluate(() => document.fonts.ready);
      const size = await page.locator('body > svg').evaluate(el => {
        const r = el.getBoundingClientRect();
        return { width: Math.ceil(r.width), height: Math.ceil(r.height) };
      });
      await page.pdf({ path: path.join(dir, base + '.pdf'), width: size.width + 'px', height: size.height + 'px',
        printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } });
      await page.setViewportSize(size);
      await page.screenshot({ path: path.join(dir, base + '.png'), fullPage: true });
      const digest = file => createHash('sha256').update(fs.readFileSync(path.join(dir, file))).digest('hex');
      results.push({ diagram: base, ...size, hashes: Object.fromEntries(
        [source, 'style.puml', ...(fixedLayout ? [dotSource, ...(base === 'use-cases' ? ['actor.svg'] : [])] : []), base + '.svg', base + '.pdf', base + '.png'].map(file => [file, digest(file)])) });
    }
  } finally { await browser.close(); }
  fs.writeFileSync(path.join(dir, 'render-manifest.json'), JSON.stringify(results, null, 2) + '\n');
  console.log(JSON.stringify(results.map(({ diagram, width, height }) => ({ diagram, width, height })), null, 2));
}
main().catch(error => { console.error(error); process.exitCode = 1; });
