import {useEffect,useState} from 'react'
import {ArrowLeft,ArrowRight,Box,ClipboardList,FolderClock,LoaderCircle,Package,Play,Save,SlidersHorizontal,Store,Users} from 'lucide-react'
import {request} from './api'
import type {OpsScenario,OpsResult,OpsProfile,OpsQueueData,OpsSaved,QueueFilters} from './opsTypes'
import {blankScenario,clone,dateTime,number} from './opsTypes'
import {AggregateEditor,OrderQueue,ScenarioSettings} from './OpsEditors'
import {FinanceEditor,InventoryEditor,TeamPlanner} from './OpsSections'
import {ImpactBreakdown,ObservationPanel,PlanComparison,PlanSummary,ReadinessResult} from './OpsResults'
import AssumptionPanel from './AssumptionPanel'
import OpsQueue from './OpsQueue'
import './operations.css'

type View='queue'|'workspace'|'lab'|'saved'
type Panel='orders'|'inventory'|'team'|'finance'|'observations'
const DRAFT='olist.operations.draft.v1'
const RECENT='olist.operations.recent.v1'
const navigation:{id:View;label:string;icon:typeof Box}[]=[{id:'queue',label:'ร้านที่ต้องดูแล',icon:Store},{id:'workspace',label:'แผนรายร้าน',icon:ClipboardList},{id:'lab',label:'ทดลองแผน',icon:SlidersHorizontal},{id:'saved',label:'แผนที่บันทึก',icon:FolderClock}]

export default function OperationsApp(){
 const params=new URLSearchParams(window.location.search)
 const initialView=params.get('ops') as View|null
 const [view,setView]=useState<View>(initialView&&navigation.some(n=>n.id===initialView)?initialView:'queue')
 const [profile,setProfile]=useState<OpsProfile|null>(null),[scenario,setScenario]=useState<OpsScenario|null>(null),[result,setResult]=useState<OpsResult|null>(null)
 const [baseline,setBaseline]=useState<OpsResult|null>(null),[baselineScenario,setBaselineScenario]=useState<OpsScenario|null>(null)
 const [dirty,setDirty]=useState(false),[compared,setCompared]=useState(false),[busy,setBusy]=useState(false),[loading,setLoading]=useState(false),[error,setError]=useState(''),[message,setMessage]=useState('')
 const [panel,setPanel]=useState<Panel>('orders'),[caseId,setCaseId]=useState<string|null>(null),[saved,setSaved]=useState<OpsSaved[]>([]),[refresh,setRefresh]=useState(0)
 const [filters,setFilters]=useState<QueueFilters>({query:'',state:'',status:'all',deadline:'not_overdue',preset:'trend',offset:0})
 const [queue,setQueue]=useState<OpsQueueData|null>(null),[queueError,setQueueError]=useState(''),[queueBusy,setQueueBusy]=useState(false)
 const [recent,setRecent]=useState<string[]>(()=>{try{return JSON.parse(localStorage.getItem(RECENT)||'[]')}catch{return []}})
 const [editingPanel,setEditingPanel]=useState<Panel|null>(null)
 const editing=editingPanel!==null
 const locked=busy||loading
 useEffect(()=>{
  if(!editing)return
  const warn=(event:BeforeUnloadEvent)=>{event.preventDefault();event.returnValue=''}
  window.addEventListener('beforeunload',warn)
  return()=>window.removeEventListener('beforeunload',warn)
 },[editing])

 async function hydrate(s:OpsScenario,p:OpsProfile|null,target:View,savedId:string|null=null,stored?:OpsResult){
  setEditingPanel(null);setScenario(clone(s));setBaselineScenario(clone(s));setProfile(p);setCaseId(savedId);setView(target);setPanel('orders');setDirty(false);setCompared(false);setResult(null);setBaseline(null)
  const r=stored??await request<OpsResult>('/operations/evaluate',s)
  setResult(r);setBaseline(r)
 }
 async function loadSeller(id:string,preset:string=filters.preset){
  setLoading(true);setError('');setMessage('');setView('workspace')
  try{const p=await request<OpsProfile>(`/operations/sellers/${encodeURIComponent(id)}`);await hydrate(preset==='raw'?p.scenario:(p.assumption_options?.find(x=>x.key===preset)?.scenario??p.scenario),p,'workspace');const list=[id,...recent.filter(x=>x!==id)].slice(0,5);setRecent(list);localStorage.setItem(RECENT,JSON.stringify(list))}catch(e){setError((e as Error).message)}finally{setLoading(false)}
 }
 async function loadExample(){setLoading(true);setError('');setMessage('');try{const s=await request<OpsScenario>('/operations/example');await hydrate(s,null,'lab')}catch(e){setError((e as Error).message)}finally{setLoading(false)}}
 async function applyAssumption(key:string){
  if(!profile||locked||editing)return
  const next=key==='raw'?profile.scenario:profile.assumption_options?.find(x=>x.key===key)?.scenario
  if(!next)return
  setBusy(true);setError('');setMessage('');setResult(null)
  try{const r=await request<OpsResult>('/operations/evaluate',next);setScenario(clone(next));setResult(r);setDirty(false);setCompared(true);setCaseId(null);setMessage(key==='raw'?'แสดงข้อมูลเดิมก่อนเติมสมมติฐาน':('ใช้สถานการณ์สมมติ: '+next.assumptions?.label))}catch(e){setError((e as Error).message)}finally{setBusy(false)}
 }
 async function createNew(){setLoading(true);setError('');setMessage('');try{await hydrate(blankScenario(),null,'lab')}catch(e){setError((e as Error).message)}finally{setLoading(false)}}
 async function openCase(id:string){
  setLoading(true);setError('');setMessage('');setView('saved')
  try{const c=await request<{id:string;scenario:OpsScenario;result:OpsResult}>(`/operations/cases/${id}`);let p:OpsProfile|null=null;if(c.scenario.seller_id)p=await request<OpsProfile>(`/operations/sellers/${c.scenario.seller_id}`).catch(()=>null);await hydrate(c.scenario,p,'workspace',c.id,c.result)}catch(e){setError((e as Error).message)}finally{setLoading(false)}
 }
 async function restoreDraft(){
  try{const raw=localStorage.getItem(DRAFT);if(!raw){setMessage('ยังไม่มีร่างที่เก็บในเบราว์เซอร์นี้');return}setLoading(true);setError('');await hydrate(JSON.parse(raw),null,'lab');setMessage('เปิดร่างล่าสุดจากเบราว์เซอร์แล้ว')}catch(e){setError((e as Error).message)}finally{setLoading(false)}
 }
 useEffect(()=>{
  const p=new URLSearchParams(window.location.search)
  if(p.get('case'))void openCase(p.get('case')!)
  else if(p.get('seller'))void loadSeller(p.get('seller')!,p.get('preset')??'trend')
  else if(p.get('ops')==='lab')void createNew()
 },[])
 useEffect(()=>{const url=new URL(window.location.href);url.searchParams.delete('view');if(view==='queue')url.searchParams.delete('ops');else url.searchParams.set('ops',view);if((view==='workspace'||view==='lab')&&caseId)url.searchParams.set('case',caseId);else url.searchParams.delete('case');if(view==='workspace'&&profile&&!caseId)url.searchParams.set('seller',profile.seller_id);else url.searchParams.delete('seller');if(view==='workspace'&&profile&&!caseId&&scenario)url.searchParams.set('preset',scenario.assumptions?.key??'raw');else url.searchParams.delete('preset');window.history.replaceState(null,'',url)},[view,profile,caseId,scenario?.assumptions?.key])
 useEffect(()=>{
  if(view!=='queue')return
  const c=new AbortController();setQueueBusy(true);setQueueError('')
  const timer=window.setTimeout(()=>request<OpsQueueData>(`/operations/queue?${new URLSearchParams({q:filters.query,state:filters.state,status:filters.status,deadline_scope:filters.deadline,preset:filters.preset,offset:String(filters.offset),limit:'20'})}`,undefined,c.signal).then(setQueue).catch(e=>{if(e.name!=='AbortError')setQueueError(e.message)}).finally(()=>{if(!c.signal.aborted)setQueueBusy(false)}),180)
  return()=>{window.clearTimeout(timer);c.abort()}
 },[view,filters,refresh])
 useEffect(()=>{if(view!=='saved')return;const c=new AbortController();setError('');request<{items:OpsSaved[]}>('/operations/cases',undefined,c.signal).then(x=>setSaved(x.items)).catch(e=>{if(e.name!=='AbortError')setError(e.message)});return()=>c.abort()},[view,refresh])
 useEffect(()=>{if(scenario&&dirty){try{localStorage.setItem(DRAFT,JSON.stringify(scenario))}catch{setMessage('เบราว์เซอร์เก็บร่างไม่ได้ กรุณาบันทึกแผนลงเครื่อง')}}},[scenario,dirty])

 function edit(change:(draft:OpsScenario)=>void){
  setScenario(current=>{if(!current)return current;const d=clone(current);change(d);if(d.assumptions)d.assumptions.user_modified=true;return d});setDirty(true);setCaseId(null);setMessage('');setError('')
 }
 async function calculate(){if(!scenario||editing)return;setBusy(true);setError('');setMessage('');try{const r=await request<OpsResult>('/operations/evaluate',scenario);setResult(r);setDirty(false);setCompared(true)}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 async function save(){if(!scenario||editing)return;setBusy(true);setError('');try{const item=await request<{id:string}>('/operations/cases',{scenario});setCaseId(item.id);setMessage('บันทึกแผนและผลคำนวณไว้ในเครื่องแล้ว');setRefresh(x=>x+1)}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 function changeView(v:View){if(editing)return;setError('');setMessage('');if(v==='lab'&&!scenario){void createNew();return}setView(v)}
 function reset(){if(!baselineScenario||editing)return;setScenario(clone(baselineScenario));setResult(baseline);setDirty(false);setCompared(false);setCaseId(null);setMessage('คืนค่าจากแผนฐานแล้ว')}
 function setAsBaseline(){if(!result||dirty||!scenario||editing)return;setBaseline(clone(result));setBaselineScenario(clone(scenario));setCompared(false);setMessage('ใช้แผนปัจจุบันเป็นฐานเปรียบเทียบแล้ว')}
 function modeChange(mode:OpsScenario['mode']){if(!scenario||editing||scenario.mode===mode)return;edit(d=>{if(mode==='aggregate'){const quantities:Record<string,number>={};for(const o of d.orders)if(o.status==='pending')for(const l of o.lines)quantities[l.product_id]=(quantities[l.product_id]??0)+l.quantity-l.prepared;d.aggregate_quantities=quantities;d.aggregate_order_count=d.orders.filter(o=>o.status!=='shipped').length;d.common_deadline=d.orders[0]?.deadline??d.start_at.slice(0,11)+'17:00';d.orders=[]}else{d.aggregate_quantities={};d.aggregate_order_count=0;d.orders=[]}d.mode=mode});setMessage('เปลี่ยนรูปแบบเป็นแผนทดลองแล้ว ใช้คืนค่าเดิมหากต้องการรายการก่อนหน้า')}

 return <div className="ops-app"><a className="ops-skip" href="#operations-main">ข้ามไปเนื้อหา</a><header className="ops-header"><a href="/" className="ops-brand" aria-label="Olist Operations หน้าแรก"><Box size={25}/><span>olist<span>.</span><small>Operations</small></span></a><nav aria-label="เมนู Olist Operations">{navigation.map(n=><button key={n.id} disabled={locked||editing||(n.id==='workspace'&&!scenario)} className={view===n.id?'active':''} aria-current={view===n.id?'page':undefined} onClick={()=>changeView(n.id)}><n.icon size={17}/>{n.label}</button>)}</nav><button className="primary ops-demo-action ops-nav-demo" disabled={locked||editing} onClick={loadExample}><Play size={17}/>ลองแผนตัวอย่าง</button></header>
 <main id="operations-main" className="ops-main" aria-busy={locked}>
 {message&&<div className="ops-message" role="status">{message}</div>}
 {error&&<div className="ops-notice error" role="alert"><div><strong>ทำรายการไม่สำเร็จ</strong><p>{error}</p></div><button className="text-button" onClick={()=>setError('')}>ปิดข้อความ</button></div>}
 {view==='queue'&&<>
  <div className="ops-page-heading"><div><span className="ops-eyebrow">OLIST OPERATIONS / ภาพข้อมูลย้อนหลัง</span><h1>ร้านที่ต้องดูแลก่อนกำหนดส่ง</h1><p>ตรวจออเดอร์ที่รับแล้ว แล้ววางแผนสินค้าและทีมงานของแต่ละร้าน</p></div></div>
  {queue&&<><div className="ops-data-context"><span>ข้อมูล ณ {dateTime(queue.as_of)} ปี 2017</span><span>{queue.assumptions_available?'มี 3 สถานการณ์สมมติพร้อมใช้ · ข้อมูลจริงยังต้องยืนยัน':'สต็อกและทีมจริงต้องยืนยัน • แบบจำลองในเครื่อง'}</span></div><div className="ops-metrics"><div><span>ร้านที่มีงานในภาพย้อนหลัง</span><strong>{number(queue.summary.sellers_with_open_observations)}</strong><small>จากร้านใน Dataset {number(queue.summary.catalog_sellers)} ร้าน</small></div><div><span>งานส่งมอบของร้าน</span><strong>{number(queue.summary.seller_orders)}</strong><small>แยกแต่ละร้านในออเดอร์</small></div><div><span>ออเดอร์ลูกค้าไม่ซ้ำ</span><strong>{number(queue.summary.customer_orders)}</strong><small>หนึ่งออเดอร์อาจมีหลายร้าน</small></div><div><span>ชิ้นในงานที่ต้องตรวจ</span><strong>{number(queue.summary.units)}</strong><small>ยังไม่ทราบจำนวนที่แพ็กจริง</small></div></div></>}
  <OpsQueue queue={queue} filters={filters} busy={queueBusy} disabled={locked||editing} error={queueError} recent={recent} onFilter={change=>setFilters(current=>({...current,...change,offset:change.offset??0}))} onOpen={loadSeller} onRetry={()=>setRefresh(x=>x+1)}/>
  <details className="ops-method ops-dataset-boundary"><summary>ที่มาของภาพย้อนหลังและสิ่งที่ยังไม่รู้</summary><p>ใช้วันอนุมัติและวันส่งมอบใน Dataset เพื่อจำลองรายการที่ยังไม่ส่งมอบ ณ snapshot ไม่ใช่สถานะร้านค้าปัจจุบัน Dataset ไม่มีประวัติยกเลิกและการแพ็กครบทุกเหตุการณ์</p><p>สต็อก ยอดจอง จำนวนคน ต้นทุน และเวลาทำงานจริงยังต้องกรอกหรือใช้สมมติฐาน ไม่ดึงข้อมูลจากบริการภายนอก</p></details>
 </>}
 {view==='saved'&&<><div className="ops-page-heading"><div><span className="ops-eyebrow">LOCAL SCENARIOS</span><h1>แผนที่บันทึกในเครื่อง</h1><p>เปิดแผนและผลคำนวณเดิม หรือเก็บผลหน้างานไว้เทียบภายหลัง</p></div><button className="secondary" disabled={locked||editing} onClick={createNew}>สร้างแผนใหม่</button></div>{!saved.length?<p className="ops-empty">ยังไม่มีแผนที่บันทึก เริ่มจากร้านค้าในคิวหรือทดลองข้อมูลที่กรอกเอง</p>:<div className="ops-table-scroll"><table><thead><tr><th>ชื่อแผน</th><th>บันทึกเมื่อ</th><th>ออเดอร์ / ชิ้น</th><th>เปิด</th></tr></thead><tbody>{saved.map(c=><tr key={c.id}><td><strong>{c.title}</strong><small>{c.seller_id?.slice(0,12)??'แผนกรอกเอง'}</small></td><td>{dateTime(c.created_at)}</td><td>{c.summary.orders} งาน / {c.summary.units} ชิ้น</td><td><button className="ops-row-action" disabled={locked||editing} onClick={()=>openCase(c.id)}>เปิดแผน<ArrowRight size={16}/></button></td></tr>)}</tbody></table></div>}</>}
 {(view==='workspace'||view==='lab')&&(loading?<div className="ops-loading" role="status"><LoaderCircle className="spin"/>กำลังเปิดแผนและคำนวณข้อมูลในเครื่อง</div>:!scenario?<div className="ops-empty"><p>เลือกร้านจากคิว หรือสร้างแผนที่กรอกเอง</p><button className="primary" onClick={createNew}>สร้างแผนทดลอง</button></div>:<>
 <div className="ops-page-heading"><div><button className="ops-back" disabled={locked||editing} onClick={()=>setView('queue')}><ArrowLeft size={15}/>กลับคิวร้าน</button><h1>{view==='lab'?'ทดลองสินค้าและทีมงาน':'แผนเตรียมสินค้า'}{profile?` · ${profile.city}, ${profile.state}`:''}</h1><p>{profile?`Seller ID ${profile.seller_id}`:'แผนที่กรอกเองหรือข้อมูลตัวอย่าง ไม่ใช่คำสั่งซื้อใหม่จาก Dataset'}</p></div><div className="ops-heading-actions"><button className="secondary" disabled={locked||editing} onClick={createNew}>แผนใหม่</button><button className="secondary" disabled={locked||editing} onClick={loadExample}><Play size={16}/>ตัวอย่างสมมติ</button>{view==='lab'&&<button className="text-button" disabled={locked||editing} onClick={restoreDraft}>เปิดร่างล่าสุด</button>}</div></div>
 <div className={`ops-data-context ${scenario.source==='illustrative'||scenario.assumptions?'illustrative':''}`}><span>{scenario.source==='illustrative'?'ตัวอย่างสมมติทั้งหมด':scenario.source==='dataset_replay'?`ภาพข้อมูลย้อนหลัง ${dateTime(scenario.source_as_of)} · การเตรียมสินค้าต้องยืนยันกับร้าน`:'ข้อมูลที่กรอกเอง'}</span><span>ค่าการเงินเป็นสมมติฐาน • กำหนดส่งมอบให้ขนส่ง</span></div>
 {profile&&<div className="ops-history-context"><span>คะแนนประวัติ {profile.historical_risk_score===null?'ไม่มีข้อมูล':`${number(profile.historical_risk_score*100,1)} / 100`}</span><details><summary>บริบทโมเดลและยอดคาดการณ์</summary><p>คะแนนประวัติหมายถึงการมีอย่างน้อยหนึ่งงานส่งมอบช้าใน 4 วัน ไม่เปลี่ยนตามสต็อก/คนที่กรอกในแผนนี้</p><p>พยากรณ์แคมเปญ {number(profile.forecast_orders??0,1)} ออเดอร์ / {number(profile.forecast_units??0,1)} ชิ้น แยกจากรายการรับแล้วด้านล่าง ความคลาดเคลื่อนยอด Black Friday 83.04% จึงต้องทบทวนก่อนใช้วางสินค้า</p></details></div>}
 <AssumptionPanel profile={profile} scenario={scenario} disabled={locked||editing} onApply={applyAssumption}/>
 <ScenarioSettings scenario={scenario} edit={edit} disabled={locked||editing}/>
 {view==='lab'&&<div className="ops-mode-switch" role="group" aria-label="รูปแบบกรอกออเดอร์"><button className={scenario.mode==='detailed'?'selected':''} disabled={locked||editing} onClick={()=>modeChange('detailed')}>แจกแจงรายออเดอร์</button><button className={scenario.mode==='aggregate'?'selected':''} disabled={locked||editing} onClick={()=>modeChange('aggregate')}>กรอกยอดรวม</button><small>สลับรูปแบบเป็นแผนทดลองใหม่ คืนค่าเดิมได้</small></div>}
 <PlanSummary result={result} dirty={dirty||editing} scenario={scenario}/><ReadinessResult result={result} dirty={dirty||editing}/>
 <div className="ops-workspace-grid"><div className="ops-working-surface"><div className="ops-panel-tabs" role="group" aria-label="ส่วนของแผนร้าน">{([{id:'orders',label:'ออเดอร์',icon:ClipboardList},{id:'inventory',label:'สินค้าและสต็อก',icon:Package},{id:'team',label:'ทีมและเวลา',icon:Users},{id:'finance',label:'สมมติฐานการเงิน',icon:SlidersHorizontal},{id:'observations',label:'ผลหน้างาน',icon:FolderClock}] as const).map(t=><button disabled={locked||(editing&&panel!==t.id)} aria-pressed={panel===t.id} className={panel===t.id?'active':''} key={t.id} onClick={()=>setPanel(t.id)}><t.icon size={16}/>{t.label}</button>)}</div>
 {panel==='orders'&&(scenario.mode==='detailed'?<OrderQueue scenario={scenario} edit={edit} disabled={locked||editing} result={dirty?null:result}/>:<AggregateEditor scenario={scenario} edit={edit} disabled={locked||editing}/>)}
 {panel==='inventory'&&<InventoryEditor scenario={scenario} edit={edit} disabled={locked} onEditingChange={active=>setEditingPanel(active?'inventory':null)}/>}
 {panel==='team'&&<TeamPlanner scenario={scenario} edit={edit} disabled={locked} onEditingChange={active=>setEditingPanel(active?'team':null)}/>}
 {panel==='finance'&&<FinanceEditor scenario={scenario} edit={edit} disabled={locked} onEditingChange={active=>setEditingPanel(active?'finance':null)}/>}
 {panel==='observations'&&<ObservationPanel caseId={caseId} scenario={scenario}/>}
 </div><ImpactBreakdown result={result} dirty={dirty||editing}/></div>
 <div className="ops-plan-actions"><div className="ops-inline-actions"><button className="secondary" disabled={locked||editing||!baselineScenario} onClick={reset}>คืนค่าเดิม</button><button className="text-button" disabled={locked||editing||dirty||!result} onClick={setAsBaseline}>ตั้งเป็นแผนฐาน</button></div><div className="ops-inline-actions"><button className="secondary" disabled={locked||editing||dirty||!result} onClick={save}><Save size={16}/>{caseId?'บันทึกเป็นฉบับใหม่':'บันทึกแผน'}</button><button className="primary" disabled={locked||editing} onClick={calculate}>{busy?<LoaderCircle className="spin" size={17}/>:<SlidersHorizontal size={17}/>}ประเมินแผน</button></div></div>
 {compared&&<PlanComparison baseline={baseline} result={result} dirty={dirty||editing}/>}
 <details className="ops-method"><summary>สมมติฐานเวลาและวิธีจัดคิว</summary>{result?.warnings.map(w=><p key={w}>{w}</p>)}<p>ผลจำลองใช้เขตเวลา {scenario.timezone} เวลาแบบ Dataset เดิมไม่มีเขตเวลากำกับครบ จึงให้เจ้าหน้าที่ยืนยันก่อนใช้งานจริง</p></details>
 </>)}
 </main><footer className="ops-footer"><span>Olist Operations · Dataset และข้อมูลในเครื่อง</span><span>BRL / R$ · วิเคราะห์จากข้อมูลในเครื่อง</span></footer></div>
}
