import test from 'node:test'
import assert from 'node:assert/strict'
import {choose,connect,reason,login,cloud} from './read.mjs'
test('no ambiguous or unauthorized installation',()=>{
 const list=[{id:'a',factoryNumber:'11'},{id:'b',factoryNumber:'22'}]
 assert.throws(()=>choose(list,''))
 assert.throws(()=>choose([{...list[0],hasAccess:false}],'11'))
 assert.equal(choose(list,'22').id,'b')
})
test('API profile URL separate from MQTT origin',async()=>{
 const api=await login(async cfg=>({url:cfg.siteBaseUrl}),'fixture','mock')
 assert.equal(api.url,cloud.appBaseUrl+'/v1')
 assert.equal(api.siteBaseUrl,cloud.siteBaseUrl)
})
test('numeric samples and status, response and notification, subscribe before reading',async()=>{
 const requests=[],listeners=[],rows=[]
 const api={
  getInstallations:async()=>[{id:'abc',factoryNumber:'22'}],
  getInstallationDetails:async()=>({components:[{componentFn:'33',producerCode:5,componentType:'vent',hardwareVersion:'h',softVersion:'s'}],
    installationInfo:{name:'panel',producerCode:65537,hardwareVersion:'h',softVersion:'s'}}),
  getProfile:async d=>d.producerCode===1?[{parameterName:'h',title:'Wilgotność'}]:
    [{parameterName:'t',title:'@temp',unit:'@C',exponent:-1},{parameterName:'pin',title:'PIN trybu'}],
  getTranslations:async()=>({temp:'Temperatura nawiewu',C:'°C'}),
  ensureMqtt:async()=>({clientId:'xyz',connection:{subscribe:async(topic,q,fn)=>listeners.push(fn)}}),
  requestValues:async(id,c,keys)=>{assert.equal(listeners.length,2);requests.push([id,c,keys])}
 }
 const poll=await connect(api,'',batch=>rows.push(...batch),assert.fail)
 await poll()
 assert.deepEqual(requests,[['abc','33',['t']],['abc','22',['h']]])
 listeners[0]('',Buffer.from(JSON.stringify({operations:[{statusCode:0,targets:[{component:'33',parameters:{t:[188],pin:45}}]}]})))
 listeners[1]('',Buffer.from(JSON.stringify({messages:[{targets:[{component:'22',parameters:{h:{'0':0}}}]}]})))
 assert.deepEqual(rows.map(x=>x.value),[18.8,0])
 assert.equal(rows[0].unit,'°C')
 assert.equal(rows[1].source,'Panel')
})
test('log classification strips credentials and URLs',()=>{
 assert.equal(reason(Error('secret@example.org')),'error')
 assert.equal(reason(Error('GET profile failed: 404 PRIVATE')),'HTTP_404')
 assert.equal(reason({cause:{code:'ENOTFOUND'}}),'ENOTFOUND')
})
