// Run via test_spatial.py, which supplies the same knowledge and offers as the web viewer.
"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const S=require("./spatial.js");
const inputs=JSON.parse(fs.readFileSync(0,"utf8"));
const run=JSON.parse(require("node:zlib").gunzipSync(
  fs.readFileSync(__dirname+"/diagnostics/pool_review_041.json.gz"))).runs[0];
const at=S.timeline(run,inputs);
const bill=(i,r,c,t="cob_cannon")=>S.evaluate(at(i),t,r,c);
const cell=(i,r,c)=>S.profile(at(i),r,c);
const suite={
  offers(){
    let checked=0;
    for(let j=0;j<run.frames.length-1;j++){
      const s=at(j);
      for(const [t,ids] of Object.entries(s.offer.plants)){
        for(const i of ids){
          const x=S.evaluate(s,t,Math.floor(i/9),i%9);
          assert.equal(x.status,"可直接执行");
          assert.equal(x.build,s.f.prices[t]??s.f.prices["imitater:"+t]);
          assert.equal(x.remove,0);
          checked++;
        }
      }
    }
    assert.equal(checked,113828);
  },
  examples(){
    for(const j of [347,707,967,1210,1445,716,942]){
      for(const [r,c,t] of [[2,5],[3,5],[2,7],[0,0],[1,1],[2,3,"peashooter"],[2,4,"peashooter"]]){
        const data=JSON.stringify(S.compact(bill(j,r,c,t)));
        console.log(j,Buffer.byteLength(data),data);
      }
    }
  },
  receipts(){
    let checked=0;
    for(const [i,f] of run.frames.entries()){
      const a=f.plant_action;
      if(!a)continue;
      const x=bill(i-1,a.row,a.col,a.seed.split(":").at(-1));
      assert.equal(x.status,"可直接执行","step "+i);
      assert.equal(x.build,a.cost_sun);
      assert.equal(x.remove,0);
      checked++;
    }
    assert.equal(checked,164);
    assert.equal(cell(14,4,0).plants[0].investment.source,"实付");
    assert.equal(cell(14,4,0).plants[0].investment.sun,50);
    assert.equal(bill(347,1,1).remove,100);
    assert.equal(bill(707,0,0).remove,600);
    assert.deepEqual(bill(707,0,0).loss,["约 −100 阳光/周期"]);
    assert.deepEqual(bill(707,1,1).loss,["约 −50 阳光/周期"]);
    assert.equal(bill(707,1,1,"twin_sunflower").remove,0);
    assert.equal(bill(707,1,1,"twin_sunflower").build,400);
  },
  layers(){
    assert.deepEqual([bill(347,2,5).build,bill(347,3,5).build,bill(347,2,7).build],[700,725,750]);
    const armor=bill(707,2,5);
    assert.deepEqual([armor.build,armor.remove,armor.reused.length],[700,125,2]);
    assert.equal(bill(716,2,5).status,"可直接执行");
    assert.equal(bill(942,2,5).build,850);
    assert.equal(bill(942,2,5).reused.length,1);
    assert.equal(bill(967,2,5).status,"已具备");
    const layered=bill(967,2,3,"peashooter");
    assert.deepEqual([layered.build,layered.remove,layered.removed.length],[100,600,1]);
    assert.equal(cell(967,2,3).plants.length,3);
    assert.equal(bill(707,3,1,"peashooter").build,100); // restored pad
    assert.equal(bill(347,3,1,"peashooter").build,125);
    assert.equal(bill(707,3,1,"peashooter").remove,300);
    assert.equal(bill(967,2,4,"peashooter").loss[0],"伞护原点失去 3，仍覆盖 13");
    assert.equal(bill(967,2,6,"peashooter").remove,950);
    assert.equal(bill(967,2,5,"peashooter").remove,950);
    const shifted=bill(967,2,6);
    assert.deepEqual([shifted.build,shifted.remove,shifted.removed.length],[975,950,1]);
    assert.equal(bill(967,2,8).status,"禁止");
    assert.equal(bill(967,2,7,"spikeweed").status,"禁止");
    assert.equal(bill(967,2,6,"pumpkin").status,"禁止");
    assert.equal(bill(967,1,7,"lily_pad").status,"禁止");
    assert.equal(bill(967,2,7,"unknown").build,null);
  },
  history(){
    const ends=[347,707,967,1210,1445];
    at(1445);
    assert.deepEqual(ends.map(i=>bill(i,2,5).threat.losses),[0,1,2,4,4]);
    assert.deepEqual(ends.map(i=>bill(i,2,5).build),[700,700,0,925,900]);
    assert.equal(bill(1445,3,5).threat.last.step,1421);
    assert.equal(bill(1445,2,5).threat.last.stage,3);
    assert.equal(bill(660,2,5).threat.losses,0);
    assert.equal(bill(661,2,5).threat.losses,1);
    assert.equal(bill(716,2,5).threat.losses,1);
    assert.equal(bill(1445,2,5).threat.hp,1260);
    assert.deepEqual(bill(1445,2,7).threat.ticks,[0,0]);
    const all=new Set(at(1445).history.flatMap(h=>h.events.filter(e=>e.kind==="loss")));
    assert.equal([...all].filter(e=>e.type==="cob_cannon").length,6);
    assert.ok([...all].every(e=>["cob_cannon","lily_pad","spikeweed","umbrella_leaf","pumpkin"].includes(e.type)));
    assert.ok(![...all].some(e=>run.shovels.some(d=>e.id===d.event.target_id)));
    const truncated={...run,frames:run.frames.slice(0,708).map(({research,...f})=>f),shovels:[]};
    const snap=S.timeline(truncated,inputs)(707);
    assert.deepEqual(S.evaluate(snap,"cob_cannon",2,5),bill(707,2,5));
    assert.equal(cell(707,2,5).threat.last.step,661);
  },
  degradation(){
    const partial={...run,frames:[run.frames[967]]};
    const s=S.timeline(partial,inputs)(0);
    assert.equal(S.evaluate(s,"peashooter",2,5).estimated,true);
    assert.equal(S.evaluate(s,"peashooter",2,5).remove,700);
    assert.equal(S.timeline({...run,sha256:"different"},inputs)(365).offer,null);
    assert.equal(S.timeline(run,{mechanics:inputs.mechanics})(365).offer,null);
    assert.equal(S.evaluate(S.timeline(run,{mechanics:inputs.mechanics})(365),"cob_cannon",2,5).status,"合法性未知");
    assert.equal(bill(12,4,0).status,"未知");
    assert.ok(bill(347,2,7).short>0);
    assert.ok(bill(365,0,8,"peashooter").missing.includes("peashooter"));
    assert.throws(()=>S.timeline({...run,frames:[run.frames[0],run.frames[2]]},inputs)(1));
  }
};
suite[process.argv[2]]();
