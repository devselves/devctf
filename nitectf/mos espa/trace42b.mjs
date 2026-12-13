import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(x,y,r){cap&&cap.jam.push({x,y,r});},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const {instance}=await WebAssembly.instantiate(bytes,imports);const S=instance.exports;
const clamp=x=>Math.max(-1,Math.min(1,x));
function truth(){cap={gates:[],drones:[],jam:[]};S.xe(E);const dT=cap.drones.find(d=>d.id===0);const gT=cap.gates.find(g=>g.flag===1);const jam=cap.jam.slice();
  cap={gates:[],drones:[],jam:[]};S.xf(E);const dS=cap.drones.find(d=>d.id===0);const gS=cap.gates.find(g=>g.flag===1);cap=null;return {dT,gT,dS,gS,jam};}
const E=S.x5(42,0);
let step=0,ppx=0,ppy=0,ppa=2;
while(!(S.xb(E)!==0)&&step<300){
  const t=truth();const g=S.xc(E);
  let a=[0,0,0,0];
  if(t.dT&&t.dS){const vx=t.dT.x-ppx,vy=t.dT.y-ppy,va=t.dS.y-ppa;ppx=t.dT.x;ppy=t.dT.y;ppa=t.dS.y;
    const gx=t.gT.x,gy=t.gT.y,ga=t.gS.y,dx=gx-t.dT.x,dy=gy-t.dT.y,da=ga-t.dS.y;const mis=Math.abs(dy)+Math.abs(da);
    let Vt=mis<0.4?0.1:0.02;if(dx<1.0)Vt=mis<0.3?0.08:0.0;
    a=[clamp(5*(Vt-vx)),clamp(2*dy-8*vy),0,clamp(2*da-8*va)];
    if(step>=60&&step<=90){console.log(`s${step} me=(${t.dT.x.toFixed(2)},${t.dT.y.toFixed(2)},${t.dS.y.toFixed(2)}) gate=(${gx.toFixed(1)},${gy.toFixed(2)},${ga.toFixed(2)}) dx=${dx.toFixed(2)} dy=${dy.toFixed(2)} da=${da.toFixed(2)} vx=${vx.toFixed(3)} act=[${a.map(x=>x.toFixed(2))}]`);}
  }
  if(S.x8(E,...a))break;step++;
}
console.log("gates",S.xc(E));
