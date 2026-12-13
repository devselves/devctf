print("CSHOT-START")
local ffi=require("ffi")
local F=0
local function save(tag)
  local ok,ss=pcall(PCSX.GPU.takeScreenShot)
  if not ok then print("shot err "..tostring(ss)); return end
  local d=ss.data
  local raw=ffi.string(d.data,#d)
  local fn="/home/ipanlinux/pcsxdl/shot_"..tag..".bin"
  local f=io.open(fn,"wb"); f:write(raw); f:close()
  print("SAVED "..fn.." "..ss.width.."x"..ss.height.." bytes="..#d)
end
pcall(function() PCSX.Events.createEventListener('GPU::Vsync', function()
  F=F+1
  if F==150 then save("f150") end
  if F==400 then save("f400") end
  if F==800 then save("f800") end
end) end)
print("CSHOT-READY")
