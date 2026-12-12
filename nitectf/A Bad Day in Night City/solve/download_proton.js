const puppeteer=require("puppeteer");const fs=require("fs"),path=require("path");
const URL="https://drive.proton.me/urls/EYGTXSQ77W#0HZF4uAe5Q0G";
const OUT=path.join(process.env.HOME,"nitecity/out");fs.rmSync(OUT,{recursive:true,force:true});fs.mkdirSync(OUT,{recursive:true});
const FILE=path.join(OUT,"handout.7z");
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
  const browser=await puppeteer.launch({headless:true,args:["--no-sandbox","--disable-dev-shm-usage"]});
  const page=await browser.newPage();await page.setViewport({width:1280,height:900});
  let fd=fs.openSync(FILE,"w"); let bytes=0; let done=false;
  await page.exposeFunction("__chunk", (b64)=>{const b=Buffer.from(b64,"base64");fs.writeSync(fd,b);bytes+=b.length;return bytes;});
  await page.exposeFunction("__fin", ()=>{done=true;return true;});
  await page.evaluateOnNewDocument(()=>{
    const enc=u=>{let s="",CH=0x8000;for(let j=0;j<u.length;j+=CH)s+=String.fromCharCode.apply(null,u.subarray(j,j+CH));return btoa(s);};
    const mk=()=>({async write(d){let x=d;if(d&&d.type&&"data"in d)x=d.data;let u;if(x instanceof Blob)u=new Uint8Array(await x.arrayBuffer());else if(x instanceof ArrayBuffer)u=new Uint8Array(x);else if(ArrayBuffer.isView(x))u=new Uint8Array(x.buffer,x.byteOffset,x.byteLength);else if(typeof x==="string")u=new TextEncoder().encode(x);else return;const P=262144;for(let o=0;o<u.length;o+=P){await window.__chunk(enc(u.subarray(o,o+P)));}},async close(){await window.__fin();},async seek(){},async truncate(){}});
    window.showSaveFilePicker=async(o)=>({kind:"file",name:(o&&o.suggestedName)||"handout.7z",async createWritable(){return mk();}});
    // also catch a blob-download fallback
    const B=window.Blob;const NB=function(p,o){const b=new B(p,o);try{if(b.size>100000){window.__blob=b;}}catch(e){}return b;};NB.prototype=B.prototype;window.Blob=NB;
    const oc=URL.createObjectURL.bind(URL);URL.createObjectURL=o=>{try{if(o&&o.size>100000)window.__blob=o;}catch(e){}return oc(o);};
  });
  await page.goto(URL,{waitUntil:"networkidle2",timeout:60000}).catch(e=>console.log("goto",e.message));
  let btns=[],texts=[];for(let i=0;i<15;i++){btns=await page.$$("button");texts=await Promise.all(btns.map(b=>page.evaluate(e=>e.textContent.trim(),b)));if(texts.some(t=>/^download$/i.test(t)))break;await sleep(2000);}
  const idxs=texts.map((t,i)=>/^download$/i.test(t)?i:-1).filter(i=>i>=0);
  await btns[idxs[idxs.length-1]].click({delay:40});console.log("clicked; streaming to disk...");
  let lastpct="",stall=0,lastbytes=0;
  for(let i=0;i<600;i++){
    const pct=await page.evaluate(()=>{const m=document.body.innerText.match(/(\d+)% completed/);return m?m[1]:null;}).catch(()=>null);
    if(pct!==lastpct){console.log(Math.round(i*2)+"s pct="+pct+"% bytes="+bytes);lastpct=pct;}
    if(done){console.log("CLOSE received");break;}
    // blob fallback: if a big blob exists and transfer looks finished
    if(bytes===lastbytes){stall++;}else{stall=0;lastbytes=bytes;}
    await sleep(2000);
  }
  // if FS path never fired but a blob was captured, dump it
  if(bytes===0){const got=await page.evaluate(async()=>{if(!window.__blob)return null;const u=new Uint8Array(await window.__blob.arrayBuffer());let s="",CH=0x8000;for(let j=0;j<u.length;j+=CH)s+=String.fromCharCode.apply(null,u.subarray(j,j+CH));return btoa(s);}).catch(()=>null);if(got){fs.writeSync(fd,Buffer.from(got,"base64"));bytes=fs.statSync(FILE).size;console.log("blob-dumped",bytes);}}
  fs.closeSync(fd);
  console.log("FINAL bytes="+bytes+" done="+done);
  try{console.log("file:",require("child_process").execSync("file "+FILE).toString().trim());}catch(e){}
  await browser.close();
})().catch(e=>{console.error("ERR",e.message);process.exit(1)});
