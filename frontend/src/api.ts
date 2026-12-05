export async function request<T>(path:string, body?:unknown, signal?:AbortSignal):Promise<T>{
  const response=await fetch(`/api${path}`,{signal,...(body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})})
  if(!response.ok){const error=await response.json().catch(()=>null);const detail=error?.detail;throw new Error(typeof detail==='string'?detail:Array.isArray(detail)?detail.map((d:{msg?:string})=>d.msg||'ตรวจค่าที่กรอก').join(' · '):`ไม่สามารถโหลดข้อมูลได้ (${response.status})`)}
  return response.json() as Promise<T>
}
