// Evaluate the trained MLP as an OBS-ONLY policy in the real sim (what the judge does).
// Also serializes to DRONEPOL .bin. Usage: node evalmlp.mjs weights.json [nSeeds] [--bin out.bin]
import { readFileSync, writeFileSync } from "node:fs";
import { serialize, flatten } from "./serialize.mjs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},f1(){},f2(){}}};
const mod=await WebAssembly.compile(bytes);
function inst(){return new WebAssembly.Instance(mod,imports).exports;}
const W=JSON.parse(readFileSync(process.argv[2]));
function mlpAct(inp){ let a=inp;
  for(const [Wl,bl] of [[W.W1,W.b1],[W.W2,W.b2],[W.W3,W.b3]]){
    const out=new Array(bl.length);
    for(let o=0;o<bl.length;o++){let s=bl[o];const row=Wl[o];for(let i=0;i<a.length;i++)s+=row[i]*a[i];out[o]=Math.tanh(s);}
    a=out; }
  return a; }
const nObs=inst().x2();
const nSeeds=parseInt(process.argv[3]||"30");
let W_=0,F=0,ss=[],gates=[];
for(let si=0;si<nSeeds;si++){
  const seed=si*13+5; // test seeds (disjoint from collect's si*17+11 where possible)
  const S=inst();const E=S.x5(seed,0);const memF=()=>new Float32Array(S.memory.buffer);
  let step=0;
  const frames=[new Array(nObs).fill(0),new Array(nObs).fill(0),new Array(nObs).fill(0),new Array(nObs).fill(0)];
  while(!(S.xb(E)!==0)&&step<12000){
    const ptr=S.x9(E);const F0=memF();const obs=Array.from(F0.subarray(ptr>>2,(ptr>>2)+nObs));
    frames.shift();frames.push(obs);
    const stack=[].concat(frames[0],frames[1],frames[2],frames[3]);
    const a=mlpAct(stack);
    if(S.x8(E,a[0],a[1],a[2],a[3]))break;
    step++;
  }
  if(S.xd(E)!==0)W_++;
  if(S.xc(E)>=S.x4(E)){F++;ss.push(step);}
  gates.push(S.xc(E));
}
console.log(`MLP eval over ${nSeeds} seeds: WINS ${W_}/${nSeeds} finishes ${F} avgFinStep ${ss.length?Math.round(ss.reduce((a,b)=>a+b,0)/ss.length):'-'}`);
console.log("per-seed gates:",gates.join(","));
// serialize to .bin
const binArg=process.argv.indexOf("--bin");
if(binArg>0){
  const flat=flatten(W.W1,W.b1,W.W2,W.b2,W.W3,W.b3);
  const bin=serialize(flat,54);
  writeFileSync(process.argv[binArg+1],Buffer.from(bin));
  console.log("wrote",process.argv[binArg+1],bin.length,"bytes");
}
