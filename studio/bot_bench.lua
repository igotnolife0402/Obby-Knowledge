--[[
  Obby-Knowledge bot bench (Roblox Studio, Server side, Play mode).

  What it does
    Builds practice stages far away from the place's own content (X >= 20000, Y = 1000),
    drives server-owned NPC rigs (R6 and R15, default HumanoidDescription) through them with
    Humanoid:Move and Humanoid.Jump, records every frame, and searches for inputs that clear
    each stage. Nothing is saved: run it in Play mode, then stop play.

  How it is run
    studio/README.md explains the steps. In short: start Play, run this file on the
    Server data model (it sets _G.AB), then call _G.AB.solveStage(stageJson) or the measurement
    helpers. Results come back as JSON strings that practice/import_studio.py writes into
    practice/stages and practice/runs.

  Character settings
    Rigs are made with Players:CreateHumanoidModelFromDescription and then set to the
    StarterPlayer defaults: UseJumpPower = false, JumpHeight = 7.2, WalkSpeed = 16.
    Workspace.Gravity is the place's value (196.2 by default).

  Frame format (one array per Heartbeat, about 60 per second)
    { t, x, y, z, moveX, moveZ, jump(0/1), humanoidState }   positions are the HumanoidRootPart
    centre in stage coordinates (stage origin subtracted).

  Controller ("waypoint headings")
    Stage coordinates: the start platform's front edge is z = 0 and forward is +z.
    A heading angle a gives the move direction (sin a, 0, cos a): 0 = forward (+z), pi/2 = +x.
      dx   sideways start offset from the stage spawn
      off  jump when the root's z reaches this value (negative = before the edge)
      a0   heading while running up
      a1, t1   heading for the first t1 seconds of the jump
      a2, t2   heading for the next t2 seconds
      a3   heading for the rest of the jump
      jump false = never jump (walking stages such as tightropes)
]]

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local HttpService = game:GetService("HttpService")

local AB = {}
_G.AB = AB

local BASE = Vector3.new(20000, 1000, 0)
local folder = workspace:FindFirstChild("ObbyKnowledgeBench") or Instance.new("Folder")
folder.Name = "ObbyKnowledgeBench"
folder.Parent = workspace
AB.folder = folder

AB.rigs = {}
for _, rt in { Enum.HumanoidRigType.R6, Enum.HumanoidRigType.R15 } do
	AB.rigs[rt.Name] = Players:CreateHumanoidModelFromDescription(Instance.new("HumanoidDescription"), rt)
end

local function r2(v)
	return math.floor(v * 100 + 0.5) / 100
end

local function heading(a)
	return Vector3.new(math.sin(a), 0, math.cos(a))
end
AB.heading = heading

-- Run one trial. spec = { rig, origin (Vector3), parts = {{size, pos, kind}}, spawn (Vector3, feet, stage coords),
--   ctrl = function(s) -> moveDir, jump, timeout, record, ws, jh }
-- kinds: "safe" (default), "kill" (touch = death), "goal" (standing on it = cleared), "wall" (safe, just named)
function AB.run(spec, done)
	local model = AB.rigs[spec.rig]:Clone()
	local hum = model:FindFirstChildOfClass("Humanoid")
	hum.UseJumpPower = false
	hum.JumpHeight = spec.jh or 7.2
	hum.WalkSpeed = spec.ws or 16
	local origin = spec.origin
	local lane = Instance.new("Folder")
	lane.Parent = folder
	local goals, dead = {}, false
	for _, p in spec.parts do
		local q = Instance.new("Part")
		q.Anchored = true
		q.Size = p.size
		q.Position = origin + p.pos
		q.Parent = lane
		if p.kind == "kill" then
			q.Color = Color3.new(1, 0, 0)
			q.Touched:Connect(function(o)
				if o:IsDescendantOf(model) then
					dead = true
				end
			end)
		elseif p.kind == "goal" then
			q.Color = Color3.new(0, 1, 0)
			table.insert(goals, q)
		end
	end
	local root = model.PrimaryPart
	local hipOff = (spec.rig == "R15") and (hum.HipHeight + root.Size.Y / 2) or 3
	local startPos = origin + spec.spawn + Vector3.new(0, hipOff, 0)
	model:PivotTo(CFrame.lookAt(startPos, startPos + Vector3.new(0, 0, 1)))
	model.Parent = lane
	root:SetNetworkOwner(nil)
	local rp = RaycastParams.new()
	rp.FilterDescendantsInstances = { model }
	rp.FilterType = Enum.RaycastFilterType.Exclude
	local frames, t, settle, result, conn = {}, 0, 0, nil, nil
	local s = { hum = hum, root = root, t = 0, mem = {}, origin = origin }
	conn = RunService.Heartbeat:Connect(function(dt)
		if result then
			return
		end
		if settle < 0.4 then
			settle += dt
			hum:Move(Vector3.zero)
			return
		end
		t += dt
		s.t = t
		s.pos = root.Position - origin
		local mv, jp = spec.ctrl(s)
		mv = mv or Vector3.zero
		hum:Move(mv, false)
		if jp then
			hum.Jump = true
		end
		local p = s.pos
		if spec.record ~= false then
			table.insert(frames, { r2(t), r2(p.X), r2(p.Y), r2(p.Z), r2(mv.X), r2(mv.Z), jp and 1 or 0, hum:GetState().Name })
		end
		if dead then
			result = "died_kill"
		elseif p.Y < spec.spawn.Y - 25 then
			result = "fell"
		elseif hum.FloorMaterial ~= Enum.Material.Air then
			local hit = workspace:Raycast(root.Position, Vector3.new(0, -8, 0), rp)
			if hit then
				for _, g in goals do
					if hit.Instance == g then
						result = "cleared"
					end
				end
			end
		end
		if not result and t > (spec.timeout or 3) then
			result = "timeout"
		end
		if result then
			conn:Disconnect()
			lane:Destroy()
			done({ result = result, t = t, frames = frames })
		end
	end)
end

-- Run many trials at once (one lane each) and wait for all of them.
function AB.batch(specs, maxWait)
	local n, got, res = #specs, 0, {}
	for i, sp in specs do
		AB.run(sp, function(o)
			res[i] = o
			got += 1
		end)
		if i % 40 == 0 then
			task.wait()
		end
	end
	local w = 0
	while got < n and w < (maxWait or 25) do
		w += task.wait()
	end
	return res
end

-- Waypoint-heading controller (see the header).
function AB.controller(p)
	return function(s)
		if p.jump == false then
			return heading(p.a0), false
		end
		if not s.mem.j then
			if s.pos.Z >= p.off then
				s.mem.j = true
				s.mem.tj = s.t
				return heading(p.a0), true
			end
			return heading(p.a0), false
		end
		local dt = s.t - s.mem.tj
		if dt < p.t1 then
			return heading(p.a1), false
		elseif dt < p.t1 + p.t2 then
			return heading(p.a2), false
		end
		return heading(p.a3), false
	end
end

local KEYS = { "dx", "off", "a0", "a1", "t1", "a2", "t2", "a3" }
AB.KEYS = KEYS

-- stage: decoded stage JSON (practice/stages/*.json); p: controller params; lane: lane number
function AB.stageSpec(stage, p, lane, rig)
	local parts = {}
	for _, q in stage.parts do
		table.insert(parts, {
			size = Vector3.new(q.size[1], q.size[2], q.size[3]),
			pos = Vector3.new(q.position[1], q.position[2], q.position[3]),
			kind = q.kind,
		})
	end
	local sp = stage.spawn
	return {
		rig = rig,
		origin = BASE + Vector3.new(lane * 60, 0, 0),
		parts = parts,
		spawn = Vector3.new(sp[1] + p.dx, sp[2], sp[3]),
		ctrl = AB.controller(p),
		timeout = stage.timeout or 3,
		ws = stage.physics and stage.physics.walk_speed,
		jh = stage.physics and stage.physics.jump_height,
	}
end

local function sample(rng, b)
	local p = {}
	for _, k in KEYS do
		p[k] = b[k][1] + rng:NextNumber() * (b[k][2] - b[k][1])
	end
	return p
end

local function perturb(rng, base, b, scale)
	local p = {}
	for _, k in KEYS do
		local w = (b[k][2] - b[k][1]) * scale
		p[k] = math.clamp(base[k] + rng:NextNumber(-1, 1) * w, b[k][1], b[k][2])
	end
	return p
end

-- Search for controller params that clear the stage, then measure how reliable the best one is.
-- Returns a table with solution params, success rate and a few recorded runs (successes and failures).
function AB.solveStage(stage, rig, opts)
	opts = opts or {}
	local rng = Random.new(opts.seed or 1)
	local b = stage.search
	for _, k in KEYS do
		b[k] = b[k] or { 0, 0 }
	end
	local noJump = stage.jump == false
	local elite, tried, runs = {}, 0, { ok = {}, fail = {} }
	for round = 1, (opts.rounds or 4) do
		local specs, ps = {}, {}
		for i = 1, (opts.n or 120) do
			local p = (#elite > 0 and rng:NextNumber() < 0.8) and perturb(rng, elite[rng:NextInteger(1, #elite)].p, b, 0.08)
				or sample(rng, b)
			if noJump then
				p.jump = false
			end
			table.insert(specs, AB.stageSpec(stage, p, i, rig))
			table.insert(ps, p)
		end
		local res = AB.batch(specs)
		tried += #specs
		for i, r in res do
			if r.result == "cleared" then
				table.insert(elite, { p = ps[i], t = r.t })
				if #runs.ok < 3 then
					table.insert(runs.ok, { p = ps[i], result = r.result, frames = r.frames })
				end
			elseif #runs.fail < 6 and r.frames and #r.frames > 0 then
				table.insert(runs.fail, { p = ps[i], result = r.result, frames = r.frames })
			end
		end
		if #elite >= 12 then
			break
		end
		task.wait(0.2)
	end
	if #elite == 0 then
		return { solved = false, tried = tried, runs = runs }
	end
	-- Robustness: pick the elite whose neighbourhood clears most often (small timing and angle noise).
	table.sort(elite, function(a, c)
		return a.t < c.t
	end)
	local best, bestRate = nil, -1
	for e = 1, math.min(4, #elite) do
		local specs = {}
		for i = 1, 20 do
			local p = perturb(rng, elite[e].p, b, 0.03)
			if noJump then
				p.jump = false
			end
			table.insert(specs, AB.stageSpec(stage, p, i + e * 20, rig))
		end
		local res = AB.batch(specs)
		local ok = 0
		for _, r in res do
			if r.result == "cleared" then
				ok += 1
			end
		end
		if ok / 20 > bestRate then
			bestRate = ok / 20
			best = elite[e]
		end
		task.wait(0.1)
	end
	-- Record the chosen solution once more for its exact inputs.
	local final = AB.batch({ AB.stageSpec(stage, best.p, 1, rig) })[1]
	return {
		solved = final.result == "cleared",
		params = best.p,
		success_rate_nearby = bestRate,
		elite_count = #elite,
		tried = tried,
		frames = final.frames,
		runs = runs,
	}
end

function AB.solveJson(json, rig, opts)
	local stage = HttpService:JSONDecode(json)
	return HttpService:JSONEncode(AB.solveStage(stage, rig, opts))
end

return AB
