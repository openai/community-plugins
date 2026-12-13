import {test} from 'node:test'
import assert from 'node:assert/strict'
import {spawn,spawnSync} from 'node:child_process'
import {createInterface} from 'node:readline'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {readFile,mkdir,mkdtemp,rm,writeFile} from 'node:fs/promises'
import {createHash,randomUUID} from 'node:crypto'
const root=resolve('plugins/omni-media')
const read=path=>readFile(join(root,path),'utf8')
test('portable package and community metadata',async()=>{
  const manifest=JSON.parse(await read('.codex-plugin/plugin.json'))
  const portable=JSON.parse(await read('plugin.json'))
  assert.equal(manifest.name,portable.name)
  assert.equal(manifest.version,portable.version)
  assert.equal(manifest.license,'MIT')
  assert.match(await read('skills/omni-media/SKILL.md'),/name: omni-media/)
  assert.equal(createHash('sha256').update(await read('media.cjs')).digest('hex'),'9580d4421bc49e133049378ae19e4c336246e94c60dce5bf597d91ea08606361')
})
test('offline credential boundary, generation replay and verified delivery',{timeout:15000},async t=>{
  const home=await mkdtemp(join(tmpdir(),'omni-'))
  t.after(()=>rm(home,{recursive:true,force:true}))
  const env={HOME:home,USERPROFILE:home,PATH:process.env.PATH}
  const bad=spawnSync(process.execPath,[join(root,'login.mjs'),'http://gateway.invalid','test'],{env,encoding:'utf8'})
  assert.equal(bad.status,1)
  const cfg=JSON.parse(await read('mcp.json')).mcpServers['omni-media']
  const child=spawn(process.execPath,['--import',resolve('tests/omni-media/support/mock.mjs'),...cfg.args.map(a=>a.replace('${PLUGIN_ROOT}',root))],{env,cwd:home,stdio:['pipe','pipe','inherit']})
  t.after(()=>child.kill())
  const lines=createInterface({input:child.stdout})[Symbol.asyncIterator]()
  let next=0
  function send(method,params,id){child.stdin.write(JSON.stringify({jsonrpc:'2.0',id,method,params})+'\n')}
  async function rpc(method,params){
    send(method,params,++next)
    const packet=JSON.parse((await lines.next()).value)
    assert.equal(packet.id,next)
    assert.ok(packet.result)
    return packet.result
  }
  await rpc('initialize',{protocolVersion:'2025-06-18',clientInfo:{name:'offline',version:'1'},capabilities:{}})
  send('notifications/initialized',{})
  assert.equal((await rpc('tools/list',{})).tools.length,6)
  async function tool(name,args={}){
    const result=await rpc('tools/call',{name,arguments:args})
    return JSON.parse(result.content[0].text)
  }
  assert.equal((await tool('list_models')).code,'LOGIN_REQUIRED')
  const dir=join(home,'.lumyne','media')
  await mkdir(dir,{recursive:true,mode:0o700})
  await writeFile(join(dir,'connection.json'),JSON.stringify({origin:'https://gateway.invalid',token:'fixture',tenant:'test',member:'a'}),{mode:0o600,flag:'wx'})
  assert.equal((await tool('list_models')).items[0].id,'demo')
  const args={model:'demo',input:{prompt:'sample'},intentId:randomUUID(),authorized:true}
  assert.equal((await rpc('tools/call',{name:'generate_media',arguments:{...args,authorized:false}})).isError,true)
  const {taskId}=await tool('generate_media',args)
  assert.ok(taskId)
  assert.equal((await tool('generate_media',args)).taskId,taskId)
  assert.equal((await tool('list_tasks')).items.length,1)
  assert.equal((await tool('generate_media',{...args,input:{prompt:'changed'}})).code,'INTENT_CONFLICT')
  const file=await tool('download_asset',{taskId})
  assert.equal(await readFile(file.destination,'utf8'),'sample')
  assert.equal((await tool('download_asset',{taskId})).code,'EEXIST')
})
