import {ArrowRight,ChevronLeft,ChevronRight,LoaderCircle,Search} from 'lucide-react'
import type {OpsQueueData,OpsQueueRow,QueueDeadline,QueueFilters} from './opsTypes'
import {dateTime,number} from './opsTypes'

type Props={queue:OpsQueueData|null;filters:QueueFilters;busy:boolean;disabled:boolean;error:string;recent:string[];onFilter:(change:Partial<QueueFilters>)=>void;onOpen:(id:string)=>void;onRetry:()=>void}
const groups:{key:QueueDeadline;label:string}[]=[{key:'not_overdue',label:'ยังไม่เลยกำหนด'},{key:'overdue',label:'มีงานเลยกำหนด'},{key:'all',label:'ทั้งหมด'}]

function Issues({row:r}:{row:OpsQueueRow}){
 const p=r.plan,issues:string[]=[]
 if(p?.shortage_units)issues.push(`ของขาด ${number(p.shortage_units)} ชิ้น`)
 if(p?.extra_workers)issues.push(`ต้องเพิ่ม ${number(p.extra_workers)} คน`)
 if(p?.upcoming_base_late_orders&&!p.shortage_units&&!p.extra_workers)issues.push('ทบทวนกะและเวลาเตรียม')
 if(r.overdue_orders)issues.push('ตรวจสถานะงานเลยกำหนด')
 if(p?.complete&&!issues.length)issues.push('พร้อมในกรณีฐาน')
 const score=r.historical_risk_score
 const historical=score===null?'ไม่มีคะแนน':score>0&&score*100<.1?'ต่ำกว่า 0.1 / 100':`${number(score*100,1)} / 100`
 return <>
  <ul className="ops-queue-issues">{issues.map(x=><li key={x}>{x}</li>)}</ul>
  <small>{p?.stock_basis==='assumed'?'ใช้สต็อกสมมติ · รอยืนยัน':'ยังไม่ทราบสต็อกจริง'}</small>
  <small>ทีมสมมติ {number(p?.workers??r.assumed_workers)} คน{r.has_saved_plan?' · มีแผนบันทึกแล้ว':''}</small>
  <details className="ops-queue-history"><summary>คะแนนย้อนหลัง {historical}</summary><p>คะแนนประวัติระดับร้านในช่วง 4 วัน ใช้เป็นข้อมูลประกอบ คะแนนต่ำไม่ได้ยืนยันว่าจะส่งทันตามแผนนี้</p></details>
 </>
}

export default function OpsQueue({queue,filters:f,busy,disabled,error,recent,onFilter,onOpen,onRetry}:Props){
 return <section className="ops-queue" aria-label="คิวร้านค้าและความเสี่ยงตามแผน">
  <div className="ops-section-heading"><div><h2>คิวร้านค้า</h2><p>แยกร้านที่มีงานเลยกำหนด เรียงแต่ละกลุ่มตามกำหนดส่งใกล้สุด</p></div><span className="ops-small" role="status">{busy?'กำลังค้นหา…':`${number(queue?.total??0)} ร้าน`}</span></div>
  <div className="ops-deadline-groups" role="group" aria-label="กลุ่มกำหนดส่ง">{groups.map(g=><button key={g.key} className={f.deadline===g.key?'selected':''} aria-pressed={f.deadline===g.key} disabled={disabled} onClick={()=>onFilter({deadline:g.key})}>{g.label}<span>{queue?number(queue.deadline_counts[g.key]):'—'}</span></button>)}</div>
  <div className="ops-filters ops-queue-filters">
   <label className="ops-field ops-queue-query"><span>ค้นหาร้านค้า</span><span className="ops-search"><Search size={17}/><input aria-label="ค้นหาร้านค้า Olist" placeholder="เมือง หรือ Seller ID" value={f.query} disabled={disabled} onChange={e=>onFilter({query:e.target.value})}/></span></label>
   <label className="ops-field"><span>รัฐ</span><select aria-label="กรองรัฐ Olist" value={f.state} disabled={disabled} onChange={e=>onFilter({state:e.target.value})}><option value="">ทุกรัฐ</option>{queue?.states.map(x=><option key={x}>{x}</option>)}</select></label>
   <label className="ops-field"><span>สถานะแผน</span><select aria-label="กรองสถานะแผน" value={f.status} disabled={disabled} onChange={e=>onFilter({status:e.target.value as QueueFilters['status']})}><option value="all">ทุกสถานะ</option><option value="missing">ยังประเมินไม่ครบ</option><option value="saved">มีแผนบันทึกแล้ว</option></select></label>
   <label className="ops-field"><span>สถานการณ์สมมติ</span><select aria-label="สถานการณ์คิวร้านค้า" value={f.preset} disabled={disabled||!queue?.assumptions_available} onChange={e=>onFilter({preset:e.target.value as QueueFilters['preset']})}><option value="trend">ตามแนวโน้ม</option><option value="tight">สต็อกตึงตัว</option><option value="ready">เตรียมพร้อม</option></select></label>
  </div>
  <p className="ops-queue-explanation">แผนสมมติ: <strong>{queue?.preset.label??'ตามแนวโน้ม'}</strong> · งานเสี่ยงคือส่งมอบให้ขนส่งช้าในกรณีฐาน ข้อมูลสต็อกและทีมยังต้องยืนยันกับร้าน</p>
  {recent.length>0&&<div className="ops-recent"><span>เปิดล่าสุด</span>{recent.map(id=><button className="text-button" disabled={disabled||busy} key={id} onClick={()=>onOpen(id)}>{id.slice(0,8)}</button>)}</div>}
  {error?<div className="ops-empty" role="alert"><p>{error}</p><button className="secondary" onClick={onRetry}>ลองโหลดคิวอีกครั้ง</button></div>:!queue?<div className="ops-empty" role="status"><LoaderCircle className="spin"/>กำลังอ่านข้อมูลในเครื่อง</div>:queue.items.length===0?<p className="ops-empty">ไม่พบร้านตามตัวกรอง ลองเปลี่ยนเมืองหรือรัฐ</p>:<>
   <p id="ops-queue-caption" className="ops-queue-caption">กำหนดส่งเทียบกับภาพข้อมูล ณ {dateTime(queue.as_of,'America/Sao_Paulo',true)} · เปิดแผนจะแสดงงานทั้งหมดของร้าน</p><div className="ops-table-scroll"><table className="ops-queue-table" aria-busy={busy} aria-describedby="ops-queue-caption"><thead><tr><th>ร้าน / เมือง</th><th>สถานะกำหนดส่ง</th><th>งาน / ชิ้น</th><th>ความเสี่ยงตามแผน</th><th>ปัญหาที่ต้องดูแล</th><th>แผนร้าน</th></tr></thead><tbody>{queue.items.map(r=><tr key={r.seller_id}>
    <td><strong>{r.city}, {r.state}</strong><code>{r.seller_id.slice(0,12)}</code></td>
    <td><span className={`ops-state ${r.overdue_orders?'warning':'success'}`}>{r.overdue_orders?`เลยกำหนด ${number(r.overdue_orders)} งาน`:'ยังไม่เลยกำหนด'}</span><div className="ops-queue-deadline">{dateTime(r.nearest_deadline,'America/Sao_Paulo',true)}</div>{r.overdue_orders>0&&r.upcoming_orders>0&&<small>ยังมีอีก {number(r.upcoming_orders)} งานไม่ถึงกำหนด<br/>ถัดไป {dateTime(r.next_upcoming_deadline,'America/Sao_Paulo',true)}</small>}</td>
    <td>{number(r.order_count)} งาน<small>{number(r.units)} ชิ้น</small></td>
    <td>{r.plan?.complete?<><strong className={`ops-queue-risk ${r.plan.base_late_orders?'warning':''}`}>{number(r.plan.base_late_orders??0)} / {number(r.plan.orders)} งานเสี่ยง</strong><small>{queue.preset.label} · สมมติ</small>{r.overdue_orders>0&&<small>รวมงานเลยกำหนด {number(r.overdue_orders)} งาน</small>}</>:<span className="ops-state warning">ยังประเมินไม่ครบ</span>}</td>
    <td><Issues row={r}/></td>
    <td><button className="ops-row-action" disabled={disabled||busy} onClick={()=>onOpen(r.seller_id)}>เปิดแผนร้าน<ArrowRight size={16}/></button></td>
   </tr>)}</tbody></table></div>
   <div className="ops-pagination"><span>{number(f.offset+1)} ถึง {number(Math.min(f.offset+20,queue.total))} จาก {number(queue.total)} ร้าน</span><button className="secondary" aria-label="คิวหน้าก่อน" disabled={f.offset===0||disabled||busy} onClick={()=>onFilter({offset:Math.max(0,f.offset-20)})}><ChevronLeft size={17}/></button><button className="secondary" aria-label="คิวหน้าถัดไป" disabled={f.offset+20>=queue.total||disabled||busy} onClick={()=>onFilter({offset:f.offset+20})}><ChevronRight size={17}/></button></div>
  </>}
 </section>
}
