import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
function inst(){return new WebAssembly.Instance(mod,imports).exports;}
const clamp=(x,lo=-1,hi=1)=>Math.max(lo,Math.min(hi,x));
const wrap=a=>{while(a>Math.PI)a-=2*Math.PI;while(a<-Math.PI)a+=2*Math.PI;return a;};
function scene(S,E){cap={gates:[],drones:[]};S.xe(E);const tg=cap.gates;let dT,gT,gi=-1;
  for(const d of cap.drones)if(d.id===0)dT=d;
  for(let i=0;i<tg.length;i++)if(tg[i].flag===1){gT=tg[i];gi=i;break;}
  cap={gates:[],drones:[]};S.xf(E);const sg=cap.gates;let dS;for(const d of cap.drones)if(d.id===0)dS=d;cap=null;
  if(!dT||!dS)return null;
  return {px:dT.x,py:dT.y,pz:dS.y,ph:dT.h,g:gT?{x:gT.x,y:gT.y,h:gT.h,z:sg[gi]?sg[gi].y:dS.y}:null};}
// faithful bot law. velocities from differencing, converted to sim units (*20).
function botAct(sc,st){ if(!sc||!sc.g)return [1,0,0,0];
  const vxp=sc.px-st.ppx, vyp=sc.py-st.ppy, vzp=sc.pz-st.ppz, vhp=sc.ph-st.pph;
  st.ppx=sc.px;st.ppy=sc.py;st.ppz=sc.pz;st.pph=sc.ph;
  const ex=sc.g.x-sc.px, ey=sc.g.y-sc.py, ez=sc.g.z-sc.pz, eh=wrap(sc.g.h-sc.ph);
  const v = vxp*20, vy=vyp*20, vz=vzp*20, om=vhp;  // sim-unit velocities; omega per-step
  // speed target
  let vt; if(ex<-0.2) vt=-5; else if(Math.abs(ey)<=1.8) vt=(ex>=5||Math.abs(eh)<=0.18)?10:3; else if(ex>=5) vt=10; else vt=3;
  const thrust=clamp(0.6*(vt - v));
  const tvy=clamp(1.5*ey,-6,6);   const strafe=clamp(0.6*(tvy - vy));
  const tvz=clamp(2*ez,-3,3);     const alt=clamp(0.8*(tvz - vz));
  const turn=clamp(2*eh - 0.8*om*20);  // om in sim-ish units
  return [thrust, strafe, turn, alt];}
function rollout(seed,fumble){const S=inst();const E=S.x5(seed,0);let step=0;const st={ppx:0,ppy:0,ppz:2,pph:0};
  // xorshift for fumble (match bot: rate 0.2519)
  let rng=BigInt(seed)*2685821657736338717n & ((1n<<64n)-1n); if(rng===0n)rng=88172645463325252n;
  const M=(1n<<64n)-1n;
  function uni(){rng^=(rng>>12n);rng&=M;rng^=(rng<<25n)&M;rng^=(rng>>27n);rng&=M;return Number((rng*2685821657736338717n>>32n)&0xffffffffn)/2**32;}
  while(!(S.xb(E)!==0)&&step<12000){const sc=scene(S,E);let a=botAct(sc,st);
    if(fumble&&uni()<0.2519){a=[uni()*2-1,uni()*2-1,uni()*2-1,uni()*2-1];}
    if(S.x8(E,a[0],a[1],a[2],a[3]))break;step++;}
  return {g:S.xc(E),won:S.xd(E)!==0,step,tot:S.x4(E)};}
const seeds=[1,2,3,7,42,99,123,777,2026,31337];
console.log("== NO fumble (my clean policy) ==");
let W=0,fs=[],gg=0;for(const s of seeds){const r=rollout(s,false);W+=r.won?1:0;gg+=r.g;if(r.g>=r.tot)fs.push(r.step);}
const avg=fs.length?Math.round(fs.reduce((a,b)=>a+b)/fs.length):0;
console.log(`wins ${W}/10 avgG ${(gg/10).toFixed(0)} finishes ${fs.length} avgStep ${avg} (${avg?(avg/369).toFixed(1):'-'} s/g) steps[${fs.join(",")}]`);
console.log("== WITH 25% fumble (should match bots ~6799-7766 IF law is faithful) ==");
W=0;fs=[];gg=0;for(const s of seeds){const r=rollout(s,true);W+=r.won?1:0;gg+=r.g;if(r.g>=r.tot)fs.push(r.step);}
const avg2=fs.length?Math.round(fs.reduce((a,b)=>a+b)/fs.length):0;
console.log(`wins ${W}/10 avgG ${(gg/10).toFixed(0)} finishes ${fs.length} avgStep ${avg2} (${avg2?(avg2/369).toFixed(1):'-'} s/g)`);
