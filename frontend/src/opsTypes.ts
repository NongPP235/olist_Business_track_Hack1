export type OpsAssumptions={key:string;label:string;description:string;history_cutoff:string;lookback_days:number;horizon_days:number;reservation_note:string;finance_note:string;overdue_orders:number;user_modified:boolean;product_basis:Record<string,Record<string,number|string|null>>}
export type OpsProduct = {
 product_id:string; name:string; price:number; variable_cost:number|null;
 weight_g:number|null; volume_cm3:number|null; size_group:string;
 minutes_low:number; minutes_mode:number; minutes_high:number; people_per_unit:number;
 on_hand:number|null; reserved_other:number|null; reserved_for_plan:number|null;
 inbound:{quantity:number;available_at:string|null}[];
 time_source:'estimated'|'user';stock_source:'unknown'|'assumed'|'confirmed';
}
export type OpsOrder = {order_id:string;destination_state?:string|null;deadline:string;ready_at:string|null;status:'pending'|'ready'|'shipped';lines:{product_id:string;quantity:number;prepared:number;unit_price:number|null}[]}
export type OpsTeam = {workers:number|null;hours_per_day:number;days:number;utilization:number;wage_per_hour:number|null;employer_addon_pct:number|null;overhead_minutes:number;source:'estimated'|'user';shifts:{start:string;end:string}[]}
export type OpsFinance = {lost_sales_pct:number|null;margin_pct:number|null;handling_per_late:number|null;expedite_per_late:number|null;penalty_per_late:number|null;refund_fee_per_lost:number|null;extra_labor_minutes_per_late:number|null;commission_pct:number|null}
export type OpsScenario = {title:string;seller_id:string|null;source:'dataset_replay'|'manual'|'illustrative';source_as_of:string|null;start_at:string;timezone:string;mode:'detailed'|'aggregate';products:OpsProduct[];orders:OpsOrder[];aggregate_quantities:Record<string,number>;aggregate_order_count:number;common_deadline:string|null;team:OpsTeam;finance:OpsFinance;seed:number;simulations:number;assumptions?:OpsAssumptions|null}
export type OpsOrderResult = {order_id:string;deadline:string;required_units:number;stock_unknown:boolean;shortage_units:number|null;allocations:{product_id:string;quantity:number;prepared:number;required:number;allocated:number|null;shortage:number|null}[];person_minutes:number;finish_at:string|null;base_late:boolean|null;conditional_time_late:boolean;risk_fraction:number|null;reason:string;merchandise_brl:number}
export type OpsResult = {
 version:string;risk_type:string;calibrated:boolean;event_type:string;complete:boolean;missing_inputs:string[];
 summary:{orders:number;units:number;person_minutes:number;shortage_units:number|null;base_late_orders:number|null;expected_late_orders:number|null;batch_late_fraction:number|null;required_workers:number|null;extra_workers:number|null;paid_shift_hours_per_worker:number;paid_labor_brl:number|null;loaded_labor_brl:number|null;extra_staff_cost_brl:number|null};
 orders:OpsOrderResult[];batch:OpsOrderResult|null;products:{product_id:string;required:number;allocated:number;shortage:number;unknown:boolean}[];
 finance:{merchandise_exposure_brl:number|null;lost_orders:number|null;lost_sales_brl:number|null;lost_contribution_brl:number|null;handling_brl:number|null;expedite_brl:number|null;penalty_brl:number|null;refund_fees_brl:number|null;extra_labor_brl:number|null;seller_loss_brl:number|null;known_components_brl:number;platform_commission_brl:number|null;scope:string};
 wage_reference:{hourly:number;monthly:number;source:string}|null;simulations:number;seed:number;warnings:string[];
}
export type OpsProfile = {seller_id:string;city:string;state:string;scenario:OpsScenario;assumption_options?:{key:string;label:string;description:string;scenario:OpsScenario}[];default_assumption?:string;historical_risk_score:number|null;forecast_orders:number|null;forecast_units:number|null;team_basis:string;notes:string[];source_note:string;wage_references:Record<string,{hourly:number;monthly:number;source:string}>}
export type QueuePreset='trend'|'tight'|'ready'
export type QueueDeadline='all'|'not_overdue'|'overdue'
export type QueueFilters={query:string;state:string;status:'all'|'missing'|'saved';deadline:QueueDeadline;preset:QueuePreset;offset:number}
export type QueuePlan={complete:boolean;orders:number;units:number;base_late_orders:number|null;expected_late_orders:number|null;shortage_units:number|null;extra_workers:number|null;workers:number|null;upcoming_base_late_orders:number|null;unconfirmed_stock:boolean;stock_basis:'assumed'|'unknown'}
export type OpsQueueRow = {seller_id:string;city:string;state:string;order_count:number;units:number;product_count:number;nearest_deadline:string|null;next_upcoming_deadline:string|null;overdue_orders:number;upcoming_orders:number;deadline_status:QueueDeadline;plan:QueuePlan|null;historical_risk_score:number|null;assumed_workers:number;stock_status:string;has_saved_plan:boolean;latest_plan:{id:string;title:string;created_at:string;complete:boolean;base_late_orders:number|null;shortage_units:number|null;orders:number}|null}
export type OpsQueueData = {as_of:string;summary:{catalog_sellers:number;sellers_with_open_observations:number;seller_orders:number;customer_orders:number;units:number};states:string[];total:number;items:OpsQueueRow[];limitations:string[];assumptions_available?:boolean;deadline_counts:Record<QueueDeadline,number>;deadline_scope:QueueDeadline;preset:{key:QueuePreset;label:string;description:string};projection_available:boolean}
export type OpsSaved = {id:string;title:string;seller_id:string|null;created_at:string;version:string;summary:OpsResult['summary']}
export type OpsObservation = {id:string;order_id:string;recorded_at:string;prep_minutes:number|null;handoff_at:string|null;note:string}
export const number=(v:number,d=0)=>new Intl.NumberFormat('th-TH',{maximumFractionDigits:d}).format(v)
export const cash=(v:number|null|undefined)=>v===null||v===undefined?'ยังไม่ทราบ':new Intl.NumberFormat('en-US',{style:'currency',currency:'BRL',maximumFractionDigits:2}).format(v)
export const percent=(v:number|null|undefined)=>v===null||v===undefined?'ยังประเมินไม่ครบ':`${number(v*100,1)}%`
export const dateTime=(v:string|null|undefined,zone='America/Sao_Paulo',includeYear=false)=>{
 if(!v)return 'ยังไม่ระบุ'
 const aware=/(Z|[+-]\d{2}:\d{2})$/.test(v)
 const date=new Date(aware?v:v+'Z')
 if(Number.isNaN(date.getTime()))return v
 return new Intl.DateTimeFormat('th-TH',{calendar:'gregory',timeZone:aware?zone:'UTC',day:'numeric',month:'short',year:includeYear?'numeric':undefined,hour:'2-digit',minute:'2-digit'}).format(date)
}
export const dateInput=(v:string|null|undefined)=>v?.slice(0,16)??''
export const clone=<T,>(v:T):T=>structuredClone(v)
export function newProduct(index:number):OpsProduct{
 return {product_id:`SKU-${index}`,name:`สินค้า ${index}`,price:0,variable_cost:null,weight_g:null,volume_cm3:null,size_group:'unknown',minutes_low:3,minutes_mode:6,minutes_high:10,people_per_unit:1,on_hand:null,reserved_other:null,reserved_for_plan:null,inbound:[],time_source:'estimated',stock_source:'unknown'}
}
export function blankScenario():OpsScenario{
 return {title:'แผนที่กรอกเอง',seller_id:null,source:'manual',source_as_of:null,start_at:'2017-11-24T09:00',timezone:'America/Sao_Paulo',mode:'detailed',products:[newProduct(1)],orders:[],aggregate_quantities:{},aggregate_order_count:0,common_deadline:'2017-11-24T17:00',team:{workers:1,hours_per_day:6,days:1,utilization:.75,wage_per_hour:4.26,employer_addon_pct:null,overhead_minutes:2,source:'estimated',shifts:[]},finance:{lost_sales_pct:null,margin_pct:null,handling_per_late:null,expedite_per_late:null,penalty_per_late:null,refund_fee_per_lost:null,extra_labor_minutes_per_late:null,commission_pct:null},seed:42,simulations:200}
}
export function requiredBySku(s:OpsScenario):Record<string,number>{
 if(s.mode==='aggregate')return s.aggregate_quantities
 const out:Record<string,number>={}
 for(const o of s.orders)if(o.status==='pending')for(const l of o.lines)out[l.product_id]=(out[l.product_id]??0)+l.quantity-l.prepared
 return out
}

export function destinationsBySku(s:OpsScenario){
 const out:Record<string,{states:string[];unknown:boolean}>={}
 if(s.mode==='aggregate')return out
 for(const order of s.orders)if(order.status==='pending')for(const line of order.lines){
  if(line.quantity<=line.prepared)continue
  const entry=out[line.product_id]??={states:[],unknown:false}
  const state=order.destination_state
  if(!state)entry.unknown=true
  else if(!entry.states.includes(state))entry.states.push(state)
 }
 for(const entry of Object.values(out))entry.states.sort()
 return out
}

export function productTitle(product:OpsScenario['products'][number]){
 const suffix=` · ${product.product_id.slice(0,8)}`
 return /^[a-f0-9]{32}$/i.test(product.product_id)&&product.name.endsWith(suffix)
  ?product.name.slice(0,-suffix.length):product.name
}
