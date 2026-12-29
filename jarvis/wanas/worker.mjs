import {readFileSync,writeFileSync,renameSync} from 'node:fs'
import {EcoNetAPIClient} from 'econet-api-client'
import {login,connect,reason} from './read.mjs'
const cfg=JSON.parse(readFileSync(0,'utf8'))
const path='/tmp/jarvis-vent.json'
const cache=new Map()
let last=0,stage='login'
function save(state){
  writeFileSync(path+'.new',JSON.stringify({state,rows:[...cache.values()]}),{mode:0o600})
  renameSync(path+'.new',path)
}
function log(step,value=''){
  process.stdout.write('WANAS '+step+' '+value+'\n')
}
function failure(e){
  const code=reason(e)
  log('failure',code)
  save(['offline','selection','profile'].includes(e?.message)?e.message:stage)
  process.exit(['NotAuthorizedException','UserNotFoundException','UserNotConfirmedException','MFA','selection','profile'].includes(code)?2:1)
}
process.on('uncaughtException',failure)
process.on('unhandledRejection',failure)
save('starting')
const timer=setTimeout(()=>failure(Error('timeout')),90000)
log('login')
const api=await login(EcoNetAPIClient,cfg.email,cfg.password)
stage='discovery'
const poll=await connect(api,cfg.serial,rows=>{
  if(!last)log('online',rows.length)
  last=Math.floor(Date.now()/1000)
  for(const r of rows){
    const id=r.source+':'+r.key
    if(cache.size<350||cache.has(id))cache.set(id,{...r,at:last})
  }
  save('ok')
},failure,log)
stage='empty';log('read')

await poll()
clearTimeout(timer)
const start=Date.now()/1000
setInterval(async()=>{
  if(Date.now()/1000-(last||start)>155)failure(Error('timeout'))
  await poll()
},60000)
setTimeout(()=>process.exit(0),45*60000)
