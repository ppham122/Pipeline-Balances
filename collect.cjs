const { chromium } = require('playwright')
const fs = require('node:fs')
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))

async function rex(page, iso, cycle, side) {
  const date = new Date(iso+'T12:00Z').toLocaleDateString('en-US',{timeZone:'UTC'})
  const code = cycle === 5 ? 6 : cycle
  const name = {R:'Receipt',D:'Delivery',E:'Eastbound',W:'Westbound'}[side]
  const point = 'RD'.includes(side)
  const path = '/Pages/'+(point?'Point':'Segment')+'.aspx?pipeline=501&type=OA'
  return page.evaluate(async ({path,date,code,name,point})=>{
    const get = async opts => {
      const res = await fetch(path, opts)
      if (!res.ok) throw Error('Tallgrass '+res.status)
      return new DOMParser().parseFromString(await res.text(),'text/html')
    }
    const form = (await get()).forms[0]
    if (!form) throw Error('Tallgrass form unavailable')
    const params = new URLSearchParams(new FormData(form))
    const set = (k,v)=>params.set('ctl00$mainContent$'+k,v)
    set('tbGasFlow',date)
    set('ddlCycle',code)
    set(point?'location':'direction','rb'+name)
    set('btnRetrieve','Retrieve')
    const doc = await get({method:'POST',body:params})
    const grid = doc.querySelector('#mainContent_GridView1')
    const fields = [...doc.querySelectorAll('input:checked,select,input[id$=tbGasFlow]')].map(el=>[el.id,el.value])
    doc.querySelectorAll('script,style').forEach(el=>el.remove())
    const meta = doc.body.textContent.replace(/\s+/g,' ').match(/.{0,150}Post Date.{0,180}/i)?.[0] || ''
    const rows = [...(grid?.rows||[])].map(row=>[...row.cells].map(c=>c.textContent.trim().replace(/\s+/g,' ')))
    return {fields,meta,rows}
  },{path,date,code,name,point})
}

async function openPage(browser,url) {
  const page = await browser.newPage({timezoneId:'America/Chicago'})
  await page.goto(url,{waitUntil:'domcontentloaded',timeout:45000})
  if(url.includes('kindermorgan')){
    await page.waitForFunction(()=>window.$find && !!window.$find('WebSplitter1_tmpl1_ContentPlaceHolder1_ddlCycleDD'))
    await page.addScriptTag({path:'ngpl/collector/ngpl_collector_browser.js'})
  } else await page.waitForSelector('#mainContent_ddlCycle')
  return page
}

async function deadline(task) {
  let timer
  try {
    return await Promise.race([task,new Promise((_,reject)=>{
      timer=setTimeout(()=>reject(Error('Posting timed out')),95000)
    })])
  } finally {clearTimeout(timer)}
}

async function pull(browser,pipe,jobs,dir){
  let pages = {}
  let failures = 0
  for(const [day,cycle] of jobs){
    const key = pipe+'-'+day+'-'+cycle
    const result = {}
    try{
      for(const side of pipe==='rex'?'DREW':'RDST'){
        const kind = {R:'Point',D:'Point',S:'Segment',T:'Storage'}[side]
        const url = pipe==='rex'?'https://pipeline.tallgrassenergylp.com/Pages/Point.aspx?pipeline=501&type=OA':
          'https://pipeline2.kindermorgan.com/Capacity/OpAvail'+kind+'.aspx?code=NGPL'
        const page = pages[url] ||= await openPage(browser,url)
        await page.bringToFront()
        result[side] = await deadline(pipe==='rex'?await rex(page,day,cycle,side):
          await page.evaluate(args=>NGPL.pull(...args),[day,cycle,kind==='Point'?side:null]))
        await sleep(1500)
      }
      result.captured = new Date().toISOString()
      fs.writeFileSync(dir+'/'+key+'.json',JSON.stringify(result))
      failures = 0
      console.log('Collected',key)
    }catch(e){
      console.error(key,e.message.slice(0,300))
      process.exitCode=1
      // A delayed posting should not block the other gas day.
      if (++failures >= 2) break
      for (const page of Object.values(pages)) await page.close().catch(()=>{})
      pages = {}
      await sleep(3000)
    }
  }
}
async function main(){
  const [file,dir] = process.argv.slice(2)
  const plan = JSON.parse(fs.readFileSync(file))
  const browser = await chromium.launch({channel:'chrome'})
  try {await Promise.all(Object.entries(plan).map(([pipe,jobs])=>pull(browser,pipe,jobs,dir)))}
  finally {await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
