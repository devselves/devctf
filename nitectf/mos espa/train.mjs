// Pure-JS behavior-cloning trainer (no numpy). 128->128->128->4, tanh after every layer.
// Reads dataset.bin ([N][132] f32: 128 obs_stack + 4 action), writes weights.json.
// Usage: node train.mjs dataset.bin weights.json [epochs] [maxSamples]
import { readFileSync, writeFileSync } from "node:fs";
const fin=process.argv[2]||"dataset.bin", fout=process.argv[3]||"weights.json";
const EPOCHS=parseInt(process.argv[4]||"40"), MAXN=parseInt(process.argv[5]||"90000");
const raw=new Float32Array(readFileSync(fin).buffer);
const Ntot=raw.length/132|0;
// subsample stride to <= MAXN
const stride=Math.max(1,Math.floor(Ntot/MAXN));
const idxs=[];for(let i=0;i<Ntot;i+=stride)idxs.push(i);
const N=idxs.length;
const X=new Float32Array(N*128), Y=new Float32Array(N*4);
for(let k=0;k<N;k++){const o=idxs[k]*132;for(let j=0;j<128;j++)X[k*128+j]=raw[o+j];for(let j=0;j<4;j++)Y[k*4+j]=raw[o+128+j];}
console.log(`Ntot=${Ntot} using N=${N} (stride ${stride})`);

const rand=(()=>{let s=12345>>>0;return()=>{s^=s<<13;s^=s>>>17;s^=s<<5;s>>>=0;return s/4294967296;};})();
function randn(){let u=0,v=0;while(!u)u=rand();while(!v)v=rand();return Math.sqrt(-2*Math.log(u))*Math.cos(2*Math.PI*v);}
function mkW(fo,fi){const a=new Float32Array(fo*fi);const sc=Math.sqrt(1/fi);for(let i=0;i<a.length;i++)a[i]=randn()*sc;return a;}
// params (row-major [out*fi+in])
const W1=mkW(128,128),b1=new Float32Array(128);
const W2=mkW(128,128),b2=new Float32Array(128);
const W3=mkW(4,128),  b3=new Float32Array(4);
const params=[W1,b1,W2,b2,W3,b3];
const mM=params.map(p=>new Float32Array(p.length)), vV=params.map(p=>new Float32Array(p.length));
const lr=2e-3,B1=0.9,B2=0.999,EPS=1e-8;let t=0;
// buffers
const a1=new Float32Array(128),a2=new Float32Array(128),a3=new Float32Array(4);
const d1=new Float32Array(128),d2=new Float32Array(128),d3=new Float32Array(4);
const gW1=new Float32Array(128*128),gb1=new Float32Array(128),gW2=new Float32Array(128*128),gb2=new Float32Array(128),gW3=new Float32Array(4*128),gb3=new Float32Array(4);
const grads=[gW1,gb1,gW2,gb2,gW3,gb3];
const BS=128;
const order=new Int32Array(N);for(let i=0;i<N;i++)order[i]=i;
for(let ep=0;ep<EPOCHS;ep++){
  for(let i=N-1;i>0;i--){const j=Math.floor(rand()*(i+1));const tmp=order[i];order[i]=order[j];order[j]=tmp;}
  let loss=0;
  for(let s=0;s<N;s+=BS){
    const m=Math.min(BS,N-s);
    for(const g of grads)g.fill(0);
    for(let bi=0;bi<m;bi++){
      const xi=order[s+bi]*128, yi=order[s+bi]*4; const x=X.subarray(xi,xi+128);
      // forward
      for(let o=0;o<128;o++){let acc=b1[o];const r=o*128;for(let k=0;k<128;k++)acc+=W1[r+k]*x[k];a1[o]=Math.tanh(acc);}
      for(let o=0;o<128;o++){let acc=b2[o];const r=o*128;for(let k=0;k<128;k++)acc+=W2[r+k]*a1[k];a2[o]=Math.tanh(acc);}
      for(let o=0;o<4;o++){let acc=b3[o];const r=o*128;for(let k=0;k<128;k++)acc+=W3[r+k]*a2[k];a3[o]=Math.tanh(acc);}
      // backward (MSE)
      for(let o=0;o<4;o++){const e=a3[o]-Y[yi+o];loss+=e*e;d3[o]=e*(1-a3[o]*a3[o])/m;}
      d2.fill(0);
      for(let o=0;o<4;o++){const r=o*128;const g=d3[o];gb3[o]+=g;for(let k=0;k<128;k++){gW3[r+k]+=g*a2[k];d2[k]+=g*W3[r+k];}}
      for(let k=0;k<128;k++)d2[k]*=(1-a2[k]*a2[k]);
      d1.fill(0);
      for(let o=0;o<128;o++){const r=o*128;const g=d2[o];gb2[o]+=g;for(let k=0;k<128;k++){gW2[r+k]+=g*a1[k];d1[k]+=g*W2[r+k];}}
      for(let k=0;k<128;k++)d1[k]*=(1-a1[k]*a1[k]);
      for(let o=0;o<128;o++){const r=o*128;const g=d1[o];gb1[o]+=g;for(let k=0;k<128;k++)gW1[r+k]+=g*x[k];}
    }
    t++;const bc1=1-Math.pow(B1,t),bc2=1-Math.pow(B2,t);
    for(let pi=0;pi<params.length;pi++){const p=params[pi],g=grads[pi],mm=mM[pi],vv=vV[pi];
      for(let i=0;i<p.length;i++){mm[i]=B1*mm[i]+(1-B1)*g[i];vv[i]=B2*vv[i]+(1-B2)*g[i]*g[i];
        p[i]-=lr*(mm[i]/bc1)/(Math.sqrt(vv[i]/bc2)+EPS);}}
  }
  if(ep%5===0||ep===EPOCHS-1)console.log(`ep${ep} mse=${(loss/(N*4)).toFixed(5)}`);
}
// to nested arrays for serialize/eval
function nest(W,fo,fi){const o=[];for(let r=0;r<fo;r++){const row=[];for(let c=0;c<fi;c++)row.push(W[r*fi+c]);o.push(row);}return o;}
const out={W1:nest(W1,128,128),b1:[...b1],W2:nest(W2,128,128),b2:[...b2],W3:nest(W3,4,128),b3:[...b3]};
let mn=1e9,mx=-1e9;for(const p of params)for(const v of p){if(v<mn)mn=v;if(v>mx)mx=v;}
console.log("weight range",mn.toFixed(3),mx.toFixed(3));
writeFileSync(fout,JSON.stringify(out));
console.log("wrote",fout);
