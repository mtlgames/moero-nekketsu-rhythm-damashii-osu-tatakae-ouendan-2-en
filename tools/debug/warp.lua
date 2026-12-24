-- Debug warp: from a cold boot, leave the first screen and make the game itself switch to any of its screens.
--   emu.py ROM --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='intro_s05'" --frames 900 --sheet
--   scene names: tools/debug/scenes.tsv; what the numbers mean: docs/re/screens.md
--   options, each --var NAME=1: GOD (life bar stays full), FAIL (life bar stays empty: game over)
--   HIT=0..3: every note counts as 300, 100, 50, miss without touching; SPIN=1: the pen keeps circling (spinners)
--   TEAM=0..1 (ours, the rivals) overrides the stage's team, COMBO=29: cheerleaders at once, FAIL=1 on easy: the captain
--   SEND=1..3 (demo_send): connected consoles
--   DIALOG=0.. every dialog shows this state (its question, its buttons, its answer..)
--   KEEP=1: the scene leaves the save as it was loaded (emu.py --sav)   LIFE=12: life bar pinned to 12 %
--   NAMECHAR=0x57: the made-up players of wireless play are called WWWWWWWWWW
--   STAGE=0..18 (the game's stage order) overrides the stage, e.g. of result_a
--   REVIEW=4000 (over_review): the time of the failure (game state +0xB0); the review starts 600 before it
--   DIFF=0..3 (easy, normal, hard, extra) overrides a scene's difficulty, SCORE=1500000 its total score (rank title)
-- Any screen by number, for exploring: --var GO=0x4007 [--var STAGE=5] [--var MODE=2] [--var LINK=1] [--var ALL=1]
-- Shot viewer: any movie shots by name, in the game's own player, one after another in one boot:
--   --var "VIEW='s01/OP_01_02 misc/title'" [--var HOLD=60] [--var EVERY=30]
--   logs "SHOWN <shot> frame <n>", writes v_<shot>_<frame of the shot>.png (EVERY frames apart, up to HOLD; HOLD=0 plays
--   the whole shot; one shot's own: 's01/OP_01_02:200') and stops after the last one with "VIEW_DONE <count>".
-- SNAP=30: also a picture every 30 frames from the warp on, s_<frame>.png (not SHOTS: emu.py's driver owns that name).
-- scene_states.py passes SCENE_FLAG/SCENE_VAL: a RAM byte, or below 0x1000 an offset into the live screen object
--   (0x8 = low byte of the screen number). SCENE_OK also needs the right screen number and the files in `want` opened.
-- Lua 5.1 (DeSmuME). Addresses are the original ROM's ARM9: a build that moves code must keep these or update them.

local PC_LOOP = 0x02056B24      -- main loop, r0 = what the current screen's update returned, r5 = screen manager
local PC_OPEN_SHOT = 0x0205F6B8 -- r1 = name of the .omv to open
local PC_OPEN_FILE = 0x0202F1DC -- r1 = path of any file; the hook on the list opener (0x0205DFF8) does not always fire
local PATH_BUFFER = 0x0209D4FC  -- where the picture loaders build a file's path
local P_GAME, P_SAVE, P_LINK = 0x020A7A88, 0x020A7A84, 0x020A79B0
local P_NEXT = 0x020A7FB4       -- what the game decided to show after a stage
local GOTO = 0xE0010000
local NOTICE, TITLE, LOBBY, INTRO, PLAY = 0x7, 0x2000, 0x805, 0x8002, 0x8000
local STAGES, DIFFS = 19, 4

local rb, rw, rd = memory.readbyte, memory.readword, memory.readdword
local wb, ww, wd = memory.writebyte, memory.writeword, memory.writedword
local function reg(r) return memory.getregister("arm9." .. r) end
local function cstr(a)
  local t = {}
  for i = 0, 63 do
    local c = rb(a + i)
    if c == 0 then break end
    t[#t + 1] = string.char(c)
  end
  return table.concat(t)
end

-- Scenes -----------------------------------------------------------------------------------------------------------
-- id: screen number. diff, stage (0-18, story order), mode (0 alone, 1 co-op, 2 versus): the game state. clears:
-- stages cleared at diff. score: total score (sets the rank title). all: every stage cleared at every difficulty.
-- link: pretend three other players are connected. want: files the screen must open. life: life bar pinned to n %.
-- hits: result counts {300, 100, 50, miss}. taps: {frame after arrival, route step, frames held}. live: the number the
-- screen reports, when not its id. after: the number of a later screen that ends the scene. settle: frames to let it
-- draw once reached (default 150). pick: open the map's card of the stage. phases: how each part of a song went, 0 good,
-- 1 bad (chooses the clear scene). bonus: number of the bonus stage that just opened. album: part of the album,
-- 7 stages, 8 areas, 9 special. via: more screens to pass through first.
local NAMES = { "OS01", "OS02", "OS04", "OS06", "OS08", "OS10", "OSB02", "OS11", "OS03", "OS07", "OS14", "OS12", "OS13",
                "OS05", "OS15A", "OS15B", "OSB03", "OSB01", "OS09" }
local SCENES = {
  notice = { id = NOTICE, settle = 200 },
  logo = { id = 0x1, want = { "misc/logo" } },
  title = { id = TITLE, want = { "misc/title" } },
  menu = { id = 0x2001 },
  close = { id = 0x2004, want = { "misc/close" } },
  difficulty = { id = 0x2002 },
  difficulty_all = { id = 0x2002, all = true },
  map_all = { id = 0x2003, all = true },
  ending = { id = 0x2009, want = { "misc/endroll0" } },
  ending_all = { id = 0x2009, all = true, want = { "misc/endroll1" } },
  -- play
  over = { id = 0x8005, want = { "govr/OS01" } },
  result = { id = 0x8006, hits = { 100, 0, 0, 0 } },
  tutorial = { id = 0x8001, live = PLAY, diff = 4, stage = 0xFFFFFFFF, want = { "seq/TUT_t" } },
  pause = { id = PLAY, life = 100, want = { "seq/OS01" }, taps = { { 330, "start", 6 } } },
  lose = { id = PLAY, life = 0, after = 0x8005, want = { "govr/OS01" } }, -- a real loss, from play to game over
  outro = { id = 0x8003, stage = 15, settle = 400,want = { "outro/OS15B" } },
  replay_save = { id = 0x8007 },
  -- options
  options = { id = 0x4000 },
  erase = { id = 0x4001 },
  config = { id = 0x4002 },
  records = { id = 0x4003 },
  records_all = { id = 0x4003, all = true },
  rank = { id = 0x4004 },
  rank_max = { id = 0x4004, score = 100000000 },
  demo = { id = 0x4005 },
  demo_send = { id = 0x400C },
  gallery = { id = 0x4006 },
  gallery_all = { id = 0x4006, all = true },
  gallery_stages = { id = 0x4007, all = true, album = 7 },
  gallery_areas = { id = 0x4007, all = true, album = 8 },
  gallery_photos = { id = 0x4007, all = true, album = 9 },
  gallery_level = { id = 0x4008, all = true },
  replays = { id = 0x4009 },
  replay_broken = { id = 0x400A, live = 0x4002 }, -- the replay menu's dialogs give themselves this number
  replay_receive = { id = 0x400B, live = 0x4002 },
  -- wireless, every player with a cartridge
  link_menu = { id = 0x800 },
  link_role_coop = { id = 0x801, mode = 1 },
  link_role_vs = { id = 0x801, mode = 2 },
  link_replay = { id = 0x802 },
  link_team_coop = { id = 0x803, mode = 1, link = true },
  link_team_vs = { id = 0x803, mode = 2, link = true },
  link_host_vs = { id = 0x804, mode = 2 },
  link_host_coop = { id = LOBBY, mode = 1 },
  link_wait_coop = { id = 0x806, mode = 1, link = true },
  link_wait_vs = { id = 0x806, mode = 2, link = true },
  link_result_coop = { id = 0x807, mode = 1, link = true },
  link_result_vs = { id = 0x807, mode = 2, link = true },
  link_level_coop = { id = 0x808, mode = 1, link = true },
  link_level_vs = { id = 0x808, mode = 2, link = true, all = true },
  link_songs_coop = { id = 0x809, mode = 1, link = true, all = true },
  link_songs_vs = { id = 0x809, mode = 2, link = true, all = true }, -- the strip of songs stays hidden: made-up players
  link_play_coop = { id = PLAY, mode = 1, link = true, life = 100, want = { "seq/OS01" } },
  link_play_vs = { id = PLAY, mode = 2, link = true, life = 100, settle = 400 },
  link_load = { id = 0x2, mode = 2, link = true },
  -- wireless, as a guest
  guest_search_vs = { id = 0x1000, mode = 2 },
  guest_search_coop = { id = 0x1002, mode = 1 },
  guest_wait_coop = { id = 0x1001, mode = 1, link = true },
  guest_wait_vs = { id = 0x1001, mode = 2, link = true },
  guest_team_coop = { id = 0x1003, mode = 1, link = true },
  guest_team_vs = { id = 0x1003, mode = 2, link = true },
  guest_songs_coop = { id = 0x1004, mode = 1, link = true },
  guest_songs_vs = { id = 0x1004, mode = 2, link = true },
  link_lost = { id = 0x1005 },
}
-- the same screens after touching them: what each choice says, the dialogs and the pages behind a button
local function touched(name, base, taps, more)
  local s = {}
  for k, v in pairs(SCENES[base]) do s[k] = v end
  for k, v in pairs(more or {}) do s[k] = v end
  s.taps = {}
  for i, t in ipairs(taps) do s.taps[i] = { t[1], t[2], 6 } end
  SCENES[name] = s
end
touched("difficulty_easy", "difficulty_all", { { 100, "t185,158" } })
touched("difficulty_hard", "difficulty_all", { { 100, "t185,88" } })
touched("difficulty_extra", "difficulty_all", { { 100, "t185,50" } })
touched("options_config", "options", { { 100, "t125,75" } })
touched("options_rank", "options", { { 100, "t208,42" } })
touched("options_demo", "options", { { 100, "t45,108" } })
touched("options_replays", "options", { { 100, "t125,142" } })
touched("options_gallery", "options", { { 100, "t205,108" } })
touched("gallery_scenes", "gallery_all", { { 100, "t182,75" } })
touched("gallery_super", "gallery_all", { { 100, "t114,150" } })
touched("gallery_stage", "gallery_stages", { { 100, "t70,50" }, { 180, "t240,176" } })
touched("gallery_area", "gallery_areas", { { 100, "t45,50" }, { 180, "t240,176" } }, { want = { "block/0_n" } })
touched("gallery_photo", "gallery_photos", { { 100, "t45,50" }, { 180, "t240,176" } })
touched("records_stage", "records_all", { { 100, "t55,42" } })
touched("records_detail", "records_all", { { 100, "t55,42" }, { 180, "t230,176" } })
touched("erase_yes", "erase", { { 100, "t86,134" } })
touched("replay_save_slot", "replay_save", { { 100, "t228,178" } })
touched("link_menu_replay", "link_menu", { { 100, "t183,87" } }, { all = true })
touched("link_menu_coop", "link_menu", { { 100, "t125,150" } })
touched("pause_quit", "pause", { { 330, "start" }, { 420, "t128,130" } }, { after = 0x2003 })
-- the skip button jumps to the "again?" question: yes, no, review
local SKIP = { 160, "t246,184" }
touched("over_again", "over", { SKIP, { 300, "-" } })
touched("over_yes", "over", { SKIP, { 420, "t72,88" } }, { after = PLAY, want = { "seq/OS01" } })
touched("over_no", "over", { SKIP, { 420, "t182,88" } }, { after = 0x2003 })
touched("over_review", "over", { SKIP, { 420, "t106,168" } }, { after = PLAY })
touched("review_pause", "over", { SKIP, { 420, "t106,168" }, { 1300, "start" } }, { after = PLAY })
touched("result_save", "result", { { 600, "t126,177" } }, { after = 0x8007 })
touched("result_next", "result", { { 600, "t238,176" } }, { after = 0x2006 })
-- with a replay recorded by the game itself: saved, then its menu
touched("replay_save_ask", "replay_save", { { 100, "t145,42" }, { 200, "t228,178" } }, { via = { PLAY } })
touched("replay_saved", "replays", { { 100, "t145,42" } }, { via = { PLAY, 0x8007 } })
SCENES.link_replay_saved = { id = 0x802, via = { PLAY, 0x8007 } }
SCENES.over, SCENES.result = nil, nil -- only bases
for i, n in ipairs(NAMES) do
  local s = i - 1
  SCENES["card_" .. n] = { id = 0x2003, stage = s, all = true, pick = true, want = { "preview/" .. n .. "_n" } }
  SCENES["intro_" .. n] = { id = INTRO, stage = s, want = { "intro/" .. n } }
  SCENES["play_" .. n] = { id = PLAY, stage = s, life = 100, want = { "seq/" .. n } }
  SCENES["clear_" .. n] = { id = 0x8004, stage = s, settle = 300, phases = { 0, 0 }, want = { "clr/" .. n .. "_nSG" } }
  SCENES["over_" .. n] = { id = 0x8005, stage = s, want = { "govr/" .. n } }
end
-- The finale's first part opens no card (0x020ABD84 starts it at once) and has no clear scene (the second part follows).
-- The second part's intro list is a placeholder: one frame of a "forbidden" sign (shot test/test).
SCENES.card_OS15A, SCENES.clear_OS15A, SCENES.intro_OS15B = nil, nil, nil
SCENES.clear_mixed ={ id = 0x8004, phases = { 0, 1 }, want = { "clr/OS01_n" } }
SCENES.clear_bad = { id = 0x8004, phases = { 1, 1 }, want = { "clr/OS01_nBD" } }
for i, hits in ipairs({ { 100, 0, 0, 0 }, { 100, 5, 0, 1 }, { 100, 25, 0, 5 }, { 100, 45, 0, 9 }, { 9, 0, 0, 90 } }) do
  SCENES["result_" .. ("sabcd"):sub(i, i)] = { id = 0x8006, hits = hits, settle = 540 } -- the rank stamp comes last
end
local RANK_AT = { 400000, 1500000, 3000000, 6000000, 10000000, 15000000, 20000000, 25000000, 35000000, 50000000, 70000000, 100000000 }
for i, score in ipairs(RANK_AT) do
  SCENES[string.format("rankup_%02d", i)] = { id = 0x2005, score = score, settle = 300, want = { string.format("rnk/LV_%02d", i - 1) } }
end
for i, clears in ipairs({ 0, 1, 4, 7, 11, 12, 14, 15 }) do -- stages cleared when each of the map's areas opens
  SCENES["map_" .. (i - 1)] = { id = 0x2003, clears = clears, stage = clears, pick = clears >= 14 } -- the finale's globe
  SCENES["block_" .. (i - 1)] = { id = 0x2006, clears = clears, want = { string.format("block/%d_n", i - 1) } }
end
touched("card_ok", "map_0", { { 260, "t124,86" }, { 460, "t241,174" } }, { after = INTRO, want = {} }) -- HELP! turns into 押忍
SCENES.block_end = { id = 0x2008, clears = 15, want = { "block/7_n" } }
for _, s in ipairs({ 16, 17, 18 }) do -- "a new request": the three bonus stages
  SCENES["bonus_" .. NAMES[s + 1]] = { id = 0x2007, all = true, bonus = s, want = { "bonus/" .. NAMES[s + 1] } }
end

-- Game state and save ------------------------------------------------------------------------------------------------
local CLEARED, OPEN = 3, 1
local AREA_OF = { 0, 1, 1, 1, 2, 2, 2, 3, 3, 3, 3, 4, 5, 5, 6, 7 } -- map area of each story stage
-- 1 = the rival team's stages: the count-in shot of their script is cmc/CM_01B, not CM_01A. The map sets this on a touch.
local TEAM_OF = { [1] = 1, [3] = 1, [6] = 1, [8] = 1, [10] = 1, [13] = 1, [16] = 1, [18] = 1 }
local function set_state(s)
  local g, save = rd(P_GAME), rd(P_SAVE)
  local diff = DIFF or s.diff or 1
  wd(g, diff)
  local stage = STAGE or s.stage or 0
  wd(g + 4, TEAM or TEAM_OF[stage] or 0)
  wd(g + 8, stage)
  wd(g + 0xCC, s.mode or 0)
  local function record(stage, d, state, rank, score)
    local r = save + 0x10 + stage * 0xA0 + d * 0x28
    wd(r, score)
    for i, n in ipairs({ 321, 45, 6, 7, 123, 89, 10 }) do ww(r + 0xA + 2 * i, n) end
    wb(r + 0x1D, state)
    wb(r + 0x1E, 1)     -- every part of the song went well: its picture is in the album
    wb(r + 0x1F, rank)
  end
  if s.clears and not KEEP then
    local area = AREA_OF[s.clears + 1] or 7
    for i = 0, 15 do
      if i < s.clears then record(i, diff, CLEARED, i % 5, 100000 + 11111 * i)
      elseif AREA_OF[i + 1] <= area then wb(save + 0x10 + i * 0xA0 + diff * 0x28 + 0x1D, OPEN) end
    end
    wb(save + 0xBF0 + diff, area) -- the area's opening scene was seen
  end
  if SCORE or s.score then record(0, 0, CLEARED, 0, SCORE or s.score) end
  if s.all and not KEEP then
    for i = 0, STAGES - 1 do for d = 0, DIFFS - 1 do record(i, d, CLEARED, (i + d) % 5, 1234567 + 11111 * i) end end
    for d = 0, DIFFS - 1 do wb(save + 0xBF0 + d, 7) end
    wb(save + 0xF, 1)   -- "against replay data" can be chosen
    wb(save + 0xBF4, 1)
  end
  if s.bonus then wb(rd(P_NEXT) + 7, s.bonus) end
  if s.album then wb(rd(P_NEXT) + 0xB, s.album) end
  if s.phases then
    wd(g + 0x84, #s.phases)
    for i, bad in ipairs(s.phases) do ww(rd(g + 0x7C) + 4 * i - 2, 1 - bad) end
  end
  if s.hits then
    local p = g + 0xD0
    for i, n in ipairs(s.hits) do ww(p + 0x28 + 2 * i, n) end
    ww(p + 0x26, 123)
    ww(p + 0x38, 45)
    ww(p + 0x3A, 67)
    wd(p + 0x3C, 9876543)
  end
end
local function set_life(percent)
  local g = rd(P_GAME)
  local v = math.max(0x1000, math.floor(rd(g + 0x158) * percent / 100))
  for _, p in ipairs({ 0xD0, 0x174, 0x1B8 }) do for o = 0x14, 0x1C, 4 do wd(g + p + o, v) end end
end
-- The wireless library is really on (the host lobby started it); only the players are made up.
local function fake_link()
  local g, w = rd(P_GAME), rd(P_LINK)
  if w == 0 then return end
  wd(w + 8, 6)
  local list = rd(w + 0x54)
  for i = 0, 3 do
    wb(g + 0x170 + i, i)
    local p = g + 0x202 + i * 0x1A
    wb(p, 1)
    wb(p + 4, i)
    for k = 0, 9 do ww(p + 6 + 2 * k, NAMECHAR or 0x41 + i) end
    if i > 0 and list ~= 0 and rd(w + 0x5C) == 4 then
      wd(list + i * 0x24, 1)
      for k = 0, 9 do ww(list + i * 0x24 + 4 + 2 * k, NAMECHAR or 0x41 + i) end
    end
  end
end

-- Main loop hook -----------------------------------------------------------------------------------------------------
local scene
if LIST then -- LIST=1: every scene with the line it needs in scenes.tsv (check.py compares them)
  for name, s in pairs(SCENES) do L.log(string.format("HAS %s\t8=%02X", name, (s.after or s.live or s.id) % 256)) end
  L.stop()
end
if GO then scene = { id = GO, stage = STAGE, mode = MODE, link = LINK, all = ALL, live = LIVE }
elseif SCENE and SCENE ~= "" then scene = SCENES[SCENE] or error("warp.lua: no scene " .. tostring(SCENE)) end
local n0 = 0              -- frame
local cur, id = 0, -1     -- live screen object and its number
local seen_at = 0         -- frame the live object was first seen
local phase = scene and "walk" or "none"
local opened = {}         -- files opened since the warp
local target              -- number of the screen that proves the scene
local arrived             -- frame the scene's screen came up
local view, vi, vname, vlen, vopen = nil, 0, nil, 0, 0
local holds = {}          -- a shot's own HOLD: VIEW='s01/OP_01_02:200'
local view_at = 0         -- frame the current shot was asked for

local function go(num) memory.setregister("arm9.r0", GOTO + num) end
if VIEW then
  view = {}
  for w in VIEW:gmatch("%S+") do
    local name, hold = w:match("^(.-):(%d+)$")
    view[#view + 1] = name or w
    holds[#view] = tonumber(hold)
  end
  scene, phase = { id = INTRO }, "walk"
end

-- The screens to pass through first: the headphone notice (it can be left for any screen), the title, which leaves the
-- displays and the sound the way menus expect them, and for wireless screens the host lobby.
local path, step = { NOTICE }, 1
if scene and scene.id ~= NOTICE then
  if scene.id ~= TITLE and scene.id ~= 0x1 then path[2] = TITLE end
  if scene.link then path[#path + 1] = LOBBY end
  for _, num in ipairs(scene.via or {}) do path[#path + 1] = num end
end
local WAIT = { [NOTICE] = 30, [LOBBY] = 90, [PLAY] = 240, [0x8007] = 420 }
local SAVE_TAPS = { { 100, "t145,42", 6 }, { 200, "t228,178", 6 }, { 300, "t86,134", 6 } } -- on the way through 0x8007
local function press(taps)
  local t = 0
  for _, tap in ipairs(taps) do
    L.press("-", tap[1] - t)
    L.press(tap[2], tap[3])
    t = tap[1] + tap[3]
  end
end

local function next_shot()
  vi = vi + 1
  vname = view[vi]
  vopen, vlen = 0, 0
  if not vname then
    L.log("VIEW_DONE " .. #view)
    phase = "end"
    L.stop()
    return
  end
  set_state(scene)
  go(INTRO)
  phase, view_at = "view_load", n0
end

L.on_exec(PC_LOOP, function()
  local obj = rd(reg("r5") + 0x14)
  local num = obj ~= 0 and rd(obj + 8) or -1
  local ret = reg("r0")
  if obj ~= cur or num ~= id then
    cur, id, seen_at = obj, num, n0
    L.log(string.format("screen %x frame %d", id, n0))
    if phase == "walk" and step > 1 and id == 0x8007 and path[step] == id then press(SAVE_TAPS) end
  end
  if phase == "walk" and id == path[step] and n0 - seen_at >= (WAIT[id] or 30) then
    if scene.link and id == LOBBY then fake_link() end
    set_state(scene)
    step = step + 1
    if path[step] then
      go(path[step])
    elseif view then
      next_shot()
    elseif scene.id == id then
      phase, target = "there", id
    else
      phase = "load"
      opened = {}
      go(scene.id)
    end
  elseif phase == "load" and id == (scene.live or scene.id) then
    target = scene.after or id
    phase = "there"
    L.log("WARP " .. (SCENE or "-") .. " frame " .. n0)
  elseif phase == "view_load" and id == INTRO and vopen > 0 then
    phase, seen_at = "view", n0 -- the new screen object can sit at the old one's address, so set the time here
    local list = obj + 0x44     -- the list player: +0 timeline (16 bytes per entry, start frame first), +0x14 shots
    vlen = rd(rd(rd(list + 0x14)) + 4)
    wd(rd(list) + 0x10, 0x7FFFFFFF) -- the host's second shot never starts
  elseif phase == "view" then
    local t = n0 - seen_at
    local hold = holds[vi] or HOLD or 60
    local last = hold == 0 and vlen or math.min(vlen, hold)
    if t > 0 and (t % (EVERY or 30) == 0 and t <= last or t == last) then
      L.shot(string.format("v_%s_%05d.png", vname:gsub("/", "-"), t))
    end
    if t >= last then
      L.log(string.format("SHOWN %s length %d frame %d", vname, vlen, n0))
      next_shot()
      return
    end
    if ret ~= 0 then memory.setregister("arm9.r0", 0) end -- the host list ended first: keep the shot up
  end
end)

L.on_exec(PC_OPEN_FILE, function()
  local list = cstr(reg("r1")):match("^data/(.+)%.oml$")
  if list then
    list = list:gsub("^mov/", "")
    opened[list] = true
    L.log("LIST " .. list)
  end
end)
L.on_exec(PC_OPEN_SHOT, function()
  local a = reg("r1")
  if phase == "view_load" then
    vopen = vopen + 1 -- the host list (stage 1's intro) opens three shots: the first becomes the one to view
    if vopen == 1 then for i = 1, 31 do wb(a + i - 1, vname:byte(i) or 0) end end
  end
  local shot = cstr(a)
  opened[shot] = true
  L.log("SHOT " .. shot)
end)

-- HIT=0..3: every beat, slide and spinner ends as 300, 100, 50 or a miss, whatever is touched. The three places of the play
-- code (overlay 5) that hand a result to the scoring (0x020BAAD0).
if HIT then
  local function hit(pc, change) L.on_exec(pc, function() if id == PLAY then change() end end) end
  hit(0x020BA404, function() ww(reg("r5") + 0x42, HIT) end)
  hit(0x020B7900, function() memory.setregister("arm9.r7", HIT) end)
  hit(0x020BD848, function() memory.setregister("arm9.r4", HIT) end)
end
-- DIALOG=0..: every dialog that opens shows this state (its controls are named "<state>--").
if DIALOG then
  L.on_exec(0x0207F518, function() memory.setregister("arm9.r2", DIALOG) end)
  L.on_exec(0x0207F5A4, function() memory.setregister("arm9.r0", 0) end) -- the buttons too, whatever was chosen
end
if SEND then -- demo_send: so many consoles are connected, so the send button comes up
  L.on_exec(0x020ACF90, function() if id == 0x400C then memory.setregister("arm9.r6", SEND) end end)
end
-- COMBO=29: the display counts 29 more in a row than there are; at 30, 60, 100.. the cheerleader comes in.
if COMBO then
  L.on_exec(0x020B3C48, function()
    local r = reg("r2")
    if id == PLAY and r > 0 then memory.setregister("arm9.r2", r + COMBO) end
  end)
end
-- SWAP='2d/bg/opt_bg1.NSCR=2d/bg/guide.NSCR ..' loads other picture files in place of a screen's own: for pictures that
-- only a second console can bring up. Names as in script/pictures.tsv, without the `_` at the end; layouts too
-- (menu/delete_dlg.gui=menu/quit_dlg.gui). SCROLL=256 shows the right half of wide backdrops on the upper screen.
if SCROLL then
  L.on_frame(function() for a = 0x04001010, 0x0400101C, 4 do ww(a, SCROLL) end end)
end
if SWAP then
  local swaps = {}
  for from, to in SWAP:gmatch("(%S-)=(%S+)") do swaps["data/" .. from] = "data/" .. to end
  local function swap(reg_name)
    local a = reg(reg_name)
    local name, tail = cstr(a):match("^(.-)(_?)$")
    local to = swaps[name]
    if to then
      to = to .. tail
      for i = 1, #to + 1 do wb(PATH_BUFFER + i - 1, to:byte(i) or 0) end
      memory.setregister("arm9." .. reg_name, PATH_BUFFER) -- a layout's path is a constant elsewhere
      L.log("SWAP " .. to)
    end
  end
  L.on_exec(0x0202EF04, function() swap("r2") end) -- the two routines that read a file
  L.on_exec(0x0202E7CC, function() swap("r1") end)
end

-- Every frame --------------------------------------------------------------------------------------------------------
local function reached()
  if phase ~= "there" or id ~= target then return false end
  for _, f in ipairs(scene.want or {}) do
    local hit = opened[f]
    if f:sub(-1) == "*" then
      for name in pairs(opened) do hit = hit or name:sub(1, #f - 1) == f:sub(1, -2) end
    end
    if not hit then return false end
  end
  if scene.taps and n0 - arrived <= scene.taps[#scene.taps][1] + 30 then return false end
  if not SCENE_FLAG then return true end
  return rb(SCENE_FLAG < 0x1000 and cur + SCENE_FLAG or SCENE_FLAG) == SCENE_VAL
end

local last, ok_at
L.on_frame(function(n)
  n0 = n
  if SNAP and n % SNAP == 0 and (phase == "load" or phase == "there") then L.shot(string.format("s_%05d.png", n)) end
  if scene and scene.link and (phase == "walk" and step > 3 or phase == "load" or phase == "there") then fake_link() end
  if scene and phase == "there" then
    if id == PLAY and (scene.life or GOD or FAIL) then
      set_life(FAIL and 0 or LIFE or scene.life or 100)
    end
    if scene.pick and arrived and n == arrived + 60 then -- +0x54 = the 3D map: +0x30 its 19 people, +0x7C the chosen one
      local map = rd(cur + 0x54)
      wd(rd(P_GAME) + 8, scene.stage)
      wd(map + 0x7C, rd(map + 0x30 + 4 * scene.stage))
    end
    if not arrived then
      arrived = n
      press(scene.taps or {})
      for i = 1, SPIN and 6000 or 0 do -- a circle in 10 steps of 1 frame
        L.press(string.format("t%d,%d", 128 + 55 * math.cos(i * 0.628), 100 + 55 * math.sin(i * 0.628)), 1)
      end
    end
  elseif GOD and id == PLAY then
    set_life(100)
  end
  if REVIEW and id == 0x8005 then wd(rd(P_GAME) + 0xB0, REVIEW) end
  if phase == "view_load" and n - view_at > 900 then -- a name with no file hangs the game's loader
    L.log("VIEW_FAIL " .. vname .. ": no such shot?")
    phase = "end"
    L.stop()
  end
  if SCENE_FLAG and scene then
    local ok = reached()
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. SCENE .. " frame " .. n)
      last, ok_at = ok, n
    end
    -- reached: let it draw, then end the run (the frames in scenes.tsv are only the limit)
    if ok and n - ok_at >= (SETTLE or scene.settle or 150) then L.stop() end
  elseif SCENE_FLAG then -- a save case: only the flag
    local ok = rb(SCENE_FLAG < 0x1000 and cur + SCENE_FLAG or SCENE_FLAG) == SCENE_VAL
    if ok ~= last then L.log((ok and "SCENE_OK - frame " or "SCENE_FAIL - frame ") .. n); last = ok end
  end
end)
