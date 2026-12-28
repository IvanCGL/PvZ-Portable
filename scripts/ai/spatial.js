// Pure offline analysis of consecutive pool-review-v1 frames. No Observer fields.
"use strict";
const Spatial = (() => {
  const bands = ["Low","Low","Low","Medium","Medium","Medium","High","High","High"];
  const transient = new Set(("cherry_bomb potato_mine squash doom_shroom jalapeno ice_shroom "+
    "tangle_kelp coffee_bean hypno_shroom blover grave_buster imitater").split(" "));
  const roles = {
    lily_pad:"水上承托", flower_pot:"承托", pumpkin:"护甲", wall_nut:"阻挡", tall_nut:"高阻挡",
    umbrella_leaf:"邻格保护", winter_melon:"范围输出、减速", melon_pult:"范围输出",
    snow_pea:"同行输出、减速", cob_cannon:"定点范围炮击", cattail:"跨行输出、防空",
    kernel_pult:"投射、黄油控制", threepeater:"跨行输出", starfruit:"多向输出",
    split_pea:"前后输出", cactus:"射击、防空", spikeweed:"地面伤害", spikerock:"地面伤害",
    gloom_shroom:"近身范围输出", sun_shroom:"周期产阳", magnet_shroom:"吸取金属",
    gold_magnet:"收集钱币", marigold:"产生钱币", garlic:"改变行进路线", torchwood:"豌豆点燃",
    plantern:"照明", chomper:"吞食", fume_shroom:"穿透输出", imitater:"变形中"
  };
  const sum = list => list.includes(null) ? null : list.reduce((a,b)=>a+b,0);
  const cellsOf = (k,i,t) => t==="cob_cannon" ? k.offsets.map(([r,c])=>i+9*r+c) : [i];
  const keyOf = (r,c) => 9*r+c;
  const valid = (r,c) => Number.isInteger(r)&&r>=0&&r<6&&Number.isInteger(c)&&c>=0&&c<9;
  const unique = list => [...new Set(list)];
  const active = p => p.working!==false && !p.asleep;
  const functionOf = (k,p) => {
    if(!active(p)) return p.asleep?"沉睡":"未启用";
    if(k.yields[p.type]) return "约"+k.yields[p.type]+" 阳光/周期";
    return roles[p.type] || (transient.has(p.type)?"一次性效果":k.plants[p.type]?"攻击":"功能未知");
  };

  // A receipt follows the entity, including ID changes during imitation and upgrades.
  function investment(k,p,f,prev,restored) {
    const receipt = f.plant_action;
    if(restored===p.id) return {sun:0,source:"铲后恢复",parts:[]};
    if(p.imitated && prev){
      const copy=prev.cells[p.i].find(q=>q.type==="imitater"&&q.imitates===p.type);
      if(copy) return copy.investment;
    }
    const type=p.imitates||p.type;
    if(!k.plants[type]) return {sun:null,source:"未知",parts:[]};
    const [base,need]=k.plants[type];
    const actual=receipt?.plant_id===p.id && Number.isFinite(receipt.cost_sun);
    const parts=[];
    let exact=actual;
    if(need){
      for(const i of cellsOf(k,p.i,type)){
        const parent=prev?.cells[i]?.find(q=>q.type===need);
        if(!parent || parent.investment.estimated) exact=false;
        parts.push({id:parent?.id,type:need,sun:parent ? parent.investment.sun : k.plants[need][0]});
      }
    }
    parts.push({id:p.id,type,sun:actual?receipt.cost_sun:base});
    return {sun:sum(parts.map(x=>x.sun)),source:exact?"实付":"估算（缺项按基价）",estimated:!exact,parts};
  }

  function advance(k,terrain,f,prev,dig,offer,prior) {
    const entities=new Map(), cells=Array.from({length:54},()=>[]);
    for(const [r,c,layer,type,hp,id] of f.plants){
      const i=keyOf(r,c);
      if(!entities.has(id)){
        const p={r,c,i,layer,type,hp,id,...f.plant_state?.[id],sites:[]};
        p.investment=prev?.entities.get(id)?.investment || investment(k,p,f,prev,dig?.restored_lily_pad_id);
        p.role=functionOf(k,p);
        entities.set(id,p);
      }
      const p=entities.get(id);
      p.sites.push(i);
      cells[i].push(p);
    }
    const events=[];
    if(prev){
      const consumed=new Set();
      // The upgrade can itself disappear before the observation at the end of the step.
      const planted=f.confirmed[0];
      if(planted.type==="plant"){
        const type=planted.seed.split(":").at(-1),need=k.plants[type]?.[1];
        if(need) for(const j of cellsOf(k,keyOf(planted.row,planted.col),type)){
          const parent=prev.cells[j].find(p=>p.type===need);
          if(parent) consumed.add(parent.id);
        }
      }
      for(const p of prev.entities.values()){
        const next=entities.get(p.id);
        const event={id:p.id,type:p.type,sites:p.sites,stage:prev.f.stage,tick:f.tick,step:f.revision};
        if(next){
          if(next.hp<p.hp) events.push({...event,kind:"damage",hp:p.hp-next.hp});
        }else if(p.id!==dig?.target_id && !consumed.has(p.id) && !transient.has(p.type)){
          if(f.held?.some(x=>x.id===p.id)||f.detached?.some(x=>x.id===p.id)) continue;
          const squished=f.residues?.some(x=>x.id===p.id);
          events.push({...event,kind:"loss",source:squished?"压扁，来源未知":"原因未知"});
        }
      }
    }
    const history=cells.map((_,i)=>{
      const old=prev?.history[i];
      const occupied=prev?.cells[i].length ? f.tick-prev.f.tick : 0;
      const changes=events.filter(e=>e.sites.includes(i));
      return {ticks:(old?.ticks||0)+occupied,events:changes.length?[...(old?.events||[]),...changes]:old?.events||[]};
    });
    return {k,terrain,f,prior,offer,entities,cells,history};
  }

  function timeline(run,inputs,prior=bands){
    const snapshots=[];
    const shovels=new Map((run.shovels||[]).map(s=>[s.after_frame,s.event]));
    const offers=inputs.sha256 && run.sha256===inputs.sha256 ? inputs.offers : null;
    return index=>{
      if(!Number.isInteger(index)||index<0||index>=run.frames.length) throw RangeError("frame");
      while(snapshots.length<=index){
        const j=snapshots.length,f=run.frames[j],prev=snapshots[j-1],o=offers?.[j];
        if(prev && (f.tick<prev.f.tick || f.revision!==prev.f.revision+1 ||
           f.confirmed?.length!==1 || (f.confirmed[0].type==="shovel"&&!shovels.has(j))))
          throw Error("Need consecutive confirmed frames and shovel receipts");
        const offer=o?.tick===f.tick && o.revision===f.revision ? o : null;
        snapshots.push(advance(inputs.mechanics,run.terrain,f,prev,shovels.get(j),offer,prior));
      }
      return snapshots[index];
    };
  }

  function threat(s,sites){
    const events=unique(sites.flatMap(i=>s.history[i].events)).sort((a,b)=>a.step-b.step);
    const losses=events.filter(e=>e.kind==="loss"), damage=events.filter(e=>e.kind==="damage");
    const last=losses.at(-1),lost={};
    for(const e of losses) lost[e.type]=(lost[e.type]||0)+1;
    return {prior:sites.map(i=>s.prior[i%9]),ticks:sites.map(i=>s.history[i].ticks),
      lost,losses:losses.length,last,damage:damage.length,hp:sum(damage.map(e=>e.hp)),events};
  }

  function profile(s,r,c){
    if(!valid(r,c)) throw RangeError("cell");
    const i=keyOf(r,c);
    return {row:r,col:c,terrain:s.terrain[r],plants:s.cells[i],threat:threat(s,[i])};
  }

  function lossOf(s,removed,reused){
    const loss=[],sun=sum(removed.map(p=>active(p)?s.k.yields[p.type]||0:0));
    if(sun) loss.push("约 −"+sun+" 阳光/周期");
    const remaining=[...s.entities.values()].filter(p=>!removed.includes(p)&&!reused.includes(p));
    const umbrella=p=>p.type==="umbrella_leaf"&&active(p);
    const covers=(u,p)=>Math.max(Math.abs(u.r-p.r),Math.abs(u.c-p.c))<=s.k.radius;
    const gone=removed.filter(umbrella);
    if(gone.length){
      const touched=remaining.filter(p=>gone.some(u=>covers(u,p)));
      const overlap=touched.filter(p=>remaining.some(u=>umbrella(u)&&covers(u,p))).length;
      loss.push("伞护原点失去 "+(touched.length-overlap)+"，仍覆盖 "+overlap);
    }
    for(const p of removed){
      if(!umbrella(p)&&!s.k.yields[p.type]) loss.push(p.role);
    }
    return unique(loss);
  }

  // A static bill, not a sequence of executable moves. Never net sunk costs against cash.
  function evaluate(s,t,r,c){
    const {k,f,offer}=s;
    const invalid=(status,why)=>({target:t,status,why,build:null,remove:null,loss:null,sites:[]});
    if(!Object.hasOwn(k.plants,t)||t==="imitater") return invalid("未知","需指定实际植物");
    const cob=t==="cob_cannon",i=keyOf(r,c);
    if(!valid(r,c)||(cob&&c===8)) return invalid("禁止","范围越界");
    const sites=cellsOf(k,i,t),water=s.terrain[r]==="water",risk=threat(s,sites);
    const stop=(why,status="禁止")=>({...invalid(status,why),sites,threat:risk});
    const here=s.cells[i], has=type=>here.find(p=>p.type===type);
    const result={target:t,sites,threat:risk};
    const direct=offer?.plants[t]?.includes(i)===true;
    if(has(t)?.i===i) return {...result,status:"已具备",build:0,remove:0,loss:[],removed:[],items:[]};
    const aquatic=["tangle_kelp","sea_shroom","lily_pad","cattail"].includes(t);
    const spike=["spikeweed","spikerock"].includes(t);
    if(aquatic&&!water || water&&(spike||["potato_mine","flower_pot"].includes(t)) || t==="grave_buster")
      return stop("地形或机制不符");
    if(sites.some(j=>f.features?.some(x=>x.row===r&&
       (x.type==="ice"&&x.first_col!=null&&x.first_col<=j%9 || x.type==="crater"&&x.col===j%9))))
      return stop("冰道或弹坑");
    if(!direct && sites.some(j=>s.cells[j].some(p=>p.type==="imitater"||f.held?.some(x=>x.id===p.id))))
      return stop("变形或抓取中","未知");
    const removed=new Set(),reused=[],items=[];
    const need=k.plants[t][1];
    function add(type,j){
      const [base,pre]=k.plants[type];
      const price=f.prices?.[type]??f.prices?.["imitater:"+type];
      const count=unique([...s.entities.values(),...(f.residues||[]),...(f.detached||[]),...(f.held||[])]
        .filter(p=>p.type===type&&!removed.has(p)).map(p=>p.id)).length;
      const adjust=[...removed].filter(p=>p.type===type).length;
      const cost=price!=null ? price-(pre?adjust*k.increment:0) : base+(pre?count*k.increment:0);
      items.push({type,site:j,cost,source:price!=null?"卡价":pre?"按存量":"基价"});
    }
    if(t==="coffee_bean"){
      if(!here.some(p=>p.layer==="main"&&p.asleep&&!p.wake_ticks)||here.some(p=>p.layer==="overlay"))
        return stop("需要沉睡且未唤醒的主植");
      add(t,i);
    }else{
      const pots=sites.filter(j=>s.cells[j].some(p=>p.type==="flower_pot"));
      if(cob&&pots.length===1) return stop("两格花盆不一致，需另定底座方案","未知");
      for(const j of sites){
        const at=layer=>s.cells[j].find(p=>p.layer===layer);
        const main=at("main"),base=at("base"),armor=at("armor");
        if(t==="pumpkin" && main?.type==="cob_cannon") return stop("炮上不可套甲");
        if(cob&&armor) removed.add(armor);
        if(t==="flower_pot"&&armor) removed.add(armor);
        if(t!=="pumpkin"&&main){
          if(main.type===need) reused.push(main);
          else removed.add(main);
        }
        const restored=main?.type==="cattail"&&armor&&!cob;
        if(restored&&["sea_shroom","tangle_kelp"].includes(t))
          return stop("恢复荷叶与裸水冲突，清层顺序未定","未知");
        if(base && (spike||["sea_shroom","tangle_kelp"].includes(t))){
          if(armor) removed.add(armor);
          removed.add(base);
        }
        if(water&&!aquatic&&!base&&!restored&&!(t==="pumpkin"&&main?.type==="cattail")) add("lily_pad",j);
        if(need==="lily_pad"){
          if(base) reused.push(base);
          else if(!restored) add(need,j);
        }else if(need&&main?.type!==need) add(need,j);
        if(t==="lily_pad"&&restored) continue;
        if(!cob) add(t,j);
      }
      if(cob) add(t,i);
    }

    const gone=[...removed],build=sum(items.map(x=>x.cost));
    const selecting=f.phase==="seed_selection";
    const missing=selecting?[]:unique(items.map(x=>x.type).filter(x=>!f.slots.includes(x)&&!f.slots.includes("imitater:"+x)));
    if(build===null) return stop("报价不完整","未知");
    const short=Math.max(0,build-f.sun.balance-f.sun.pending);
    if(direct && (gone.length || items.length!==1 || short)) return stop("静态规则与合法动作冲突","未知");
    const status=direct?"可直接执行":gone.length||items.length>1?"需清理或前置":
      f.phase!=="playing"?"非种植阶段":missing.length?"缺卡":short?"阳光不足":offer?"当前不可用":"合法性未知";
    return {...result,status,selecting,build,items,remove:sum(gone.map(p=>p.investment.sun)),
      estimated:gone.some(p=>p.investment.estimated),removed:gone,reused,missing,short,
      reachable:offer?gone.filter(p=>offer.dig.includes(p.id)).length:null,
      loss:lossOf(s,gone,reused)};
  }

  function compact(x){
    const a=x.threat;
    return {target:x.target,at:x.sites.map(i=>[Math.floor(i/9),i%9]),build:x.build,
      remove:x.estimated?"≈"+x.remove:x.remove,loss:x.loss,threat:a?{prior:a.prior.join("/"),lost:a.lost,occupied:a.ticks}:null,
      state:[x.status,x.why,x.selecting?"待选卡":null,x.short?"差"+x.short:null,x.missing?.length?"缺"+x.missing.join("/"):null].filter(Boolean)};
  }
  // Caller supplies explicit, sourced reservations only. Shared terrain need not mean exclusion.
  function overlaps(s,x,reservations){
    const result=[];
    for(const {type,row,col,quote} of reservations){
      if(!quote || !valid(row,col) || !Object.hasOwn(s.k.plants,type)) continue;
      const planned=cellsOf(s.k,keyOf(row,col),type);
      if(planned.some(i=>Math.floor(i/9)!==row)) continue;
      if(type===x.target && planned[0]===x.sites[0]) continue;
      const common=x.sites.filter(i=>planned.includes(i));
      if(common.length) result.push({plan:[type,row,col],quote,
        shared:common.map(i=>[Math.floor(i/9),i%9,s.cells[i].map(p=>p.type)])});
    }
    return result;
  }
  return {timeline,profile,evaluate,compact,overlaps,bands:Object.freeze(bands)};
})();
if(typeof module!=="undefined") module.exports=Spatial;
