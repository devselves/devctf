// Collect BC dataset from the bot-law teacher: (obs_stack[128], teacher_action[4]).
// DAgger: pass a weights.json as argv[3] to DRIVE with the MLP but LABEL with the teacher.
import { readFileSync, writeFileSync } from "node:fs";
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
const {NAMES,mean}=JSON.parse(readFileSync("./botlaw_params.json"));
function mkTeacher(p){const P={};NAMES.forEach((n,i)=>P[n]=p[i]);
  return function(sc,st){ if(!sc||!sc.g)return [1,0,0,0];
    const vxp=sc.px-st.ppx,vyp=sc.py-st.ppy,vzp=sc.pz-st.ppz,vhp=sc.ph-st.pph;
    st.ppx=sc.px;st.ppy=sc.py;st.ppz=sc.pz;st.pph=sc.ph;
    const ex=sc.g.x-sc.px,ey=sc.g.y-sc.py,ez=sc.g.z-sc.pz,eh=wrap(sc.g.h-sc.ph);
    const v=vxp*P.vscale,vy=vyp*P.vscale,vz=vzp*P.vscale,om=vhp*P.vscale;
    let vt; if(ex<-0.2)vt=-5; else if(Math.abs(ey)<=P.latTol)vt=(ex>=P.farX||Math.abs(eh)<=P.headTol)?P.vcruise:P.vslow; else if(ex>=P.farX)vt=P.vcruise; else vt=P.vslow;
    return [clamp(P.kfwd*(vt-v)),clamp(P.klat*(clamp(P.klatT*ey,-6,6)-vy)),clamp(P.kturnP*eh-P.kturnD*om),clamp(P.kalt*(clamp(P.kaltT*ez,-3,3)-vz))];};}
const teacher=mkTeacher(mean);
const wfile=process.argv[3]; let mlp=wfile?JSON.parse(readFileSync(wfile)):null;
function mlpAct(W,inp){let a=inp;for(const [Wl,bl] of [[W.W1,W.b1],[W.W2,W.b2],[W.W3,W.b3]]){const o=new Array(bl.length);for(let i=0;i<bl.length;i++){let s=bl[i];const r=Wl[i];for(let j=0;j<a.length;j++)s+=r[j]*a[j];o[i]=Math.tanh(s);}a=o;}return a;}
const nObs=inst().x2();
const nSeeds=parseInt(process.argv[2]||"60");
const X=[],Y=[];let won=0;
for(let si=0;si<nSeeds;si++){
  const seed=si*17+11;const S=inst();const E=S.x5(seed,0);const memF=()=>new Float32Array(S.memory.buffer);
  let step=0;const st={ppx:0,ppy:0,ppz:2,pph:0};
  const fr=[new Array(nObs).fill(0),new Array(nObs).fill(0),new Array(nObs).fill(0),new Array(nObs).fill(0)];
  while(!(S.xb(E)!==0)&&step<10000){
    const sc=scene(S,E);const ptr=S.x9(E);const F=memF();const obs=Array.from(F.subarray(ptr>>2,(ptr>>2)+nObs));
    fr.shift();fr.push(obs);const stack=[].concat(fr[0],fr[1],fr[2],fr[3]);
    const ta=teacher(sc,st);
    X.push(stack);Y.push(ta);
    let drive=ta; if(mlp)drive=mlpAct(mlp,stack);
    if(S.x8(E,drive[0],drive[1],drive[2],drive[3]))break;step++;
  }
  if(S.xd(E)!==0)won++;
}
const N=X.length;const buf=new Float32Array(N*132);
for(let i=0;i<N;i++){for(let j=0;j<128;j++)buf[i*132+j]=X[i][j];for(let j=0;j<4;j++)buf[i*132+128+j]=Y[i][j];}
writeFileSync(process.env.OUT||"./dataset.bin",Buffer.from(buf.buffer));
console.log(`collected N=${N} from ${nSeeds} seeds; teacher wins ${won}/${nSeeds}; wrote ${process.env.OUT||"./dataset.bin"}`);
