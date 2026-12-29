import test from 'node:test'
import assert from 'node:assert/strict'
import {choose,connect} from './read.mjs'
test('no ambiguous or unauthorized installation',()=>{
 const list=[{id:'a',factoryNumber:'11'},{id:'b',factoryNumber:'22'}]
 assert.throws(()=>choose(list,''))
 assert.throws(()=>choose([{...list[0],hasAccess:false}],'11'))
 assert.equal(choose(list,'22').id,'b')
})
test('only reads, two sources and restricted telemetry',async()=>{
 const requests=[], listeners=[], rows=[]
 const stream=()=>({subscribe:({next})=>listeners.push(next)})
 const api={
  getInstallations:async()=>[{id:'abc',factoryNumber:'22'}],
  getInstallationDetails:async()=>({components:[{componentFn:'33'}]}),
  getInstallationParameters:async()=>[{key:'u7',label:'Temperatura nawiewu',unit:'°C'}],
  ensureMqtt:async()=>{}, installationResponse$:stream, installationNotifications$:stream,
  requestAllValues:async(id,o)=>requests.push([id,o.componentId])
 }
 const poll=await connect(api,'',batch=>rows.push(...batch),assert.fail)
 await poll()
 assert.deepEqual(requests,[['abc','33'],['abc','22']])
 for(const fn of listeners)fn({labeled:{messages:[{targets:[{component:'33',parameters:{
   '@u7':{value:18.8},z:{value:1111,label:'PIN trybu'},x:{value:'secret',label:'Temperatura'}
 }},{component:'22',parameters:{hum:{value:0,label:'Wilgotność'}}}]}]}})
 assert.deepEqual(rows.map(x=>x.value),[18.8,0,18.8,0])
 assert.equal(rows[1].source,'Panel')
 assert.equal(rows[0].unit,'°C')
})
