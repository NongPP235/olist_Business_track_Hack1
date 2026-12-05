import {useEffect,useRef,useState} from 'react'
import type {FormEvent,ReactNode} from 'react'
import {Check,Coins,Package,Pencil,Users,X} from 'lucide-react'
import {FinanceFields,InventoryFields,TeamFields} from './OpsEditors'
import type {Edit} from './OpsEditors'
import type {OpsScenario} from './opsTypes'
import {cash,clone,dateTime,number,percent,requiredBySku,productTitle,destinationsBySku} from './opsTypes'
import {stateLabel} from './brazilStates'

type Fields={scenario:OpsScenario;edit:Edit;disabled:boolean}
type Props=Fields&{onEditingChange:(active:boolean)=>void}
const quantity=(v:number|null)=>v===null?'ยังไม่ทราบ':`${number(v)} ชิ้น`
function EditableSection({scenario,edit,disabled,onEditingChange,scope,summary,fields}:Props&{
 scope:'inventory'|'team'|'finance';summary:ReactNode;fields:(props:Fields)=>ReactNode
}){
 const [draft,setDraft]=useState<OpsScenario|null>(null)
 const [error,setError]=useState('')
 const form=useRef<HTMLFormElement>(null),button=useRef<HTMLButtonElement>(null)
 const editing=draft!==null
 const title=scope==='inventory'?'สินค้าและสต็อก':scope==='team'?'ทีมและเวลา':'สมมติฐานผลกระทบ'
 useEffect(()=>{if(editing)form.current?.querySelector<HTMLInputElement>('input')?.focus()},[editing])
 function finish(){setDraft(null);setError('');onEditingChange(false);requestAnimationFrame(()=>button.current?.focus())}
 const draftEdit:Edit=change=>setDraft(current=>{if(!current)return current;const next=clone(current);change(next);return next})
 function apply(event:FormEvent){
  event.preventDefault()
  if(!draft||disabled)return
  if(scope==='inventory'&&draft.products.some(p=>p.minutes_low>p.minutes_mode||p.minutes_mode>p.minutes_high)){
   setError('ตรวจช่วงเวลาเตรียมสินค้า: เวลาต่ำสุดต้องไม่เกินเวลาปกติ และเวลาปกติต้องไม่เกินเวลาสูงสุด');return
  }
  if(scope==='team'&&draft.team.shifts.some(s=>s.end<=s.start)){
   setError('เวลาจบกะต้องอยู่หลังเวลาเริ่มกะ');return
  }
  edit(current=>{
   if(scope==='team'){current.team=clone(draft.team);return}
   if(scope==='finance'){current.finance=clone(draft.finance);return}
   const changedPrices=new Map(draft.products.filter(p=>scenario.products.find(old=>old.product_id===p.product_id)?.price!==p.price).map(p=>[p.product_id,p.price]))
   current.products=clone(draft.products)
   current.aggregate_quantities=clone(draft.aggregate_quantities)
   for(const order of current.orders)for(const line of order.lines){
    if(changedPrices.has(line.product_id))line.unit_price=changedPrices.get(line.product_id)!
   }
  })
  finish()
 }
 return <section className="ops-detail-section" aria-label={`ข้อมูล${title}`}>
  {draft?<form ref={form} onSubmit={apply} className="ops-edit-form">
   {fields({scenario:draft,edit:draftEdit,disabled})}
   {error&&<p className="ops-notice error" role="alert">{error}</p>}
   <div className="ops-section-actions"><p>ยืนยันการแก้ไขก่อนประเมินและบันทึกแผน</p>
    <button type="button" className="secondary" disabled={disabled} onClick={finish}><X size={17}/>ยกเลิก</button>
    <button type="submit" className="primary" disabled={disabled}><Check size={17}/>ยืนยันการแก้ไข</button>
   </div>
  </form>:<>{summary}<div className="ops-section-actions">
   <button ref={button} type="button" className="primary" aria-label={`แก้ไขข้อมูล${title}`} disabled={disabled} onClick={()=>{setDraft(clone(scenario));setError('');onEditingChange(true)}}><Pencil size={17}/>แก้ไขข้อมูล</button>
  </div></>}
 </section>
}

function InventorySummary({scenario:s}:{scenario:OpsScenario}){
 const needs=requiredBySku(s),destinations=destinationsBySku(s)
 return <><div className="ops-section-heading"><div><h2><Package size={20}/>สินค้าและสต็อก</h2><p>ยอดในคลังคือของที่ยังไม่แพ็ก แยกยอดจองให้งานอื่นออกจากแผนนี้</p></div></div>
  {s.products.length?<div className="ops-table-scroll"><table className="ops-stock-summary"><thead><tr>
   <th>สินค้า / ราคาขาย</th><th>ต้องเตรียม</th><th>ของในคลัง</th><th>ยอดจอง</th><th>เวลาเตรียม</th><th>รัฐปลายทาง</th>
  </tr></thead><tbody>{s.products.map(p=><tr key={p.product_id}>
   <td data-label="สินค้า"><strong>{productTitle(p)}</strong><code>{p.product_id}</code><span className="ops-read-price">{cash(p.price)} / ชิ้น</span>
    <details className="ops-read-details"><summary>ต้นทุนและขนาด</summary><p>ต้นทุนผันแปร: {cash(p.variable_cost)} / ชิ้น</p><p>{p.weight_g===null?'ยังไม่ทราบน้ำหนัก':`${number(p.weight_g)} g`} · {p.volume_cm3===null?'ยังไม่ทราบปริมาตร':`${number(p.volume_cm3)} cm³`}</p></details>
   </td>
   <td data-label="ต้องเตรียม"><strong>{quantity(needs[p.product_id]??0)}</strong></td>
   <td data-label="ของในคลัง"><strong>{quantity(p.on_hand)}</strong><small>{p.stock_source==='assumed'?'สต็อกสมมติ':p.stock_source==='confirmed'?'ข้อมูลที่กรอกเอง':'รอยืนยันกับร้านค้า'}</small></td>
   <td data-label="ยอดจอง"><span>งานอื่น: {quantity(p.reserved_other)}</span><span>แผนนี้: {quantity(p.reserved_for_plan)}</span><small>แผนนี้รวมอยู่ในของในคลัง</small></td>
   <td data-label="เวลาเตรียม"><strong>{number(p.minutes_mode,2)} นาที / ชิ้น</strong><small>{p.time_source==='estimated'?'ประมาณจากขนาด':'กำหนดเอง'}</small><span className="ops-read-meta">ช่วง {number(p.minutes_low,2)}–{number(p.minutes_high,2)} นาที</span><span className="ops-read-meta">ใช้ {number(p.people_per_unit)} คน / ชิ้น</span></td>
   <td data-label="รัฐปลายทาง">{destinations[p.product_id]?.states.map(state=><span key={state}>{stateLabel(state)}</span>)}
    {destinations[p.product_id]?.unknown&&<span className="ops-small">ไม่ทราบรัฐปลายทาง</span>}
    {!destinations[p.product_id]&&<span className="ops-small">{s.mode==='aggregate'?'ไม่มีปลายทางรายออเดอร์':'ไม่มีงานค้างส่ง'}</span>}
   </td>
  </tr>)}</tbody></table></div>:<p className="ops-empty">ยังไม่มีสินค้า กดแก้ไขข้อมูลเพื่อเพิ่มสินค้าในแผน</p>}
  <p className="ops-help">ของที่ใช้ได้ = ของในคลัง − จองให้งานอื่น + ของเข้าทันกำหนด ระบบจัดสรรกองกลางครั้งเดียวตามกำหนดส่ง สต็อกที่ยังไม่ทราบต่างจาก 0 ชิ้น</p>
  <p className="ops-help">รัฐปลายทางแสดงเฉพาะสินค้าที่ยังต้องเตรียมในแผนนี้{ s.source==='dataset_replay'?' อ้างอิงรัฐของลูกค้าจาก Dataset ผ่านรหัสออเดอร์':' จากข้อมูลปลายทางในออเดอร์ของแผน'} หากไม่มีข้อมูลจะแสดงว่าไม่ทราบรัฐปลายทาง</p>
 </>
}

function TeamSummary({scenario:s}:{scenario:OpsScenario}){
 const t=s.team,year=Number(s.start_at.slice(0,4)),ref=year===2017?4.26:year===2018?4.34:null
 const items=[
  ['คนที่มีในแผน',t.workers===null?'ยังไม่ทราบ':`${number(t.workers)} คน`,t.source==='estimated'?'สมมติฐานจากภาระงานเดิม':'ข้อมูลที่เจ้าหน้าที่กรอก'],
  ['ชั่วโมงจ่ายต่อวัน / คน',`${number(t.hours_per_day,2)} ชั่วโมง`,null],
  ['จำนวนวันทำงานในแผน',`${number(t.days)} วัน`,null],
  ['เวลาทำงานได้จริง',percent(t.utilization),'เผื่อพัก เดินหยิบ และงานอื่น โดยไม่ลดค่าจ้างที่ต้องจ่าย'],
  ['ค่าแรงต่อชั่วโมง',cash(t.wage_per_hour), 'BRL / ชั่วโมง'],
  ['เช็กและติดฉลาก / ออเดอร์',`${number(t.overhead_minutes,2)} นาที`,null],
  ['ต้นทุนจ้างเพิ่มจากค่าจ้าง',t.employer_addon_pct===null?'ยังไม่ทราบ':`${number(t.employer_addon_pct,2)}%`,t.employer_addon_pct===null?'จะแสดงเฉพาะค่าจ้างฐาน':null]
 ]
 return <><div className="ops-section-heading"><div><h2><Users size={20}/>ทีมงานและเวลาที่มี</h2><p>{t.source==='estimated'?'ทีมเริ่มต้นเป็นสมมติฐานจากภาระงานเดิม กรุณายืนยันกับร้านค้า':'ค่าที่เจ้าหน้าที่กรอกสำหรับแผนนี้'}</p></div></div>
  <dl className="ops-read-grid">{items.map(([label,value,help])=><div key={label}><dt>{label}</dt><dd>{value}</dd>{help&&<small>{help}</small>}</div>)}</dl>
  {ref!==null&&<p className="ops-help">อ้างอิงขั้นต่ำระดับประเทศปี {year}: {cash(ref)} / ชั่วโมง ค่าแรงจริงอาจต่างกัน</p>}
  {t.shifts.length?<div className="ops-read-shifts"><h3>กะที่กำหนดเอง</h3><p className="ops-help">ใช้กะที่ระบุแทนตารางทุกวัน · {s.timezone}</p><ol>{t.shifts.map((shift,i)=><li key={i}><span>กะ {i+1}</span><strong>{dateTime(shift.start,s.timezone)} – {dateTime(shift.end,s.timezone)}</strong></li>)}</ol></div>:<p className="ops-help">ใช้ตารางทำงานรายวันตามจำนวนวันและชั่วโมงที่ระบุ</p>}
 </>
}

export function InventoryEditor(props:Props){
 return <EditableSection {...props} scope="inventory" summary={<InventorySummary scenario={props.scenario}/>} fields={p=><InventoryFields {...p}/>}/>
}
export function TeamPlanner(props:Props){
 return <EditableSection {...props} scope="team" summary={<TeamSummary scenario={props.scenario}/>} fields={p=><TeamFields {...p}/>}/>
}

function FinanceSummary({scenario:s}:{scenario:OpsScenario}){
 const f=s.finance
 const rate=(v:number|null)=>v===null?'ยังไม่ทราบ':`${number(v,2)}%`
 const items=[
  ['งานส่งมอบช้าที่เสียยอดขาย',rate(f.lost_sales_pct),'สมมติฐาน ไม่ใช่อัตรายกเลิกที่โมเดลเรียนรู้'],
  ['กำไรส่วนเกินต่อยอดขาย',rate(f.margin_pct),'หลังต้นทุนผันแปรและค่าธรรมเนียม ถ้าไม่ระบุจะใช้ต้นทุนรายสินค้าที่กรอกไว้'],
  ['ประสานงาน / แพ็กใหม่',cash(f.handling_per_late),'BRL / ออเดอร์ช้า'],
  ['ค่าส่งเร่งด่วนเพิ่ม',cash(f.expedite_per_late),'BRL / งานช้า'],
  ['ค่าปรับ',cash(f.penalty_per_late),'BRL / งานช้า'],
  ['ค่าธรรมเนียมคืน',cash(f.refund_fee_per_lost),'BRL / งานที่เสียยอดขาย'],
  ['แรงงานแก้ปัญหาเพิ่ม',f.extra_labor_minutes_per_late===null?'ยังไม่ทราบ':`${number(f.extra_labor_minutes_per_late,2)} นาที`,'ต่องานช้า เฉพาะส่วนที่ยังไม่รวมในค่าประสานงานหรืออัตรากำไร'],
  ['ค่าธรรมเนียม Olist',rate(f.commission_pct),'ส่วนเสริม แสดงแยกจากผลต่อร้านค้า']
 ]
 return <div className="ops-finance-summary"><div className="ops-section-heading"><div><h2><Coins size={20}/>สมมติฐานผลกระทบ</h2><p>อัตราและค่าใช้จ่ายที่ใช้ประเมินแผนนี้ เป็นสมมติฐานที่ปรับแก้ได้</p></div></div>
  <dl className="ops-read-grid">{items.map(([label,value,help])=><div key={label}><dt>{label}</dt><dd>{value}</dd><small>{help}</small></div>)}</dl>
  <p className="ops-help">ค่าว่างคือยังไม่ทราบ ส่วน 0 คือกำหนดค่าเป็นศูนย์ กรอกอัตรากำไรหรือต้นทุนรายสินค้าก่อนสรุปกำไรที่อาจเสีย</p>
 </div>
}

export function FinanceEditor(props:Props){
 return <EditableSection {...props} scope="finance" summary={<FinanceSummary scenario={props.scenario}/>} fields={p=><FinanceFields {...p}/>}/>
}
