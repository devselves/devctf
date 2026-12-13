// Fetch the CURRENT live round and stamp weights2.json into an upload-ready policy.bin.
// The policy is round-agnostic (verified transfer round54->60 at ~100%); only the round_id
// header must match the live round / X-Round-Id. Run this right before uploading.
// Usage: node make_bin.mjs [out.bin]   (or: node make_bin.mjs out.bin <round_id> to force)
import { readFileSync, writeFileSync } from "node:fs";
import { serialize, flatten } from "./serialize.mjs";
const out=process.argv[2]||"policy.bin";
let round=process.argv[3]?parseInt(process.argv[3]):null;
if(round===null){
  const r=await fetch("https://mosespa.nitectf.com/api/round",{cache:"no-store"}).then(r=>r.json());
  round=r.round_id;
  console.log(`live round_id=${round} artifact=${r.artifact}`);
}
const W=JSON.parse(readFileSync("./weights2.json"));
const flat=flatten(W.W1,W.b1,W.W2,W.b2,W.W3,W.b3);
const bin=serialize(flat, round);
writeFileSync(out, Buffer.from(bin));
console.log(`wrote ${out} (${bin.length} bytes) stamped round_id=${round}`);
console.log(`Upload this now with X-Round-Id: ${round}. If the round rolls before you upload, re-run this.`);
