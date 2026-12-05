import {test,expect} from '@playwright/test'
import fs from 'node:fs'
fs.mkdirSync('test-results',{recursive:true})

for(const view of ['overview','sellers','loss','design','simulation','models','graph']){
 test(`retired ${view} URL returns to Operations without loading legacy APIs`,async({page})=>{
  const legacyRequests:string[]=[]
  page.on('request',request=>{const path=new URL(request.url()).pathname;if(/^\/api\/(overview|sellers|loss|simulate|plan)(\/|$)/.test(path))legacyRequests.push(path)})
  await page.goto('/?view='+view)
  await expect(page).toHaveURL('http://127.0.0.1:8000/')
  await expect(page.getByRole('heading',{name:'ร้านที่ต้องดูแลก่อนกำหนดส่ง',exact:true})).toBeVisible()
  await expect(page.locator('.ops-queue-table tbody tr')).toHaveCount(20)
  await expect(page.locator('.shell,.sidebar,.seller-section,.loss-picker,.design-intro,.demo-guide,.simulation-layout')).toHaveCount(0)
  await expect(page.getByRole('link',{name:'เครื่องมือแคมเปญเดิม',exact:true})).toHaveCount(0)
  expect(legacyRequests).toEqual([])
 })
}

test('Operations is the only workspace and developer graph stays internal',async({page,request})=>{
 await page.goto('/')
 await expect(page).toHaveTitle('Olist Operations')
 await expect(page.locator('.ops-queue-table tbody tr')).toHaveCount(20)
 await expect(page.getByRole('navigation',{name:'เมนู Olist Operations'}).getByRole('button')).toHaveText(['ร้านที่ต้องดูแล','แผนรายร้าน','ทดลองแผน','แผนที่บันทึก'])
 await expect(page.locator('a[href*="view="]')).toHaveCount(0)
 await expect(page.getByRole('link',{name:'เครื่องมือแคมเปญเดิม',exact:true})).toHaveCount(0)
 await expect(page.locator('iframe')).toHaveCount(0)
 expect((await request.get('/graph/graph.html')).status()).toBe(404)
 await page.screenshot({path:'../artifacts/operations_only_desktop.png',animations:'disabled'})
})

test('retired campaign links keep the current workspace usable on mobile',async({page})=>{
 await page.setViewportSize({width:390,height:844})
 for(const view of ['overview','loss','design']){
  await page.goto('/?view='+view)
  await expect(page).toHaveURL('http://127.0.0.1:8000/')
  await expect(page.locator('.ops-queue-table tbody tr')).toHaveCount(20)
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy()
 }
 await page.screenshot({path:'../artifacts/operations_only_mobile.png',animations:'disabled'})
 await page.getByRole('button',{name:'ลองแผนตัวอย่าง',exact:true}).click()
 await expect(page.getByRole('heading',{name:'ทดลองสินค้าและทีมงาน',exact:true})).toBeVisible()
 await expect(page.locator('.ops-loss-total strong')).toHaveText('R$56.00')
})

test('Operations and API docs run locally with K2D and no external requests',async({page,context})=>{
 const external:string[]=[],errors:string[]=[],local=new Set<string>()
 page.on('pageerror',error=>errors.push(error.message))
 await context.route('**/*',route=>{
  const url=new URL(route.request().url())
  if(['http:','https:'].includes(url.protocol)&&url.origin!=='http://127.0.0.1:8000'){external.push(url.href);return route.abort()}
  local.add(url.href);return route.continue()
 })
 await page.goto('/')
 await expect(page.locator('.ops-queue-table tbody tr')).toHaveCount(20)
 await page.evaluate(()=>document.fonts.ready)
 expect(await page.locator('body').evaluate(el=>getComputedStyle(el).fontFamily)).toContain('K2D')
 await page.getByRole('button',{name:'ลองแผนตัวอย่าง',exact:true}).click()
 await expect(page.locator('.ops-loss-total strong')).toHaveText('R$56.00')
 await page.getByRole('button',{name:'สมมติฐานการเงิน',exact:true}).click()
 await expect(page.locator('.ops-finance-summary dd')).toHaveCount(8)
 await page.goto('/docs')
 await expect(page.locator('.swagger-ui .info .title')).toContainText('Olist Operations')
 expect(external).toEqual([]);expect(errors).toEqual([])
 fs.writeFileSync('test-results/local-only-audit.json',JSON.stringify({checked_at:new Date().toISOString(),external_http_requests:external,local_http_resources:[...local].sort(),page_errors:errors,coverage:['operations_queue','current_demo','finance_summary','local_k2d_fonts','swagger_api_docs'],result:'passed'},null,2))
})
