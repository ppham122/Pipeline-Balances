const {chromium}=require('playwright'),assert=require('assert');
(async()=>{
const b=await chromium.launch({channel:'chrome',headless:true}),p=await b.newPage({viewport:{width:1330,height:970}});p.setDefaultTimeout(4000)
p.on('pageerror',e=>{console.error(e);process.exitCode=1})
await p.goto(require('url').pathToFileURL(process.cwd()+'/Henry Hub.html').href)
console.log(await p.innerText('#check'))
await p.screenshot({path:'preview.png'})
await p.fill('#local','3.24');assert.equal(await p.innerText('#quote'),'+0.15')
await p.click('#latest');assert(await p.isDisabled('#local'))
await p.click('#net');await p.click('#map g[role] rect');await p.click('#overlay')
await p.selectOption('#scope','All Sabine');await p.fill('#search','NGPL')
assert.equal(await p.locator('#table tbody tr').count(),2)
let [dl]=await Promise.all([p.waitForEvent('download'),p.click('#save')]);console.log(dl.suggestedFilename())
await p.selectOption('#scope','Henry Hub');await p.fill('#search','')
for(let d of await p.locator('#day option').evaluateAll(os=>os.map(o=>o.value))){
 await p.selectOption('#day',d);assert.equal(await p.locator('#table tbody tr').count(),21)
}
await p.setViewportSize({width:390,height:800});assert(await p.evaluate(()=>document.body.scrollWidth<=390))
await b.close()
})().catch(e=>{console.error(e);process.exit(1)})
