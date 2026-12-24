-- warp.lua for tools/tour.py: also logs every picture the game loads, and can end the run at a later screen.
--   FILE <path under data/>   a file read whole (2d pictures)      TEX <name under data/3d>   a raw texture
--   --var UNTIL=0x8006 [--var STAY=400]: stop STAY frames after that screen came up, with "UNTIL_OK"
-- Needs --var "WARP='<absolute path of warp.lua, forward slashes>'" (emu.py runs a copy of this file elsewhere).
local PC_OPEN_FILE = 0x0202F1DC -- r1 = path
local PC_READ_FILE = { [0x0202EF04] = "r2", [0x0202E7CC] = "r1" } -- the two routines that read a file, register of the path
local PC_LOAD_TEX = 0x0203708C  -- r1 = name
local PC_LOOP = 0x02056B24      -- r5 = screen manager, +0x14 the live screen object, its +8 = screen number

dofile(WARP)

local seen = {}
local function log_once(kind, register)
  local a, t = memory.getregister("arm9." .. register), {}
  for i = 0, 95 do
    local c = a ~= 0 and memory.readbyte(a + i) or 0
    if c < 33 or c > 126 then break end
    t[#t + 1] = string.char(c)
  end
  local line = kind .. " " .. table.concat(t)
  if #t > 0 and not seen[line] then seen[line] = true; L.log(line) end
end
L.on_exec(PC_OPEN_FILE, function() log_once("FILE", "r1") end)
for pc, register in pairs(PC_READ_FILE) do L.on_exec(pc, function() log_once("FILE", register) end) end
L.on_exec(PC_LOAD_TEX, function() log_once("TEX", "r1") end)

if UNTIL then
  local since, now = nil, 0
  L.on_frame(function(n)
    now = n
    if since and n - since >= (STAY or 400) then L.log("UNTIL_OK frame " .. n); L.stop() end
  end)
  L.on_exec(PC_LOOP, function()
    if since or now < 300 then return end
    local obj = memory.readdword(memory.getregister("arm9.r5") + 0x14)
    if obj ~= 0 and memory.readdword(obj + 8) == UNTIL then since = now end
  end)
end
