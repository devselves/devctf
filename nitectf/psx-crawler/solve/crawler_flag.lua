-- crawler_flag.lua  —  PCSX-Redux flag capture for nitectf "psx-crawler"
-- Paste this whole file into the PCSX-Redux Lua console (File > Lua console,
-- or the Lua editor) and run it, AFTER you have loaded crawler.exe and the
-- bridge shows the game "LINK UP".
--
-- What it does:
--   1. Scans the PS1's 2 MB RAM for flag-shaped text and prints anything new.
--      This catches the real flag the instant it lands in RAM — whether the
--      server sends it, it gets decrypted, or it gets drawn on screen — even
--      if your character dies to the "winters" one frame later.
--   2. Hooks the game's text-draw routine set_text @0x8001947c so every string
--      the game displays (HP, menus, dialogue, the "dead talk") is logged the
--      moment it is set, and triggers a backup scan.
--
-- Usage: it runs automatically once executed. You can also type   scan()
--        in the console at any time (e.g. while the dead-talk text is on
--        screen) to force a full RAM sweep right now.

local DECOY = "flag{s3cr3t_th4t_l13s}"   -- known fake; ignored
local SET_TEXT = 0x8001947c               -- set_text(slot, fmt, ...)
local RAM_SIZE = 0x200000                 -- 2 MB main RAM
local seen = {}

-- read the 2MB RAM pointer (LuaJIT FFI uint8_t*)
local function memptr()
  local ok, p = pcall(PCSX.getMemPtr)
  if ok and p then return p end
  return nil
end

-- read a NUL/garbage-terminated printable C string at a KSEG-masked addr
local function readstr(mem, addr, maxlen)
  addr = addr & 0x1fffff
  if addr < 0 or addr >= RAM_SIZE then return "" end
  local out = {}
  for i = 0, (maxlen or 255) do
    local b = mem[addr + i]
    if b == nil or b < 0x20 or b > 0x7e then break end
    out[#out + 1] = string.char(b)
  end
  return table.concat(out)
end

-- is this string worth reporting?
local function interesting(s)
  if #s < 5 or #s > 200 then return false end
  if s == DECOY then return false end
  local low = s:lower()
  if s:find("{", 1, true) and s:find("}", 1, true) then return true end  -- bracketed
  for _, kw in ipairs({ "nite", "secret", "dead", "grave", "igloo", "flag", "fragment" }) do
    if low:find(kw, 1, true) then return true end
  end
  return false
end

local function report(tag, s)
  if seen[s] then return end
  seen[s] = true
  print(("[%s] %s"):format(tag, s))
  local low = s:lower()
  if s:find("{", 1, true) or low:find("nite", 1, true) then
    print("   *** CANDIDATE FLAG -> wrap as nite{...} lowercased if needed ***")
  end
end

-- full RAM sweep for flag-shaped printable runs
function scan()
  local mem = memptr()
  if not mem then print("scan: getMemPtr failed"); return end
  local run = {}
  local hits = 0
  for a = 0, RAM_SIZE - 1 do
    local b = mem[a]
    if b and b >= 0x20 and b <= 0x7e then
      run[#run + 1] = string.char(b)
    else
      if #run >= 5 then
        local s = table.concat(run)
        if interesting(s) then report("SCAN", s); hits = hits + 1 end
      end
      run = {}
    end
  end
  if #run >= 5 then
    local s = table.concat(run)
    if interesting(s) then report("SCAN", s) end
  end
  print(("scan: done (%d new candidate(s); %d uniques seen total)"):format(hits, (function() local n=0 for _ in pairs(seen) do n=n+1 end return n end)()))
end

-- breakpoint callback: dump the string args of set_text, then throttled scan
local hitcount = 0
local function on_set_text()
  local mem = memptr()
  if mem then
    local ok, regs = pcall(PCSX.getRegs)
    if ok and regs and regs.GPR then
      local g = regs.GPR
      local function reg(nm, idx)
        -- try ABI-name access, then numeric
        local v
        if g.n and g.n[nm] ~= nil then v = g.n[nm]
        elseif g.r and g.r[idx] ~= nil then v = g.r[idx] end
        return v
      end
      for _, pr in ipairs({ { "a1", 5 }, { "a2", 6 }, { "a3", 7 } }) do
        local v = reg(pr[1], pr[2])
        if v and v ~= 0 then
          local s = readstr(mem, v, 200)
          if interesting(s) then report("TEXT", s) end
        end
      end
    end
  end
  hitcount = hitcount + 1
  if hitcount % 25 == 0 then scan() end   -- periodic backup sweep
end

-- install the breakpoint (defensive: tolerate API shape differences)
local function install_bp()
  local ok, bp = pcall(function()
    return PCSX.addBreakpoint(SET_TEXT, 'Exec', 4, 'crawler_set_text', on_set_text)
  end)
  if ok and bp then
    print("hook: breakpoint on set_text @0x8001947c installed")
    return bp
  end
  -- fallback: some builds want the masked address
  ok, bp = pcall(function()
    return PCSX.addBreakpoint(SET_TEXT & 0x1fffff, 'Exec', 4, 'crawler_set_text', on_set_text)
  end)
  if ok and bp then
    print("hook: breakpoint installed (masked address)")
    return bp
  end
  print("hook: addBreakpoint failed on this build — use scan() manually instead.")
  print("      (Type  scan()  in this console whenever text is on screen.)")
  return nil
end

print("=== crawler_flag.lua loaded ===")
install_bp()
print("Running an initial RAM scan now; then play to the Old Graveyard / igloo")
print("and interact (O) with the dead. Watch for [TEXT]/[SCAN] lines, or type scan().")
scan()
