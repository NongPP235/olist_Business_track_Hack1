import type {IncomingMessage,ServerResponse} from 'node:http'

type Request=IncomingMessage&{body?:unknown;query?:Record<string,string|string[]|undefined>}
const limit=4*1024*1024
function fail(res:ServerResponse,status:number,detail:string){
 res.statusCode=status
 res.setHeader('Content-Type','application/json; charset=utf-8')
 res.setHeader('Cache-Control','no-store')
 res.end(JSON.stringify({detail}))
}

// Only the configured backend is reachable. No database secrets reach the browser.
export default async function handler(req:Request,res:ServerResponse){
 res.setHeader('Cache-Control','no-store')
 const method=req.method??'GET'
 if(!['GET','POST','HEAD'].includes(method))return fail(res,405,'ไม่รองรับวิธีเรียก API นี้')
 let origin:URL
 try{
  origin=new URL(process.env.OLIST_API_ORIGIN??'')
  if(origin.protocol!=='https:'||origin.username||origin.password||origin.pathname!=='/'||origin.search||origin.hash)throw new Error()
 }catch{return fail(res,503,'ตั้ง OLIST_API_ORIGIN ของ Frontend เป็น HTTPS URL ของ Backend โดยไม่ใส่ /api')}
 const incoming=new URL(req.url??'/','https://frontend.invalid')
 if(!incoming.pathname.startsWith('/api/'))return fail(res,404,'ไม่พบ API นี้')
 const routed=req.query?.__olist_path??incoming.searchParams.get('__olist_path')
 const path=Array.isArray(routed)?routed.join('/'):routed??incoming.pathname.slice(5)
 if(!/^(health|operations(?:\/[a-zA-Z0-9_-]+)*)$/.test(path))return fail(res,404,'ไม่พบ API นี้')
 incoming.searchParams.delete('__olist_path')
 const target=new URL('/api/'+path,origin)
 target.search=incoming.search
 const body=method==='POST'?(Buffer.isBuffer(req.body)?req.body.toString('utf8'):typeof req.body==='string'?req.body:JSON.stringify(req.body??{})):undefined
 if(body!==undefined&&Buffer.byteLength(body)>limit)return fail(res,413,'ข้อมูลแผนใหญ่เกินขนาดที่รองรับ')
 try{
  const upstream=await fetch(target,{
   method,body,redirect:'manual',signal:AbortSignal.timeout(55000),
   headers:{Accept:'application/json',...(body===undefined?{}:{'Content-Type':'application/json'})}
  })
  if(upstream.status>=300&&upstream.status<400)return fail(res,502,'Backend เปลี่ยนเส้นทาง ตรวจ URL และ Deployment Protection ของ Backend')
  if(!upstream.headers.get('content-type')?.includes('application/json')&&method!=='HEAD')return fail(res,502,'Backend ไม่ได้ตอบเป็น JSON ตรวจ URL และ Deployment Protection')
  const bytes=Buffer.from(await upstream.arrayBuffer())
  if(bytes.length>limit)return fail(res,502,'ผลลัพธ์จาก Backend ใหญ่เกินขนาดที่รองรับ')
  res.statusCode=upstream.status
  res.setHeader('Content-Type',upstream.headers.get('content-type')??'application/json')
  res.end(method==='HEAD'?undefined:bytes)
 }catch{return fail(res,502,'ติดต่อ Backend ไม่สำเร็จ ลองอีกครั้งหรือตรวจ Runtime Logs ใน Vercel')}
}
