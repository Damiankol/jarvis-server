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

// The public portal uses the signed /v1/profiles API, not the static website.
// Restore the site origin before the client establishes the WebSocket.
export async function login(factory, username, password){
  const api=await factory({...cloud,username,password,siteBaseUrl:cloud.appBaseUrl+'/v1'})
  api.siteBaseUrl=cloud.siteBaseUrl
  return api
}
export function reason(e){
  const msg=String(e?.message||'')
  for(const key of [e?.cause?.code,e?.code,e?.name,msg]){
    if(['selection','offline','profile','timeout','NotAuthorizedException','UserNotFoundException',
        'TooManyRequestsException','UserNotConfirmedException','ENOTFOUND','ECONNRESET','EAI_AGAIN',
        'ECONNREFUSED','ETIMEDOUT','UND_ERR_CONNECT_TIMEOUT','CERT_HAS_EXPIRED','ERR_MODULE_NOT_FOUND'].includes(key))return key
  }
  if(/MFA is required/i.test(msg))return 'MFA'
  const code=msg.match(/failed[: (]+([45]\d\d)\b/)
  return code?'HTTP_'+code[1]:'error'
}
function fields(schema,dict){
  const params=new Map()
  const translate=s=>typeof s==='string'?String(dict[s.replace(/^@/,'')]??dict[s]??s):''
  function visit(o,parent=''){
    if(!o||typeof o!=='object')return
    const title=translate(o.title)||parent
    const k=o.parameterName||o.parameter
    if(typeof k==='string' && k && k.length<=100){
      const old=params.get(k)
      const label=[title,translate(k),old?.label].find(s=>s&&safe.test(s))
      if(label&&!blocked.test(label+' '+k)){
        const scale=Number.isInteger(o.exponent)&&Math.abs(o.exponent)<=9?o.exponent:old?.scale??0
        params.set(k,{label:label.slice(0,105),unit:(translate(o.unit)||old?.unit||'').slice(0,12),scale})
      }
    }
    for(const child of Object.values(o))visit(child,title)
  }
  visit(schema)
  return params
}
export function readings(packet,profiles){
  const rows=[]
  for(const msg of packet?.operations??packet?.messages??[]){
    if(msg.statusCode!=null && Number(msg.statusCode)!==0)continue
    for(const t of msg.targets??[]){
      const profile=profiles.get(String(t.component))
      if(!profile)continue
      for(const [key,p] of Object.entries(t.parameters??{})){
        const meta=profile.params.get(key)
        if(!meta)continue
        const n=p?.[0]??(Array.isArray(p?.value)?p.value[0]:p?.value??p)
        if(!Number.isFinite(n))continue
        const value=n*10**meta.scale
        if(Number.isFinite(value))rows.push({source:profile.source,key,label:meta.label,unit:meta.unit,value})
      }
    }
  }
  return rows
}
export async function connect(api,serial,receive,fail,log=()=>{}){
  log('installations')
  const list=await api.getInstallations()
  log('count',list.length)
  const site=choose(list,serial)
  log('details')
  const {installationInfo:info,components=[]}=await api.getInstallationDetails(site.id)
  if(info?.isConnected===false)throw Error('offline')
  const profiles=new Map()
  let problem
  async function load(id,source,producerCode,deviceName,d){
    if(!id||!deviceName||producerCode==null||!d.hardwareVersion||!d.softVersion)return
    const desc={producerCode,deviceName,firmware:d.hardwareVersion,schema:d.softVersion}
    try{
      const schema=await api.getProfile(desc)
      let dict={}
      for(const lang of ['pl','en']){
        try{dict=await api.getTranslations({...desc,lang});break}
        catch(e){log('translation',reason(e))}
      }
      const params=fields(schema,dict)
      log(source==='Panel'?'gateway_fields':'controller_fields',params.size)
      if(params.size)profiles.set(String(id),{source,params})
    }catch(e){problem=e;log('profile_error',reason(e))}
  }
  log('profiles',components.length)
  for(const [i,c] of components.entries())if(!c.isHidden)
    await load(c.componentFn,'Sterownik '+(i+1),c.producerCode,c.componentType,c)
  if(info)await load(info.factoryNumber||site.factoryNumber,'Panel',info.producerCode&65535,info.name,info)
  if(!profiles.size)throw problem||Error('profile')
  log('mqtt')
  const {connection,clientId}=await api.ensureMqtt()
  let seen=false
  function next(topic,buf){
    try{
      const packet=JSON.parse(buf.toString('utf8'))
      const rows=readings(packet,profiles)
      if(!seen){log('first_packet',rows.length);seen=true}
      if(rows.length)receive(rows)
    }catch(e){fail(e)}
  }
  log('subscribe')
  await Promise.all([site.id+'/'+clientId+'/installationResponse',site.id+'/installationNotifications']
    .map(topic=>connection.subscribe(topic,1,next)))
  let tx=0
  return async()=>{
    for(const [id,p] of profiles){
      const keys=[...p.params.keys()]
      for(let i=0;i<keys.length;i+=50)await api.requestValues(site.id,id,keys.slice(i,i+50),String(++tx))
    }
  }
}
