print("SESSION-START")
local ffi=require("ffi")
local mem=PCSX.getMemPtr()
local pad=PCSX.SIO0.slots[1].pads[1]
local BTN={U=4,D=6,L=7,R=5,X=14,O=13,T=12,Q=15,S=3,SEL=0,L1=10,R1=11,L2=8,R2=9}
local CMDFILE="/home/ipanlinux/pcsxdl/cmd.txt"
local SHOTFILE="/home/ipanlinux/pcsxdl/nav_cur.bin"
local DUMPFILE="/home/ipanlinux/pcsxdl/ram_dump.bin"

local function save(fn)
  local ok,ss=pcall(PCSX.GPU.takeScreenShot); if not ok then print("shot err"); return end
  local d=ss.data; local raw=ffi.string(d.data,#d)
  local f=io.open(fn or SHOTFILE,"wb"); if f then f:write(raw); f:close() end
  print("SHOT "..(fn or SHOTFILE).." "..ss.width.."x"..ss.height)
end
local function dumpram()
  local raw=ffi.string(mem,0x200000)
  local f=io.open(DUMPFILE,"wb"); if f then f:write(raw); f:close() end
  print("RAMDUMP 2MB")
end

local queue={}; local qi=0; local curLeft=0; local curBtn=nil; local lastId=-1; local doneShot=true; local doDump=false

local function parse(text)
  local nl=text:find("\n"); local id=tonumber(text:sub(1,(nl or #text+1)-1))
  if not id or id<=lastId then return end
  lastId=id; queue={}; qi=0; doneShot=false; doDump=false
  local body=nl and text:sub(nl+1) or ""
  for tok in body:gmatch("%S+") do
    if tok:upper()=="DUMP" then doDump=true
    else
      local b,n=tok:match("^(%a+):?(%d*)$")
      if b then b=b:upper(); n=tonumber(n) or 10
        if b=="W" then queue[#queue+1]={btn=nil,fr=n}
        elseif BTN[b] then queue[#queue+1]={btn=BTN[b],fr=n} end
      end
    end
  end
  print("CMD id="..id.." steps="..#queue..(doDump and " +DUMP" or ""))
end

local F=0
local function tick()
  F=F+1
  if F%300==0 then print("HB F="..F.." lastId="..lastId) end
  if F%10==0 then local f=io.open(CMDFILE,"r"); if f then local t=f:read("*a"); f:close(); if t and #t>0 then parse(t) end end end
  if #queue>0 and qi<=#queue then
    if curLeft<=0 then
      if curBtn~=nil then pad.clearOverride(curBtn); curBtn=nil end
      if qi>=1 then save(string.format("/home/ipanlinux/pcsxdl/nav_s%d.bin",qi)) end
      qi=qi+1
      if qi<=#queue then curBtn=queue[qi].btn; curLeft=queue[qi].fr; if curBtn then pad.setOverride(curBtn) end
      else if not doneShot then if doDump then dumpram() end save(); doneShot=true; print("DONE id="..lastId) end end
    else curLeft=curLeft-1 end
  elseif #queue==0 and not doneShot then
    if doDump then dumpram() end save(); doneShot=true; print("DONE id="..lastId)
  end
end
pcall(function() PCSX.Events.createEventListener('GPU::Vsync', function()
  local ok,err=pcall(tick); if not ok then print("TICK-ERR "..tostring(err)) end
end) end)
print("SESSION-READY")
