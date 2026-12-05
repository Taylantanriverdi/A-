// Uçtan uca tarayıcı testi (isteğe bağlı). Kullanım:  node tests/e2e_playwright.js [adres] [iPad|Windows]
// Gereksinim: Node.js + playwright paketi. Sunucu önceden çalışıyor olmalıdır.
// Sayfadaki $ / $$ / Q global değişkenleri uygulama kodundan gelir (static/app.js).
const { chromium } = require('playwright');
const BASE = process.argv[2] || 'http://localhost:8765';
const PROFILE = process.argv[3] || 'iPad';
const OUT = process.env.SHOTS || '/tmp';
const VIEW = PROFILE === 'iPad' ? { width: 1024, height: 768, touch: true } : { width: 1366, height: 768, touch: false };

async function main() {
  const browser = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
  const ctx = await browser.newContext({ viewport: { width: VIEW.width, height: VIEW.height }, hasTouch: VIEW.touch, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  await page.goto(BASE);
  await page.waitForSelector('.planets');
  await page.screenshot({ path: `${OUT}/${PROFILE}_01_home.png` });
  await page.click('[data-act="start-daily"]');
  const seen = {};
  let total = 0;
  for (let i = 0; i < 15; i++) {
    await page.waitForSelector('#qcard .qtext', { timeout: 40000 });
    await page.waitForTimeout(500);
    total++;
    const kind = await page.evaluate(() => {
      if ($('#pad')) return 'rhythm';
      if ($('#kb') && $('#entered')) return 'melody';
      if ($('#kb') && $('#send')) return 'note';
      if ($$('.opt').length) return 'mcq';
      return 'parent';
    });
    seen[kind] = (seen[kind] || 0) + 1;
    if (!seen['shot_' + kind]) { seen['shot_' + kind] = 1; await page.screenshot({ path: `${OUT}/${PROFILE}_q_${kind}.png` }); }
    if (kind === 'mcq') {
      await page.click('.opt >> nth=0');
      await page.waitForTimeout(400);
      if (!(await page.$('[data-act="next"]'))) await page.click('.opt:not([disabled]) >> nth=0');
    } else if (kind === 'note') {
      await page.click('.wk >> nth=2'); await page.click('#send');
      await page.waitForTimeout(400);
      if (!(await page.$('[data-act="next"]'))) { await page.click('.wk >> nth=4'); await page.click('#send'); }
    } else if (kind === 'melody') {
      for (let rep = 0; rep < 2; rep++) {
        const len = await page.evaluate(() => Q.cur.q.media.keyboard.length);
        for (let k = 0; k < len; k++) await page.click(`.wk >> nth=${k % 7}`);
        await page.click('#send'); await page.waitForTimeout(400);
        if (await page.$('[data-act="next"]')) break;
      }
    } else if (kind === 'rhythm') {
      await page.waitForFunction(() => !Q.cur.listening, null, { timeout: 40000 });
      const box = await page.locator('#pad').boundingBox();
      for (let k = 0; k < 4; k++) { await page.mouse.click(box.x + 100, box.y + 100); await page.waitForTimeout(450); }
      await page.click('#send');
    } else {
      await page.click('[data-act="parent-answer"]');
      await page.waitForSelector('#pw');
      await page.fill('#pw', 'test1234'); await page.click('#pok');
      await page.waitForSelector('#ptxt'); await page.fill('#ptxt', 'Toprak söyledi'); await page.click('[data-m="correct"]');
    }
    await page.waitForSelector('[data-act="next"]', { timeout: 10000 });
    if (i === 3) await page.screenshot({ path: `${OUT}/${PROFILE}_02_feedback.png` });
    await page.waitForTimeout(650);  // "Devam" tuşunun çift dokunma kilidi (500 ms)
    await page.click('[data-act="next"]');
  }
  await page.waitForSelector('.ring', { timeout: 15000 });
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${OUT}/${PROFILE}_03_result.png`, fullPage: true });
  await page.click('[data-act="home"]');
  await page.waitForSelector('.planets');
  await page.click('[data-act="parent"]');
  await page.waitForSelector('.kpis, #pw');
  if (await page.$('#pw')) { await page.fill('#pw', 'test1234'); await page.click('#pok'); }
  await page.waitForSelector('.kpis');
  await page.screenshot({ path: `${OUT}/${PROFILE}_04_parent.png`, fullPage: true });
  for (const t of ['testler', 'sorular', 'degerlendirme', 'ayarlar']) { await page.click(`[data-tab="${t}"]`); await page.waitForTimeout(500); }
  await page.screenshot({ path: `${OUT}/${PROFILE}_05_settings.png`, fullPage: true });
  console.log(JSON.stringify({ profile: PROFILE, questions: total, kinds: seen, errors }));
  await browser.close();
  if (errors.length) process.exit(1);
}
main().catch(e => { console.error('E2E HATA:', e); process.exit(2); });
