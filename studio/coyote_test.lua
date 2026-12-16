--[[
  Obby-Knowledge coyote window test (Roblox Studio, Server side, Play mode, empty baseplate).

  Measures what happens when a character walks off an edge:
    1. walk-off: where the body starts to drop, and where the Humanoid switches Running -> Freefall
    2. latest jump: the latest point past the edge where pressing jump still jumps (the coyote window)
    3. fps limiter: the same, with the player's input read only every 1, 2 or 3 server frames (60, 30, 20 fps)

  How to run: open an empty baseplate, press Play, then run this file with the Studio MCP execute_luau tool in
  the Server datamodel (or paste it into the server command bar). It builds an anchored 40x2x40 platform (top at
  y = 51, front edge at z = 20) and takes over the player's character (network owner = server). Nothing is saved:
  the platform disappears when Play stops.

  Results (2026-12-16, gravity 196.2, JumpHeight 7.2, WalkSpeed 16), stored in data/measured.json:
  R6 (the simulator's rig):
    forward:  drop starts 0.81 past the edge; latest jump 2.03 past the edge (root already 0.72 lower)
    sideways: drop starts 1.17 past the edge; latest jump 2.16 past the edge (root already 0.52 lower)
    fps limiter, forward, latest jump past the edge: 60 fps 1.25-1.66, 30 fps 1.30-1.71, 20 fps 0.51-1.55
  R15:
    forward:  drop starts 0.84 past the edge; latest jump 1.74-1.79 past the edge (root already 0.46 lower)
    sideways: drop starts 1.18 past the edge; latest jump 2.08 past the edge
    the state stays Running for about 4 frames at 60 fps (until the root is about 1 stud lower)
    fps limiter, forward, latest jump past the edge: 60 fps 1.44-1.69, 30 fps 0.74-1.79, 20 fps 0.74-1.58

  A server script runs at 60 Hz, so input faster than 60 fps cannot be tested here; the 240 fps best case is
  found by sweeping the start position (the timing phase) in small steps instead.
]]

local RIG = "R6" -- "R6" or "R15": R6 swaps the player's character for a default R6 one (Play mode only)

local RS = game:GetService("RunService")
local plr = game.Players:GetPlayers()[1]
local ch = plr.Character or plr.CharacterAdded:Wait()
if RIG == "R6" and ch:FindFirstChildOfClass("Humanoid").RigType ~= Enum.HumanoidRigType.R6 then
	local r6 = game.Players:CreateHumanoidModelFromDescription(Instance.new("HumanoidDescription"), Enum.HumanoidRigType.R6)
	r6.Name = plr.Name
	local cf = ch:GetPivot()
	ch:Destroy()
	r6:PivotTo(cf)
	plr.Character = r6
	r6.Parent = workspace
	ch = r6
	task.wait(1.5)
end
local hum = ch:WaitForChild("Humanoid")
local root = ch:WaitForChild("HumanoidRootPart")
hum.UseJumpPower = false -- match the place's default jump: JumpHeight 7.2
hum.JumpHeight = 7.2
local DOWN = RIG == "R6" and 3 or (hum.HipHeight + root.Size.Y / 2) -- root to feet

local EDGE = 20
local plat = workspace:FindFirstChild("CoyotePlat") or Instance.new("Part")
plat.Name = "CoyotePlat"
plat.Anchored = true
plat.Size = Vector3.new(40, 2, 40)
plat.Position = Vector3.new(0, 50, 0)
plat.Parent = workspace
root:SetNetworkOwner(nil)

-- side = true: shift lock style, body turned side-on (AutoRotate off) while moving forward (+z)
local function place(back, side)
	hum:Move(Vector3.zero)
	hum.Jump = false
	hum.AutoRotate = not side
	root.AssemblyLinearVelocity = Vector3.zero
	local cf = CFrame.new(0, 51 + DOWN, EDGE - back)
	if side then
		cf = cf * CFrame.Angles(0, math.rad(90), 0)
	end
	ch:PivotTo(cf)
	task.wait(0.9)
end

-- One run. m = input every m server frames (fps limiter: 60/m fps). pressAt(frameInfo) returns true on the frame
-- to press jump. Returns jumped, root distance past the edge at the press, drop at the press, peak above the floor.
local function run(back, side, m, pressAt)
	place(back, side)
	local y0 = root.Position.Y
	local frame, info, pressed, peak, t, done = 0, { drop = -1, tick = -1 }, nil, -99, 0, false
	local conn = RS.PreSimulation:Connect(function()
		frame += 1
		local dy = root.Position.Y - y0
		if info.drop < 0 and dy < -0.001 then
			info.drop = 0
			info.dropAt = root.Position.Z - EDGE
		end
		if frame % m == 0 then
			hum:Move(Vector3.new(0, 0, 1))
			if root.Position.Z > EDGE and not pressed then
				info.tick += 1
				if pressAt(info) then
					hum.Jump = true
					pressed = { root.Position.Z - EDGE, dy }
				end
			end
		end
		if info.drop >= 0 and not pressed then
			info.drop += 1
		end
		if pressed then
			t += 1
			peak = math.max(peak, root.Position.Y - y0)
		end
		if t > 40 or root.Position.Y < y0 - 12 then
			done = true
		end
	end)
	while not done do
		task.wait()
	end
	conn:Disconnect()
	hum:Move(Vector3.zero)
	hum.Jump = false
	hum.AutoRotate = true
	if not pressed then
		return false, 0, 0, 0, info.dropAt
	end
	return peak > pressed[2] + 1, pressed[1], -pressed[2], peak, info.dropAt
end

local out = {}

-- 1 + 2: latest jump with the best timing, both facings (timing phase swept in 0.045-stud steps)
for _, side in { false, true } do
	local best, bestDrop, bestPeak, drops = -1, 0, 0, {}
	for i = 0, 5 do
		for k = 2, 5 do
			local ok, at, drop, peak, dropAt = run(8 + i * 0.045, side, 1, function(info)
				return info.drop == k
			end)
			if dropAt then
				table.insert(drops, dropAt)
			end
			if ok and at > best then
				best, bestDrop, bestPeak = at, drop, peak
			end
		end
	end
	local s = 0
	for _, v in drops do
		s += v
	end
	table.insert(out, string.format("%s: drop starts ~%.2f past the edge; latest jump %.2f past the edge (root %.2f lower), peak %.2f",
		side and "SIDEWAYS" or "FORWARD", s / #drops, best, bestDrop, bestPeak))
end

-- 3: fps limiter, forward: press on the k-th input frame past the edge, k rising until it no longer jumps
for _, m in { 1, 2, 3 } do
	local lates = {}
	for p = 0, 5 do
		local back = 8 + p * (m * 16 / 60) / 6
		local last = 0
		for k = 0, 12 do
			local ok, at = run(back, false, m, function(info)
				return info.tick == k
			end)
			if not ok then
				break
			end
			last = at
		end
		table.insert(lates, last)
	end
	table.sort(lates)
	local s = 0
	for _, v in lates do
		s += v
	end
	table.insert(out, string.format("%d fps input: latest jump past the edge min %.2f, mean %.2f, max %.2f",
		60 / m, lates[1], s / #lates, lates[#lates]))
end

print(table.concat(out, "\n"))
return table.concat(out, "\n")
