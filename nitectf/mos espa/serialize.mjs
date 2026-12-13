// DRONEPOL v1 serializer.
// Header (24B): "DRONEPOL"(8) | version u32 @8 | round_id u32 @12 | FNV-1a-64 u64 @16 (over body)
// Body: 33540 LE f32 = W1[128x128],b1[128],W2[128x128],b2[128],W3[4x128],b3[4]  (output rows first)
// total = 24 + 33540*4 = 134184
import { writeFileSync } from "node:fs";

const FNV_OFFSET = 0xcbf29ce484222325n;
const FNV_PRIME  = 0x100000001b3n;
const MASK64 = (1n<<64n)-1n;
export function fnv1a64(bytes){
  let h = FNV_OFFSET;
  for(let i=0;i<bytes.length;i++){ h ^= BigInt(bytes[i]); h = (h*FNV_PRIME)&MASK64; }
  return h;
}
// weights: {W1:Float like [128][128], b1:[128], W2, b2, W3:[4][128], b3:[4]} flattened output-rows-first
export function serialize(flatWeights, roundId){
  if(flatWeights.length!==33540) throw new Error("need 33540 weights, got "+flatWeights.length);
  const body = new ArrayBuffer(33540*4);
  const bf = new Float32Array(body);
  for(let i=0;i<33540;i++){ const v=flatWeights[i]; if(!Number.isFinite(v)||v< -64||v>64) throw new Error(`w[${i}]=${v} out of [-64,64]`); bf[i]=Math.fround(v); }
  const bodyBytes = new Uint8Array(body);
  const out = new Uint8Array(24 + bodyBytes.length);
  // magic
  const magic="DRONEPOL"; for(let i=0;i<8;i++)out[i]=magic.charCodeAt(i);
  const dv = new DataView(out.buffer);
  dv.setUint32(8, 1, true);          // version
  dv.setUint32(12, roundId>>>0, true); // round_id
  const ck = fnv1a64(bodyBytes);
  dv.setBigUint64(16, ck, true);     // checksum over body
  out.set(bodyBytes, 24);
  if(out.length!==134184) throw new Error("bad total "+out.length);
  return out;
}
// flatten helper: layers in order, each W output-rows-first then its bias
export function flatten(W1,b1,W2,b2,W3,b3){
  const out=[];
  for(const row of W1) for(const v of row) out.push(v); // 128*128
  for(const v of b1) out.push(v);                        // 128
  for(const row of W2) for(const v of row) out.push(v); // 128*128
  for(const v of b2) out.push(v);                        // 128
  for(const row of W3) for(const v of row) out.push(v); // 4*128
  for(const v of b3) out.push(v);                        // 4
  return out;
}
// self-test when run directly
if(import.meta.url===`file://${process.argv[1]}`){
  // FNV sanity: known vector FNV-1a-64("") = offset; FNV-1a-64("a") = 0xaf63dc4c8601ec8c
  const empty = fnv1a64(new Uint8Array([]));
  const a = fnv1a64(new Uint8Array([0x61]));
  console.log("FNV('') =", empty.toString(16), empty===FNV_OFFSET?"OK(offset)":"FAIL");
  console.log("FNV('a')=", a.toString(16), a===0xaf63dc4c8601ec8cn?"OK":"FAIL (expect af63dc4c8601ec8c)");
  // zero-weights .bin layout test
  const W1=Array.from({length:128},()=>new Array(128).fill(0));
  const b1=new Array(128).fill(0);
  const W2=Array.from({length:128},()=>new Array(128).fill(0));
  const b2=new Array(128).fill(0);
  const W3=Array.from({length:4},()=>new Array(128).fill(0));
  const b3=new Array(4).fill(0);
  const flat=flatten(W1,b1,W2,b2,W3,b3);
  console.log("flat length", flat.length, flat.length===33540?"OK":"FAIL");
  const bin=serialize(flat,54);
  console.log("bin total", bin.length, bin.length===134184?"OK":"FAIL");
  console.log("magic", String.fromCharCode(...bin.slice(0,8)));
  const dv=new DataView(bin.buffer);
  console.log("version", dv.getUint32(8,true), "round_id", dv.getUint32(12,true), "checksum", dv.getBigUint64(16,true).toString(16));
  writeFileSync("/private/tmp/claude-502/s/986254512358/scratchpad/selftest.bin", bin);
  console.log("wrote selftest.bin");
}
