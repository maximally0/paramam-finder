const {chromium}=require(require('node:path').join(require('node:path').dirname(process.execPath),'package'))
;(async()=>{
 const b=await chromium.launch({headless:true})
 try{
  const page=await b.newPage()
  await page.setContent('<h1>Example store</h1><button data-item-id="phone:demo">Test number</button>')
  if(await page.locator('button[data-item-id^="phone:"]').textContent()!=='Test number')throw Error('Browser fixture failed')
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
