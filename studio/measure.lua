--[[
  Measurements behind data/measured.json (run on the Play-mode server after bot_bench.lua is loaded:
  local AB = require(ServerScriptService.ObbyKnowledgeBench); local M = require(<this module>)(AB)).

  Every helper builds simple stages in bench coordinates (forward +z, start platform edge at z = 0)
  and returns plain tables. Results from 2026-12-15 are in data/measured.json and
  docs/measured_in_studio.md.
]]
return function(AB)
	local M = {}
	local fwd = Vector3.new(0, 0, 1)

	local function plat(len, z0, kind, top)
		-- platform 8 wide, 2 tall, from z0 to z0 + len, top at `top` (default 1)
		top = top or 1
		return { size = Vector3.new(8, 2, len), pos = Vector3.new(0, top - 1, z0 + len / 2), kind = kind }
	end

	local function spec(rig, lane, parts, spawn, ctrl, timeout)
		return {
			rig = rig,
			origin = Vector3.new(20000 + lane * 60, 1000, 0),
			parts = parts,
			spawn = spawn,
			ctrl = ctrl,
			timeout = timeout or 2.5,
		}
	end

	-- Jump rise, air time and flat travel from one running jump on a long platform.
	function M.basics(rig)
		local r = AB.batch({
			spec(rig, 1, { plat(80, -40) }, Vector3.new(0, 1, -36), function(s)
				local j = s.t > 0.8 and not s.mem.j
				if j then
					s.mem.j = true
				end
				return fwd, j
			end, 1.6),
			spec(rig, 2, { plat(80, -40) }, Vector3.new(0, 1, -36), function(s)
				return s.t < 0.8 and fwd or Vector3.zero, false
			end, 1.6),
		})
		local f = r[1].frames
		local y0, peak, tUp, tDown, z0, z1 = f[1][3], -1e9, nil, nil, nil, nil
		for _, fr in f do
			peak = math.max(peak, fr[3])
			if not tUp and fr[3] > y0 + 0.05 then
				tUp, z0 = fr[1], fr[4]
			end
			if tUp and not tDown and fr[1] > tUp + 0.1 and fr[3] <= y0 + 0.05 then
				tDown, z1 = fr[1], fr[4]
			end
		end
		local g = r[2].frames
		local tFull, zRelease
		for i = 2, #g do
			local v = (g[i][4] - g[i - 1][4]) / (g[i][1] - g[i - 1][1])
			if not tFull and v >= 15.5 then
				tFull = g[i][1]
			end
			if not zRelease and g[i][1] >= 0.8 then
				zRelease = g[i][4]
			end
		end
		return {
			rise = peak - y0,
			air_time = (tDown or 0) - (tUp or 0),
			flat_travel = (z1 or 0) - (z0 or 0),
			time_to_full_speed = tFull,
			stop_slide = g[#g][4] - (zRelease or 0),
		}
	end

	-- Latest jump: how far past the edge (root position) a jump still starts.
	function M.latestJump(rig)
		local specs, offs = {}, {}
		for o = 1.0, 3.0, 0.0625 do
			table.insert(offs, o)
			table.insert(specs, spec(rig, #offs, { plat(20, -20) }, Vector3.new(0, 1, -16), function(s)
				if not s.mem.j and s.pos.Z >= o then
					s.mem.j = true
					return fwd, true
				end
				return fwd, false
			end, 1.2))
		end
		local last = 0
		for i, r in AB.batch(specs) do
			for _, fr in r.frames do
				if fr[8] == "Jumping" then
					last = math.max(last, offs[i])
				end
			end
		end
		return last
	end

	-- Highest ledge reached by holding forward and jump into it.
	function M.ledge(rig)
		local specs, hs = {}, {}
		for h = 5, 10, 0.25 do
			table.insert(hs, h)
			table.insert(specs, spec(rig, #hs, {
				plat(20, -20),
				{ size = Vector3.new(8, h * 2, 10), pos = Vector3.new(0, 1, 5), kind = "goal" },
			}, Vector3.new(0, 1, -6), function(s)
				return fwd, s.t > 0.3
			end, 2))
		end
		local best = 0
		for i, r in AB.batch(specs) do
			if r.result == "cleared" then
				best = math.max(best, hs[i])
			end
		end
		return best
	end

	-- Long jump success rate per gap: straight hold-forward jump, random take-off point.
	function M.longJump(rig, tries, seed)
		local rng = Random.new(seed or 7)
		local tally = {}
		for _ = 1, math.ceil((tries or 30) / 10) do
			local specs, meta = {}, {}
			for g = 9, 13, 0.25 do
				for _ = 1, 10 do
					local off = 0.75 + rng:NextNumber() * 1.25
					table.insert(meta, g)
					table.insert(specs, spec(rig, #meta, { plat(20, -20), plat(20, g, "goal") }, Vector3.new(0, 1, -16), function(s)
						if not s.mem.j and s.pos.Z >= off then
							s.mem.j = true
							return fwd, true
						end
						return fwd, false
					end))
				end
			end
			for i, r in AB.batch(specs) do
				local g = meta[i]
				tally[g] = tally[g] or { cleared = 0, tries = 0, no_climb = 0 }
				tally[g].tries += 1
				if r.result == "cleared" then
					tally[g].cleared += 1
					local yAt
					for _, fr in r.frames do
						if fr[4] >= g and not yAt then
							yAt = fr[3] - r.frames[1][3]
						end
					end
					if yAt and yAt > -0.3 then
						tally[g].no_climb += 1
					end
				end
			end
			task.wait(0.5)
		end
		return tally
	end

	-- Largest wall thickness (stickout 0) or stickout (wall 1) the bot clears, growing the size in steps
	-- and searching controller params around the last successes (cross-entropy style).
	function M.wrapLimit(rig, what, seed)
		local stage = function(size)
			local w, so = (what == "wall") and size or 1, (what == "stickout") and size or 0
			return {
				parts = {
					{ size = { 6, 2, 6 }, position = { -3, 0, -3 }, kind = "safe" },
					{ size = { w, 24, 20 + so }, position = { w / 2, 11, (-20 + so) / 2 }, kind = "wall" },
					{ size = { 6, 2, 6 }, position = { w + 3, 0, -3 }, kind = "goal" },
				},
				spawn = { -1.15, 1, -5 },
				search = {
					dx = { -0.85, 0.85 }, off = { 0, 2.5 }, a0 = { -0.3, 0.8 }, a1 = { -0.2, 1.6 }, t1 = { 0, 0.45 },
					a2 = { 0.6, 2.6 }, t2 = { 0, 0.5 }, a3 = { 1.5, 3.4 },
				},
				timeout = 2.5,
			}
		end
		local size = (what == "wall") and 4 or 0.5
		local best, log = nil, {}
		local fails = 0
		while fails < 2 do
			local res = AB.solveStage(stage(size), rig, { seed = seed or 11, n = 150, rounds = 2 })
			table.insert(log, { size = size, solved = res.elite_count and res.elite_count > 0, elite = res.elite_count or 0 })
			if res.elite_count and res.elite_count > 0 then
				best = size
				size += 0.5
				fails = 0
			else
				fails += 1
			end
			task.wait(0.2)
		end
		return best, log
	end

	return M
end
