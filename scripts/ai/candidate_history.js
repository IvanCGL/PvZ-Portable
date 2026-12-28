// Aggregate every observed site, across all plant types, before any proposal exists.
"use strict";
const Spatial=require("./spatial.js");
const {run,mechanics}=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
const s=Spatial.timeline(run,{mechanics})(run.frames.length-1);
const groups=new Map(), lost=new Set();
for(const event of new Set(s.history.flatMap(h=>h.events))){
  const key=JSON.stringify([event.type,event.sites.map(i=>[Math.floor(i/9),i%9])]);
  if(!groups.has(key))groups.set(key,[...JSON.parse(key),[],0,0]);
  const row=groups.get(key);
  if(event.kind==="loss"){
    if(lost.has(event.id))continue;
    lost.add(event.id);
    row[2].push([event.stage,event.step,event.source==="压扁，来源未知"?"压":"离"]);
  }else if(event.kind==="damage"){
    row[3]++;
    row[4]+=event.hp;
  }
}
process.stdout.write(JSON.stringify({
  occupied:Array.from({length:6},(_,i)=>s.history.slice(i*9,i*9+9).map(h=>h.ticks)),
  changes:[...groups.values()]
}));
