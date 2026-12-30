(() => {
  "use strict";
  const get = id => document.getElementById(id);
  const arrows = {DoubleUp:"↑↑",SingleUp:"↑",FortyFiveUp:"↗",Flat:"→",FortyFiveDown:"↘",SingleDown:"↓",DoubleDown:"↓↓"};
  const trendText = {DoubleUp:["Hausse rapide","Rapid rise"],SingleUp:["Hausse","Rising"],FortyFiveUp:["Hausse modérée","Slow rise"],Flat:["Stable","Steady"],FortyFiveDown:["Baisse modérée","Slow fall"],SingleDown:["Baisse","Falling"],DoubleDown:["Baisse rapide","Rapid fall"]};
  const ranges = [60,180,360,720,1440];
  const defaults = {bg:"#141a26",accent:"#70d6b1",low:"#ff8b89",high:"#ffd284"};
  let entries = {};
  const french = () => !(phonebox.lang || "").length || phonebox.lang.toLowerCase().startsWith("fr");
  const tr = (fr,en) => french()?fr:en;
  const valid = p => p && Number.isInteger(p.mgdl) && p.mgdl>=36 && p.mgdl<=600 && Number.isFinite(p.timestamp);
  const format = (n,mmol) => mmol?(n/18).toFixed(1):String(n);
  const hex = (v, fallback) => typeof v==="string" && /^#[0-9a-f]{6}$/i.test(v)?v:fallback;
  const number = (v,fallback,min,max) => (v!=="" && v!==null && ["number","string"].includes(typeof v) && Number.isFinite(Number(v)))?Math.max(min,Math.min(max,Number(v))):fallback;
  const luminance = color => {
    const rgb = color.slice(1).match(/../g).map(s=>parseInt(s,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
    return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2];
  };
  const safeColor = (color,bg,fg,ratio=4.5) => {
    const a=luminance(color), b=luminance(bg);
    return (Math.max(a,b)+.05)/(Math.min(a,b)+.05)>=ratio?color:fg;
  };
  function options() {
    const o=phonebox.options||{}, bg=hex(o.background,defaults.bg);
    const fg=luminance(bg)>.179?"#000000":"#ffffff", muted=safeColor(luminance(bg)>.179?"#46536a":"#aab8ca",bg,fg);
    const accent=safeColor(hex(o.accent,defaults.accent),bg,fg);
    const lowColor=safeColor(hex(o.lowColor,defaults.low),bg,fg), highColor=safeColor(hex(o.highColor,defaults.high),bg,fg);
    const low=number(o.low,70,36,599), high=number(o.high,180,37,600);
    const history=Number(o.history);
    return {demo:o.source==="glucobox.demo", mmol:o.unit==="mmol", layout:o.layout||"auto", scale:number(o.textScale,100,80,130)/100,
      provider:o.showProvider!==false, delta:o.showDelta!==false,time:o.showTime!==false,graph:o.showGraph!==false,
      thresholds:o.showThresholds!==false && low<high, low,high,validThresholds:low<high,
      history:ranges.includes(history)?history:180, bg,fg,muted,accent,lowColor,highColor};
  }
  function timeText(t) {
    return new Date(t).toLocaleTimeString(french()?"fr-FR":"en-GB",{hour:"2-digit",minute:"2-digit",hour12:false});
  }
  function colorAt(n,opt) {
    if(!opt.validThresholds)return opt.accent;
    return n<opt.low?opt.lowColor:n>opt.high?opt.highColor:opt.accent;
  }
  function historyPoints(data,opt) {
    const end=data.latest.timestamp, start=end-opt.history*60000, map=new Map();
    if(Array.isArray(data.history)){
      for(const p of data.history.slice(-2000))if(valid(p)&&p.timestamp>=start&&p.timestamp<=end)map.set(p.timestamp,p);
    }
    map.set(end,data.latest);
    return [...map.values()].sort((a,b)=>a.timestamp-b.timestamp);
  }
  function chart(points,opt) {
    const canvas=get("graph"), rect=canvas.getBoundingClientRect();
    if(rect.width<30||rect.height<24)return;
    const dpr=Math.min(window.devicePixelRatio||1,2), w=rect.width,h=rect.height;
    canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
    const c=canvas.getContext("2d");if(!c)return;
    c.scale(dpr,dpr);
    const values=points.map(p=>p.mgdl);
    if(opt.thresholds)values.push(opt.low,opt.high);
    const low=Math.max(0,Math.floor((Math.min(...values)-8)/10)*10), high=Math.ceil((Math.max(...values)+8)/10)*10;
    const end=points.at(-1).timestamp,start=end-opt.history*60000;
    const fs=Math.min(13,Math.max(9,Math.round(w/36))), left=w>=120?(opt.mmol?34:29):4,right=5,top=fs/2+3,bottom=h-(h>=42?fs+6:3);
    const pw=w-left-right,ph=bottom-top;
    if(pw<=5||ph<=5)return;
    const x=t=>left+pw*(t-start)/(end-start),y=n=>top+ph*(high-n)/(high-low);
    c.font=fs+"px system-ui";c.fillStyle=opt.muted;c.textBaseline="middle";
    if(left>4){
      c.textAlign="left";c.fillText(format(high,opt.mmol),0,top);c.fillText(format(low,opt.mmol),0,bottom);
    }
    c.save();
    c.beginPath();c.rect(left,top,pw,ph);c.clip();
    if(opt.thresholds){
      c.globalAlpha=.095;c.fillStyle=opt.accent;c.fillRect(left,y(opt.high),pw,y(opt.low)-y(opt.high));c.globalAlpha=1;
      for(const threshold of [opt.low,opt.high]){
        c.lineWidth=1;c.strokeStyle=colorAt(threshold===opt.low?threshold-1:threshold+1,opt);c.globalAlpha=.65;
        c.setLineDash([4,4]);c.beginPath();c.moveTo(left,y(threshold));c.lineTo(left+pw,y(threshold));c.stroke();
      }
      c.setLineDash([]);c.globalAlpha=1;
    }
    c.strokeStyle=opt.muted;c.lineWidth=1;c.globalAlpha=.25;
    c.beginPath();c.moveTo(left,top);c.lineTo(left,bottom);c.lineTo(left+pw,bottom);c.stroke();c.globalAlpha=1;
    c.strokeStyle=opt.accent;c.lineWidth=2;c.lineJoin="round";c.lineCap="round";
    c.beginPath();
    points.forEach((p,i)=>{
      if(!i||p.timestamp-points[i-1].timestamp>8*60000)c.moveTo(x(p.timestamp),y(p.mgdl));
      else c.lineTo(x(p.timestamp),y(p.mgdl));
    });
    c.stroke();
    if(points.length<=150)for(const p of points){c.beginPath();c.fillStyle=colorAt(p.mgdl,opt);c.arc(x(p.timestamp),y(p.mgdl),1.6,0,Math.PI*2);c.fill();}
    const last=points.at(-1);c.beginPath();c.fillStyle=colorAt(last.mgdl,opt);c.arc(x(last.timestamp),y(last.mgdl),3,0,Math.PI*2);c.fill();
    c.restore();
    if(h>=42&&w>=120){
      c.fillStyle=opt.muted;c.textAlign="left";c.fillText(timeText(start),left,h-fs/2-1);
      if(w>=230){c.textAlign="center";c.fillText(timeText((start+end)/2),left+pw/2,h-fs/2-1);}
      c.textAlign="right";c.fillText(timeText(end),w-1,h-fs/2-1);
    }
  }
  function render() {
    const opt=options(), root=get("widget"), rect=root.getBoundingClientRect(), style=root.style;
    const compact=opt.layout==="compact"||rect.height<125||rect.width<112;
    const extended=!compact && (opt.layout==="extended"||opt.layout==="auto") && rect.width>=360&&rect.height>=220;
    root.dataset.layout=compact?"compact":extended?"extended":"standard";
    for(const [key,value] of Object.entries({bg:opt.bg,fg:opt.fg,muted:opt.muted,accent:opt.accent,scale:opt.scale}))
      style.setProperty("--"+key,String(value));
    const record=entries[opt.demo?"glucobox.demo":"glucobox.live"], data=record?.data;
    const age=valid(data?.latest)?Date.now()-data.latest.timestamp:Infinity;
    const current=data?.schema===1 && data.demo===opt.demo && data.status==="ok" && valid(data.latest) && age>=-60000 && age<=720000;
    root.dataset.state=current?"current":"empty";
    style.setProperty("--reading",current?colorAt(data.latest.mgdl,opt):opt.fg);
    get("heading").textContent=tr("Glycémie","Glucose");
    get("demo").hidden=!opt.demo;
    get("demo").textContent=tr("DÉMO","DEMO");
    const provider=!opt.demo&&data?.schema===1&&data.demo===false?({"libre":"Libre (β)","dexcom":"Dexcom"}[data.provider]||""):"";
    get("provider").textContent=provider;get("provider").hidden=!provider||!opt.provider;
    get("unit").textContent=opt.mmol?"mmol/L":"mg/dL";
    get("value").textContent=current?format(data.latest.mgdl,opt.mmol):"—";
    const trend=current?trendText[data.latest.trend]:null;
    get("arrow").textContent=trend?arrows[data.latest.trend]:"";
    get("arrow").hidden=!trend;
    get("value").setAttribute("aria-label",current?format(data.latest.mgdl,opt.mmol)+" "+get("unit").textContent+(trend?", "+trend[french()?0:1]:""):tr("Donnée indisponible","Data unavailable"));
    let rangeText="";
    if(current&&opt.validThresholds)rangeText=data.latest.mgdl<opt.low?tr("Sous le seuil","Below threshold"):data.latest.mgdl>opt.high?tr("Au-dessus du seuil","Above threshold"):tr("Dans la plage","In range");
    get("range").textContent=rangeText;get("range").hidden=!rangeText;
    const delta=current&&opt.delta&&Number.isFinite(data.delta)&&Math.abs(data.delta)<=564?("Δ "+(data.delta>0?"+":"")+format(data.delta,opt.mmol)):"";
    get("delta").textContent=delta;get("delta").hidden=!delta;
    let status=tr("En attente de données","Waiting for data");
    if(current){
      status=tr("Il y a ","Age: ")+Math.max(0,Math.floor(age/60000))+" min";
      if(opt.time)status=timeText(data.latest.timestamp)+" · "+status;
    }else if(data?.schema===1&&data.demo===opt.demo&&data.status==="stopped")status=tr("Transmission arrêtée","Transmission stopped");
    else if(data?.schema===1&&data.demo===opt.demo&&data.status==="error")status=tr("Connexion indisponible","Connection unavailable");
    else if(record)status=tr("Données anciennes ou invalides","Stale or invalid data");
    get("status").textContent=status;
    const graphVisible=current&&opt.graph&&!compact;
    root.dataset.graph=graphVisible?"on":"off";
    get("chartPanel").hidden=!graphVisible;
    if(!graphVisible){get("graph").width=0;get("graph").height=0;return;}
    const points=historyPoints(data,opt), minutes=(points.at(-1).timestamp-points[0].timestamp)/60000;
    get("duration").textContent=tr("Historique","History")+" · "+opt.history/60+" h";
    const partial=minutes<opt.history-10;
    get("coverage").hidden=!partial||points.length<2;
    get("coverage").textContent=partial?(tr("Disponible : ","Available: ")+Math.floor(minutes/60)+" h "+Math.floor(minutes%60)+" min"):"";
    get("plot").hidden=points.length<2;
    get("graphEmpty").hidden=points.length>=2;
    get("graphEmpty").textContent=tr("Historique insuffisant","Not enough history");
    get("graph").hidden=points.length<2;
    get("graph").setAttribute("aria-label",tr("Historique glycémique, ","Glucose history, ")+opt.history/60+" h"+(partial?", "+get("coverage").textContent:""));
    if(points.length>=2){
      // A dense tile must never sacrifice the reading or status for the graph.
      if(get("plot").getBoundingClientRect().height<24){
        root.dataset.layout="compact";
        root.dataset.graph="off";
        get("chartPanel").hidden=true;
        get("graph").width=0;get("graph").height=0;
      }else chart(points,opt);
    }else{get("graph").width=0;get("graph").height=0;}
  }
  phonebox.on("push", e=>{entries=e||{};render();});
  phonebox.on("options",render);
  phonebox.on("lang",render);
  if(typeof ResizeObserver!=="undefined")new ResizeObserver(render).observe(document.body);
  setInterval(render,15000);
  render();
})();
