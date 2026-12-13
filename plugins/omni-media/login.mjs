import {homedir} from 'node:os'
import {join} from 'node:path'
import {mkdir,lstat,writeFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
const [origin,enterprise]=process.argv.slice(2)
const dir=join(homedir(),'.lumyne','media')
const path=join(dir,'connection.json')
let cookie
async function call(endpoint,body){
  const r=await fetch(origin+'/manage/'+endpoint,{method:body?'POST':'GET',redirect:'error',
    headers:{origin,'content-type':'application/json',...(cookie&&{cookie})},
    body:body&&JSON.stringify(body),signal:AbortSignal.timeout(20000)})
  if(!r.ok)throw Error()
  cookie=r.headers.get('set-cookie')?.split(';')[0]||cookie
  return r.json()
}
try{
  if(!origin?.startsWith('https://')||new URL(origin).origin!==origin||!enterprise?.trim())throw Error()
  await mkdir(dir,{recursive:true,mode:0o700})
  const meta=await lstat(dir)
  if(!meta.isDirectory()||process.platform==='win32'||meta.uid!==process.getuid()||(meta.mode&63))throw Error()
  if(await lstat(path).catch(e=>e.code==='ENOENT'?null:Promise.reject(e))){
    console.log('PROFILE_EXISTS');process.exitCode=1
  }else{
    const start=await call('auth/start',{})
    if(new URL(start.authorizationUrl).protocol!=='https:')throw Error()
    console.log(JSON.stringify({authorizationUrl:start.authorizationUrl,userCode:start.userCode}))
    for(let i=0;i<260;i++){
      await sleep(2200)
      if(!(await call('auth/poll',{handle:start.handle})).pending)break
    }
    const me=await call('me')
    if(!cookie||me.enterpriseName!==enterprise||!me.member||!me.tenant)throw Error()
    const result=await call('personal-key',{scope:'media',label:'Omni Media'})
    if(!result.key||result.mediaOrigin!==origin)throw Error()
    await writeFile(path,JSON.stringify({origin,enterprise,tenant:me.tenant,member:me.member,
      expires:result.expires,token:result.key}),{mode:0o600,flag:'wx'})
    console.log('CONNECTED')
  }
}catch{console.error('LOGIN_FAILED');process.exitCode=1}
finally{if(cookie)await call('logout',{}).catch(()=>{})}
