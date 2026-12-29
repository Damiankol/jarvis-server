// Public web client settings from evonetcloud.eu, December 2026.
// Only GET_VALUES is requested. No generic command interface.
export const cloud = {
  region:'eu-central-1', lang:'pl', siteBaseUrl:'https://evonetcloud.eu',
  userPoolId:'eu-central-1_que8JCEVH', clientId:'3qga0ntgrj7fblcgau24plp2h4',
  identityPoolId:'eu-central-1:d1f8d4ae-7401-4d69-b603-1e992f635253',
  iotEndpoint:'wss://a24t7r3f2r1nrr-ats.iot.eu-central-1.amazonaws.com/mqtt',
  appBaseUrl:'https://6tx17a8ijh.execute-api.eu-central-1.amazonaws.com/prod',
  econetBaseUrl:'https://api.evonetcloud.eu/api'
}
export function choose(list, serial){
  const found=list.filter(i=>i.hasAccess!==false && (!serial || String(i.factoryNumber)===serial))
  if(found.length!==1 || !found[0].id) throw Error('selection')
  return found[0]
}
const safe=/temperatur|wilgotno|sterowanie|wentylat|nagrzew|bypass|by-pass|okap|styk|od r1|przegląd|filtr|dni pracy|czas pracy|tryb|wydajno|nawiew|wywiew|wyciąg|przepływ|ciśnieni|obrot|powietrz|co2|co₂|odzysk|kominek|imprez|wietrzen|alarm|sprawno|ogrzew|chłodz|humidity|fan speed|airflow|heater|service interval|exhaust|supply air|mode/i
const blocked=/hasło|password|token|secret|pin\b|adres|klucz|login|ssid|kod dostępu|serial|numer seryjny/i
export function readings(packet, sources, profile){
  const out=[]
  for(const msg of packet?.labeled?.messages??[]){
    for(const t of msg.targets??[]){
      const source=sources.get(String(t.component??t.componentFn??''))
      if(!source)continue
      for(const [key,p] of Object.entries(t.parameters??{})){
        const k=key.replace(/^@/,'').replace(/^(?=\d+$)/,'u')
        const label=String(p.label||profile.get(k)?.label||'').trim().slice(0,105)
        if(!safe.test(label)||blocked.test(label+' '+k)||!Number.isFinite(p.value))continue
        out.push({source,key:k.slice(0,80),label,value:p.value,unit:String(p.unit||profile.get(k)?.unit||'').slice(0,12)})
      }
    }
  }
  return out
}
export async function connect(api,serial,receive,fail){
  const site=choose(await api.getInstallations(),serial)
  const {installationInfo:info,components=[]}=await api.getInstallationDetails(site.id)
  if(info?.isConnected===false)throw Error('offline')
  const sources=new Map()
  for(const c of components)if(c.componentFn&&!c.isHidden)
    sources.set(String(c.componentFn),'Sterownik '+(sources.size+1))
  const gateway=info?.factoryNumber||site.factoryNumber
  if(gateway)sources.set(String(gateway),'Panel')
  const profile=new Map((await api.getInstallationParameters(site.id)).map(p=>[p.key,p]))
  if(!profile.size||!sources.size)throw Error('profile')
  const next=packet=>{
    const rows=readings(packet,sources,profile)
    if(rows.length)receive(rows)
  }
  await api.ensureMqtt()
  for(const stream of [api.installationResponse$(site.id),api.installationNotifications$(site.id)])
    stream.subscribe({next,error:fail})
  let tx=1000
  return async()=>{
    for(const componentId of sources.keys()){
      const n=await api.requestAllValues(site.id,{componentId,transactionStart:tx})
      tx+=Math.ceil(n/100)+1
    }
  }
}
