import {test} from 'node:test'
import assert from 'node:assert/strict'
import handler from '../api/proxy.ts'
import type {IncomingMessage,ServerResponse} from 'node:http'

type Input=IncomingMessage&{body?:unknown}
async function invoke({url='/api/operations/queue?preset=trend',method='GET',body=undefined as unknown,origin='https://backend.example',respond=async()=>new Response('{"ok":true}',{headers:{'content-type':'application/json'}})}={}){
 const savedFetch=globalThis.fetch,savedOrigin=process.env.OLIST_API_ORIGIN
 const calls:{url:string;options:RequestInit|undefined}[]=[],headers:Record<string,string>={}
 let output=''
 const response={statusCode:200,setHeader:(key:string,value:string)=>{headers[key.toLowerCase()]=value},end:(value?:unknown)=>{output=value===undefined?'':String(value)}}
 try{
  process.env.OLIST_API_ORIGIN=origin
  globalThis.fetch=async(input,options)=>{calls.push({url:String(input),options});return respond()}
  await handler({url,method,body} as Input,response as unknown as ServerResponse)
  return {status:response.statusCode,headers,body:output,calls}
 }finally{
  globalThis.fetch=savedFetch
  if(savedOrigin===undefined)delete process.env.OLIST_API_ORIGIN
  else process.env.OLIST_API_ORIGIN=savedOrigin
 }
}

test('forwards API path/query to fixed backend without caching or changing the body',async()=>{
 const result=await invoke({method:'POST',url:'/api/operations/evaluate?seed=42',body:{title:'แผนร้านค้า',stock:0}})
 assert.equal(result.status,200)
 assert.equal(result.calls[0].url,'https://backend.example/api/operations/evaluate?seed=42')
 assert.deepEqual(JSON.parse(result.calls[0].options!.body as string),{title:'แผนร้านค้า',stock:0})
 assert.equal(result.headers['cache-control'],'no-store')
 assert.equal(result.calls[0].options!.redirect,'manual')
})
test('missing or unsafe backend configuration fails before any network call',async()=>{
 for(const origin of ['', 'http://backend.example','https://user:password@backend.example','https://backend.example/api']){
  const result=await invoke({origin})
  assert.equal(result.status,503);assert.equal(result.calls.length,0)
  assert.ok(!result.body.includes('password@'))
 }
})
test('query parameters cannot redirect the proxy to a different origin',async()=>{
 const result=await invoke({url:'/api/operations/queue?url=https://evil.example&path=//evil.example'})
 assert.equal(new URL(result.calls[0].url).origin,'https://backend.example')
})
test('explicit Vercel rewrite preserves queries and strips internal routing metadata',async()=>{
 const result=await invoke({url:'/api/proxy?__olist_path=operations/queue&q=sao%20paulo&preset=ready'})
 assert.equal(result.calls[0].url,'https://backend.example/api/operations/queue?q=sao+paulo&preset=ready')
 for(const path of ['../elsewhere','//evil.example','operations/../../elsewhere']){
  const denied=await invoke({url:'/api/proxy?__olist_path='+encodeURIComponent(path)})
  assert.equal(denied.status,404);assert.equal(denied.calls.length,0)
 }
})
test('returns structured backend validation errors with the original status',async()=>{
 const result=await invoke({respond:async()=>new Response('{"detail":"ข้อมูลไม่ครบ"}',{status:422,headers:{'content-type':'application/json'}})})
 assert.equal(result.status,422);assert.equal(JSON.parse(result.body).detail,'ข้อมูลไม่ครบ')
})
test('does not follow backend login redirects or relay HTML as API data',async()=>{
 for(const respond of [async()=>new Response(null,{status:307,headers:{location:'https://login.example'}}),async()=>new Response('<html>login</html>',{headers:{'content-type':'text/html'}})]){
  const result=await invoke({respond})
  assert.equal(result.status,502);assert.equal(result.calls.length,1)
  assert.ok(!result.body.includes('<html>'))
 }
})
test('network failure is sanitized and a POST is never retried',async()=>{
 const result=await invoke({method:'POST',respond:async()=>{throw new Error('internal sensitive URL')}})
 assert.equal(result.status,502);assert.equal(result.calls.length,1)
 assert.ok(!result.body.includes('sensitive'))
})
test('rejects oversized requests before calling the backend',async()=>{
 const result=await invoke({method:'POST',body:'x'.repeat(4*1024*1024+1)})
 assert.equal(result.status,413);assert.equal(result.calls.length,0)
})
test('does not act as a proxy for unsupported methods or non-API paths',async()=>{
 assert.equal((await invoke({method:'DELETE'})).status,405)
 const result=await invoke({url:'/elsewhere'})
 assert.equal(result.status,404);assert.equal(result.calls.length,0)
})
