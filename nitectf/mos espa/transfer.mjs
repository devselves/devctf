import { readFileSync } from "node:fs";
const wasm=process.argv[2], wf=process.argv[3], NS=parseInt(process.argv[4]||"40");
const bytes=readFileSync(wasm);let cap=null;
const imports={c:{f0(){},f4(){},f3(){},f1(){},f2(){}}};
const mod=await WebAssembly.compile(bytes);const inst=()=>new WebAssembly.Instance(mod,imports).exports;
const W=JSON.parse(readFileSync(wf));
function mlp(inp){let a=inp;for(const [Wl,bl] of [[W.W1,W.b1],[W.W2,W.b2],[W.W3,W.b3]]){const o=new Array(bl.length);for(let i=0;i<bl.length;i++){let s=bl[i];const r=Wl[i];for(let j=0;j<a.length;j++)s+=r[j]*a[j];o[i]=Math.tanh(s);}a=o;}return a;}
const nObs=inst().x2();let Wn=0,F=0,ss=0;const bad=[];
for(let si=0;si<NS;si++){const seed=si*13+5;const S=inst();const E=S.x5(seed,0);const mf=()=>new Float32Array(S.memory.buffer);let step=0;
  const fr=[new Array(nObs).fill(0),new Array(nObs).fill(0),new Array(nObs).fill(0),new Array(nObs).fill(0)];
  while(!(S.xb(E)!==0)&&step<12000){const ptr=S.x9(E)>>>2;const F0=mf();const obs=Array.from(F0.subarray(ptr,ptr+nObs));fr.shift();fr.push(obs);
    const a=mlp([].concat(fr[0],fr[1],fr[2],fr[3]));if(S.x8(E,a[0],a[1],a[2],a[3]))break;step++;}
  if(S.xd(E)!==0){Wn++;ss+=step;}else bad.push(seed+":"+S.xc(E));}
console.log(`${wasm}: WINS ${Wn}/${NS} (${(100*Wn/NS).toFixed(0)}%) avgWinStep ${Wn?Math.round(ss/Wn):0}`);
console.log("non-wins:",bad.slice(0,20).join(" ")||"none");
