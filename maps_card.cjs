// A single result opens a place card instead of a scrollable feed.
const fs=require('node:fs')
const {chromium}=require(require('node:path').join(require('node:path').dirname(process.execPath),'package'))
async function read(){
 const browser=await chromium.launch({headless:true})
 try{
  const page=await browser.newPage({locale:'en-IN'})
  const q=fs.readFileSync('query.txt','utf8').trim()
  await page.goto('https://www.google.com/maps/search/'+encodeURIComponent(q)+'?hl=en',{waitUntil:'domcontentloaded',timeout:18000})
  await page.locator('h1,[role=feed],#captcha-form').first().waitFor({timeout:10500}).catch(()=>{})
  await page.waitForTimeout(1200)
  const t=await page.title()
  if(/captcha|unusual traffic|before you continue/i.test(t)||/consent.google|\/sorry\//.test(page.url())||await page.locator('iframe[src*="recaptcha"]').count())throw Error('captcha')
  if(!page.url().startsWith('https://www.google.com/maps/'))throw Error('Unexpected page')
  const hit=await page.evaluate(()=>{
   const val=s=>document.querySelector(s)?.textContent?.replace(/[\uE000-\uF8FF]/g,'').trim()||''
   return {title:val('h1'),address:val('button[data-item-id="address"]'),phone:val('button[data-item-id^="phone:"]'),web_site:document.querySelector('a[data-item-id="authority"]')?.href||'',link:location.href}
  })
  if(!hit.title||!hit.address)throw Error('No readable place card')
  fs.writeFileSync('matches.jsonl',JSON.stringify(hit))
 }finally{await browser.close()}
}
read().catch(e=>{console.error(e.message);process.exitCode=1})
