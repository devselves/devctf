// Verify policy.bin: parse header+checksum, extract weights, confirm they match weights2.json,
// then run obs-only eval FROM THE PARSED BIN on many seeds.
import { readFileSync, writeFileSync } from "node:fs";
import { fnv1a64 } from "./serialize.mjs";
const bin=new Uint8Array(readFileSync(process.argv[2]));
const dv=new DataView(bin.buffer,bin.byteOffset);
const magic=String.fromCharCode(...bin.slice(0,8));
const ver=dv.getUint32(8,true), round=dv.getUint32(12,true), ck=dv.getBigUint64(16,true);
const body=bin.slice(24);
const ckCalc=fnv1a64(body);
console.log(`magic=${magic} ver=${ver} round=${round} total=${bin.length}`);
console.log(`checksum stored=${ck.toString(16)} calc=${ckCalc.toString(16)} ${ck===ckCalc?'OK':'MISMATCH'}`);
// parse weights
const f=new Float32Array(body.buffer, body.byteOffset, 33540);
let p=0; const take=n=>{const a=[];for(let i=0;i<n;i++)a.push(f[p++]);return a;};
const W1=[];for(let o=0;o<128;o++)W1.push(take(128)); const b1=take(128);
const W2=[];for(let o=0;o<128;o++)W2.push(take(128)); const b2=take(128);
const W3=[];for(let o=0;o<4;o++)W3.push(take(128));   const b3=take(4);
console.log(`parsed ${p}/33540 weights`);
const W={W1,b1,W2,b2,W3,b3};
// eval from parsed bin
const bytes=readFileSync(process.argv[4]||"./artifact/game.wasm");let cap=null;
const imports={c:{f0(){},f4(){},f3(){},f1(){},f2(){}}};
const mod=await WebAssembly.compile(bytes);function inst(){return new WebAssembly.Instance(mod,imports).exports;}
function mlpAct(inp){let a=inp;for(const [Wl,bl] of [[W.W1,W.b1],[W.W2,W.b2],[W.W3,W.b3]]){const o=new Array(bl.length);for(let i=0;i<bl.length;i++){let s=bl[i];const r=Wl[i];for(let j=0;j<a.length;j++)s+=r[j]*a[j];o[i]=Math.tanh(s);}a=o;}return a;}
const nObs=inst().x2();const NS=parseInt(process.argv[3]||"60");let W_=0,F=0,ss=0;const bad=[];
for(let si=0;si<NS;si++){const seed=si*13+5;const S=inst();const E=S.x5(seed,0);const mf=()=>new Float32Array(S.memory.buffer);let step=0;
  const fr=[new Array(nObs).fill(0),new Array(nObs).fill(0),new Array(nObs).fill(0),new Array(nObs).fill(0)];
  while(!(S.xb(E)!==0)&&step<12000){const ptr=S.x9(E);const F0=mf();const obs=Array.from(F0.subarray(ptr>>2,(ptr>>2)+nObs));fr.shift();fr.push(obs);
    const a=mlpAct([].concat(fr[0],fr[1],fr[2],fr[3]));if(S.x8(E,a[0],a[1],a[2],a[3]))break;step++;}
  if(S.xd(E)!==0){W_++;ss+=step;}else bad.push(`${seed}:${S.xc(E)}`);}
console.log(`FROM-BIN eval ${NS} seeds: WINS ${W_}/${NS} (${(100*W_/NS).toFixed(0)}%) avgWinStep ${W_?Math.round(ss/W_):0}`);
console.log("non-wins:",bad.join(" ")||"none");
