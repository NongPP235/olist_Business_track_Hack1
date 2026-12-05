/** Standalone, offline evidence figure. Does not add a website page or retrain models. */
import fs from 'node:fs'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {createRequire} from 'node:module'

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..')
const require=createRequire(path.join(root,'frontend/package.json'))
const {chromium}=require('@playwright/test')
const artifacts=path.join(root,'artifacts')
const out=path.join(root,'../outputs/olist-model-summary-20261204')
fs.mkdirSync(out,{recursive:true})
const json=name=>JSON.parse(fs.readFileSync(path.join(artifacts,name),'utf8'))
const csv=name=>{
 const [head,...lines]=fs.readFileSync(path.join(artifacts,name),'utf8').trim().split(/\r?\n/)
 const keys=head.split(',')
 return lines.map(line=>Object.fromEntries(line.split(',').map((v,i)=>[keys[i],v===''?null:Number.isFinite(Number(v))?Number(v):v])))
}
const card=json('model_card.json'),report=json('training_report.json')
const validation=csv('validation_metrics.csv'),test=csv('black_friday_metrics.csv')
const find=(rows,task,method)=>rows.find(x=>x.task===task&&x.method===method)
const vo=find(validation,'y_orders','baseline_28d'),vm=find(validation,'y_orders','hist_poisson')
const vu=find(validation,'y_units','baseline_28d'),vum=find(validation,'y_units','hist_poisson')
const vr=find(validation,'risk_any_late','history_volume'),vrm=find(validation,'risk_any_late','hist_classifier')
const to=find(test,'y_orders','selected'),tu=find(test,'y_units','selected'),tr=find(test,'risk_any_late','selected')
const pct=(v,d=2)=>(v*100).toFixed(d)+'%'
const num=v=>Math.round(v).toLocaleString('en-US')
const fixed=(v,d=3)=>v.toFixed(d)
if(card.features.length!==17||card.demand_selected.y_orders!=='baseline_28d'||card.demand_selected.y_units!=='baseline_28d'||card.risk_selected!=='history_volume')throw new Error('Model selection changed: revise the figure before rendering')
const latin=weight=>fs.readFileSync(path.join(root,`frontend/node_modules/@fontsource/ibm-plex-sans/files/ibm-plex-sans-latin-${weight}-normal.woff2`)).toString('base64')
const thai=weight=>fs.readFileSync(path.join(root,`frontend/node_modules/@fontsource/ibm-plex-sans-thai/files/ibm-plex-sans-thai-thai-${weight}-normal.woff2`)).toString('base64')
const fonts=[400,500,600,700].map(w=>`@font-face{font-family:Plex;src:url(data:font/woff2;base64,${latin(w)}) format('woff2');font-weight:${w}}@font-face{font-family:PlexThai;src:url(data:font/woff2;base64,${thai(w)}) format('woff2');font-weight:${w}}`).join('')
const featureGroups=[
 ['ยอดซื้อและกิจกรรมย้อนหลัง · 7 ตัว','orders_7 · orders_28 · orders_56<br>units_28 · units_56<br>active_days_28 · mean_units_28'],
 ['มูลค่า ค่าส่ง และระยะทาง · 3 ตัว','mean_gmv_28 · mean_freight_28<br>mean_distance_28 <span class="muted">(ระยะพิกัด ZIP ไม่ใช่เวลาขับรถ)</span>'],
 ['ประวัติส่งมอบให้ขนส่ง · 3 ตัว','closed_handoffs_56 · late_rate_smoothed<br>handoff_median_56'],
 ['อายุร้าน และตัวแทนงานค้าง · 2 ตัว','seller_age_days · open_28_proxy<br><span class="muted">งานที่ยังไม่พบการส่งมอบ ณ วันตัด ไม่ใช่สต็อกจริง</span>'],
 ['ฤดูกาลตามปฏิทิน · 2 ตัว','month · target_month<br><span class="muted">เดือน ณ วันประเมิน และเดือนเป้าหมาย</span>']
]
const section=(n,title,sub='')=>`<div class="section-title"><span>${n}</span><h2>${title}</h2>${sub?`<p>${sub}</p>`:''}</div>`
const html=`<!doctype html><html lang="th"><head><meta charset="utf-8"><title>Olist model evidence summary</title><style>
${fonts}
*{box-sizing:border-box}body{margin:0;background:#fff;color:#172338;font-family:Plex,PlexThai,sans-serif;font-size:23px;line-height:1.55}main{width:1600px;padding:48px 60px 38px;border-top:12px solid #1749b3}h1,h2,h3,p{margin:0}h1{font-size:47px;line-height:1.35;font-weight:600;letter-spacing:-.5px}h2{font-size:30px;font-weight:600}h3{font-size:25px;font-weight:600}.muted{color:#5a687c}.small{font-size:20px}.eyebrow{font-size:20px;color:#1749b3;letter-spacing:1.5px;font-weight:600}.header{display:flex;justify-content:space-between;align-items:start;gap:30px}.brand{background:#1749b3;color:#f9d44a;padding:16px 26px;font-size:31px;font-weight:700;white-space:nowrap;line-height:1.2}.brand small{display:block;font-size:15px;letter-spacing:1px;font-weight:400}.subtitle{margin-top:10px;color:#5a687c;font-size:22px}.decision{margin-top:25px;padding:17px 24px;background:#fff5cc;border-left:6px solid #f2c630;font-size:27px;font-weight:500}.decision small{display:block;font-size:21px;font-weight:400;color:#5a552e;margin-top:3px}.section{margin-top:27px}.section-title{display:flex;align-items:baseline;gap:14px;margin-bottom:13px;flex-wrap:wrap}.section-title>span{font-weight:600;font-size:22px;color:#1749b3}.section-title>p{font-size:20px;color:#5a687c}.data-line{background:#f1f5fb;padding:13px 20px;font-size:22px;display:flex;gap:24px;align-items:center}.data-line strong{color:#1749b3}.features{display:grid;grid-template-columns:1fr 1fr;gap:0 28px;margin-top:7px}.feature{padding:13px 0 12px;border-bottom:1px solid #d6deea}.feature h3{font-size:22px;margin-bottom:4px}.feature p{font-size:20px;line-height:1.5;overflow-wrap:anywhere}.feature:last-child{grid-column:1}.feature-note{grid-column:2;align-self:center;padding:12px 20px;background:#f1f5fb;font-size:20px}.feature-note strong{color:#1749b3}.models{display:grid;grid-template-columns:1fr 1fr;gap:24px}.model{padding:19px 22px;background:#f1f5fb;border-top:4px solid #1749b3}.model h3{color:#1749b3;font-size:27px}.model p{font-size:21px;margin-top:6px}.chip{display:inline-block;background:#f9d44a;color:#172338;font-size:18px;font-weight:600;padding:2px 9px;margin-right:8px}.method{font-size:27px;font-weight:600;margin-top:8px}.formula{font-size:20px;color:#405169;margin-top:8px;padding-top:8px;border-top:1px solid #d6deea}.outputs{margin-top:8px;padding-top:8px;border-top:1px solid #d6deea;font-size:21px}.outputs strong{color:#1749b3}.metrics{width:100%;border-collapse:collapse;font-size:21px;margin-top:13px}th{text-align:left;color:#5a687c;font-weight:500;font-size:20px;padding:8px 14px;background:#f1f5fb}td{padding:8px 14px;border-bottom:1px solid #d6deea}td:nth-child(3){font-weight:600;color:#1749b3}.selection-note{font-size:20px;color:#5a687c;margin-top:9px}.timeline{display:grid;grid-template-columns:1fr 1fr 1fr;gap:18px;margin-top:4px}.phase{padding:11px 17px;border-left:4px solid #a6b9dc;background:#f6f8fc}.phase:last-child{border-color:#f2c630;background:#fff9e5}.phase h3{font-size:24px;color:#1749b3}.phase p{font-size:20px;margin-top:2px}.partition{font-size:20px}.partition td,.partition th{padding:6px 14px}.partition td:nth-child(3){font-weight:400;color:inherit}.test-grid{display:grid;grid-template-columns:1fr 1fr;gap:24px}.test-panel{padding:17px 22px;background:#f1f5fb}.test-panel h3{font-size:25px;color:#1749b3}.big-metrics{display:flex;gap:48px;margin:9px 0}.big{font-size:42px;line-height:1.2;font-weight:600;color:#1749b3}.metric-label{font-size:19px;color:#5a687c}.bar-row{display:grid;grid-template-columns:105px 1fr 100px;gap:12px;align-items:center;font-size:21px;margin-top:8px}.track{height:21px;background:#dfe7f3}.bar{height:100%;background:#1749b3}.bar.expected{background:#f2c630}.test-panel .note{font-size:20px;margin-top:11px;color:#5a687c}.risk-detail{font-size:21px;margin-top:12px}.risk-detail b{font-size:28px;color:#1749b3}.risk-detail small{font-size:20px;color:#5a687c}.simulation{display:grid;grid-template-columns:1.06fr .9fr 1.2fr;gap:18px}.sim-input,.sim-engine,.sim-output{padding:17px 21px;background:#f1f5fb;min-width:0}.sim-engine{background:#fff5cc}.simulation h3{font-size:24px;color:#1749b3;margin-bottom:7px}.simulation p{font-size:21px}.simulation .small{font-size:19px;margin-top:6px}.sim-output p{margin-bottom:5px}.sim-output b{font-weight:600}.limit{margin-top:17px;padding:13px 20px;border-left:5px solid #d69a16;background:#fff9e5;font-size:20px}.limit strong{font-size:22px}.footer{border-top:1px solid #ccd6e5;margin-top:21px;padding-top:12px;font-size:17px;color:#5a687c}.footer div{margin-top:3px}.footer strong{color:#1749b3}.refit{font-size:19px;color:#5a687c;margin-top:7px}sup{font-size:65%}
</style></head><body><main id="poster">
<div class="header"><div><div class="eyebrow">MODEL EVIDENCE • LOCAL OLIST DATA</div><h1>ใช้โมเดลอะไร ทำนายอะไร<br>และผล Train / Test เป็นอย่างไร?</h1></div><div class="brand">olist.<small>OPERATIONS PROTOTYPE</small></div></div>
<p class="subtitle">สรุปจากโค้ดและผลรันที่บันทึกไว้ • ข้อมูลตัด ณ 17 พ.ย. 2017 • จัดทำ 4 ธ.ค. 2026</p>
<div class="decision">เทรน Gradient Boosting แล้ว → เลือกวิธีพื้นฐานที่ชนะบน Validation<small>โมเดลคาดการณ์ย้อนหลัง และตัวจำลองแผนร้าน เป็นคนละส่วนของระบบ</small></div>

<section class="section">${section('01','Feature input ที่ใช้เทรน ML','17 ตัวแปร • หน่วยข้อมูล = ร้าน × snapshot รายสัปดาห์')}
<div class="data-line"><strong>Olist 9 ตาราง</strong><span>99,441 ออเดอร์</span><span>3,095 ร้าน</span><span>32,951 สินค้า</span><span>สร้าง Feature จากข้อมูลก่อนวันตัด</span></div>
<div class="features">${featureGroups.map(([name,body])=>`<div class="feature"><h3>${name}</h3><p>${body}</p></div>`).join('')}<div class="feature-note"><strong>_7 / _28 / _56 = ช่วงย้อนหลังเป็นวัน</strong><br>Seller ID ใช้เชื่อมตาราง ไม่ป้อนเป็น Feature<br>ไม่ใช้รีวิว/สถานะ/ผลส่งมอบที่ยังไม่รู้ ณ วันตัด</div></div>
</section>

<section class="section">${section('02','โมเดลที่เทรน → วิธีที่เลือกใช้จริง → Output')}
<div class="models">
 <div class="model"><h3>A · คาดการณ์จำนวนออเดอร์และชิ้น</h3><p>เทรน: HistGradientBoostingRegressor (Poisson)<br>แยก 2 โมเดล: y_orders และ y_units</p><div class="method"><span class="chip">เลือกใช้</span>baseline_28d</div><div class="formula">Input ที่ใช้จริง: orders_28, units_28<br>คาดการณ์ 4 วัน = ยอดย้อนหลัง 28 วัน × 4 / 28</div><div class="outputs"><strong>Output:</strong> predicted_orders, predicted_units<br>จำนวนงาน/ชิ้นต่อร้านใน 4 วัน • SKU แบ่งตามสัดส่วนเดิม</div></div>
 <div class="model"><h3>B · จัดอันดับความเสี่ยงระดับร้าน</h3><p>เทรน: HistGradientBoostingClassifier<br>เป้าหมาย: มีงานส่งมอบให้ขนส่งช้า ≥ 1 งาน ใน 4 วัน</p><div class="method"><span class="chip">เลือกใช้</span>history_volume</div><div class="formula">Input ที่ใช้จริง: late_rate_smoothed, orders_28<br>คะแนน = 1 − (1 − อัตราช้าย้อนหลัง)<sup>ยอดคาดการณ์</sup></div><div class="outputs"><strong>Output:</strong> risk_score (0–1) ต่อร้าน<br>ใช้จัดลำดับตรวจร้าน • ยังไม่ยืนยันการสอบเทียบความน่าจะเป็น</div></div>
</div>
<table class="metrics"><thead><tr><th>ผล Validation / เกณฑ์เลือก</th><th>Gradient Boosting ที่เทรน</th><th>วิธีพื้นฐานที่เลือกใช้</th></tr></thead><tbody>
 <tr><td>จำนวนออเดอร์ · WAPE ↓</td><td>${pct(vm.WAPE)}</td><td>baseline_28d · ${pct(vo.WAPE)}</td></tr>
 <tr><td>จำนวนชิ้น · WAPE ↓</td><td>${pct(vum.WAPE)}</td><td>baseline_28d · ${pct(vu.WAPE)}</td></tr>
 <tr><td>ความเสี่ยง · PR-AUC (AP) ↑</td><td>${fixed(vrm.PR_AUC,4)}</td><td>history_volume · ${fixed(vr.PR_AUC,4)}</td></tr>
</tbody></table><p class="selection-note">เลือก Demand ด้วย WAPE ต่ำสุด; เลือก Risk ด้วย PR-AUC สูงสุด (ใช้ Brier ตัดสินเมื่อเสมอ) • ไม่มีการเลือกโมเดลด้วยผล Black Friday</p>
</section>

<section class="section">${section('03','Train / Validation / Test แบ่งตามเวลา','ไม่สุ่มปนอดีตกับอนาคต • ทำนายล่วงหน้า 7 วัน ครอบคลุม 4 วัน')}
<div class="timeline"><div class="phase"><h3>TRAIN</h3><p>Target จบภายใน 1 ก.ย. 2017<br>ฝึกจาก Label ที่ทราบแล้วเท่านั้น</p></div><div class="phase"><h3>VALIDATION</h3><p>Snapshot ตั้งแต่ 1 ก.ย. 2017<br>Target จบภายใน 17 พ.ย. 2017</p></div><div class="phase"><h3>TEST · BLACK FRIDAY</h3><p>24–27 พ.ย. 2017<br>วันออกคำทำนาย: 17 พ.ย. 2017</p></div></div>
<table class="metrics partition"><thead><tr><th>จำนวนแถวร้าน × snapshot</th><th>Train</th><th>Validation</th><th>Test</th></tr></thead><tbody><tr><td>Demand</td><td>${num(report.partitions.train_d)}</td><td>${num(report.partitions.val_d)}</td><td>${num(report.partitions.test_d)}</td></tr><tr><td>Risk</td><td>${num(report.partitions.train_r)}</td><td>${num(report.partitions.val_r)}</td><td>${num(report.partitions.test_r)}</td></tr></tbody></table>
<p class="refit">Refit โมเดล ML ด้วย Label ที่พร้อมก่อนวันทำนาย: Demand ${num(report.partitions.fit_d)} / Risk ${num(report.partitions.fit_r)} แถว • รายงานบันทึกคะแนน Validation/Test; ไม่ได้บันทึก Train-set score</p>
</section>

<section class="section">${section('04','ผล Test จริงของวิธีที่เลือก','Black Friday holdout • ผลดังกล่าวยังไม่พอให้สั่งสต็อก/จ้างคนอัตโนมัติ')}
<div class="test-grid"><div class="test-panel"><h3>Demand · คลาดเคลื่อนสูงช่วงแคมเปญ</h3><div class="big-metrics"><div><div class="big">${pct(to.WAPE)}</div><div class="metric-label">WAPE ออเดอร์ ↓</div></div><div><div class="big">${pct(tu.WAPE)}</div><div class="metric-label">WAPE จำนวนชิ้น ↓</div></div></div><div class="bar-row"><span>ทำนาย</span><div class="track"><div class="bar expected" style="width:${to.predicted_total/to.actual_total*100}%"></div></div><b>≈ ${num(to.predicted_total)}</b></div><div class="bar-row"><span>เกิดขึ้นจริง</span><div class="track"><div class="bar" style="width:100%"></div></div><b>${num(to.actual_total)}</b></div><p class="note">หน่วย: seller–order ของร้านที่มีประวัติ<br>WAPE คือความคลาดเคลื่อน ไม่ใช่ % Accuracy</p></div>
<div class="test-panel"><h3>Risk · ใช้ช่วยคัดร้านเข้าตรวจ</h3><div class="big-metrics"><div><div class="big">${fixed(tr.PR_AUC)}</div><div class="metric-label">PR-AUC (AP) ↑</div></div><div><div class="big">${fixed(tr.ROC_AUC)}</div><div class="metric-label">ROC-AUC ↑</div></div></div><div class="risk-detail">ในกลุ่มเสี่ยงสูงสุด 10% ร้านที่มีงานช้าจริง <b>${pct(tr.Precision_at_top10pct)}</b><br><small>เทียบสัดส่วนร้านที่มีงานช้ารวม ${pct(tr.prevalence)} • Brier ${fixed(tr.Brier,4)} ↓</small></div><p class="note">ประเมิน ${num(tr.rows)} ร้าน–ช่วงเวลา เฉพาะออเดอร์ร้านเดียวที่มี Label ครบ<br>วัดส่งมอบให้ขนส่งช้า ไม่ใช่ทุกกรณีถึงมือลูกค้าช้า</p></div></div>
</section>

<section class="section">${section('05','เปอร์เซ็นต์ความเสี่ยงใน “แผนร้าน” มาจากอะไร?','ส่วนนี้เป็นกฎและการจำลอง ไม่ได้เทรนด้วย Label สต็อกหรือเวลาแพ็กจริง')}
<div class="simulation"><div class="sim-input"><h3>INPUT</h3><p><b>Dataset:</b> ออเดอร์ จำนวน กำหนดส่งมอบ น้ำหนัก/ขนาดสินค้า</p><p class="small"><b>สมมติหรือกรอกเอง:</b> สต็อก ยอดจอง ทีม กะ เวลาแพ็ก ค่าแรง และอัตรากำไร</p><p class="small">ยอดจองประมาณจากแนวโน้ม 7/28 วัน<br>ไม่ใช่ยอดจองที่วัดได้จริง</p></div><div class="sim-engine"><h3>ENGINE →</h3><p>จัดสรรสต็อกตามกำหนดส่ง<br>จัดงานลงคนและกะ<br><b>Monte Carlo ปกติ 200 รอบ</b><br>สุ่มเวลาแพ็กแบบ Triangular</p><p class="small">แผนใหญ่อาจลดรอบจำลอง<br>เปรียบเทียบ 3 สถานการณ์:<br>ตามแนวโน้ม / ตึงตัว / เตรียมพร้อม</p></div><div class="sim-output"><h3>OUTPUT</h3><p><b>รายออเดอร์:</b> สัดส่วนจำลองส่งมอบช้า ของขาด และเวลาเสร็จ</p><p><b>รายร้าน:</b> ชิ้นที่ต้องเตรียม คนที่ต้องใช้ ค่าแรง และกำไรที่อาจเสียรวมค่าแก้ปัญหา</p><p class="small">ผลต่อค่าธรรมเนียมแพลตฟอร์มแสดงแยก<br>กำไรใช้สูตรจากสมมติฐาน ไม่ใช่โมเดลกำไร</p></div></div>
<div class="limit"><strong>อ่านผลให้ตรงความหมาย:</strong> สัดส่วนจากการจำลอง ≠ ความน่าจะเป็นที่ยืนยันกับหน้างานแล้ว • ผลจำลองยังไม่พิสูจน์กำไรที่กู้คืนได้จริง<br>มี Black Friday เพียงแคมเปญเดียว • ยังขาดสต็อก/เวลาแพ็ก/กำลังคนจริง จึงต้องจับเวลาและทดลองกับร้านก่อนใช้งานจริง</div>
</section>
<footer class="footer"><div><strong>แหล่งหลักฐานในโปรเจกต์:</strong> model_card.json · training_report.json · validation_metrics.csv · black_friday_metrics.csv · ml/predict.py · domain/operations.py</div><div>ผลเทรนที่บันทึกไว้ 2 ธ.ค. 2026 (เวลาไทย) • 56 Notebook checks ผ่าน เป็นการตรวจข้อมูล/ตรรกะ ไม่ใช่ Accuracy • รูปสรุปสำหรับนำเสนอ ไม่เพิ่มหน้าผลโมเดลในเว็บไซต์</div></footer>
</main></body></html>`
fs.writeFileSync(path.join(out,'model-summary.html'),html)
fs.writeFileSync(path.join(out,'model-summary-evidence.json'),JSON.stringify({prepared_on:'2026-12-04',model_card:card,partitions:report.partitions,training_recorded_at:report.trained_at,validation_metrics:validation,test_metrics:test,artifact_sources:['model_card.json','training_report.json','validation_metrics.csv','black_friday_metrics.csv','ml/predict.py','domain/operations.py'],notice:'Derived summary only; no model training or website changes.'},null,2))
const browser=await chromium.launch({headless:true})
try{
 const page=await browser.newPage({viewport:{width:1600,height:1300},deviceScaleFactor:2})
 const errors=[];page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/*',r=>r.abort())
 await page.setContent(html,{waitUntil:'load'})
 await page.evaluate(()=>document.fonts.ready)
 const audit=await page.evaluate(()=>{
  const poster=document.querySelector('#poster'),pr=poster.getBoundingClientRect()
  const outside=[...poster.querySelectorAll('*')].filter(el=>{const r=el.getBoundingClientRect();return r.width&&r.height&&(r.right>pr.right+1||r.left<pr.left-1)})
  return {width:pr.width,height:pr.height,overflowing_elements:outside.map(el=>({tag:el.tagName,text:el.textContent.slice(0,80)})),fonts:document.fonts.status,text:poster.innerText}
 })
 if(errors.length||audit.overflowing_elements.length)throw new Error(JSON.stringify({errors,...audit}))
 await page.locator('#poster').screenshot({path:path.join(out,'model-summary.png'),animations:'disabled'})
 fs.writeFileSync(path.join(out,'render-audit.json'),JSON.stringify({width:audit.width,height:audit.height,fonts:audit.fonts,overflowing_elements:audit.overflowing_elements,errors,external_requests:0,visible_text:audit.text},null,2))
 console.log(JSON.stringify({image:path.join(out,'model-summary.png'),width:audit.width*2,height:audit.height*2,errors,overflow:audit.overflowing_elements.length}))
}finally{await browser.close()}
