import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
const S=new WebAssembly.Instance(mod,imports).exports;
const wrap=a=>{while(a>Math.PI)a-=2*Math.PI;while(a<-Math.PI)a+=2*Math.PI;return a;};
function truth(E){cap={gates:[],drones:[]};S.xe(E);let dT,gT;for(const d of cap.drones)if(d.id===0)dT=d;for(const g of cap.gates)if(g.flag===1){gT=g;break;}
  cap={gates:[],drones:[]};S.xf(E);let dS,gS;for(const d of cap.drones)if(d.id===0)dS=d;for(const g of cap.gates)if(g.flag===1){gS=g;break;}cap=null;
  return {px:dT.x,py:dT.y,pz:dS.y,phead:dT.h,gx:gT?gT.x:dT.x+8,gy:gT?gT.y:0,gz:gS?gS.y:0,gh:gT?gT.h:0};}
const P=[0.6298,0.2122,0.187,0.1033,3.5599,4.9229,1.1218,13.2382,3.4827,5.3043,6.274,6.7337];
const N=["vmax","vfloor","kv","valign","wh","ks","ky","dvy","kh","dvh","ka","dva"];const PP={};N.forEach((n,i)=>PP[n]=P[i]);
const clamp=x=>Math.max(-1,Math.min(1,x));
const memI=()=>new Int32Array(S.memory.buffer);
// find opponent gate offsets: scan candidates
const E=S.x5(7,0);
let st={ppx:0,ppy:0,ppa:2,pph:0};let step=0;
const I=()=>new Int32Array(S.memory.buffer);
function oppGates(E){const i=I();const b=E>>2;return [i[b+344/4],i[b+388/4],i[b+432/4],i[b+304/4],i[b+260/4],i[b+216/4]];}
let myFin=-1,oppFin=[-1,-1,-1];
while(!(S.xb(E)!==0)&&step<16000){
  const t=truth(E);
  const vx=t.px-st.ppx,vy=t.py-st.ppy,va=t.pz-st.ppa,vh=t.phead-st.pph;st.ppx=t.px;st.ppy=t.py;st.ppa=t.pz;st.pph=t.phead;
  const dx=t.gx-t.px,dy=t.gy-t.py,da=t.gz-t.pz,dh=wrap(t.gh-t.phead);
  const mis=Math.abs(dy)+Math.abs(da)+PP.wh*Math.abs(dh);
  let Vt=Math.min(PP.vmax,Math.max(PP.vfloor,PP.kv*dx));Vt=Math.max(PP.vfloor,Vt-PP.valign*mis);
  const a=[clamp(PP.ks*(Vt-vx)),clamp(PP.ky*dy-PP.dvy*vy),clamp(PP.kh*dh-PP.dvh*vh),clamp(PP.ka*da-PP.dva*va)];
  const og=oppGates(E);
  if(myFin<0&&S.xc(E)>=369)myFin=step;
  if(step%1000===0)console.log(`step ${step}: me=${S.xc(E)} opp(344,388,432,304,260,216)=[${og}]`);
  if(S.x8(E,a[0],a[1],a[2],a[3]))break;step++;
}
console.log(`\nDONE step=${step} xb=${S.xb(E)} my_gates=${S.xc(E)} won=${S.xd(E)} myFinishStep=${myFin}`);
console.log("final opp raw:",oppGates(E));
