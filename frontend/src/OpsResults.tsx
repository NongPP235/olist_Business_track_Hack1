import {useEffect,useState} from 'react'
import {ArrowRight,CheckCircle2,Clock3,TriangleAlert} from 'lucide-react'
import {request} from './api'
import type {OpsScenario,OpsResult,OpsObservation} from './opsTypes'
import {cash,number,percent,dateTime} from './opsTypes'

export function PlanSummary({result:r,dirty,scenario:s}:{result:OpsResult|null;dirty:boolean;scenario:OpsScenario}){
 const waiting=dirty||!r
 const values=[
  {label:'ออเดอร์ในแผน',value:s.mode==='aggregate'?number(s.aggregate_order_count):number(s.orders.filter(o=>o.status!=='shipped').length),unit:'งานของร้านนี้'},
  {label:'สินค้าค้างเตรียม',value:waiting?'รอคำนวณ':number(r.summary.units),unit:'ชิ้น'},
  {label:s.mode==='aggregate'?'ทั้งชุดเสี่ยงเกินกำหนด':'เสี่ยงในกรณีฐาน',value:waiting?'รอคำนวณ':s.mode==='aggregate'?percent(r.summary.batch_late_fraction):r.summary.base_late_orders===null?'ข้อมูลยังไม่ครบ':`${number(r.summary.base_late_orders)} / ${number(r.summary.orders)}`,unit:'ผลจำลองส่งมอบให้ขนส่ง',warning:true},
  {label:'สต็อกที่ขาด',value:waiting?'รอคำนวณ':r.summary.shortage_units===null?'ยังไม่ทราบ':number(r.summary.shortage_units),unit:'ชิ้น',warning:true}
 ]
 return <div className="ops-metrics">{values.map(v=><div key={v.label}><span>{v.label}</span><strong className={v.warning?'ops-risk-value':''}>{v.value}</strong><small>{v.unit}</small></div>)}</div>
}

export function ReadinessResult({result:r,dirty}:{result:OpsResult|null;dirty:boolean}){
 if(dirty)return <div className="ops-stale" role="status"><Clock3 size={18}/>ค่าเปลี่ยนแล้ว กด “ประเมินแผน” เพื่อใช้ข้อมูลล่าสุด</div>
 if(!r)return null
 return <>
 {!r.complete&&<div className="ops-notice warning"><TriangleAlert size={18}/><div><strong>ยังประเมินความเสี่ยงได้ไม่ครบ</strong><p>เติม {r.missing_inputs.slice(0,4).join(' · ')}{r.missing_inputs.length>4?` และอีก ${r.missing_inputs.length-4} รายการ`:''} หรือใช้สต็อกสมมติเพื่อทดลอง</p></div></div>}
 <div className="ops-capacity-summary"><div><span>เวลาทำงานต่อเนื่อง</span><strong>{number(r.summary.person_minutes,1)} นาทีต่อคน</strong><small>เทียบแรงงาน 1 คน รวมตรวจและติดฉลาก</small></div><div><span>คนที่ต้องใช้ ถ้าของพร้อม</span><strong>{r.summary.required_workers===null?'เพิ่มคนอย่างเดียวไม่พอ':`${r.summary.required_workers} คน`}</strong><small>พิจารณากำหนดส่งและกะ</small></div><div><span>คนที่ต้องเพิ่ม</span><strong>{r.summary.extra_workers===null?'ยังสรุปไม่ได้':`${r.summary.extra_workers} คน`}</strong><small>ไม่เติมเป็นคนที่มีให้อัตโนมัติ</small></div><div><span>ค่าแรงกะเดิม</span><strong>{cash(r.summary.paid_labor_brl)}</strong><small>จ่ายตามชั่วโมงของกะ</small></div></div>
 {r.summary.loaded_labor_brl!==null&&<p className="ops-help">รวมต้นทุนจ้างเพิ่มที่กรอกแล้ว: {cash(r.summary.loaded_labor_brl)}</p>}
 {r.summary.extra_workers!==null&&r.summary.extra_workers>0&&<p className="ops-help">ถ้าเพิ่ม {r.summary.extra_workers} คนให้ครบตามกรณีฐาน ค่าจ้างเพิ่มประมาณ {cash(r.summary.extra_staff_cost_brl)} ตลอดกะในแผน (เฉพาะค่าจ้างฐาน และยังต้องมีของพร้อม)</p>}
 {r.complete&&r.orders.length>0&&<div className="ops-simulation-note"><CheckCircle2 size={16}/><span>จำนวนงานช้าคาดหมาย {number(r.summary.expected_late_orders??0,2)} งาน จาก {r.simulations} รอบจำลองตามช่วงเวลาแพ็ก ไม่ใช่ความน่าจะเป็น AI ที่ยืนยันกับงานจริง</span></div>}
 {r.batch&&<div className="ops-inline-note"><span>ทั้งชุดคาดว่าเสร็จ {dateTime(r.batch.finish_at)} · ประเมินระดับชุดงาน จะแสดงรายออเดอร์เมื่อมีการแจกแจงรายการ</span></div>}
 </>
}

export function ImpactBreakdown({result:r,dirty}:{result:OpsResult|null;dirty:boolean}){
 const f=!dirty?r?.finance:null
 const lines:[string,number|null|undefined][]=[['กำไรส่วนที่อาจเสีย',f?.lost_contribution_brl],['ประสานงาน / แพ็กใหม่',f?.handling_brl],['ค่าส่งเร่งด่วนเพิ่ม',f?.expedite_brl],['ค่าปรับเพิ่ม',f?.penalty_brl],['ค่าธรรมเนียมคืนที่เสียเพิ่ม',f?.refund_fees_brl],['แรงงานแก้ปัญหาเพิ่ม',f?.extra_labor_brl]]
 return <section className="ops-impact"><div className="ops-section-heading"><div><h2>ผลกระทบต่อร้านค้า</h2><p>กำไรที่อาจสูญเสีย รวมค่าแก้ปัญหาเพิ่ม</p></div><span className="ops-state warning">สถานการณ์สมมติ</span></div><div className="ops-loss-total" aria-live="polite"><strong>{dirty?'รอคำนวณใหม่':f?.seller_loss_brl===null||f?.seller_loss_brl===undefined?'รอสมมติฐานการเงิน':cash(f.seller_loss_brl)}</strong><p>ต่อแผนนี้ ไม่ใช่ความเสียหายที่เกิดขึ้นจริงหรือกำไรสุทธิของร้าน</p></div>
 <div className="ops-exposure"><div><span>มูลค่าสินค้าในงานเสี่ยง</span><strong>{dirty?'รอคำนวณ':cash(f?.merchandise_exposure_brl)}</strong><small>ไม่ใช่ยอดขายที่หายทั้งหมด</small></div><div><span>ยอดขายที่สมมติว่าอาจเสีย</span><strong>{dirty?'รอคำนวณ':cash(f?.lost_sales_brl)}</strong><small>ขึ้นกับสัดส่วนสูญเสียยอดขายที่กรอก</small></div></div>
 <dl className="ops-cost-lines">{lines.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{dirty?'รอคำนวณ':cash(value)}</dd></div>)}</dl>
 {f&&f.seller_loss_brl===null&&<p className="ops-help">องค์ประกอบที่คำนวณได้ตอนนี้ {cash(f.known_components_brl)} ยังไม่ใช่ยอดความเสียหายรวม เพราะบางรายการไม่ทราบ</p>}
 <div className="ops-platform-impact"><h3>ผลต่อแพลตฟอร์ม Olist</h3><p>ค่าธรรมเนียมที่อาจไม่ได้รับ: <strong>{dirty?'รอคำนวณ':cash(f?.platform_commission_brl)}</strong></p><small>ส่วนเสริม แสดงแยกจากผลต่อร้านค้า</small></div>
 <details className="ops-method"><summary>วิธีคิดและขอบเขต</summary><p>มูลค่างานเสี่ยง = โอกาสส่งมอบช้าจากการจำลอง × ยอดสินค้าของร้านในออเดอร์นั้น</p><p>กำไรที่อาจเสีย = มูลค่างานเสี่ยง × สัดส่วนเสียยอดขาย × อัตรากำไร หรือส่วนต่างหลังต้นทุนต่อสินค้า</p><p>บวกเฉพาะค่าแก้ปัญหาส่วนเพิ่มที่ยังไม่รวมในต้นทุนหรือ margin ค่าแรงกะเดิมไม่ใช่ค่าเสียหายจากส่งช้าทั้งก้อน</p><p>ไม่บวกยอดขายที่หายซ้ำกับกำไรที่เสีย และไม่สมมติว่าการส่งมอบช้าจะทำให้ถึงลูกค้าช้าทุกออเดอร์</p></details>
 </section>
}

export function PlanComparison({baseline:b,result:r,dirty}:{baseline:OpsResult|null;result:OpsResult|null;dirty:boolean}){
 if(!b||!r)return null
 const avoided=b.finance.seller_loss_brl!==null&&r.finance.seller_loss_brl!==null?b.finance.seller_loss_brl-r.finance.seller_loss_brl:null
 const baseLabor=b.summary.loaded_labor_brl??b.summary.paid_labor_brl,currentLabor=r.summary.loaded_labor_brl??r.summary.paid_labor_brl
 const extra=baseLabor!==null&&currentLabor!==null?Math.max(0,currentLabor-baseLabor):null
 const net=avoided!==null&&extra!==null?avoided-extra:null
 return <section className="ops-compare"><div className="ops-section-heading"><div><h2>เทียบกับแผนฐาน</h2><p>{b.seed===r.seed&&b.simulations===r.simulations?'ใช้รอบจำลองและ seed เดียวกัน เพื่อเปรียบเทียบสมมติฐาน':'จำนวนรอบหรือ seed ต่างกัน จึงควรอ่านผลเปรียบเทียบอย่างระมัดระวัง'}</p></div><ArrowRight size={20}/></div>{dirty?<p className="ops-stale">ประเมินใหม่ก่อนเปรียบเทียบ</p>:<><div className="ops-table-scroll"><table><thead><tr><th>สิ่งที่เปลี่ยน</th><th>แผนฐาน</th><th>แผนปัจจุบัน</th></tr></thead><tbody><tr><td>งานช้าคาดหมาย</td><td>{b.summary.expected_late_orders===null?'ยังไม่ทราบ':number(b.summary.expected_late_orders,2)}</td><td>{r.summary.expected_late_orders===null?'ยังไม่ทราบ':number(r.summary.expected_late_orders,2)}</td></tr><tr><td>ของขาด (ชิ้น)</td><td>{b.summary.shortage_units??'ยังไม่ทราบ'}</td><td>{r.summary.shortage_units??'ยังไม่ทราบ'}</td></tr><tr><td>ผลต่อกำไรร้าน (BRL)</td><td>{cash(b.finance.seller_loss_brl)}</td><td>{cash(r.finance.seller_loss_brl)}</td></tr><tr><td>ค่าแรงตามกะ (BRL)</td><td>{cash(b.summary.paid_labor_brl)}</td><td>{cash(r.summary.paid_labor_brl)}</td></tr></tbody></table></div><p className="ops-compare-net">ผลสุทธิหลังค่าแรงเพิ่ม: <strong>{cash(net)}</strong></p><small>ความเสียหายที่สมมติว่าเลี่ยงได้ − ค่าแรงกะที่เพิ่ม ยังไม่รวมต้นทุนช่วยประเภทอื่นที่ไม่ได้กรอก และยังไม่พิสูจน์ผลจริง</small></>}</section>
}

export function ObservationPanel({caseId,scenario:s}:{caseId:string|null;scenario:OpsScenario}){
 const [items,setItems]=useState<OpsObservation[]>([]),[order,setOrder]=useState(''),[minutes,setMinutes]=useState(''),[handoff,setHandoff]=useState(''),[note,setNote]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false),[revision,setRevision]=useState(0)
 useEffect(()=>{if(!caseId){setItems([]);return}const c=new AbortController();request<{items:OpsObservation[]}>(`/operations/cases/${caseId}/observations`,undefined,c.signal).then(x=>setItems(x.items)).catch(e=>{if(e.name!=='AbortError')setError(e.message)});return()=>c.abort()},[caseId,revision])
 async function record(){if(!caseId)return;setBusy(true);setError('');try{if(minutes===''&&handoff==='')throw new Error('ระบุเวลาที่จับจริงหรือเวลาส่งมอบก่อน');await request(`/operations/cases/${caseId}/observations`,{order_id:order||s.orders[0]?.order_id,prep_minutes:minutes===''?null:Number(minutes),handoff_at:handoff||null,note});setRevision(x=>x+1);setMinutes('');setHandoff('');setNote('')}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 return <section className="ops-editor"><h2>บันทึกผลหน้างาน</h2><p className="ops-help">บันทึกเมื่อมีผลจริง เพื่อเทียบเวลาที่วางแผนไว้ ยังไม่ได้นำข้อมูลนี้ไปเทรนโมเดลอัตโนมัติ</p>{!caseId?<p className="ops-empty">บันทึกแผนก่อน แล้วจึงผูกผลหน้างานกับแผนฉบับนั้นได้</p>:<><fieldset disabled={busy}><div className="ops-form-grid"><label className="ops-field"><span>ออเดอร์ที่มีผลจริง</span><select aria-label="ออเดอร์ที่มีผลจริง" value={order||s.orders[0]?.order_id||''} onChange={e=>setOrder(e.target.value)}>{s.orders.map(o=><option key={o.order_id} value={o.order_id}>{o.order_id}</option>)}</select></label><label className="ops-field"><span>เวลาจับจริง (คน-นาที)</span><input aria-label="เวลาจับจริง (คน-นาที)" type="number" min="0" value={minutes} onChange={e=>setMinutes(e.target.value)}/></label><label className="ops-field"><span>ส่งมอบจริงเมื่อ</span><input aria-label="ส่งมอบจริงเมื่อ" type="datetime-local" value={handoff} onChange={e=>setHandoff(e.target.value)}/></label><label className="ops-field"><span>บันทึกประกอบ</span><input aria-label="บันทึกประกอบ" value={note} maxLength={1000} onChange={e=>setNote(e.target.value)}/></label></div></fieldset>{error&&<p role="alert" className="error">{error}</p>}<button className="secondary" disabled={busy||!s.orders.length} onClick={record}>บันทึกผลที่สังเกตจริง</button><ul className="ops-observations">{items.map(x=><li key={x.id}><code>{x.order_id.slice(0,12)}</code><span>{x.prep_minutes===null?'ไม่ระบุเวลา':`${number(x.prep_minutes,1)} คน-นาที`} · {x.handoff_at?dateTime(x.handoff_at,s.timezone):'ไม่ระบุส่งมอบ'}</span><small>{x.note}</small></li>)}</ul></>}</section>
}
