import {defineConfig} from '@playwright/test'
// The same journeys support both offline SQLite and remote Supabase reads.
export default defineConfig({testDir:'./e2e',fullyParallel:false,workers:1,timeout:60000,expect:{timeout:20000},use:{baseURL:'http://127.0.0.1:8000',headless:true,viewport:{width:1440,height:1060},screenshot:'only-on-failure',trace:'retain-on-failure'},reporter:[['list'],['html',{open:'never',outputFolder:'playwright-report'}],['json',{outputFile:'test-results/browser-results.json'}]]})
