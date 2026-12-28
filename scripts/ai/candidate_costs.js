// Post-processing only. All quotes use the same confirmed snapshot, not previous targets.
"use strict";
const S=require("./spatial.js");
const {run,inputs,targets}=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
const state=S.timeline(run,inputs)(run.frames.length-1);

function cost({row,col,type,intent}){
  const origin=row*9+col;
  const positions=type==="cob_cannon"?[origin,origin+1]:[origin];
  if(type==="cob_cannon"&&col===8)return {state:["越界"],build:null,remove:null,at:[]};
  const at=positions.map(i=>[Math.floor(i/9),i%9]);
  const current=positions.map(i=>state.cells[i].map(p=>p.type));
  const existing=state.cells[origin].find(p=>p.type===type&&p.i===origin);
  const info={at,current};
  if(intent==="DEFER")return {...info,state:["暂缓，不计当前支出"],build:null,remove:null};
  if(["KEEP","REBUILD_IF_LOST","REMOVE"].includes(intent)){
    if(!existing)return {...info,state:["指定原点缺少该实体"],build:null,remove:null};
    if(intent==="REMOVE")return {...info,state:["拟铲除"],build:0,remove:existing.investment.sun,
      estimated:existing.investment.estimated,loss:[existing.role]};
    if(intent==="REBUILD_IF_LOST")return {...info,state:["条件未发生，未来费用未知"],build:null,remove:null};
    return {...info,state:["现有"],build:0,remove:0};
  }
  const x=S.evaluate(state,type,row,col);
  const q=S.compact(x);
  const reuse=(x.reused||[]).map(p=>p.type);
  if(existing&&intent==="REPLACE")return {...info,state:["同种替换，顺序未定"],build:null,remove:null};
  if(x.items)for(const i of positions){
    const base=state.cells[i].find(p=>p.layer==="base");
    if(base&&!x.removed.includes(base)&&!x.reused.includes(base))reuse.push(base.type);
  }
  return {...info,build:q.build,remove:q.remove,loss:q.loss,state:q.state,reuse,
          removed:x.removed?.map(p=>p.type),items:x.items};
}
process.stdout.write(JSON.stringify(targets.map(cost)));
