import {useEffect,useState} from 'react'
import {FlaskConical,RefreshCw} from 'lucide-react'
import type {OpsProfile,OpsScenario} from './opsTypes'
import {dateTime,number,productTitle} from './opsTypes'

export default function AssumptionPanel({profile,scenario,disabled,onApply}:{profile:OpsProfile|null;scenario:OpsScenario;disabled:boolean;onApply:(key:string)=>void}){
 const current=scenario.assumptions?.key??'raw'
 const [selected,setSelected]=useState(current)
 useEffect(()=>setSelected(current),[current,profile?.seller_id])
 const options=profile?.assumption_options??[]
 if(!options.length)return null
 const meta=scenario.assumptions,choice=options.find(x=>x.key===selected)
 return <section className="ops-assumptions" aria-label="สถานการณ์สมมติอิง Dataset">
  <div className="ops-assumption-heading"><FlaskConical size={19}/><div><h2>สถานการณ์สมมติอิง Dataset</h2><p>ออเดอร์และกำหนดส่งมาจากข้อมูลย้อนหลัง ส่วนสต็อก ยอดจอง ทีม และการเงินเป็นค่าที่สมมติ</p></div></div>
  <div className="ops-assumption-controls"><label className="ops-field"><span>เลือกสถานการณ์</span><select aria-label="เลือกสถานการณ์สมมติ" value={selected} disabled={disabled} onChange={e=>setSelected(e.target.value)}><option value="raw">ข้อมูลเดิม · ยังไม่เติมสมมติฐาน</option>{options.map(x=><option key={x.key} value={x.key}>{x.label}</option>)}</select></label>
   <button type="button" className="primary" disabled={disabled||(selected===current&&!meta?.user_modified)} onClick={()=>onApply(selected)}><RefreshCw size={16}/>ใช้สถานการณ์นี้</button>
  </div>
  <p className="ops-assumption-description">{choice?.description??'ดูข้อมูลออเดอร์เดิม โดยสต็อกและยอดจองที่ Dataset ไม่มีจะยังไม่ทราบ'} · การใช้สถานการณ์จะแทนแผนที่กำลังดู</p>
  {meta&&<><span className="ops-state warning">{meta.user_modified?'ปรับค่าจากสถานการณ์: ':'กำลังใช้: '}{meta.label}</span>
   {meta.overdue_orders>0&&<p className="ops-assumption-overdue">{number(meta.overdue_orders)} งานเลยกำหนดก่อนเริ่มแผน การเติมของหรือเพิ่มคนไม่ทำให้งานเหล่านี้ส่งทันย้อนหลัง</p>}
   <details className="ops-assumption-basis"><summary>ที่มาของยอดจองและค่าที่สมมติ</summary>
    <p>ใช้ยอดซื้อที่อนุมัติแล้วก่อน {dateTime(meta.history_cutoff,scenario.timezone)} ปี {meta.history_cutoff.slice(0,4)} · ย้อนหลัง {meta.lookback_days} วัน และแนวโน้ม 7 วัน · ประมาณความต้องการใหม่ {meta.horizon_days} วัน</p><p>{meta.reservation_note}</p>
    <div className="ops-table-scroll"><table><thead><tr><th>สินค้า</th><th>ชิ้นใน 7 วัน</th><th>ชิ้นใน 28 วัน</th><th>คาดใหม่ 4 วัน</th><th>จองงานอื่นสมมติ</th><th>ของในคลังสมมติ</th></tr></thead><tbody>{scenario.products.map(p=>{const b=meta.product_basis[p.product_id];return <tr key={p.product_id}><td>{productTitle(p)}<code>{p.product_id}</code>{b?.history_source==='category_fallback'&&<small>ใช้แนวโน้มกลุ่มสินค้า</small>}</td><td>{number(Number(b?.units_7d??0))}</td><td>{number(Number(b?.units_28d??0))}</td><td>{number(Number(b?.projected_units_4d??0),2)}</td><td>{p.reserved_other===null?'ยังไม่ทราบ':number(p.reserved_other)}</td><td>{p.on_hand===null?'ยังไม่ทราบ':number(p.on_hand)}</td></tr>})}</tbody></table></div>
    <p>{meta.finance_note}</p><p>ค่าจองเป็นตัวประมาณความต้องการเพิ่มเติม ไม่ใช่หลักฐานการจองจริง การเปรียบเทียบสถานการณ์เป็นผลจำลอง ยังไม่ใช่กำไรที่กู้คืนได้จริง</p>
   </details>
  </>}
 </section>
}
