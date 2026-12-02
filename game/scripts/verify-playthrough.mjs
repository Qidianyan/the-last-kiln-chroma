import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const gameRoot = path.resolve(__dirname, '..');
const distDir = path.join(gameRoot, 'dist');
const materialsDir = path.resolve(gameRoot, '..', '..', '..', 'materials');
const shotsDir = path.resolve(gameRoot, '..', '..', '..', 'shots');

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.mp3': 'audio/mpeg',
};

function findChromiumExecutable() {
  const pwExecutable = (() => {
    try {
      return chromium.executablePath();
    } catch {
      return '';
    }
  })();

  const candidates = [
    process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
    process.env.CHROME_EXECUTABLE_PATH,
    pwExecutable,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    '/usr/bin/google-chrome',
  ].filter(Boolean);

  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) {
      return candidate;
    }
  }
  throw new Error(
    `No local Chromium binary found. Set PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH or install Playwright Chromium. Checked: ${candidates.join(', ')}`
  );
}

function startStaticServer(rootDir) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = (req.url || '/').split('?')[0];
      const relPath = cleanUrl === '/' ? 'index.html' : cleanUrl.replace(/^\/+/, '');
      const fullPath = path.join(rootDir, relPath);
      if (!fullPath.startsWith(rootDir) || !fs.existsSync(fullPath)) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const ext = path.extname(fullPath);
      res.writeHead(200, { 'Content-Type': MIME_TYPES[ext] || 'application/octet-stream' });
      fs.createReadStream(fullPath).pipe(res);
    });
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, url: `http://127.0.0.1:${addr.port}/` });
    });
  });
}

async function main() {
  if (!fs.existsSync(path.join(distDir, 'index.html'))) {
    throw new Error('dist/index.html missing. Run `npm run build` first.');
  }
  fs.mkdirSync(materialsDir, { recursive: true });
  fs.mkdirSync(shotsDir, { recursive: true });

  const executablePath = findChromiumExecutable();
  const { server, url } = await startStaticServer(distDir);
  const consoleErrors = [];
  const pageErrors = [];

  const browser = await chromium.launch({
    executablePath,
    headless: true,
    args: ['--no-sandbox', '--disable-gpu-sandbox', '--use-mock-keychain', '--password-store=basic'],
  });

  try {
    const context = await browser.newContext({
      viewport: { width: 1280, height: 720 },
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();

    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        consoleErrors.push(msg.text());
      }
    });
    page.on('pageerror', (err) => {
      pageErrors.push(String(err));
    });

    await page.goto(url, { waitUntil: 'networkidle' });
    // Verify all 7 art plates, VO manifest, and all 16 dedicated Kokoro VO MP3 files load HTTP 200 (0 404s)
    const assetCheck = await page.evaluate(async () => {
      const manifestResp = await fetch('./audio/vo/manifest.json');
      const manifestJson = await manifestResp.json();
      const voUrls = (manifestJson.availableCues || []).map((id) => `./audio/vo/${id}.mp3`);
      const artUrls = [
        './art/hearth_scene.png',
        './art/glaze_table.png',
        './art/kiln_fire.png',
        './art/kintsugi_dawn.png',
        './art/singing_hearth.png',
        './art/ash_witness.png',
        './art/olive_shoots_ash.png',
      ];
      const results = await Promise.all(
        [...artUrls, ...voUrls].map(async (u) => {
          const r = await fetch(u);
          const blob = await r.blob();
          return { url: u, ok: r.ok, status: r.status, bytes: blob.size };
        }),
      );
      return {
        manifestOk: manifestResp.ok,
        availableCueCount: (manifestJson.availableCues || []).length,
        results,
      };
    });
    if (!assetCheck.manifestOk || assetCheck.availableCueCount !== 16) {
      throw new Error(`VO manifest check failed: ${JSON.stringify(assetCheck)}`);
    }
    for (const item of assetCheck.results) {
      if (!item.ok || item.bytes < 10000) {
        throw new Error(`Missing or undersized game asset: ${JSON.stringify(item)}`);
      }
    }
    await page.waitForTimeout(650);

    // Verify canvas is painted with non-empty warm content
    const canvasCheck = await page.evaluate(() => {
      const c = document.querySelector('canvas');
      if (!c) return { ok: false, reason: 'no canvas' };
      const ctx = c.getContext('2d');
      const px = ctx.getImageData(Math.floor(c.width / 2), Math.floor(c.height / 2), 1, 1).data;
      return { ok: c.width >= 1280 && c.height >= 720 && px[3] > 0, width: c.width, height: c.height, rgba: [...px] };
    });
    if (!canvasCheck.ok) {
      throw new Error(`Canvas check failed: ${JSON.stringify(canvasCheck)}`);
    }

    // Shot 1: Act I — Enable Audio & Foley toggle, listen to echo, stoke bellows & vent flue
    await page.getByTestId('audio-toggle-btn').click();
    await page.getByTestId('listen-echo-btn').click();
    await page.getByTestId('stoke-bellows-btn').click();
    await page.getByTestId('stoke-bellows-btn').click();
    await page.getByTestId('toggle-flue-btn').click();
    await page.getByTestId('toggle-flue-btn').click();
    await page.waitForTimeout(350);
    await page.screenshot({
      path: path.join(materialsDir, 'game_shot_01_hearth_title.png'),
      type: 'png',
    });
    await page.screenshot({
      path: path.join(shotsDir, 'after_act1_hearth.png'),
      type: 'png',
    });
    await page.screenshot({
      path: path.join(shotsDir, 'v5_after_act1_hearth.png'),
      type: 'png',
    });

    // Advance through Act I to Act II
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('stoke-bellows-btn').click();
    await page.getByTestId('advance-btn').click();
    await page.waitForTimeout(300);

    // Shot 2: Act II — The Mineral Table (mix Cinnabar + Gold Leaf, advance to choice I)
    await page.getByTestId('primary-glaze-cinnabar').click();
    await page.getByTestId('secondary-glaze-gold').click();
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('choice-one-ledger').click();
    await page.waitForTimeout(350);
    await page.screenshot({
      path: path.join(materialsDir, 'game_shot_02_glaze_alchemy.png'),
      type: 'png',
    });

    // Advance into Act III — The Stoking Watch
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('stoke-bellows-btn').click();
    await page.getByTestId('stoke-bellows-btn').click();
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('choice-two-lullaby').click();
    await page.waitForTimeout(350);

    // Shot 3: Act III — Stoking the Kiln Watch
    await page.screenshot({
      path: path.join(materialsDir, 'game_shot_03_stoking_kiln.png'),
      type: 'png',
    });

    // Advance into Act IV — Vitrification Hour (1300C blackbody + Interactive Kintsugi tracing!)
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('stoke-bellows-btn').click();
    await page.getByTestId('stoke-bellows-btn').click();
    await page.waitForTimeout(250);

    // Real pointer drag directly on the interactive Kintsugi canvas MUST raise coverage before any button click
    await page.mouse.move(630, 230);
    await page.mouse.down();
    await page.mouse.move(612, 282, { steps: 6 });
    await page.mouse.move(648, 340, { steps: 6 });
    await page.mouse.move(622, 410, { steps: 6 });
    await page.mouse.up();
    await page.waitForTimeout(150);

    const dragOnlyText = await page.getByTestId('kintsugi-coverage-value').textContent();
    const dragOnlyPct = Number.parseInt((dragOnlyText || '0').replace('%', ''), 10);
    if (Number.isNaN(dragOnlyPct) || dragOnlyPct <= 0) {
      throw new Error(`Canvas pointer drag failed to register Kintsugi lacquer: coverage=${dragOnlyText}`);
    }

    await page.getByTestId('kintsugi-trace-btn').click();
    await page.getByTestId('kintsugi-trace-btn').click();
    await page.getByTestId('kintsugi-trace-btn').click();
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('choice-three-kintsugi').click();
    await page.waitForTimeout(350);

    const kintsugiText = await page.getByTestId('kintsugi-coverage-value').textContent();
    const kintsugiGrade = await page.getByTestId('kintsugi-grade-pill').textContent();
    const coverageNum = Number.parseInt((kintsugiText || '0').replace('%', ''), 10);
    if (Number.isNaN(coverageNum) || coverageNum < 60) {
      throw new Error(`Interactive Kintsugi repair verification failed: coverage=${kintsugiText}, grade=${kintsugiGrade}`);
    }

    await page.screenshot({
      path: path.join(shotsDir, 'after_act4_kintsugi.png'),
      type: 'png',
    });
    await page.screenshot({
      path: path.join(shotsDir, 'v7_after_act4_kintsugi.png'),
      type: 'png',
    });

    // Verify Act IV Kiln Pyrometer clearance (>= 12px horizontal or clean vertical wrap)
    const pyrometerClearance = await page.evaluate(() => {
      const valEl = document.querySelector('.thermal-value');
      const tgtEl = document.querySelector('.thermal-target');
      if (!valEl || !tgtEl) return { ok: false, reason: 'missing pyrometer elements' };
      const vr = valEl.getBoundingClientRect();
      const tr = tgtEl.getBoundingClientRect();
      const horizGap = tr.left - vr.right;
      const stackedCleanly = tr.top >= vr.bottom - 2;
      return {
        ok: horizGap >= 12 || stackedCleanly,
        horizGap: Number(horizGap.toFixed(1)),
        stackedCleanly,
        valText: valEl.textContent,
        tgtText: tgtEl.textContent,
      };
    });
    if (!pyrometerClearance.ok) {
      throw new Error(`Act IV Kiln Pyrometer crowding failed: ${JSON.stringify(pyrometerClearance)}`);
    }

    // Advance into Act V — Unsealing & Reveal Collectible Ceramic Relic Card
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('advance-btn').click();
    await page.getByTestId('advance-btn').click();
    await page.waitForTimeout(450);

    // Verify native <dialog> opened and relic card canvas rendered cleanly with Kintsugi signature
    const dialogCheck = await page.evaluate(() => {
      const dlg = document.querySelector('dialog[open]');
      const relicCanvas = dlg ? dlg.querySelector('canvas') : null;
      return {
        dialogOpen: Boolean(dlg),
        relicWidth: relicCanvas ? relicCanvas.width : 0,
        relicHeight: relicCanvas ? relicCanvas.height : 0,
        title: dlg ? dlg.querySelector('h2')?.textContent : null,
        hasSignature: dlg ? /EV-[SABC]-[0-9A-F]{4}/.test(dlg.textContent || '') : false,
      };
    });

    if (
      !dialogCheck.dialogOpen ||
      dialogCheck.relicWidth !== 1000 ||
      dialogCheck.relicHeight !== 1400 ||
      !dialogCheck.hasSignature
    ) {
      throw new Error(`Ending dialog / Relic Card verification failed: ${JSON.stringify(dialogCheck)}`);
    }

    // Shot 4: Illustrated Ending & Collectible Ceramic Relic Card Modal
    await page.screenshot({
      path: path.join(materialsDir, 'game_shot_04_relic_ending.png'),
      type: 'png',
    });
    await page.screenshot({
      path: path.join(shotsDir, 'after_act5_relic.png'),
      type: 'png',
    });

    // Verify all 4 distinct ending artworks & Relic Cards render uniquely
    await page.getByRole('button', { name: 'Close Archive' }).click();
    await page.waitForTimeout(150);

    const endingFingerprints = {};
    const endingPresets = [
      { id: 'gilded_reliquary', label: 'The Gilded Reliquary' },
      { id: 'singing_hearth_vessel', label: 'The Singing Hearth-Vessel' },
      { id: 'ash_witness_urn', label: 'The Ash-Witness Urn' },
      { id: 'open_kiln_dawn', label: 'The Open-Kiln Dawn' },
    ];
    for (const ep of endingPresets) {
      await page.getByTestId('chapters-btn').click();
      await page.waitForTimeout(150);
      await page.getByRole('button', { name: new RegExp(ep.label) }).click();
      await page.waitForTimeout(350);
      const fp = await page.evaluate(() => {
        const dlg = document.querySelector('dialog[open]');
        const c = dlg?.querySelector('canvas');
        if (!c) return null;
        const ctx = c.getContext('2d');
        const img = ctx.getImageData(120, 245, 760, 460).data;
        let sumR = 0, sumG = 0, sumB = 0;
        for (let i = 0; i < img.length; i += 64) {
          sumR += img[i];
          sumG += img[i + 1];
          sumB += img[i + 2];
        }
        return `${Math.round(sumR)}-${Math.round(sumG)}-${Math.round(sumB)}`;
      });
      if (!fp) throw new Error(`Missing Relic canvas pixels for ending ${ep.id}`);
      endingFingerprints[ep.id] = fp;
      await page.screenshot({
        path: path.join(shotsDir, `v7_ending_${ep.id}.png`),
        type: 'png',
      });
      await page.getByRole('button', { name: 'Close Archive' }).click();
      await page.waitForTimeout(150);
    }
    if (new Set(Object.values(endingFingerprints)).size < 4) {
      throw new Error(`All 4 endings must render distinct portraits: ${JSON.stringify(endingFingerprints)}`);
    }

    // Verify 390x844 mobile portrait first-fold layout (visible oil painting + Continue Reading above fold)
    const mobileCtx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 2,
    });
    const mPage = await mobileCtx.newPage();
    mPage.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(`mobile:${msg.text()}`);
    });
    mPage.on('pageerror', (err) => {
      pageErrors.push(`mobile:${String(err)}`);
    });
    await mPage.goto(url, { waitUntil: 'networkidle' });
    await mPage.waitForTimeout(550);
    const mobileCheck = await mPage.evaluate(() => {
      const adv = document.querySelector('[data-testid="advance-btn"]');
      const hero = document.querySelector('.hero-aperture');
      const advRect = adv ? adv.getBoundingClientRect() : null;
      const heroRect = hero ? hero.getBoundingClientRect() : null;
      return {
        scrollWidth: document.documentElement.scrollWidth,
        scrollHeight: document.documentElement.scrollHeight,
        heroHeight: heroRect ? Math.round(heroRect.height) : 0,
        heroTop: heroRect ? Math.round(heroRect.top) : 0,
        advText: adv?.textContent || '',
        advBottom: advRect ? Math.round(advRect.bottom) : 9999,
      };
    });
    await mPage.screenshot({
      path: path.join(shotsDir, 'v7_mobile_390x844_act1.png'),
      type: 'png',
    });
    await mobileCtx.close();
    if (
      mobileCheck.scrollWidth > 390 ||
      mobileCheck.scrollHeight > 844 ||
      mobileCheck.heroHeight < 165 ||
      mobileCheck.advBottom > 844
    ) {
      throw new Error(`Mobile 390x844 first-fold check failed: ${JSON.stringify(mobileCheck)}`);
    }

    if (consoleErrors.length > 0 || pageErrors.length > 0) {
      throw new Error(
        `Runtime errors detected: consoleErrors=${JSON.stringify(consoleErrors)}, pageErrors=${JSON.stringify(pageErrors)}`,
      );
    }

    console.log(
      JSON.stringify(
        {
          status: 'PASS',
          voCount: assetCheck.availableCueCount,
          pyrometerClearance,
          endingFingerprints,
          mobileCheck,
          canvasCheck,
          dialogCheck,
          screenshots: [
            'materials/game_shot_01_hearth_title.png',
            'materials/game_shot_02_glaze_alchemy.png',
            'materials/game_shot_03_stoking_kiln.png',
            'materials/game_shot_04_relic_ending.png',
            'shots/v7_mobile_390x844_act1.png',
          ],
          consoleErrors: 0,
          pageErrors: 0,
        },
        null,
        2,
      ),
    );
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
