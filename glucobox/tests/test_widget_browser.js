// Optional development check: node tests/test_widget_browser.js (requires Playwright and Chromium).
const {chromium}=require("playwright"),fs=require("fs"),assert=require("node:assert/strict");
const path="phonebox/glucobox/";
(async()=>{
 const browser=await chromium.launch({...(process.env.CHROMIUM?{executablePath:process.env.CHROMIUM}:{}),headless:true,args:["--no-sandbox"]});
 try {
  const page=await browser.newPage({viewport:{width:400,height:250}});
  const failures=[];page.on("pageerror",e=>failures.push(e.message));
  const html=fs.readFileSync(path+"glucose.html","utf8"),css=fs.readFileSync(path+"glucose.css","utf8"),js=fs.readFileSync(path+"glucose.js","utf8");
  await page.setContent('<style>'+css+'</style>'+html+'<script>window.handlers={};window.phonebox={lang:"fr",options:{},on:(k,f)=>handlers[k]=f};</script><script>'+js+'</script>');
  await page.evaluate(()=>{
   const now=Date.now()-60000,history=Array.from({length:36},(_,i)=>({mgdl:Math.round(135+35*Math.sin(i/5)),timestamp:now-(35-i)*300000,trend:"Flat"}));
   window.sample={"glucobox.live":{data:{schema:1,demo:false,status:"ok",provider:"dexcom",latest:history.at(-1),delta:6,history}}};
   handlers.push(sample);
  });
  for(const [w,h,layout] of [[160,105,"compact"],[150,220,"standard"],[220,155,"standard"],[260,205,"standard"],[320,240,"standard"],[380,190,"standard"],[400,250,"extended"],[768,350,"extended"],[1024,450,"extended"]]){
    await page.setViewportSize({width:w,height:h});
    await page.waitForTimeout(100);
    const metrics=await page.evaluate(()=>{
      const r=document.querySelector("#widget").getBoundingClientRect(),els=[...document.querySelectorAll("header,.reading,.meta,#status,.chart-header,.plot")].filter(e=>e.getClientRects().length);
      return {layout:document.querySelector("#widget").dataset.layout,clipped:els.filter(e=>{const b=e.getBoundingClientRect();return b.right>r.right+.5||b.bottom>r.bottom+.5||e.scrollWidth>e.clientWidth+1;}).map(e=>e.className||e.id),graphHeight:document.querySelector("#graph").getBoundingClientRect().height};
    });
    console.log(w,h,metrics);
    // Dense tiles may intentionally fall back to compact.
    assert(layout===metrics.layout || (layout==="standard"&&metrics.layout==="compact"));
    assert.deepEqual(metrics.clipped,[]);
    if(metrics.layout!=="compact")assert(metrics.graphHeight>=24);
  }
  await page.evaluate(()=>{phonebox.options={layout:"compact",unit:"mmol",textScale:130};handlers.options();});
  await page.setViewportSize({width:160,height:105});await page.waitForTimeout(100);
  assert.equal(await page.locator("#chartPanel").isVisible(),false);
  assert.deepEqual(failures,[]);
  console.log("Chromium layout checks passed");
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exit(1)});
