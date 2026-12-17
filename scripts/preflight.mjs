import { chromium } from 'playwright'
import { inspect } from './inspect-frame.mjs'

const bytes=[]
for await (const b of process.stdin) bytes.push(b)
const text=Buffer.concat(bytes).toString('utf8')
const input=text.startsWith('{')?JSON.parse(text):{html:text}
let browser
try {
  browser=await chromium.launch({headless:true,channel:process.env.SL_BROWSER||'chrome',
    chromiumSandbox:true,args:['--disable-background-networking']})
  console.log(JSON.stringify(await inspect(browser,input)))
} catch (e) {
  console.log(JSON.stringify({error:e.message.slice(0,350)}))
} finally {
  await browser?.close()
}
