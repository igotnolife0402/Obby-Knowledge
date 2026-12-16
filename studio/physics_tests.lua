--[[
  Obby-Knowledge physics tests (Roblox Studio, Server side, Play mode, empty baseplate).

  Measures the movement physics Roblox does not document, on a default R6 character (or R15, see RIG):
    rise        running jump: root rise, air time and travel on flat ground
    accel       ground speed-up from standing and stopping distance after letting go
    stepup      tallest ledge walked onto without jumping
    land        how far outside a part's top the root may be when dropping onto it and still land
    climb       tallest ledge reached by jumping into it (carried up its edge), facing forward and sideways
    air         air control: stopping and reversing in the air
    headhit     what a ceiling does to a rising jump
    wall        falling and jumping against a wall
    rejump      delay between landing and the next jump with jump held
    truss       truss climb speed and how far away a jump can grab it
    coyote2     the mid-air "coyote jump" trick: jump in place at an edge, step off as you land, jump again
    terminal    fall speed after long drops

  Results (2026-12-16, R6), stored in data/measured.json and docs/roblox_foundations.txt section 12b:
    rise 7.53 (standing and running); running jump 0.53-0.55 s, 8.6-9.0 studs
    accel: full speed in 2 frames, stops in 4 frames sliding 0.12
    stepup 2.1 forward, 2.0 sideways;  land (straight drop) 0.35 forward, 0.80 sideways
    climb 9.75 forward, 9.5 sideways;  air: letting go stops in ~9 frames (+1.1 studs)
    headhit: no jump with 1 stud or less above the head; otherwise bounce down at ~22 studs/s
    wall: jumping into a wall rises 8.96; falling pressed into it ~15% slower
    buffer: none, first working tap is 1 frame after landing; held jump re-jumps after 1-2 frames
    truss 8.29 studs/s, grabbed across a 15-stud gap;  terminal: none up to 844 studs/s
    (coyote2 was replaced by buffer: its "second jump" hits were ordinary jumps after landing)

  How to run: open an empty baseplate, press Play, then run this file with the Studio MCP execute_luau tool in the
  Server datamodel. It runs the tests named in TESTS below and keeps everything in _G.OKP, so later calls can run
  other tests with `return _G.OKP.run({ "climb", "truss" })`. Every part it builds lives in workspace.OKPhysics and disappears when Play stops.
]]

local RIG = "R6"
local TESTS = { "rise" }

local Players = game:GetService("Players")
local RS = game:GetService("RunService")

local P = {}
P.EDGE = 20 -- the start platform's front edge (z), its top at y = 51
P.TOP = 51

function P.character()
	local plr = Players:GetPlayers()[1]
	while not plr do
		task.wait(0.2)
		plr = Players:GetPlayers()[1]
	end
	local ch = plr.Character or plr.CharacterAdded:Wait()
	local want = RIG == "R6" and Enum.HumanoidRigType.R6 or Enum.HumanoidRigType.R15
	if ch:FindFirstChildOfClass("Humanoid").RigType ~= want then
		local new = Players:CreateHumanoidModelFromDescription(Instance.new("HumanoidDescription"), want)
		new.Name = plr.Name
		local cf = ch:GetPivot()
		ch:Destroy()
		new:PivotTo(cf)
		plr.Character = new
		new.Parent = workspace
		ch = new
		task.wait(1.5)
	end
	P.ch, P.hum, P.root = ch, ch:WaitForChild("Humanoid"), ch:WaitForChild("HumanoidRootPart")
	P.hum.UseJumpPower = false
	P.hum.JumpHeight = 7.2
	P.hum.WalkSpeed = 16
	P.DOWN = RIG == "R6" and 3 or (P.hum.HipHeight + P.root.Size.Y / 2)
	P.root:SetNetworkOwner(nil)
end

function P.folder()
	local f = workspace:FindFirstChild("OKPhysics")
	if f then
		f:ClearAllChildren()
	else
		f = Instance.new("Folder")
		f.Name = "OKPhysics"
		f.Parent = workspace
	end
	return f
end

function P.part(size, pos, class)
	local p = Instance.new(class or "Part")
	p.Anchored = true
	p.Size = size
	p.Position = pos
	p.Parent = workspace.OKPhysics
	return p
end

-- the start platform: 40 wide, 40 long, top at P.TOP, front edge at z = P.EDGE
function P.start()
	return P.part(Vector3.new(40, 2, 40), Vector3.new(0, P.TOP - 1, P.EDGE - 20))
end

-- stand still at (x, feet y, z), facing +z (side = turned 90 degrees, shift lock style, AutoRotate off)
function P.place(x, feetY, z, side)
	local hum, root = P.hum, P.root
	hum:Move(Vector3.zero)
	hum.Jump = false
	hum.AutoRotate = not side
	root.AssemblyLinearVelocity = Vector3.zero
	local cf = CFrame.new(x, feetY + P.DOWN, z)
	if side then
		cf = cf * CFrame.Angles(0, math.rad(90), 0)
	end
	P.ch:PivotTo(cf)
	task.wait(0.8)
end

-- run a controller once per frame (60 Hz) until it returns true or maxFrames pass; ctl(frame, root, hum)
function P.drive(ctl, maxFrames)
	local frame, done = 0, false
	local conn
	conn = RS.PreSimulation:Connect(function()
		frame += 1
		if ctl(frame, P.root, P.hum) or frame >= maxFrames then
			done = true
			conn:Disconnect()
		end
	end)
	while not done do
		task.wait()
	end
	P.hum:Move(Vector3.zero)
	P.hum.Jump = false
	P.hum.AutoRotate = true
end

_G.OKP = P

local T = {}
P.T = T -- later calls can add or change tests: _G.OKP.T.name = function() ... end

-- running jump on flat ground: rise, air time, travel
function T.rise()
	P.folder()
	P.part(Vector3.new(40, 2, 200), Vector3.new(0, P.TOP - 1, 0))
	local out = {}
	for run = 1, 3 do
		P.place(0, P.TOP, -80, false)
		local y0, z0, t0, peak, landed, airborne = P.root.Position.Y, nil, nil, -99, nil, false
		P.drive(function(f, root, hum)
			hum:Move(Vector3.new(0, 0, 1))
			if f == 30 then
				hum.Jump = true
				z0 = root.Position.Z
			end
			if z0 then
				local dy = root.Position.Y - y0
				peak = math.max(peak, dy)
				if dy > 0.05 and not airborne then
					airborne, t0 = true, f
				end
				if airborne and dy < 0.05 and root.AssemblyLinearVelocity.Y <= 0 then
					landed = { f - t0, root.Position.Z - z0 }
					return true
				end
			end
		end, 200)
		table.insert(out, string.format("rise run %d: peak %.3f, air %.3f s, travel %.2f", run, peak, landed and landed[1] / 60 or -1, landed and landed[2] or -1))
	end
	-- standing jump
	P.place(0, P.TOP, -80, false)
	local y0, peak = P.root.Position.Y, -99
	P.drive(function(f, root, hum)
		if f == 5 then
			hum.Jump = true
		end
		peak = math.max(peak, root.Position.Y - y0)
		return f > 60
	end, 80)
	table.insert(out, string.format("standing jump peak %.3f", peak))
	return out
end

-- ground speed-up and stopping
function T.accel()
	P.folder()
	P.part(Vector3.new(40, 2, 200), Vector3.new(0, P.TOP - 1, 0))
	P.place(0, P.TOP, -80, false)
	local z0 = P.root.Position.Z
	local speeds, stopAt, stopZ = {}, nil, nil
	P.drive(function(f, root, hum)
		if f <= 40 then
			hum:Move(Vector3.new(0, 0, 1))
			if f <= 8 then
				table.insert(speeds, string.format("%.1f", root.AssemblyLinearVelocity.Z))
			end
		else
			hum:Move(Vector3.zero)
			if not stopAt then
				stopAt = root.Position.Z
			end
			if math.abs(root.AssemblyLinearVelocity.Z) < 0.05 then
				stopZ = { f - 40, root.Position.Z - stopAt }
				return true
			end
		end
	end, 200)
	return {
		"speed (z) on the first 8 frames after pressing: " .. table.concat(speeds, ", "),
		string.format("stops %d frames (%.3f s) after letting go, sliding %.3f studs", stopZ and stopZ[1] or -1, stopZ and stopZ[1] / 60 or -1, stopZ and stopZ[2] or -1),
	}
end

-- tallest ledge walked onto without jumping
function T.stepup()
	local out = {}
	for _, side in { false, true } do
		local best = 0
		for i = 1, 24 do
			local h = i * 0.1
			P.folder()
			P.start()
			P.part(Vector3.new(40, h, 20), Vector3.new(0, P.TOP + h / 2, P.EDGE + 10))
			P.part(Vector3.new(40, 2, 20), Vector3.new(0, P.TOP - 1, P.EDGE + 10))
			P.place(0, P.TOP, P.EDGE - 4, side)
			local ok = false
			P.drive(function(f, root, hum)
				hum:Move(Vector3.new(0, 0, 1))
				if root.Position.Z > P.EDGE + 3 and root.Position.Y - P.DOWN > P.TOP + h - 0.3 then
					ok = true
					return true
				end
			end, 90)
			if ok then
				best = h
			end
		end
		table.insert(out, string.format("%s: tallest ledge walked onto %.1f studs", side and "sideways" or "forward", best))
	end
	return out
end

-- drop straight down onto a part's edge from 2 studs above: does it land with the root o outside the top?
function T.land()
	local out = {}
	for _, side in { false, true } do
		local best = -1
		for i = 0, 30 do
			local o = i * 0.05
			P.folder()
			P.part(Vector3.new(40, 2, 10), Vector3.new(0, P.TOP - 1, P.EDGE - 5))
			P.place(0, P.TOP + 2, P.EDGE + o, side)
			local ok = false
			P.drive(function(f, root, hum)
				if f > 50 then
					ok = root.Position.Y - P.DOWN > P.TOP - 0.5
					return true
				end
			end, 60)
			if ok then
				best = o
			end
		end
		table.insert(out, string.format("%s: drops onto the top with the root up to %.2f outside the edge", side and "sideways" or "forward", best))
	end
	return out
end

-- running jump into a ledge h above the floor; takeoff d studs before the ledge's face: tallest climbed
function T.climb()
	local out = {}
	for _, side in { false, true } do
		local best = 0
		local bestD = 0
		for i = 0, 20 do
			local h = 6 + i * 0.25
			local okAny = false
			for _, d in { 0.5, 1, 1.5, 2, 2.5, 3, 3.5 } do
				P.folder()
				P.start()
				P.part(Vector3.new(40, h, 10), Vector3.new(0, P.TOP + h / 2, P.EDGE + 5))
				P.place(0, P.TOP, P.EDGE - 8, side)
				local jumped, ok = false, false
				P.drive(function(f, root, hum)
					hum:Move(Vector3.new(0, 0, 1))
					if not jumped and root.Position.Z >= P.EDGE - d then
						hum.Jump = true
						jumped = true
					end
					if root.Position.Y - P.DOWN > P.TOP + h - 0.3 and root.Position.Z > P.EDGE + 0.5 then
						ok = true
						return true
					end
				end, 120)
				if ok then
					okAny = true
					bestD = d
					break
				end
			end
			if okAny then
				best = h
			end
		end
		table.insert(out, string.format("%s: tallest ledge got onto by jumping into it %.2f studs", side and "sideways" or "forward", best))
	end
	return out
end

-- air control: jump while running, let go of the key (or press back) at the top of the jump
function T.air()
	P.folder()
	P.part(Vector3.new(40, 2, 200), Vector3.new(0, P.TOP - 1, 0))
	local out = {}
	for _, mode in { "release", "reverse" } do
		P.place(0, P.TOP, -80, false)
		local y0, t, zAt, vz = P.root.Position.Y, nil, nil, {}
		P.drive(function(f, root, hum)
			if f == 30 then
				hum.Jump = true
			end
			local up = root.AssemblyLinearVelocity.Y
			if f > 32 and not t and up <= 0 then
				t = f
				zAt = root.Position.Z
			end
			if t then
				hum:Move(mode == "release" and Vector3.zero or Vector3.new(0, 0, -1))
				if (f - t) % 2 == 0 and #vz < 10 then
					table.insert(vz, string.format("%.1f", root.AssemblyLinearVelocity.Z))
				end
				if root.Position.Y - y0 < 0.05 and f - t > 3 then
					table.insert(out, string.format("%s at the top of the jump: z speed every 2 frames %s; moved %.2f more before landing", mode, table.concat(vz, ", "), root.Position.Z - zAt))
					return true
				end
			else
				hum:Move(Vector3.new(0, 0, 1))
			end
		end, 200)
	end
	return out
end

-- ceiling c studs above the head: what happens to the jump
function T.headhit()
	local out = {}
	for _, c in { 0.5, 1, 2, 3 } do
		P.folder()
		P.part(Vector3.new(40, 2, 40), Vector3.new(0, P.TOP - 1, 0))
		local headTop = P.TOP + P.DOWN + (RIG == "R6" and 2 or 2.5)
		P.part(Vector3.new(40, 1, 40), Vector3.new(0, headTop + c + 0.5, 0))
		P.place(0, P.TOP, 0, false)
		local y0, peak, vys, hitF, land = P.root.Position.Y, -99, {}, nil, nil
		P.drive(function(f, root, hum)
			if f == 5 then
				hum.Jump = true
			end
			local dy, vy = root.Position.Y - y0, root.AssemblyLinearVelocity.Y
			peak = math.max(peak, dy)
			if f > 5 and #vys < 14 then
				table.insert(vys, string.format("%.0f", vy))
			end
			if f > 8 and dy < 0.05 and vy <= 0 then
				land = f - 5
				return true
			end
		end, 120)
		table.insert(out, string.format("ceiling %.1f above the head: peak %.2f, back down after %.3f s, vy per frame %s", c, peak, (land or 0) / 60, table.concat(vys, " ")))
	end
	return out
end

-- falling and jumping against a wall
function T.wall()
	P.folder()
	P.part(Vector3.new(40, 2, 40), Vector3.new(0, P.TOP - 1, 0))
	P.part(Vector3.new(40, 60, 2), Vector3.new(0, P.TOP + 30, 2.5))
	local out = {}
	-- jump while walking into the wall
	P.place(0, P.TOP, 0, false)
	local y0, peak, land = P.root.Position.Y, -99, nil
	P.drive(function(f, root, hum)
		hum:Move(Vector3.new(0, 0, 1))
		if f == 20 then
			hum.Jump = true
		end
		if f > 20 then
			local dy = root.Position.Y - y0
			peak = math.max(peak, dy)
			if f > 23 and dy < 0.05 then
				land = f - 20
				return true
			end
		end
	end, 120)
	table.insert(out, string.format("jump while walking into a wall: peak %.2f, air %.3f s", peak, (land or 0) / 60))
	-- fall down along a wall from 20 studs, pressing into it
	P.place(0, P.TOP + 20, 0.6, false)
	local vyAt = {}
	P.drive(function(f, root, hum)
		hum:Move(Vector3.new(0, 0, 1))
		if f % 6 == 0 and #vyAt < 6 then
			table.insert(vyAt, string.format("%.1f", root.AssemblyLinearVelocity.Y))
		end
		return root.Position.Y - P.DOWN < P.TOP + 0.2
	end, 120)
	table.insert(out, "fall pressed into a wall, vy every 0.1 s: " .. table.concat(vyAt, ", ") .. " (free fall: -19.6, -39.2, -58.9, ...)")
	return out
end

-- hold jump: delay from landing to the next take-off
function T.rejump()
	P.folder()
	P.part(Vector3.new(40, 2, 40), Vector3.new(0, P.TOP - 1, 0))
	P.place(0, P.TOP, 0, false)
	local y0, events, air = P.root.Position.Y, {}, false
	P.drive(function(f, root, hum)
		hum.Jump = true
		local dy, vy = root.Position.Y - y0, root.AssemblyLinearVelocity.Y
		if not air and vy > 1 then
			air = true
			table.insert(events, { "up", f })
		elseif air and dy < 0.02 and vy <= 0.01 then
			air = false
			table.insert(events, { "down", f })
		end
		return #events >= 8
	end, 400)
	local gaps = {}
	for i = 2, #events do
		if events[i][1] == "up" and events[i - 1][1] == "down" then
			table.insert(gaps, tostring(events[i][2] - events[i - 1][2]))
		end
	end
	return { "frames on the ground between held-jump bounces: " .. table.concat(gaps, ", ") }
end

-- truss: climb speed, and the farthest gap a running jump grabs it from
function T.truss()
	local out = {}
	P.folder()
	P.start()
	local tr = P.part(Vector3.new(2, 40, 2), Vector3.new(0, P.TOP + 10, P.EDGE + 1), "TrussPart")
	P.place(0, P.TOP, P.EDGE - 3, false)
	local ys = {}
	P.drive(function(f, root, hum)
		hum:Move(Vector3.new(0, 0, 1))
		if hum:GetState() == Enum.HumanoidStateType.Climbing then
			table.insert(ys, root.Position.Y)
		end
		return #ys >= 61
	end, 200)
	if #ys >= 61 then
		table.insert(out, string.format("truss climb speed %.2f studs/s", (ys[61] - ys[1])))
	else
		table.insert(out, "truss: did not climb")
	end
	local best = -1
	for i = 0, 36 do
		local gap = i * 0.5
		P.folder()
		P.start()
		P.part(Vector3.new(2, 30, 2), Vector3.new(0, P.TOP - 5, P.EDGE + gap + 1), "TrussPart")
		P.place(0, P.TOP, P.EDGE - 8, false)
		local grabbed, jumped = false, false
		P.drive(function(f, root, hum)
			hum:Move(Vector3.new(0, 0, 1))
			if not jumped and root.Position.Z >= P.EDGE + 1.2 then
				hum.Jump = true
				jumped = true
			end
			if hum:GetState() == Enum.HumanoidStateType.Climbing then
				grabbed = true
				return true
			end
			return root.Position.Y < P.TOP - 25
		end, 200)
		if grabbed then
			best = gap
		end
	end
	table.insert(out, string.format("longest gap to a truss grabbed with a running jump: %.1f studs (jump 1.2 past the edge)", best))
	return out
end

-- the mid-air coyote trick: jump in place with the root 0.3 inside the edge, and at frame k before/after landing
-- step off the edge (+z) and press jump again
function T.coyote2()
	local out = {}
	for k = -6, 6 do
		P.folder()
		P.start()
		P.place(0, P.TOP, P.EDGE - 0.3, false)
		local y0, phase, landF, pressF, second = P.root.Position.Y, 0, nil, nil, false
		local fall, peak2 = 0, -99
		P.drive(function(f, root, hum)
			local dy, vy = root.Position.Y - y0, root.AssemblyLinearVelocity.Y
			if f == 3 then
				hum.Jump = true
			end
			if f > 3 and phase == 0 and vy < 0 then
				phase = 1 -- coming down
				fall = f
			end
			-- predicted landing frame: the frame the jump returned to the start height on an earlier run is about
			-- 32 frames after take-off; use the real one: first frame with dy <= 0.05 while falling
			if phase == 1 and dy <= 0.05 then
				landF = f
				phase = 2
			end
			local target = (fall > 0) and (fall + 16 + k) or math.huge -- about 16 frames from the top to landing
			if f >= target then
				hum:Move(Vector3.new(0, 0, 1))
			end
			if f == target then
				hum.Jump = true
				pressF = f
			elseif pressF and f > pressF then
				hum.Jump = false
			end
			if pressF and f > pressF + 2 and vy > 20 then
				second = true
			end
			return f > (fall > 0 and fall + 60 or 200)
		end, 260)
		table.insert(out, string.format("press %+d frames from the expected landing (landed frame %s, pressed %s): %s", k, tostring(landF and (landF - fall) or "-"), tostring(pressF and (pressF - fall) or "-"), second and "SECOND JUMP" or "no"))
	end
	return out
end

-- fall speed on long drops
function T.terminal()
	P.folder()
	P.place(0, 2000, 0, false)
	local samples = {}
	P.drive(function(f, root, hum)
		if f % 30 == 0 then
			table.insert(samples, string.format("%.0f", root.AssemblyLinearVelocity.Y))
		end
		return f >= 300
	end, 300)
	return { "vy every 0.5 s while falling: " .. table.concat(samples, ", ") }
end

-- falling beside a tall wall, free and pressed into it (sampled from the start of the fall)
function T.wallfall()
	local out = {}
	for _, press in { false, true } do
		P.folder()
		P.part(Vector3.new(40, 2, 40), Vector3.new(0, P.TOP - 1, 0))
		P.part(Vector3.new(40, 80, 2), Vector3.new(0, P.TOP + 40, 2.5))
		P.place(0, P.TOP, 0.9, false)
		local vyAt = {}
		P.ch:PivotTo(CFrame.new(0, P.TOP + 40 + P.DOWN, 0.9))
		P.root.AssemblyLinearVelocity = Vector3.zero
		P.drive(function(f, root, hum)
			hum:Move(press and Vector3.new(0, 0, 1) or Vector3.zero)
			if f % 6 == 0 and #vyAt < 8 then
				table.insert(vyAt, string.format("%.1f", root.AssemblyLinearVelocity.Y))
			end
			return #vyAt >= 8
		end, 100)
		table.insert(out, string.format("%s: vy every 0.1 s %s", press and "pressed into the wall" or "next to the wall", table.concat(vyAt, ", ")))
	end
	return out
end

-- jump buffer: tap jump k frames before / after landing from a standing jump; does it jump again?
function T.buffer()
	local out = {}
	for _, hold in { 1, 2 } do
		local row = {}
		for k = -8, 2 do
			local hits = 0
			for _ = 1, 3 do
				P.folder()
				P.part(Vector3.new(40, 2, 40), Vector3.new(0, P.TOP - 1, 0))
				P.place(0, P.TOP, 0, false)
				local top, pressF, second = nil, nil, false
				P.drive(function(f, root, hum)
					local vy = root.AssemblyLinearVelocity.Y
					if f == 3 then
						hum.Jump = true
					elseif f == 4 then
						hum.Jump = false
					end
					if f > 6 and not top and vy < 0 then
						top = f
					end
					local target = top and (top + 16 + k) -- R6 lands 16 frames after the top
					if target and f == target then
						hum.Jump = true
						pressF = f
					elseif pressF and f >= pressF + hold then
						hum.Jump = false
					end
					if pressF and f > pressF + 3 and vy > 20 then
						second = true
					end
					return top and f > top + 50
				end, 200)
				if second then
					hits += 1
				end
			end
			table.insert(row, string.format("%+d:%d/3", k, hits))
		end
		table.insert(out, string.format("tap held %d frame(s), frames from landing: %s", hold, table.concat(row, " ")))
	end
	return out
end

function P.run(list)
	P.character()
	local lines = { "rig " .. RIG }
	for _, name in list do
		local ok, res = pcall(T[name])
		if ok then
			for _, l in res do
				table.insert(lines, name .. ": " .. l)
			end
		else
			table.insert(lines, name .. ": ERROR " .. tostring(res))
		end
	end
	print(table.concat(lines, "\n"))
	return table.concat(lines, "\n")
end

-- later calls can run more tests with:  return _G.OKP.run({ "climb" })
return P.run(TESTS)
