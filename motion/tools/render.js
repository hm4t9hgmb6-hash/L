// Rendu d'une page animée (index.html par défaut) avec Playwright.
//   node render.js mode=stills times=0,0.5,1 out=DIR [w=1440 h=1440] [page=essai/index.html]
//   node render.js mode=frames out=DIR [fps=60 sub=4 shutter=0.75 workers=4 w= h=]
//   node render.js mode=events out=FILE.json
// En mode frames, chaque image est rendue en `sub` sous-images réparties sur
// `shutter` × la durée d'une image, centrées sur son instant ; ffmpeg (tmix)
// les fond ensuite en une image floutée par le mouvement.
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const args = Object.fromEntries(process.argv.slice(2).map(a => { const i = a.indexOf('='); return [a.slice(0, i), a.slice(i + 1)]; }));
const W = +(args.w || 1440), H = +(args.h || 1440);
const out = args.out;
const url = 'file://' + path.resolve(__dirname, '..', args.page || 'index.html') + `?render=1&w=${W}&h=${H}`;

async function openPage(browser) {
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  await page.goto(url);
  await page.evaluate(() => window.fontsReady);
  await page.evaluate(() => document.fonts.ready);
  return page;
}
async function shoot(page, t, file) {
  await page.evaluate(t => window.seek(t), t);
  const png = await page.screenshot({ type: 'png', clip: { x: 0, y: 0, width: W, height: H }, animations: 'disabled' });
  // écriture atomique : une image interrompue (arrêt de la machine) ne passe jamais pour finie,
  // et un rendu relancé reprend là où il s'était arrêté
  fs.writeFileSync(file + '.part', png);
  fs.renameSync(file + '.part', file);
}

(async () => {
  const browser = await chromium.launch();
  const mode = args.mode || 'stills';
  if (mode === 'events') {
    const page = await openPage(browser);
    const ev = await page.evaluate(() => window.soundEvents());
    fs.writeFileSync(out, JSON.stringify(ev, null, 1));
    console.log(ev.length, 'events ->', out);
  } else if (mode === 'stills') {
    fs.mkdirSync(out, { recursive: true });
    const times = args.times.split(',').map(Number);
    const page = await openPage(browser);
    for (const t of times) await shoot(page, t, path.join(out, `t_${t.toFixed(3)}.png`));
    console.log(times.length, 'stills ->', out);
  } else if (mode === 'frames') {
    fs.mkdirSync(out, { recursive: true });
    const fps = +(args.fps || 60), sub = +(args.sub || 4), shutter = +(args.shutter || 0.75), workers = +(args.workers || 4);
    const probe = await openPage(browser);                 // la période vient de la page (window.PERIOD)
    const period = await probe.evaluate(() => window.PERIOD);
    await probe.close();
    const nFrames = Math.round(period * fps);
    console.log(`période ${period} s : ${nFrames} images, ${nFrames * sub} sous-images`);
    const N = nFrames * sub;
    const timeOf = i => {
      const m = Math.floor(i / sub), k = i % sub;
      return (m + shutter * ((k + 0.5) / sub - 0.5)) / fps;
    };
    const t0 = Date.now();
    let done = 0;
    await Promise.all(Array.from({ length: workers }, async (_, wi) => {
      const page = await openPage(browser);
      for (let i = wi; i < N; i += workers) {
        const file = path.join(out, `s_${String(i).padStart(5, '0')}.png`);
        if (fs.existsSync(file)) { done++; continue; }
        await shoot(page, timeOf(i), file);
        done++;
        if (done % 200 === 0) {
          const el = (Date.now() - t0) / 1000;
          console.log(`${done}/${N} sous-images, ${el.toFixed(0)} s, reste ~${(el / done * (N - done)).toFixed(0)} s`);
        }
      }
    }));
    console.log('fini :', N, 'sous-images en', ((Date.now() - t0) / 1000).toFixed(0), 's');
  }
  await browser.close();
})();
