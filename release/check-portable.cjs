const {chromium}=require(require('node:path').join(require('node:path').dirname(process.execPath),'package'))
const {spawn}=require('node:child_process')
const {once}=require('node:events')
async function test(){
 const env={...process.env}
 for(const key of Object.keys(env))if(/^(path|python.*|virtual_env|pkg_config_path)$/i.test(key))delete env[key]
 env.PATH=env.SystemRoot+'\\System32;'+env.SystemRoot
 const proc=spawn('cmd.exe',['/d','/c','Finder\\Start-Finder.bat','--test'],{
   cwd:'test folder',env,stdio:['ignore','pipe','inherit']
 })
 const done=once(proc,'exit')
 let output=''
 const address=await new Promise((resolve,reject)=>{
  proc.stdout.on('data',chunk=>{
   output+=chunk
   process.stdout.write(chunk)
   const match=output.match(/http:\/\/127\.0\.0\.1:\d+\//)
   if(match)resolve(match[0])
  })
  proc.on('exit',()=>reject(Error('Launcher exited before startup')))
 })
 const browser=await chromium.launch({headless:true})
 try{
  const page=await browser.newPage()
  await page.goto(address)
  await page.getByText('Sample Studio',{exact:true}).first().waitFor()
  if((await done)[0]!==0)throw Error('Launcher failed')
 }finally{await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1})
