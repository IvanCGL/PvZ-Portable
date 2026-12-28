// Reads only the public prefix sent by the offline runner.
"use strict";
const S=require("./spatial.js");
const {run,inputs,plans,at,options}=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
const s=S.timeline(run,inputs)(at);
const quotes=options.map(({targets},i)=>({id:i+1,items:targets.map(({type,row,col})=>{
  const x=S.evaluate(s,type,row,col);
  const shared=S.overlaps(s,x,plans);
  return {...S.compact(x),...(shared.length?{overlap:shared}:{})};
})}));
process.stdout.write(JSON.stringify(quotes));
