(() => {
  "use strict";
  const get = id => document.getElementById(id);
  const arrows = {DoubleUp:"↑↑",SingleUp:"↑",FortyFiveUp:"↗",Flat:"→",FortyFiveDown:"↘",SingleDown:"↓",DoubleDown:"↓↓"};
  let entries = {};
  const english = () => (phonebox.lang || "").toLowerCase().startsWith("en");
  const tr = (fr,en) => english()?en:fr;
  function valid(p) {
    return p && Number.isInteger(p.mgdl) && p.mgdl >= 36 && p.mgdl <= 600 && Number.isFinite(p.timestamp);
  }
  const format = (n,mmol) => mmol?(n/18).toFixed(1):String(n);
  function chart(points, mmol) {
    const canvas = get("graph"), rect = canvas.getBoundingClientRect();
    if (canvas.hidden || rect.width < 5 || rect.height < 6) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(rect.width*dpr); canvas.height=Math.round(rect.height*dpr);
    const ctx=canvas.getContext("2d"); ctx.scale(dpr,dpr);
    if(points.length<2) return;
    const low=Math.min(...points.map(p=>p.mgdl))-5, high=Math.max(...points.map(p=>p.mgdl))+5;
    const start=points[points.length-1].timestamp-180*60000, end=points[points.length-1].timestamp;
    const labelWidth=rect.width>90?28:0;
    if(labelWidth){ctx.font="9px system-ui";ctx.fillStyle="#a7b3c5";ctx.fillText(format(high,mmol),1,9);ctx.fillText(format(low,mmol),1,rect.height-2);}
    ctx.strokeStyle="#8bbfff"; ctx.lineWidth=2; ctx.lineJoin="round"; ctx.lineCap="round";
    ctx.beginPath();
    points.forEach((p,i)=>{
      const x=2+labelWidth+(rect.width-4-labelWidth)*(p.timestamp-start)/(end-start);
      const y=2+(rect.height-4)*(high-p.mgdl)/(high-low);
      if(i===0 || p.timestamp-points[i-1].timestamp>8*60000)ctx.moveTo(x,y);else ctx.lineTo(x,y);
    });
    ctx.stroke();
  }
  function render() {
    const opt=phonebox.options||{}, demo=opt.source==="glucobox.demo", mmol=opt.unit==="mmol";
    const record=entries[demo?"glucobox.demo":"glucobox.live"], data=record?.data;
    const age=data?.latest?Date.now()-data.latest.timestamp:Infinity;
    const current=data?.schema===1 && data.demo===demo && data.status==="ok" && valid(data.latest) && age>=-60000 && age<=720000;
    get("heading").textContent=tr("Glycémie","Glucose")+(!demo&&data?.provider==="libre"?" · Libre (β)":!demo&&data?.provider==="dexcom"?" · Dexcom":"");
    get("demo").hidden=!demo;
    get("unit").textContent=mmol?"mmol/L":"mg/dL";
    get("value").textContent=current?format(data.latest.mgdl,mmol):"—";
    get("arrow").textContent=current?(arrows[data.latest.trend]||""):"";
    let status=tr("Données indisponibles","Data unavailable");
    if (current) {
      status=tr("Il y a ","Age: ")+Math.max(0,Math.floor(age/60000))+" min";
      if(Number.isFinite(data.delta))status+=" · Δ "+(data.delta>0?"+":"")+format(data.delta,mmol);
    } else if(data?.status==="stopped")status=tr("Transmission arrêtée","Transmission stopped");
    else if(data?.status==="error")status=tr("Connexion indisponible","Connection unavailable");
    else if(record)status=tr("Données anciennes ou invalides","Stale or invalid data");
    get("status").textContent=status;
    get("graph").hidden=!current||opt.showGraph===false;
    if(current&&Array.isArray(data.history)){
      const points=data.history.filter(valid).filter(p=>p.timestamp<=data.latest.timestamp&&p.timestamp>=data.latest.timestamp-180*60000)
        .slice(-288).sort((a,b)=>a.timestamp-b.timestamp);
      chart(points, mmol);
    }
  }
  phonebox.on("push", e=>{entries=e||{};render();});
  phonebox.on("options",render);
  phonebox.on("lang",render);
  if(typeof ResizeObserver!=="undefined")new ResizeObserver(render).observe(document.body);
  setInterval(render,15000);
  render();
})();
