-- Hook for the skill's humanqa.py: logs every picture file the game loads, each time (playlog.py turns them into picture ids).
--   FILE <path under data/>   a file read whole (2d pictures)      TEX <name under data/3d>   a raw texture
-- Same addresses as tourlog.lua, without the warp.
local PC_OPEN_FILE = 0x0202F1DC -- r1 = path
local PC_READ_FILE = { [0x0202EF04] = "r2", [0x0202E7CC] = "r1" } -- the two routines that read a file, register of the path
local PC_LOAD_TEX = 0x0203708C  -- r1 = name

local seen = {}
local function note(kind, register)
  local a, t = memory.getregister("arm9." .. register), {}
  for i = 0, 95 do
    local c = a ~= 0 and memory.readbyte(a + i) or 0
    if c < 33 or c > 126 then break end
    t[#t + 1] = string.char(c)
  end
  if #t == 0 then return end
  local line = kind .. " " .. table.concat(t)
  if L.event then
    L.event(line) -- under humanqa.py: every read, so that a screen shown again is named again
  elseif not seen[line] then
    seen[line] = true
    L.log(line)
  end
end
L.on_exec(PC_OPEN_FILE, function() note("FILE", "r1") end)
for pc, register in pairs(PC_READ_FILE) do L.on_exec(pc, function() note("FILE", register) end) end
L.on_exec(PC_LOAD_TEX, function() note("TEX", "r1") end)
