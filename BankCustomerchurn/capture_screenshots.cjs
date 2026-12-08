// Uses Playwright and an existing Chrome installation; no remote content is captured.
const fs = require('fs');
const path = require('path');
const playwright = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = __dirname;
const out = path.join(root, 'submission', 'screenshots');
const {pathToFileURL} = require('url');
(async () => {
  fs.mkdirSync(out, {recursive:true});
  const browser = await playwright.chromium.launch({headless:true,
    ...(process.env.CHROME_EXECUTABLE ? {executablePath:process.env.CHROME_EXECUTABLE} : {}),
    args:['--disable-dev-shm-usage']});
  const page = await browser.newPage({viewport:{width:1360,height:820},deviceScaleFactor:1});
  for (const name of ['dashboard','data-quality',
      'api-01_deployment_and_schedule','api-02_flow','api-03_latest_run','api-04_logs','api-05_not_found']) {
    const file = path.join(root,'submission',name+'.html');
    if (!fs.existsSync(file)) continue;
    await page.goto(pathToFileURL(file).href);
    await page.screenshot({path:path.join(out,name+'.png')});
  }
  for (const [name,url] of (process.argv.includes('--static-only') ? [] : [
    ['prefect-runs','http://127.0.0.1:8420/runs'],
    ['prefect-deployment','http://127.0.0.1:8420/deployments/deployment/'+
      JSON.parse(fs.readFileSync(path.join(root,'outputs/evidence/local/scheduled_runs.json'))).deployment_id]])) {
    await page.goto(url);
    await page.waitForLoadState('networkidle');
    const skip = page.getByRole('button',{name:'Skip',exact:true});
    if (await skip.isVisible()) await skip.click();
    const dismiss = page.getByRole('button',{name:'Dismiss',exact:true});
    if (await dismiss.isVisible()) await dismiss.click();
    await page.getByText('Completed',{exact:true}).first().waitFor({state:'visible',timeout:15000});
    if (name === 'prefect-runs') {
      await page.locator('a[href*="/runs/flow-run/"]').first().scrollIntoViewIfNeeded();
    }
    await page.screenshot({path:path.join(out,name+'.png')});
  }
  await browser.close();
  console.log('Captured actual dashboard and API evidence views into '+out);
})().catch(error=>{console.error(error);process.exit(1)});
