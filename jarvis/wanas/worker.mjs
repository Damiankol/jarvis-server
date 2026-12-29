import {readFileSync,writeFileSync,renameSync} from 'node:fs'
import {EcoNetAPIClient} from 'econet-api-client'
import {cloud,connect} from './read.mjs'
const cfg=JSON.parse(readFileSync(0,'utf8'))
const path='/tmp/jarvis-vent.json'
const cache=new Map()
let last=0,stage='login'
function save(state){
  writeFileSync(path+'.new',JSON.stringify({state,rows:[...cache.values()]}),{mode:0o600})
  renameSync(path+'.new',path)
}
function failure(e){
  save(['offline','selection','profile'].includes(e?.message)?e.message:stage)
  process.exit(1)
}
process.on('uncaughtException',failure)
process.on('unhandledRejection',failure)
save('starting')
const timer=setTimeout(()=>failure(),65000)
const api=await EcoNetAPIClient({...cloud,username:cfg.email,password:cfg.password})
stage='discovery'
const poll=await connect(api,cfg.serial,rows=>{
  last=Math.floor(Date.now()/1000)
  for(const r of rows){
    const id=r.source+':'+r.key
    if(cache.size<350||cache.has(id))cache.set(id,{...r,at:last})
  }
  save('ok')
},failure)
stage='empty'
await new Promise(r=>setTimeout(r,1200))
await poll()
clearTimeout(timer)
const start=Date.now()/1000
setInterval(async()=>{
  if(Date.now()/1000-(last||start)>155)failure()
  await poll()
},60000)
setTimeout(()=>process.exit(0),45*60000)
