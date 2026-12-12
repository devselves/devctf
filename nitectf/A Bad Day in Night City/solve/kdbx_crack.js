const crypto=require("crypto"),fs=require("fs"),zlib=require("zlib");
const buf=fs.readFileSync(process.argv[2]);
let o=12; const H={};
while(true){const id=buf[o];o++;const len=buf.readUInt16LE(o);o+=2;const val=buf.slice(o,o+len);o+=len;H[id]=val;if(id===0)break;}
const masterSeed=H[4],transformSeed=H[5],rounds=Number(H[6].readBigUInt64LE(0)),iv=H[7],ssb=H[9],comp=H[3].readUInt32LE(0);
const payload=buf.slice(o);
function transform(composite){
  // AES-256-ECB, rounds, no padding, encrypt 32 bytes
  let data=Buffer.from(composite);
  const c=crypto.createCipheriv("aes-256-ecb",transformSeed,Buffer.alloc(0));c.setAutoPadding(false);
  for(let i=0;i<rounds;i++){data=c.update(data);}
  // note: for many rounds, update accumulates; simpler loop below
  return crypto.createHash("sha256").update(data.slice(0,32)).digest();
}
function tryPw(pw){
  const pwHash=crypto.createHash("sha256").update(Buffer.from(pw,"utf8")).digest();
  const composite=crypto.createHash("sha256").update(pwHash).digest();
  // AES-ECB rounds properly: re-init each full pass is wrong; do block-wise repeated encrypt
  let data=Buffer.from(composite);
  const c=crypto.createCipheriv("aes-256-ecb",transformSeed,Buffer.alloc(0));c.setAutoPadding(false);
  for(let i=0;i<rounds;i++) data=c.update(data);
  const tk=crypto.createHash("sha256").update(data).digest();
  const masterKey=crypto.createHash("sha256").update(Buffer.concat([masterSeed,tk])).digest();
  const d=crypto.createDecipheriv("aes-256-cbc",masterKey,iv);d.setAutoPadding(false);
  let plain;try{plain=Buffer.concat([d.update(payload),d.final()]);}catch(e){return null;}
  if(!plain.slice(0,32).equals(ssb))return null;
  let xml=plain.slice(32);
  // strip hashed-block format (KDBX3): blocks: [idx(4)][hash(32)][size(4)][data]
  let p=0,out=[];
  while(p+40<=xml.length){const size=xml.readUInt32LE(p+36);const data=xml.slice(p+40,p+40+size);if(size===0)break;out.push(data);p+=40+size;}
  let content=Buffer.concat(out);
  if(comp===1){try{content=zlib.gunzipSync(content);}catch(e){}}
  return content.toString("utf8");
}
// candidates
let cands=fs.readFileSync(process.argv[3],"utf8").split("\n").map(s=>s.replace(/@+$/,"").trim()).filter(Boolean);
cands=[...new Set([...cands,"6947849385","iwilljournalyou","iwilljournalyou@outlook.com","VDKKYARP4HAEWP2LTKMQUWK4BHE2LV43"])];
console.log("rounds="+rounds+" comp="+comp+" candidates="+cands.length);
for(const pw of cands){const r=tryPw(pw);if(r){console.log("\n*** KeePass MASTER PASSWORD:",JSON.stringify(pw),"***");
  // extract entries (title, username, password, url)
  const rx=/<Key>(Title|UserName|Password|URL)<\/Key><Value[^>]*>([^<]*)<\/Value>/g;let m;const fields=[];
  while((m=rx.exec(r)))fields.push(m[1]+"="+m[2]);
  console.log(fields.join("\n"));
  process.exit(0);
}}
console.log("no candidate opened the kdbx");
