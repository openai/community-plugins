import {createHash} from 'node:crypto'
const taskId='a77f4079-7ebf-4ef1-beb9-97540a33121e'
const data=Buffer.from('sample')
const model={id:'demo',modality:'image',inputSchema:{type:'object',properties:{prompt:{type:'string'}},required:['prompt'],additionalProperties:false}}
const job={taskId,model:'demo',state:'succeeded',output:{assets:[{key:taskId,bytes:data.length,mime:'image/png',sha256:createHash('sha256').update(data).digest('hex')}]}}
let count=0
globalThis.fetch=async (url,init)=>{
  if(!url.startsWith('https://gateway.invalid/api/v1/')||init.headers.authorization!=='Bearer fixture')throw Error()
  const send=data=>Response.json({code:200,data})
  const path=new URL(url).pathname
  if(path==='/api/v1/models')return send({items:[model]})
  if(path==='/api/v1/models/demo')return send(model)
  if(path==='/api/v1/jobs/quote')return send({model:'demo',maxChargeUsd:'0.10',currency:'USD',expiresAt:new Date(Date.now()+60000).toISOString()})
  if(path==='/api/v1/jobs/createTask'&&init.headers['idempotency-key']&&++count===1)return send(job)
  if(path==='/api/v1/jobs/recordInfo')return send(job)
  if(path==='/api/v1/jobs')return send({items:Array(count).fill(job)})
  if(path==='/api/v1/assets/'+taskId)return new Response(data)
  throw Error()
}
