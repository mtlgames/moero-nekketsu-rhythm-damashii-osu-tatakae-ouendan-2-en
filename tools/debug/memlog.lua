-- warp.lua plus a log of memory use, to see how much bigger the pictures may get (docs/re/graphics.md, Room):
--   HEAP <shot> free <bytes> largest <bytes>   least free main memory while that shot was on (only new lows of each shot)
-- Needs --var "WARP='<absolute path of warp.lua, forward slashes>'".
dofile(WARP)

local rd = memory.readdword
local P_HEAP = 0x02098EC8 -- the NitroSystem expanded heap everything is allocated from
local where, low, before = "-", {}, nil
L.on_exec(0x0205F6B8, function() -- opens a shot, r1 = its name
  local a, t = memory.getregister("arm9.r1"), {}
  for i = 0, 31 do
    local c = memory.readbyte(a + i)
    if c == 0 then break end
    t[#t + 1] = string.char(c)
  end
  where = table.concat(t)
end)
L.on_frame(function(n)
  local h = rd(P_HEAP)
  if h < 0x02000000 or h > 0x02400000 or rd(h) ~= 0x45585048 then return end -- "EXPH"
  local b, sum, big, count = rd(h + 0x24), 0, 0, 0
  while b ~= 0 and count < 4000 do
    local size = rd(b + 4)
    sum, big, count = sum + size, math.max(big, size), count + 1
    b = rd(b + 12)
  end
  -- A frame can end while the game rearranges the list, with its biggest block missing: count only what two frames show.
  local now = sum
  sum = math.max(sum, before or 0)
  before = now
  local l = low[where]
  if not l or sum < l - 2048 then low[where] = sum; L.log(string.format("HEAP %s free %d largest %d", where, sum, big)) end
end)
