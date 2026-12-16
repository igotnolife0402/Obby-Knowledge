--[[
Obby-Knowledge full R6 physics suite (studio/physics_suite.lua)

Run in Roblox Studio, Play mode, an EMPTY BASEPLATE (never a real game place). Paste this whole file into the
command bar / execute_luau on the SERVER datamodel. It installs _G.OKP (helpers) and _G.OKP.T (tests), spawns a
default R6 NPC named "OKBot" (NOT the player's character: driving the player's own character from the server gives
a false walking stutter, speed dropping to 3.6 every few frames and averaging 12.7-13.5 instead of 16), and runs the
tests listed at the bottom. Then paste studio/physics_suite_client.lua on the CLIENT datamodel to show the test label
(top), the live Humanoid state panel and the results log (bottom right) and to point the camera at the bot.

Setup used for every number: gravity 196.2, JumpHeight 7.2 (UseJumpPower false), WalkSpeed 16, server-owned
(SetNetworkOwner(nil)), inputs once per 60 Hz frame from RunService.PreSimulation, 0.8 s settle after every PivotTo,
anchored Plastic test parts in workspace.OKPhysics, start platform top y 51, front edge z 20. Facing forward =
AutoRotate on, facing +z; sideways (shift lock style) = AutoRotate off, body turned 90 degrees.

RESULTS (R6 NPC, measured 2026-12-16)
  jump            running jump apex 7.529, airtime 0.550 s, travel 8.80 studs (3 of 3 identical)
  settings        JumpHeight 2/4/7.2/10/15/25 -> apex 2.06/4.08/7.53/10.39/15.48/25.61, airtime .283/.400/.550/.633/.783/1.0 s
                  JumpPower 30/50/75/100 -> apex 2.64/7.49/16.60/29.30; gravity 98.1/196.2/300 at JH 7.2 -> apex 7.43/7.53/7.33
  walkspeed       real speed = WalkSpeed exactly (8..100); 95% of it after 3-10 frames; stop 4-11 frames,
                  slide 0.15 (WS 8) 0.25 (16) 0.61 (24) 1.11 (32) 2.33 (50) 7.60 (100)
  air             release at apex: speed 16 -> 0 in 8 frames (-2.4 per frame), +1.13 studs; counter-strafe reverses to -16 in 13 frames
  airturn         pressing sideways at apex: sideways speed 0 -> 16 in ~10 frames, forward speed 16 -> 0 in the same frames
  turn            AutoRotate 90 deg turn within 2 deg after 29 frames, 180 deg after 33; ground reversal full speed back in 5 frames
  stepup          auto step-up 2.1 studs forward and sideways; stepslow: no time lost on steps 0.5-2.0 (45 frames for 12 studs either way)
  wallslide       speed along a wall walking into it at 0/15/30/45/60/75 deg: 16.00/14.21/12.99/9.36/3.84/0
  slope           wedges up to 50 deg walked at ~15.6+, 60 deg 15.3, 70 deg stalls after 10 studs (4.3 studs/s), 80+ deg not climbable; no sliding when standing
  land            straight drop lands with the root up to 0.40 (forward) / 0.80 (sideways) outside the edge
  edgestand       stands still with the root 0.40 (forward) / 0.80 (sideways) past an edge
  tinypart        stands on a pillar down to 0.05 x 0.05
  coyote          body starts dropping 0.80 / 1.19 past the edge; latest jump 1.78 forward / 2.22 sideways past the edge (root 0.72 lower, apex 6.43 / 6.59)
  longjump        longest gap 10 studs forward and sideways (fails 11), jump 1.2-2.1 past the edge
  ledge           max ledge climb 9.50 forward / 9.25 sideways (take-off 5.0 / 5.5 before the wall); on top when the feet are ~2.0-2.1 below the top at wall contact
  thin            9-stud ledge of any thickness 0.2 to 6 is climbable both facings
  headhit         no jump with 1 stud or less above the head; 1.5 -> apex 1.70 (0.117 s), 2 -> 1.87, 3 -> 2.92, 5 -> 5.01 (0.300 s); bonk turns vy to about -24 at once
  wall            jump while walking into a wall: apex 6.66, airtime 0.550 s (free jump next to it: 7.53, 0.583 s)
  wallfall        pressing into a wall slows a fall ~20% (-105.8 vs -114.4 after 0.6 s)
  rejump          held jump: 1-2 frames on the ground between jumps
  buffer          no jump buffer: taps up to the landing frame never jump; +1 frame 2/3, +2 frames 3/3
  truss           climb up 11.17 studs/s, down (pressing back) 10.2 studs/s, holds still with no input; sideways (AutoRotate off) did not grab;
                  jumping while climbing pushes off at 23 studs/s backwards and 27 up; running edge jump grabs a truss across 15.5 studs
  bigfall         no landing stun: jump fires 1-2 frames after touching down from 0 to 80 studs; full run speed regained in 9 frames
  kill            kill brick touched by non-colliding legs kills (Left Leg); torso kills; 0.1 above the head survives
  headroom        walks under a ceiling 4.9 above the floor (R6 is 5 tall)
  squeeze         narrowest slot 2.0 forward, 0.9 sideways
  material        15 studs/s after: Plastic 4, Ice 7, Glacier 5, Sand 3, Metal 4 frames; stop slide Ice 0.78, Glacier 0.59, Plastic 0.38
  carry           conveyor 10 studs/s: carried 10.17, with input 26.4, against -6.1; jump keeps only 0.66 studs of drift in 0.5 s;
                  PrismaticConstraint platform carries exactly (8.13 of 8.13); anchored platform moved by CFrame does NOT carry (0.00)
  platjump        jumping off a PrismaticConstraint platform moving at 8 keeps NO platform speed (0 horizontal in the air, moved 0.48)
  spinner         bar 12 long at 2 rad/s pushes at up to 15.6 studs/s; at 5 rad/s 24.8 and knocks into Freefall; no ragdoll
  ladder          rungs (4 x 0.2 x 1 parts) every 1 to 2.5 studs climb like a truss, 11.17 studs/s; every 3 studs: no climb
  water           terrain water: swim 12.96 studs/s, rise 13.7 holding jump; cannot jump out (feet stay ~1 under the surface)
  r15             R15 (root to feet 3.19): step-up 2.3 / 2.2, landing 0.40 / 0.80, squeeze 1.9 / 1.0, ledge climb 9.50 / 9.50
  coyotepar       latest jump PRESSED 1.72 forward / 2.12 sideways past the edge, lifts off 2 frames later at 2.25 / 2.65;
                  same at 60, 30 and 20 fps input; press-to-lift-off always exactly 2 frames on the NPC
  walkcheck       (player character, not NPC) Move every frame 12.7 studs/s with 30+ dips; MoveTo 16.0: the stutter is the player's client input
]]

local Players = game:GetService("Players")
local RS = game:GetService("RunService")
local Rep = game:GetService("ReplicatedStorage")
local P = { TOP = 51, EDGE = 20, RIG = "R6" }
_G.OKP = P
P.T = {}
local T = P.T

-- ===== kit helpers =====

function P.defaults()
	P.hum.UseJumpPower = false
	P.hum.JumpHeight = 7.2
	P.hum.WalkSpeed = 16
	workspace.Gravity = 196.2
end

function P.folder()
	local f = workspace:FindFirstChild("OKPhysics")
	if f then f:ClearAllChildren() else f = Instance.new("Folder") f.Name = "OKPhysics" f.Parent = workspace end
	return f
end

function P.part(size, pos, class, props)
	local p = Instance.new(class or "Part")
	p.Anchored = true
	p.Size = size
	p.Position = pos
	for k, v in props or {} do p[k] = v end
	p.Parent = workspace.OKPhysics
	return p
end

function P.start(len) return P.part(Vector3.new(40, 2, len or 40), Vector3.new(0, P.TOP - 1, P.EDGE - (len or 40) / 2)) end
function P.floor() return P.part(Vector3.new(60, 2, 300), Vector3.new(0, P.TOP - 1, 0)) end
function P.place(x, feetY, z, side, yaw)
	local hum, root = P.hum, P.root
	hum:Move(Vector3.zero) hum.Jump = false hum.AutoRotate = not side
	root.AssemblyLinearVelocity = Vector3.zero root.AssemblyAngularVelocity = Vector3.zero
	local cf = CFrame.new(x, feetY + P.DOWN, z) * CFrame.Angles(0, yaw or math.pi, 0) -- yaw pi = facing +z
	if side then cf = CFrame.new(x, feetY + P.DOWN, z) * CFrame.Angles(0, math.rad(90), 0) end
	P.ch:PivotTo(cf)
	task.wait(0.8)
end

function P.drive(ctl, maxFrames)
	local frame, done = 0, false
	local conn
	conn = RS.PreSimulation:Connect(function()
		frame += 1
		if ctl(frame, P.root, P.hum) or frame >= maxFrames then done = true conn:Disconnect() end
	end)
	while not done do task.wait() end
	P.hum:Move(Vector3.zero) P.hum.Jump = false P.hum.AutoRotate = true
end

-- ===== the test bot: a plain NPC, never the player's own character =====
function P.character()
	for _, m in workspace:GetChildren() do
		if m.Name == "OKBot" and (m ~= P.npc or m.Humanoid.Health <= 0) then m:Destroy() end -- remove corpses: they block paths and the camera
	end
	local npc = P.npc
	if not npc or not npc.Parent or npc.Humanoid.Health <= 0 then
		npc = Players:CreateHumanoidModelFromDescription(Instance.new("HumanoidDescription"), P.RIG == "R6" and Enum.HumanoidRigType.R6 or Enum.HumanoidRigType.R15)
		npc.Name = "OKBot"
		npc.Parent = workspace
		P.npc = npc
	end
	P.ch, P.hum, P.root = npc, npc.Humanoid, npc.HumanoidRootPart
	P.defaults()
	P.DOWN = P.RIG == "R6" and 3 or (P.hum.HipHeight + P.root.Size.Y / 2)
	P.root:SetNetworkOwner(nil)
	-- park the player's own character out of the way
	local plr = Players:GetPlayers()[1]
	if plr and plr.Character and plr.Character:FindFirstChild("HumanoidRootPart") then
		plr.Character:PivotTo(CFrame.new(500, 100, 500))
		plr.Character.HumanoidRootPart.Anchored = true
	end
end

-- ===== on-screen label, live state and results log (shown by physics_suite_client.lua) =====
local function value(name)
	local v = Rep:FindFirstChild(name) or Instance.new("StringValue")
	v.Name = name
	v.Parent = Rep
	return v
end
local labelV, liveV, logV = value("OKTestLabel"), value("OKLive"), value("OKLog")
function P.setLabel(name) labelV.Value = "TEST: " .. name .. " - " .. (P.LABEL[name] or "") end
function P.log(s)
	local lines = string.split(logV.Value, "\n")
	table.insert(lines, s)
	while #lines > 14 do table.remove(lines, 1) end
	logV.Value = table.concat(lines, "\n")
end
if P.liveConn then P.liveConn:Disconnect() end
local seen = {}
P.liveConn = RS.Heartbeat:Connect(function()
	local h, r = P.hum, P.root
	if not (h and r and r.Parent) then return end
	local st = h:GetState().Name
	if seen[#seen] ~= st then table.insert(seen, st) if #seen > 6 then table.remove(seen, 1) end end
	local v, p = r.AssemblyLinearVelocity, r.Position
	liveV.Value = string.format("STATE: %s\nrecent: %s\nspeed fwd %.1f  side %.1f  up %.1f\nfeet above start top %.2f\nfloor %s  jump %s",
		st, table.concat(seen, " > "), v.Z, v.X, v.Y, p.Y - P.DOWN - P.TOP, h.FloorMaterial.Name, tostring(h.Jump))
end)

function P.run(list)
	P.character()
	local lines = { "rig " .. P.RIG .. " (NPC)" }
	for _, name in list do
		local t0 = os.clock()
		P.setLabel(name)
		P.log("== " .. name .. " (running)")
		table.insert(lines, "== " .. name .. ": " .. (P.LABEL[name] or "?") .. " ==")
		local ok, res = pcall(P.T[name])
		if not ok then res = { "ERROR " .. tostring(res) } end
		for _, l in res do table.insert(lines, "  " .. l) end
		P.log("== " .. name)
		for _, l in res do P.log(l) end
		table.insert(lines, string.format("  (took %.0f s)", os.clock() - t0))
		P.defaults()
		if P.hum.Health <= 0 then P.npc = nil P.character() end
	end
	labelV.Value = "TEST: batch finished"
	return table.concat(lines, "\n")
end


-- ===== plain-language labels (proper Roblox / obby terms) shown on screen =====
P.LABEL = {
 settings="JumpHeight / JumpPower / Workspace.Gravity vs jump apex and airtime",
 walkspeed="WalkSpeed vs real speed, acceleration and deceleration slide",
 edgestand="edge overhang: max root offset past a ledge while standing",
 tinypart="minimum standable part size (pillar width)",
 stepslow="auto step-up: speed lost walking into a step",
 wallslide="wall sliding: speed along a wall at each approach angle",
 turn="AutoRotate turn rate and ground direction reversal",
 airturn="air strafing: mid-air acceleration sideways",
 thin="ledge climb on thin parts vs part thickness",
 slope="MaxSlopeAngle: walking up and standing on wedges",
 material="material friction: acceleration and slide on Ice and others",
 carry="conveyors (AssemblyLinearVelocity) and moving platforms",
 ledge="ledge climb: max climb height, grab depth and climb slowdown",
 jump="running jump: apex, airtime and jump distance",
 air="air control: stopping mid-air by release or counter-strafe",
 stepup="auto step-up: max step height walked onto",
 land="landing hitbox: max overhang that still lands on a drop",
 coyote="coyote time: latest jump after walking off a ledge",
 longjump="max gap length with an edge jump",
 buffer="jump buffering: jump pressed before landing",
 headhit="headhitter: ceiling clearance and bonk",
 wall="wall hug jump and wall friction on falls",
 truss="truss climb: up / down speed, sideways climb, grab distance",
 bigfall="fall damage-free landing: Landed state stun after big drops",
 kill="kill brick: touched by non-colliding limbs",
 headroom="crouch-free clearance: lowest ceiling walked under",
 squeeze="squeeze gap: narrowest slot, forward vs shift lock",
 walkcheck="input method check: Move vs MoveTo speed",
 wallfall="wall friction: fall speed next to / pressed into a wall",
 rejump="held jump (bunny hop): frames on the ground between jumps",
}

-- ===== tests (each returns a list of result lines) =====

function T.settings()
	P.folder() P.floor()
	local out = {}
	local function jump()
		P.place(0, P.TOP, 0, false)
		local y0, peak, t0, land = P.root.Position.Y, -99, nil, nil
		P.drive(function(f, root, hum)
			if f == 3 then hum.Jump = true elseif f == 4 then hum.Jump = false end
			local dy = root.Position.Y - y0
			peak = math.max(peak, dy)
			if not t0 and dy > 0.05 then t0 = f end
			if t0 and f > t0 + 2 and dy < 0.05 then land = f - t0 return true end
		end, 400)
		return peak, (land or 0) / 60
	end
	local row = {}
	for _, jh in { 2, 4, 7.2, 10, 15, 25 } do P.hum.JumpHeight = jh local pk, at = jump() table.insert(row, string.format("JH %g->rise %.2f air %.3f", jh, pk, at)) end
	table.insert(out, table.concat(row, "; "))
	P.hum.JumpHeight = 7.2 P.hum.UseJumpPower = true
	row = {}
	for _, jp in { 30, 50, 75, 100 } do P.hum.JumpPower = jp local pk, at = jump() table.insert(row, string.format("JP %g->rise %.2f air %.3f", jp, pk, at)) end
	table.insert(out, table.concat(row, "; "))
	P.hum.UseJumpPower = false
	row = {}
	for _, g in { 98.1, 196.2, 300 } do workspace.Gravity = g local pk, at = jump() table.insert(row, string.format("g %g->rise %.2f air %.3f", g, pk, at)) end
	workspace.Gravity = 196.2
	table.insert(out, table.concat(row, "; "))
	return out
end

function T.walkspeed()
	P.folder() P.floor()
	local out = {}
	for _, ws in { 8, 16, 24, 32, 50, 100 } do
		P.hum.WalkSpeed = ws
		P.place(0, P.TOP, -140, false)
		local vs, reach, stopZ, stopF = {}, nil, nil, nil
		P.drive(function(f, root, hum)
			local v = root.AssemblyLinearVelocity.Z
			if f <= 60 then
				hum:Move(Vector3.new(0, 0, 1))
				if not reach and v >= 0.95 * ws then reach = f end
				if f > 40 then table.insert(vs, v) end
			else
				hum:Move(Vector3.zero)
				if not stopZ then stopZ = root.Position.Z end
				if math.abs(v) < 0.05 then stopF = f - 60 stopZ = root.Position.Z - stopZ return true end
			end
		end, 200)
		local s = 0 for _, v in vs do s += v end
		table.insert(out, string.format("WS %g: steady %.2f, 95%% after %s frames, stop %s frames sliding %.2f", ws, s / #vs, tostring(reach), tostring(stopF), stopZ or -1))
	end
	return out
end

function T.edgestand()
	local out = {}
	for _, side in { false, true } do
		local best = 0
		for i = 0, 50 do
			local o = i * 0.05
			P.folder() P.start()
			P.place(0, P.TOP, P.EDGE + o, side)
			local ok = false
			P.drive(function(f, root, hum) if f > 90 then ok = root.Position.Y > P.TOP + P.DOWN - 0.3 return true end end, 100)
			if ok then best = o else break end
		end
		table.insert(out, string.format("%s: stands still with the root %.2f past the edge", side and "sideways" or "forward", best))
	end
	return out
end

function T.tinypart()
	local row = {}
	for _, s in { 0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1 } do
		P.folder()
		P.part(Vector3.new(s, 20, s), Vector3.new(0, P.TOP - 10, 0))
		P.place(0, P.TOP, 0, false)
		local ok = false
		P.drive(function(f, root, hum) if f > 120 then ok = root.Position.Y > P.TOP + P.DOWN - 0.3 return true end end, 130)
		table.insert(row, string.format("%g:%s", s, ok and "stands" or "falls"))
	end
	return { "standing still on a square pillar of side: " .. table.concat(row, " ") }
end

function T.stepslow()
	local out = {}
	for _, side in { false, true } do
		for _, h in { 0, 0.5, 1, 1.5, 2 } do
			P.folder() P.start(60)
			if h > 0 then P.part(Vector3.new(40, h, 40), Vector3.new(0, P.TOP + h / 2, P.EDGE + 20)) end
			P.part(Vector3.new(40, 2, 40), Vector3.new(0, P.TOP - 1, P.EDGE + 20))
			P.place(0, P.TOP, P.EDGE - 8, side)
			local minv, arrive, t0 = 99, nil, nil
			P.drive(function(f, root, hum)
				hum:Move(Vector3.new(0, 0, 1))
				local z = root.Position.Z - P.EDGE
				if z > -2 and z < 3 then minv = math.min(minv, root.AssemblyLinearVelocity.Z) end
				if not t0 and z >= -4 then t0 = f end
				if z >= 8 then arrive = f - t0 return true end
			end, 200)
			table.insert(out, string.format("%s step %.1f: min speed %.2f near the step, 12 studs took %d frames (flat: 45)", side and "sideways" or "forward", h, minv, arrive or -1))
		end
	end
	return out
end

function T.wallslide()
	local out = {}
	for _, a in { 0, 15, 30, 45, 60, 75, 85 } do
		P.folder() P.floor()
		P.part(Vector3.new(2, 20, 300), Vector3.new(3, P.TOP + 10, 0))
		P.place(0, P.TOP, -100, false)
		local r = math.rad(a)
		local dir = Vector3.new(math.sin(r), 0, math.cos(r))
		local zs = {}
		P.drive(function(f, root, hum)
			hum:Move(dir)
			if f > 60 then table.insert(zs, root.AssemblyLinearVelocity.Z) end
			return f >= 120
		end, 130)
		local s = 0 for _, v in zs do s += v end
		table.insert(out, string.format("%d deg into the wall: speed along it %.2f (16*cos = %.2f)", a, s / #zs, 16 * math.cos(r)))
	end
	return out
end

function T.turn()
	P.folder() P.floor()
	local out = {}
	for _, deg in { 90, 180 } do
		P.place(0, P.TOP, -50, false)
		local target = deg == 90 and Vector3.new(1, 0, 0) or Vector3.new(0, 0, -1)
		local angs, done90 = {}, nil
		P.drive(function(f, root, hum)
			if f <= 30 then hum:Move(Vector3.new(0, 0, 1)) return end
			hum:Move(target)
			local look = root.CFrame.LookVector
			local ang = math.deg(math.acos(math.clamp(look:Dot(target), -1, 1)))
			if #angs < 12 then table.insert(angs, string.format("%.0f", ang)) end
			if ang < 2 and not done90 then done90 = f - 30 end
			return f >= 100
		end, 110)
		table.insert(out, string.format("turn %d: angle to the new direction per frame %s; within 2 deg after %s frames", deg, table.concat(angs, " "), tostring(done90)))
	end
	-- reversal: running +z, press -z
	P.place(0, P.TOP, -50, false)
	local vz, zr, rev = {}, nil, nil
	P.drive(function(f, root, hum)
		if f <= 40 then hum:Move(Vector3.new(0, 0, 1)) return end
		hum:Move(Vector3.new(0, 0, -1))
		if not zr then zr = root.Position.Z end
		if #vz < 8 then table.insert(vz, string.format("%.1f", root.AssemblyLinearVelocity.Z)) end
		if not rev and root.AssemblyLinearVelocity.Z <= -15.2 then rev = f - 40 end
		return f >= 100
	end, 110)
	table.insert(out, string.format("reverse: z speed per frame %s; full speed back after %s frames", table.concat(vz, " "), tostring(rev)))
	return out
end

function T.airturn()
	P.folder() P.floor()
	P.place(0, P.TOP, -100, false)
	local t, vx, vz = nil, {}, {}
	local y0 = P.root.Position.Y
	P.drive(function(f, root, hum)
		if f == 30 then hum.Jump = true elseif f == 31 then hum.Jump = false end
		if f > 32 and not t and root.AssemblyLinearVelocity.Y <= 0 then t = f end
		if t then
			hum:Move(Vector3.new(1, 0, 0))
			table.insert(vx, string.format("%.1f", root.AssemblyLinearVelocity.X))
			table.insert(vz, string.format("%.1f", root.AssemblyLinearVelocity.Z))
			if root.Position.Y - y0 < 0.05 then return true end
		else hum:Move(Vector3.new(0, 0, 1)) end
	end, 200)
	return { "x speed per frame after pressing sideways at the top: " .. table.concat(vx, " "), "z speed per frame: " .. table.concat(vz, " ") }
end

function T.walkcheck()
	P.folder() P.floor()
	local out = {}
	for _, mode in { "presim_every_frame", "set_once", "heartbeat", "moveto" } do
		P.place(0, P.TOP, -140, false)
		local z0 = P.root.Position.Z
		local hum = P.hum
		local conn, dips = nil, 0
		if mode == "set_once" then hum:Move(Vector3.new(0, 0, 1))
		elseif mode == "heartbeat" then conn = RS.Heartbeat:Connect(function() hum:Move(Vector3.new(0, 0, 1)) end)
		elseif mode == "moveto" then hum:MoveTo(Vector3.new(0, P.TOP + 3, 140))
		else conn = RS.PreSimulation:Connect(function() hum:Move(Vector3.new(0, 0, 1)) end) end
		task.wait(0.5)
		local za, ta = P.root.Position.Z, os.clock()
		local c2 = RS.PostSimulation:Connect(function() if P.root.AssemblyLinearVelocity.Z < 12 then dips += 1 end end)
		task.wait(2)
		local zb, tb = P.root.Position.Z, os.clock()
		c2:Disconnect()
		if conn then conn:Disconnect() end
		hum:Move(Vector3.zero) hum:MoveTo(P.root.Position)
		table.insert(out, string.format("%s: %.2f studs/s over %.2f s, %d frames under 12", mode, (zb - za) / (tb - ta), tb - ta, dips))
	end
	return out
end

function T.ledge()
	local out = {}
	for _, side in { false, true } do
		local lastOk = nil
		for i = 0, 10 do
			local h = 8.5 + i * 0.25
			local best, tried = nil, {}
			for _, d in { 2.5, 3, 3.5, 4, 4.5, 5, 5.5 } do
				P.folder() P.start()
				P.part(Vector3.new(40, h, 10), Vector3.new(0, P.TOP + h / 2, P.EDGE + 5))
				P.place(0, P.TOP, P.EDGE - 10, side)
				local half = side and 1 or 0.5
				local jumped, ok, touch, touchF, minvz, onF, vyAt = false, false, nil, nil, 99, nil, nil
				P.drive(function(f, root, hum)
					hum:Move(Vector3.new(0, 0, 1))
					local z = root.Position.Z
					local feet = root.Position.Y - P.DOWN
					if not jumped and z >= P.EDGE - d then hum.Jump = true jumped = true end
					if jumped and not touch and z + half >= P.EDGE - 0.05 then touch = (P.TOP + h) - feet touchF = f vyAt = root.AssemblyLinearVelocity.Y end
					if touch then minvz = math.min(minvz, root.AssemblyLinearVelocity.Z) end
					if feet > P.TOP + h - 0.3 and z > P.EDGE + 0.3 then ok = true onF = f return true end
					return feet < P.TOP - 4 or f > 130
				end, 140)
				table.insert(tried, string.format("%.1f:%s", d, ok and "ok" or (touch and string.format("miss(%.2f below)", touch) or "miss")))
				if ok then best = string.format("%.2f: take-off %.1f before the wall, feet %.2f below the top at wall contact (rising %.1f), on top %d frames after contact, min forward speed %.2f", h, d, touch or -1, vyAt or 0, onF - (touchF or onF), minvz) break end
			end
			local line = (side and "sideways " or "forward ") .. (best or string.format("%.2f: no take-off got on top [%s]", h, table.concat(tried, " ")))
			P.log(line) table.insert(out, line)
			if best then lastOk = h else table.insert(out, string.format("%s max climb %.2f", side and "sideways" or "forward", lastOk or 0)) break end
		end
	end
	return out
end

function T.thin()
	local out = {}
	for _, side in { false, true } do
		local row = {}
		for _, t in { 0.2, 0.5, 1, 2, 3, 6 } do
			local got = nil
			for _, d in { 3, 3.5, 4, 4.5, 5, 5.5 } do
				P.folder() P.start()
				P.part(Vector3.new(40, 9, t), Vector3.new(0, P.TOP + 4.5, P.EDGE + 0.01 + t / 2))
				P.place(0, P.TOP, P.EDGE - 10, side)
				local jumped, ok = false, false
				P.drive(function(f, root, hum)
					hum:Move(Vector3.new(0, 0, 1))
					if not jumped and root.Position.Z >= P.EDGE - d then hum.Jump = true jumped = true end
					if root.Position.Y - P.DOWN > P.TOP + 8.8 and math.abs(root.AssemblyLinearVelocity.Y) < 1 then ok = true return true end
					return f > 110
				end, 120)
				if ok then got = d break end
			end
			table.insert(row, string.format("%g:%s", t, got and ("on top (take-off " .. got .. ")") or "no"))
		end
		table.insert(out, string.format("%s, 9-high ledge of thickness: %s", side and "sideways" or "forward", table.concat(row, "  ")))
	end
	return out
end

function T.slope()
	local out = {}
	for _, a in { 10, 20, 30, 40, 45, 50, 60, 70, 80, 89 } do
		P.folder() P.start()
		local r = math.rad(a)
		local len = 20
		local h = len * math.tan(r)
		if h > 40 then h = 40 len = h / math.tan(r) end
		P.part(Vector3.new(20, h, len), Vector3.new(0, P.TOP + h / 2, P.EDGE + len / 2), "WedgePart")
		P.place(0, P.TOP, P.EDGE - 4, false)
		local maxY, states, spd = 0, {}, {}
		P.drive(function(f, root, hum)
			hum:Move(Vector3.new(0, 0, 1))
			maxY = math.max(maxY, root.Position.Y - P.DOWN - P.TOP)
			states[hum:GetState().Name] = true
			if root.Position.Z > P.EDGE + 1 and root.Position.Z < P.EDGE + len - 1 then table.insert(spd, root.AssemblyLinearVelocity.Magnitude) end
			return f >= 150
		end, 150)
		local s = 0 for _, v in spd do s += v end
		local st = {} for k in states do table.insert(st, k) end
		-- stand still halfway up
		P.place(0, P.TOP + h * 0.5 + 0.3, P.EDGE + len * 0.5, false)
		local y1 = P.root.Position.Y
		task.wait(1)
		table.insert(out, string.format("%d deg: walked up %.2f of %.2f, speed on it %.2f, states %s; standing still slid down %.2f in 1 s", a, maxY, h, #spd > 0 and s / #spd or 0, table.concat(st, ","), y1 - P.root.Position.Y))
	end
	return out
end

function T.material()
	local out = {}
	for _, m in { Enum.Material.Plastic, Enum.Material.Ice, Enum.Material.Glacier, Enum.Material.Sand, Enum.Material.Metal } do
		P.folder()
		P.part(Vector3.new(60, 2, 300), Vector3.new(0, P.TOP - 1, 0), nil, { Material = m })
		P.place(0, P.TOP, -140, false)
		local reach, stopF, stopZ, z0 = nil, nil, nil, nil
		P.drive(function(f, root, hum)
			local v = root.AssemblyLinearVelocity.Z
			if f <= 90 then
				hum:Move(Vector3.new(0, 0, 1))
				if not reach and v >= 15 then reach = f end
			else
				hum:Move(Vector3.zero)
				if not z0 then z0 = root.Position.Z end
				if math.abs(v) < 0.1 then stopF = f - 90 stopZ = root.Position.Z - z0 return true end
			end
		end, 400)
		table.insert(out, string.format("%s: 15 studs/s after %s frames, stops %s frames after letting go, sliding %.2f", m.Name, tostring(reach), tostring(stopF), stopZ or -1))
	end
	return out
end

function T.carry()
	local out = {}
	P.folder()
	local conv = P.part(Vector3.new(20, 2, 200), Vector3.new(0, P.TOP - 1, 0))
	conv.AssemblyLinearVelocity = Vector3.new(0, 0, 10)
	for _, mv in { 0, 1, -1 } do
		P.place(0, P.TOP, -60, false)
		local z0
		P.drive(function(f, root, hum)
			if mv ~= 0 then hum:Move(Vector3.new(0, 0, mv)) end
			if f == 30 then z0 = root.Position.Z end
			return f >= 90
		end, 90)
		table.insert(out, string.format("conveyor 10 studs/s, input %s: moved %.2f studs/s", mv == 0 and "none" or mv > 0 and "with it" or "against it", (P.root.Position.Z - z0)))
	end
	-- jump on the conveyor: does the air keep its speed?
	P.place(0, P.TOP, -60, false)
	local za, zb
	P.drive(function(f, root, hum)
		if f == 10 then hum.Jump = true za = root.Position.Z elseif f == 11 then hum.Jump = false end
		if f == 40 then zb = root.Position.Z return true end
	end, 50)
	table.insert(out, string.format("standing jump on the conveyor: drifted %.2f studs in 0.5 s of air", zb - za))
	-- moving platform: unanchored part on a prismatic motor at 8 studs/s
	P.folder()
	local base = P.part(Vector3.new(2, 2, 2), Vector3.new(0, P.TOP - 20, -40))
	local plat = P.part(Vector3.new(10, 1, 10), Vector3.new(0, P.TOP - 0.5, -40), nil, { Anchored = false })
	local a0 = Instance.new("Attachment", base) local a1 = Instance.new("Attachment", plat)
	a0.Position = Vector3.new(0, 19.5, 0)
	a0.Axis = Vector3.new(0, 0, 1) a1.Axis = Vector3.new(0, 0, 1)
	local pc = Instance.new("PrismaticConstraint", base) pc.Attachment0 = a0 pc.Attachment1 = a1
	pc.ActuatorType = Enum.ActuatorType.Motor pc.Velocity = 8 pc.MotorMaxForce = 1e9 pc.MotorMaxAcceleration = 1e9
	local ao = Instance.new("AlignOrientation", plat) ao.Mode = Enum.OrientationAlignmentMode.OneAttachment ao.Attachment0 = a1 ao.RigidityEnabled = true
	plat:SetNetworkOwner(nil)
	task.wait(0.3)
	P.ch:PivotTo(plat.CFrame * CFrame.new(0, 0.5 + P.DOWN, 0) * CFrame.Angles(0, math.pi, 0))
	task.wait(1)
	local z0, p0 = P.root.Position.Z, plat.Position.Z
	task.wait(1)
	table.insert(out, string.format("prismatic platform at 8 studs/s: platform moved %.2f, character %.2f in 1 s", plat.Position.Z - p0, P.root.Position.Z - z0))
	-- anchored platform moved by CFrame each frame (tween-style)
	P.folder()
	local ap = P.part(Vector3.new(10, 1, 10), Vector3.new(0, P.TOP - 0.5, -40))
	P.place(0, P.TOP, -40, false)
	local z1 = P.root.Position.Z
	local c = RS.PreSimulation:Connect(function(dt) ap.CFrame = ap.CFrame + Vector3.new(0, 0, 8 * dt) end)
	task.wait(1) c:Disconnect()
	table.insert(out, string.format("anchored platform moved by CFrame at 8 studs/s: character moved %.2f in 1 s", P.root.Position.Z - z1))
	return out
end

function T.jump()
	P.folder() P.floor()
	local out = {}
	for run = 1, 3 do
		P.place(0, P.TOP, -100, false)
		local y0, z0, t0, peak, landed = P.root.Position.Y, nil, nil, -99, nil
		P.drive(function(f, root, hum)
			hum:Move(Vector3.new(0, 0, 1))
			if f == 30 then hum.Jump = true elseif f == 31 then hum.Jump = false end
			local dy = root.Position.Y - y0
			peak = math.max(peak, dy)
			if not t0 and dy > 0.02 then t0 = f z0 = root.Position.Z end
			if t0 and f > t0 + 3 and dy < 0.02 then landed = { f - t0, root.Position.Z - z0 } return true end
		end, 200)
		table.insert(out, string.format("running jump %d: rise %.3f, air %.3f s, travel %.2f", run, peak, landed[1] / 60, landed[2]))
	end
	return out
end

function T.air()
	P.folder() P.floor()
	local out = {}
	for _, mode in { "keep", "release", "reverse" } do
		P.place(0, P.TOP, -100, false)
		local y0, t, zAt, vz = P.root.Position.Y, nil, nil, {}
		P.drive(function(f, root, hum)
			if f == 30 then hum.Jump = true elseif f == 31 then hum.Jump = false end
			if f > 32 and not t and root.AssemblyLinearVelocity.Y <= 0 then t = f zAt = root.Position.Z end
			if t then
				hum:Move(mode == "keep" and Vector3.new(0, 0, 1) or mode == "release" and Vector3.zero or Vector3.new(0, 0, -1))
				table.insert(vz, string.format("%.1f", root.AssemblyLinearVelocity.Z))
				if root.Position.Y - y0 < 0.02 then
					table.insert(out, string.format("%s from the top: z speed per frame %s; moved %.2f more (%d frames)", mode, table.concat(vz, " "), root.Position.Z - zAt, f - t))
					return true
				end
			else hum:Move(Vector3.new(0, 0, 1)) end
		end, 200)
	end
	return out
end

function T.stepup()
	local out = {}
	for _, side in { false, true } do
		local best = 0
		for i = 1, 30 do
			local h = i * 0.1
			P.folder() P.start()
			P.part(Vector3.new(40, h, 20), Vector3.new(0, P.TOP + h / 2, P.EDGE + 10))
			P.place(0, P.TOP, P.EDGE - 4, side)
			local ok = false
			P.drive(function(f, root, hum)
				hum:Move(Vector3.new(0, 0, 1))
				if root.Position.Z > P.EDGE + 3 and root.Position.Y - P.DOWN > P.TOP + h - 0.3 then ok = true return true end
			end, 90)
			if ok then best = h else break end
		end
		table.insert(out, string.format("%s: tallest step walked onto %.1f studs", side and "sideways" or "forward", best))
	end
	return out
end

function T.land()
	local out = {}
	for _, side in { false, true } do
		local best = -1
		for i = 0, 40 do
			local o = i * 0.05
			P.folder()
			P.part(Vector3.new(40, 2, 10), Vector3.new(0, P.TOP - 1, P.EDGE - 5))
			P.place(0, P.TOP + 2, P.EDGE + o, side)
			local ok = false
			P.drive(function(f, root, hum) if f > 50 then ok = root.Position.Y - P.DOWN > P.TOP - 0.5 return true end end, 60)
			if ok then best = o end
		end
		table.insert(out, string.format("%s: dropping straight down, lands with the root up to %.2f outside the edge", side and "sideways" or "forward", best))
	end
	return out
end

function T.coyote()
	local out = {}
	for _, side in { false, true } do
		local best, bestDrop, dropAt, peakAt = -1, 0, {}, 0
		for ph = 0, 7 do
			for k = 0, 8 do
				P.folder() P.start()
				P.place(0, P.TOP, P.EDGE - 8 + ph * 0.034, side)
				local y0, drop, pressed, jumped, peak = P.root.Position.Y, nil, nil, false, -99
				P.drive(function(f, root, hum)
					hum:Move(Vector3.new(0, 0, 1))
					local z, dy = root.Position.Z - P.EDGE, root.Position.Y - y0
					if not drop and dy < -0.001 then drop = 0 table.insert(dropAt, z) end
					if drop and not pressed then
						if drop == k then hum.Jump = true pressed = { z, -dy } end
						drop += 1
					end
					if pressed and root.AssemblyLinearVelocity.Y > 20 then jumped = true end
					if pressed then peak = math.max(peak, dy) end
					return (pressed and f > 80) or dy < -10
				end, 160)
				if jumped and pressed[1] > best then best, bestDrop, peakAt = pressed[1], pressed[2], peak end
				if not jumped then break end
			end
		end
		local s = 0 for _, v in dropAt do s += v end
		table.insert(out, string.format("%s: body starts dropping %.2f past the edge; latest jump %.2f past the edge (root already %.2f lower, peak %.2f)", side and "sideways" or "forward", s / #dropAt, best, bestDrop, peakAt))
	end
	return out
end

function T.longjump()
	local out = {}
	for _, side in { false, true } do
		local last = 0
		for gap = 8, 15 do
			local made = false
			for _, at in { 1.2, 1.5, 1.8, 2.0, 2.1 } do
				P.folder() P.start()
				P.part(Vector3.new(40, 2, 20), Vector3.new(0, P.TOP - 1, P.EDGE + gap + 10))
				P.place(0, P.TOP, P.EDGE - 10, side)
				local jumped, res = false, nil
				P.drive(function(f, root, hum)
					hum:Move(Vector3.new(0, 0, 1))
					local z = root.Position.Z - P.EDGE
					if not jumped and z >= at then hum.Jump = true jumped = true end
					if jumped and f > 5 and root.AssemblyLinearVelocity.Y <= 0.5 and hum.FloorMaterial ~= Enum.Material.Air and z > 2.5 then res = root.Position.Y - P.DOWN > P.TOP - 0.5 and z > gap end
					if root.Position.Y < P.TOP - 5 then res = false end
					return res ~= nil
				end, 200)
				if res then made = true break end
			end
			if made then last = gap else table.insert(out, string.format("%s: longest gap %d, fails %d", side and "sideways" or "forward", last, gap)) break end
		end
	end
	return out
end

function T.bigfall()
	local out = {}
	for _, hgt in { 0, 5, 10, 20, 40, 80 } do
		P.folder() P.floor()
		P.place(0, P.TOP + hgt, -100, false)
		local land, jumpF, vz, states, seen = nil, nil, {}, {}, {}
		P.drive(function(f, root, hum)
			local st = hum:GetState().Name
			if seen[#seen] ~= st then table.insert(seen, st) end
			if not land and hum.FloorMaterial ~= Enum.Material.Air and f > 2 and root.Position.Y - P.DOWN < P.TOP + 0.2 then land = f end
			if land then
				hum:Move(Vector3.new(0, 0, 1))
				hum.Jump = true
				if f - land < 12 then table.insert(vz, string.format("%.1f", root.AssemblyLinearVelocity.Z)) end
				if not jumpF and root.AssemblyLinearVelocity.Y > 20 then jumpF = f - land end
				return jumpF ~= nil and f - land > 12
			end
		end, 400)
		table.insert(out, string.format("drop %d: jump fired %s frames after touching down; forward speed per frame after touchdown %s; states %s", hgt, tostring(jumpF), table.concat(vz, " "), table.concat(seen, ">")))
	end
	return out
end

function T.kill()
	local out = {}
	local cases = {
		{ "flat kill pad 0.2 tall on the floor, walked onto", Vector3.new(10, 0.2, 4), 0.1, true },
		{ "non-colliding kill part at shin height (feet +0.3 to +1.3)", Vector3.new(10, 1, 4), 0.8, false },
		{ "non-colliding kill part at torso height (feet +2.5 to +3.5)", Vector3.new(10, 1, 4), 3, false },
		{ "non-colliding kill part 0.1 above the head (feet +5.1 to +6)", Vector3.new(10, 0.9, 4), 5.55, false },
		{ "non-colliding kill part 0.5 above the head (feet +5.5 to +6.5)", Vector3.new(10, 1, 4), 6, false },
	}
	for _, c in cases do
		P.character()
		P.folder() P.floor()
		local k = P.part(c[2], Vector3.new(0, P.TOP + c[3], -100), nil, { CanCollide = c[4], BrickColor = BrickColor.new("Really red") })
		local hitBy = nil
		local con = k.Touched:Connect(function(hit) if not hitBy and hit:IsDescendantOf(P.ch) then hitBy = hit.Name end end)
		P.place(0, P.TOP, -110, false)
		P.drive(function(f, root, hum) hum:Move(Vector3.new(0, 0, 1)) return f > 60 end, 70)
		con:Disconnect()
		table.insert(out, string.format("%s: %s", c[1], hitBy and ("KILLED (touched by " .. hitBy .. ")") or "survived"))
		if hitBy then P.hum.Health = 0 task.wait(0.1) P.npc = nil end
	end
	P.character()
	return out
end

function T.headroom()
	local out = {}
	for _, side in { false } do
		local low = nil
		for i = 0, 14 do
			local c = 4.3 + i * 0.1
			P.folder() P.floor()
			P.part(Vector3.new(20, 2, 6), Vector3.new(0, P.TOP + c + 1, -100))
			P.place(0, P.TOP, -110, side)
			local through = false
			P.drive(function(f, root, hum) hum:Move(Vector3.new(0, 0, 1)) if root.Position.Z > -96 then through = true return true end return f > 90 end, 100)
			if through then low = c break end
		end
		table.insert(out, string.format("lowest ceiling walked under: %.1f studs above the floor (R6 is 5 tall)", low or -1))
	end
	return out
end

function T.squeeze()
	local out = {}
	for _, side in { false, true } do
		local narrow = nil
		for i = 0, 25 do
			local w = 0.8 + i * 0.1
			P.folder() P.floor()
			P.part(Vector3.new(10, 10, 6), Vector3.new(-5 - w / 2, P.TOP + 5, -100))
			P.part(Vector3.new(10, 10, 6), Vector3.new(5 + w / 2, P.TOP + 5, -100))
			P.place(0, P.TOP, -110, side)
			local through = false
			P.drive(function(f, root, hum) hum:Move(Vector3.new(0, 0, 1)) if root.Position.Z > -96 then through = true return true end return f > 90 end, 100)
			if through then narrow = w break end
		end
		table.insert(out, string.format("%s: narrowest gap walked through %.1f studs", side and "sideways (shift lock)" or "forward", narrow or -1))
	end
	return out
end

function T.headhit()
	local out = {}
	for _, c in { 0.5, 1, 1.5, 2, 3, 5 } do
		P.folder()
		P.part(Vector3.new(40, 2, 40), Vector3.new(0, P.TOP - 1, 0))
		local headTop = P.TOP + P.DOWN + 2
		P.part(Vector3.new(40, 1, 40), Vector3.new(0, headTop + c + 0.5, 0))
		P.place(0, P.TOP, 0, false)
		local y0, peak, vys, land = P.root.Position.Y, -99, {}, nil
		P.drive(function(f, root, hum)
			if f == 5 then hum.Jump = true elseif f == 6 then hum.Jump = false end
			local dy, vy = root.Position.Y - y0, root.AssemblyLinearVelocity.Y
			peak = math.max(peak, dy)
			if f > 5 and #vys < 12 then table.insert(vys, string.format("%.0f", vy)) end
			if f > 8 and dy < 0.05 and vy <= 0 then land = f - 5 return true end
		end, 120)
		table.insert(out, string.format("ceiling %.1f above the head: peak %.2f, airtime %.3f s, vy per frame %s", c, peak, (land or 0) / 60, table.concat(vys, " ")))
	end
	return out
end

function T.wall()
	P.folder()
	P.part(Vector3.new(40, 2, 40), Vector3.new(0, P.TOP - 1, 0))
	P.part(Vector3.new(40, 60, 2), Vector3.new(0, P.TOP + 30, 2.5))
	local out = {}
	for _, mode in { "into", "none" } do
		P.place(0, P.TOP, 0.9, false)
		local y0, peak, land = P.root.Position.Y, -99, nil
		P.drive(function(f, root, hum)
			if mode == "into" then hum:Move(Vector3.new(0, 0, 1)) end
			if f == 20 then hum.Jump = true elseif f == 21 then hum.Jump = false end
			if f > 20 then
				local dy = root.Position.Y - y0
				peak = math.max(peak, dy)
				if f > 23 and dy < 0.05 then land = f - 20 return true end
			end
		end, 120)
		table.insert(out, string.format("jump %s: apex %.2f, airtime %.3f s", mode == "into" and "while walking into a wall (wall hug)" or "standing next to a wall, no input", peak, (land or 0) / 60))
	end
	return out
end

function T.wallfall()
	local out = {}
	for _, press in { false, true } do
		P.folder()
		P.part(Vector3.new(40, 2, 40), Vector3.new(0, P.TOP - 1, 0))
		P.part(Vector3.new(40, 80, 2), Vector3.new(0, P.TOP + 40, 2.5))
		P.place(0, P.TOP, 0.9, false)
		local vyAt = {}
		P.ch:PivotTo(CFrame.new(0, P.TOP + 40 + P.DOWN, 0.9) * CFrame.Angles(0, math.pi, 0))
		P.root.AssemblyLinearVelocity = Vector3.zero
		P.drive(function(f, root, hum)
			hum:Move(press and Vector3.new(0, 0, 1) or Vector3.zero)
			if f % 6 == 0 and #vyAt < 8 then table.insert(vyAt, string.format("%.1f", root.AssemblyLinearVelocity.Y)) end
			return #vyAt >= 8
		end, 100)
		table.insert(out, string.format("%s: vy every 0.1 s %s (free fall -19.6, -39.2, -58.9 ...)", press and "pressed into the wall" or "next to the wall", table.concat(vyAt, ", ")))
	end
	return out
end

function T.rejump()
	P.folder()
	P.part(Vector3.new(40, 2, 40), Vector3.new(0, P.TOP - 1, 0))
	P.place(0, P.TOP, 0, false)
	local y0, events, air = P.root.Position.Y, {}, false
	P.drive(function(f, root, hum)
		hum.Jump = true
		local dy, vy = root.Position.Y - y0, root.AssemblyLinearVelocity.Y
		if not air and vy > 1 then air = true table.insert(events, { "up", f })
		elseif air and dy < 0.02 and vy <= 0.01 then air = false table.insert(events, { "down", f }) end
		return #events >= 10
	end, 500)
	local gaps = {}
	for i = 2, #events do if events[i][1] == "up" and events[i - 1][1] == "down" then table.insert(gaps, tostring(events[i][2] - events[i - 1][2])) end end
	return { "held jump, frames on the ground between bounces: " .. table.concat(gaps, ", ") }
end

function T.buffer()
	local out = {}
	local row = {}
	for k = -6, 2 do
		local hits = 0
		for _ = 1, 3 do
			P.folder()
			P.part(Vector3.new(40, 2, 40), Vector3.new(0, P.TOP - 1, 0))
			P.place(0, P.TOP, 0, false)
			local top, pressF, second, landF = nil, nil, false, nil
			P.drive(function(f, root, hum)
				local vy = root.AssemblyLinearVelocity.Y
				if f == 3 then hum.Jump = true elseif f == 4 then hum.Jump = false end
				if f > 6 and not top and vy < 0 then top = f end
				local target = top and (top + 16 + k)
				if target and f == target then hum.Jump = true pressF = f elseif pressF and f >= pressF + 1 then hum.Jump = false end
				if pressF and f > pressF + 3 and vy > 20 then second = true end
				return top and f > top + 50
			end, 200)
			if second then hits += 1 end
		end
		table.insert(row, string.format("%+d:%d/3", k, hits))
	end
	table.insert(out, "1-frame jump tap, frames relative to landing (landing = apex + 16): " .. table.concat(row, " "))
	return out
end

function T.truss()
	local out = {}
	for _, side in { false, true } do
		P.folder() P.start()
		P.part(Vector3.new(2, 40, 2), Vector3.new(0, P.TOP + 10, P.EDGE + 1), "TrussPart")
		P.place(0, P.TOP, P.EDGE - 3, side)
		local ys, state, downs = {}, "up", {}
		P.drive(function(f, root, hum)
			local climbing = hum:GetState() == Enum.HumanoidStateType.Climbing
			if state == "up" then
				hum:Move(Vector3.new(0, 0, 1))
				if climbing then table.insert(ys, root.Position.Y) end
				if #ys >= 61 then state = "down" end
			elseif state == "down" then
				hum:Move(Vector3.new(0, 0, -1))
				table.insert(downs, { root.Position.Y, hum:GetState().Name })
				if #downs >= 31 then state = "idle" end
			else
				hum:Move(Vector3.zero)
				table.insert(downs, { root.Position.Y, hum:GetState().Name })
				return #downs >= 61
			end
			return f > 400
		end, 420)
		if #ys >= 61 then
			local d = downs
			table.insert(out, string.format("%s: up %.2f studs/s; pressing back for 0.5 s: moved %.2f (state %s); no input 0.5 s: moved %.2f (state %s)", side and "sideways" or "forward", ys[61] - ys[1], d[31][1] - d[1][1], d[31][2], d[61][1] - d[31][1], d[61][2]))
		else table.insert(out, (side and "sideways" or "forward") .. ": did not climb (" .. #ys .. " frames)") end
	end
	-- jump off a truss while climbing
	P.folder() P.start()
	P.part(Vector3.new(2, 40, 2), Vector3.new(0, P.TOP + 10, P.EDGE + 1), "TrussPart")
	P.place(0, P.TOP, P.EDGE - 3, false)
	local c, j, vAt = 0, nil, nil
	P.drive(function(f, root, hum)
		hum:Move(Vector3.new(0, 0, 1))
		if hum:GetState() == Enum.HumanoidStateType.Climbing then c += 1 end
		if c == 30 and not j then hum.Jump = true j = f end
		if j and f == j + 3 then hum.Jump = false end
		if j and f == j + 6 then vAt = root.AssemblyLinearVelocity return true end
	end, 300)
	table.insert(out, vAt and string.format("jump while climbing (holding into it): velocity after 0.1 s x %.1f y %.1f z %.1f", vAt.X, vAt.Y, vAt.Z) or "jump off truss: no data")
	local best = -1
	for i = 0, 36 do
		local gap = i * 0.5
		P.folder() P.start()
		P.part(Vector3.new(2, 30, 2), Vector3.new(0, P.TOP - 5, P.EDGE + gap + 1), "TrussPart")
		P.place(0, P.TOP, P.EDGE - 8, false)
		local grabbed, jumped = false, false
		P.drive(function(f, root, hum)
			hum:Move(Vector3.new(0, 0, 1))
			if not jumped and root.Position.Z >= P.EDGE + 1.2 then hum.Jump = true jumped = true end
			if hum:GetState() == Enum.HumanoidStateType.Climbing then grabbed = true return true end
			return root.Position.Y < P.TOP - 25
		end, 200)
		if grabbed then best = gap end
	end
	table.insert(out, string.format("longest gap to a truss grabbed with a running edge jump: %.1f studs", best))
	return out
end


-- ===== extra tests (2026-12-16, second batch) =====
P.LABEL.coyotefine = "coyote time recheck: 8-phase sweep, where the jump was pressed vs where it fired"
P.LABEL.fps = "fps limiter: coyote time at 30 / 20 fps input"
P.LABEL.platjump = "momentum: jumping off a moving platform keeps its speed?"
P.LABEL.spinner = "spinner: a rotating bar hitting the character (push and knockback)"
P.LABEL.ladder = "ladder climb: rungs of thin parts vs truss"
P.LABEL.water = "terrain water: swim speed, swim up, jump-out height"
P.LABEL.r15 = "R15 rig: auto step-up, landing hitbox, squeeze gap, ledge climb"
P.LABEL.coyotepar = "coyote time and fps limiter, 48 bots in parallel lanes"
-- latest jump after walking off; inputs only read every m frames (m=1: 60 fps, 2: 30, 3: 20)
local function coyote(side, m, phases)
	local best = { fired = -9 }
	local lat = {}
	for ph = 0, phases - 1 do
		for k = 0, 12 do
			P.folder() P.start()
			P.place(0, P.TOP, P.EDGE - 8 + ph * (16 / 60 * m) / phases, side)
			local y0, drop, pressed, fired, firedZ, pressF = P.root.Position.Y, nil, nil, false, nil, nil
			P.drive(function(f, root, hum)
				if f % m == 0 then
					hum:Move(Vector3.new(0, 0, 1))
					local z, dy = root.Position.Z - P.EDGE, root.Position.Y - y0
					if not drop and dy < -0.001 then drop = 0 end
					if drop and not pressed then
						if drop >= k then hum.Jump = true pressed = z pressF = f end
						drop += m
					end
				end
				if pressed and not fired and root.AssemblyLinearVelocity.Y > 5 then fired = true firedZ = root.Position.Z - P.EDGE table.insert(lat, f - pressF) end
				return (pressed and f > pressF + 20) or root.Position.Y - y0 < -12
			end, 200)
			if fired and firedZ > best.fired then best = { fired = firedZ, pressed = pressed } end
			if not fired then break end
		end
	end
	local s, mn, mx = 0, 99, 0 for _, v in lat do s += v mn = math.min(mn, v) mx = math.max(mx, v) end
	return string.format("%s %d fps: latest jump fired %.2f past the edge (pressed at %.2f); press-to-lift-off delay %d-%d frames (mean %.1f)", side and "sideways" or "forward", 60 / m, best.fired, best.pressed or -1, mn, mx, #lat > 0 and s / #lat or 0)
end
function T.coyotefine()
	return { coyote(false, 1, 8), coyote(true, 1, 8) }
end
function T.fps()
	return { coyote(false, 2, 6), coyote(false, 3, 6), coyote(true, 2, 6), coyote(true, 3, 6) }
end
function T.platjump()
	local out = {}
	for _, dir in { Vector3.new(0, 0, 1), Vector3.new(1, 0, 0) } do
		P.folder()
		local base = P.part(Vector3.new(2, 2, 2), Vector3.new(0, P.TOP - 30, -60))
		local plat = P.part(Vector3.new(12, 1, 12), Vector3.new(0, P.TOP - 0.5, -60), nil, { Anchored = false })
		local a0 = Instance.new("Attachment", base) local a1 = Instance.new("Attachment", plat)
		a0.Position = Vector3.new(0, 29.5, 0)
		local ax = dir.X > 0 and Vector3.new(1, 0, 0) or Vector3.new(0, 0, 1)
		a0.Axis = ax a1.Axis = ax
		local pc = Instance.new("PrismaticConstraint", base) pc.Attachment0 = a0 pc.Attachment1 = a1
		pc.ActuatorType = Enum.ActuatorType.Motor pc.Velocity = 8 pc.MotorMaxForce = 1e9 pc.MotorMaxAcceleration = 1e9
		local ao = Instance.new("AlignOrientation", plat) ao.Mode = Enum.OrientationAlignmentMode.OneAttachment ao.Attachment0 = a1 ao.RigidityEnabled = true
		plat:SetNetworkOwner(nil)
		task.wait(0.5)
		P.ch:PivotTo(plat.CFrame * CFrame.new(0, 0.5 + P.DOWN, 0) * CFrame.Angles(0, math.pi, 0))
		P.root.AssemblyLinearVelocity = Vector3.zero
		task.wait(0.8)
		local p0, v5, landed, air = nil, nil, nil, 0
		P.drive(function(f, root, hum)
			if f == 2 then hum.Jump = true p0 = root.Position elseif f == 3 then hum.Jump = false end
			if f == 8 then v5 = root.AssemblyLinearVelocity end
			if f > 8 and hum.FloorMaterial ~= Enum.Material.Air then landed = root.Position - p0 air = f return true end
		end, 120)
		table.insert(out, string.format("platform moving %s at 8: velocity in the air (%.1f, %.1f) along x,z; moved %.2f along the platform's path while airborne (%d frames); landed back on it: %s",
			dir.X > 0 and "sideways (x)" or "forward (z)", v5.X, v5.Z, dir.X > 0 and landed.X or landed.Z, air, tostring(math.abs((P.root.Position - plat.Position).Magnitude) < 8)))
	end
	return out
end
function T.spinner()
	local out = {}
	for _, w in { 2, 5 } do
		P.folder() P.floor()
		local hub = P.part(Vector3.new(1, 1, 1), Vector3.new(0, P.TOP + 1.5, -100))
		local bar = P.part(Vector3.new(24, 1, 1), Vector3.new(0, P.TOP + 1.5, -100), nil, { Anchored = false, CanCollide = true })
		local a0 = Instance.new("Attachment", hub) local a1 = Instance.new("Attachment", bar)
		a0.Axis = Vector3.new(0, 1, 0) a1.Axis = Vector3.new(0, 1, 0)
		local h = Instance.new("HingeConstraint", hub) h.Attachment0 = a0 h.Attachment1 = a1
		h.ActuatorType = Enum.ActuatorType.Motor h.AngularVelocity = w h.MotorMaxTorque = 1e9 h.MotorMaxAcceleration = 1e9
		bar:SetNetworkOwner(nil)
		P.place(0, P.TOP, -100 + 7, false)
		local maxv, states, p0 = 0, {}, P.root.Position
		P.drive(function(f, root, hum)
			local v = root.AssemblyLinearVelocity
			maxv = math.max(maxv, Vector3.new(v.X, 0, v.Z).Magnitude)
			states[hum:GetState().Name] = true
			return f > 150
		end, 150)
		local st = {} for k in states do table.insert(st, k) end
		table.insert(out, string.format("bar 12 long spinning %d rad/s (tip %.0f studs/s), character 7 from the hub: max push speed %.1f, moved %.1f in 2.5 s, states %s",
			w, w * 12, maxv, (P.root.Position - p0).Magnitude, table.concat(st, ",")))
	end
	return out
end
function T.ladder()
	local out = {}
	for _, gap in { 1, 1.5, 2, 2.5, 3 } do
		P.folder() P.floor()
		for y = 0.5, 30, gap do P.part(Vector3.new(4, 0.2, 1), Vector3.new(0, P.TOP + y, -98.5)) end
		P.place(0, P.TOP, -101, false)
		local ys, climbing = {}, false
		P.drive(function(f, root, hum)
			hum:Move(Vector3.new(0, 0, 1))
			if hum:GetState() == Enum.HumanoidStateType.Climbing then climbing = true table.insert(ys, root.Position.Y) end
			return #ys >= 61 or f > 200
		end, 210)
		table.insert(out, string.format("rungs every %.1f studs: %s", gap, climbing and string.format("climbs, %.2f studs/s", #ys >= 61 and ys[61] - ys[1] or (ys[#ys] - ys[1]) * 60 / #ys) or "no climb"))
	end
	return out
end
function T.water()
	local out = {}
	P.folder() P.floor()
	local t = workspace.Terrain
	t:FillBlock(CFrame.new(0, P.TOP + 10, -100), Vector3.new(40, 20, 120), Enum.Material.Water)
	task.wait(0.5)
	P.place(0, P.TOP + 6, -140, false)
	task.wait(0.5)
	local z0, y0 = P.root.Position.Z, P.root.Position.Y
	local st = {}
	P.drive(function(f, root, hum) hum:Move(Vector3.new(0, 0, 1)) st[hum:GetState().Name] = true return f >= 60 end, 60)
	local s = {} for k in st do table.insert(s, k) end
	table.insert(out, string.format("swim forward: %.2f studs/s (y drift %.2f), states %s", P.root.Position.Z - z0, P.root.Position.Y - y0, table.concat(s, ",")))
	local y1 = P.root.Position.Y
	local surfaced, peak, ups = nil, -99, {}
	P.drive(function(f, root, hum)
		hum.Jump = true
		if f <= 30 then table.insert(ups, root.AssemblyLinearVelocity.Y) end
		peak = math.max(peak, root.Position.Y)
		return f > 240
	end, 240)
	local u = 0 for _, v in ups do u += v end
	table.insert(out, string.format("holding jump in water: rise speed %.2f studs/s; highest feet reached %.2f above the water surface", u / #ups, peak - P.DOWN - (P.TOP + 20)))
	t:Clear()
	return out
end
function T.r15()
	local out = {}
	P.RIG = "R15" P.npc = nil P.character()
	table.insert(out, string.format("R15 root to feet %.2f, HipHeight %.2f", P.DOWN, P.hum.HipHeight))
	for _, side in { false, true } do
		local best = 0
		for i = 15, 30 do
			local h = i * 0.1
			P.folder() P.start()
			P.part(Vector3.new(40, h, 20), Vector3.new(0, P.TOP + h / 2, P.EDGE + 10))
			P.place(0, P.TOP, P.EDGE - 4, side)
			local ok = false
			P.drive(function(f, root, hum) hum:Move(Vector3.new(0, 0, 1)) if root.Position.Z > P.EDGE + 3 and root.Position.Y - P.DOWN > P.TOP + h - 0.3 then ok = true return true end end, 90)
			if ok then best = h else break end
		end
		local land = -1
		for i = 0, 30 do
			local o = i * 0.05
			P.folder()
			P.part(Vector3.new(40, 2, 10), Vector3.new(0, P.TOP - 1, P.EDGE - 5))
			P.place(0, P.TOP + 2, P.EDGE + o, side)
			local ok = false
			P.drive(function(f, root) if f > 50 then ok = root.Position.Y - P.DOWN > P.TOP - 0.5 return true end end, 60)
			if ok then land = o else break end
		end
		local narrow = -1
		for i = 0, 25 do
			local w = 0.8 + i * 0.1
			P.folder() P.floor()
			P.part(Vector3.new(10, 10, 6), Vector3.new(-5 - w / 2, P.TOP + 5, -100))
			P.part(Vector3.new(10, 10, 6), Vector3.new(5 + w / 2, P.TOP + 5, -100))
			P.place(0, P.TOP, -110, side)
			local through = false
			P.drive(function(f, root, hum) hum:Move(Vector3.new(0, 0, 1)) if root.Position.Z > -96 then through = true return true end return f > 90 end, 100)
			if through then narrow = w break end
		end
		local climb = 0
		for i = 0, 8 do
			local h = 8.5 + i * 0.25
			local ok = false
			for _, d in { 3.5, 4, 4.5, 5, 5.5 } do
				P.folder() P.start()
				P.part(Vector3.new(40, h, 10), Vector3.new(0, P.TOP + h / 2, P.EDGE + 5))
				P.place(0, P.TOP, P.EDGE - 10, side)
				local jumped = false
				P.drive(function(f, root, hum)
					hum:Move(Vector3.new(0, 0, 1))
					if not jumped and root.Position.Z >= P.EDGE - d then hum.Jump = true jumped = true end
					if root.Position.Y - P.DOWN > P.TOP + h - 0.3 and root.Position.Z > P.EDGE + 0.3 then ok = true return true end
					return f > 130
				end, 140)
				if ok then break end
			end
			if ok then climb = h else break end
		end
		table.insert(out, string.format("%s: step-up %.1f, landing margin %.2f, squeeze %.1f, ledge climb %.2f", side and "sideways" or "forward", best, land, narrow, climb))
	end
	P.RIG = "R6" P.npc = nil P.character()
	return out
end

-- ===== PARALLEL LANES: run many bots at once, each with its own NPC, parts and result slot, merged at the end =====
-- 48 coyote/fps bots finished in 9 s instead of about 10 minutes one after another. Lanes are 40 studs apart on x
-- (x 440+), in workspace.OKPar, so they never touch the sequential tests or each other.
-- parallel lanes: each lane = own NPC, own parts, 40 studs apart on x, own result slot; merged at the end
local PAR = {}
P.PAR = PAR
local root = workspace:FindFirstChild("OKPar") or Instance.new("Folder") root.Name = "OKPar" root.Parent = workspace
function PAR.lane(i)
	local L = { x = 400 + i * 40, i = i }
	L.folder = Instance.new("Folder") L.folder.Name = "lane" .. i L.folder.Parent = root
	local npc = Players:CreateHumanoidModelFromDescription(Instance.new("HumanoidDescription"), Enum.HumanoidRigType.R6)
	npc.Name = "OKLane" .. i npc.Parent = L.folder
	L.ch, L.hum, L.root = npc, npc.Humanoid, npc.HumanoidRootPart
	L.hum.UseJumpPower = false L.hum.JumpHeight = 7.2 L.hum.WalkSpeed = 16
	L.root:SetNetworkOwner(nil)
	L.parts = Instance.new("Folder", L.folder)
	return L
end
function PAR.clear(L) L.parts:ClearAllChildren() end
function PAR.part(L, size, pos) local p = Instance.new("Part") p.Anchored = true p.Size = size p.Position = pos + Vector3.new(L.x, 0, 0) p.Parent = L.parts return p end
function PAR.place(L, feetY, z, side)
	L.hum:Move(Vector3.zero) L.hum.Jump = false L.hum.AutoRotate = not side
	L.root.AssemblyLinearVelocity = Vector3.zero L.root.AssemblyAngularVelocity = Vector3.zero
	local cf = CFrame.new(L.x, feetY + 3, z) * CFrame.Angles(0, side and math.rad(90) or math.pi, 0)
	L.ch:PivotTo(cf) task.wait(0.8)
end
function PAR.drive(L, ctl, maxF)
	local f, done = 0, false local c
	c = RS.PreSimulation:Connect(function() f += 1 if ctl(f, L.root, L.hum) or f >= maxF then done = true c:Disconnect() end end)
	while not done do task.wait() end
	L.hum:Move(Vector3.zero) L.hum.Jump = false L.hum.AutoRotate = true
end
function PAR.runAll(jobs) -- jobs: list of functions(L) returning a result; all start at once
	local results, left = {}, #jobs
	for i, job in jobs do
		task.spawn(function()
			local L = PAR.lane(i)
			local ok, r = pcall(job, L)
			results[i] = ok and r or ("ERROR " .. tostring(r))
			L.folder:Destroy()
			left -= 1
		end)
	end
	while left > 0 do task.wait(0.2) end
	return results
end
-- coyote lane: one facing, one fps, one phase; sweeps the press frame k
local function coyoteLane(side, m, ph, phases)
	return function(L)
		local best, lat = nil, {}
		for k = 0, 12 do
			PAR.clear(L)
			PAR.part(L, Vector3.new(30, 2, 40), Vector3.new(0, P.TOP - 1, P.EDGE - 20))
			PAR.place(L, P.TOP, P.EDGE - 8 + ph * (16 / 60 * m) / phases, side)
			local y0, drop, pressed, fired, pressF = L.root.Position.Y, nil, nil, nil, nil
			PAR.drive(L, function(f, root, hum)
				if f % m == 0 then
					hum:Move(Vector3.new(0, 0, 1))
					local z, dy = root.Position.Z - P.EDGE, root.Position.Y - y0
					if not drop and dy < -0.001 then drop = 0 end
					if drop and not pressed then
						if drop >= k then hum.Jump = true pressed = z pressF = f end
						drop += m
					end
				end
				if pressed and not fired and root.AssemblyLinearVelocity.Y > 5 then fired = root.Position.Z - P.EDGE table.insert(lat, f - pressF) end
				return (pressed and f > pressF + 20) or root.Position.Y - y0 < -12
			end, 200)
			if not fired then break end
			if not best or fired > best.fired then best = { fired = fired, pressed = pressed } end
		end
		return { side = side, m = m, best = best, lat = lat }
	end
end
function P.T.coyotepar()
local jobs, t0 = {}, os.clock()
for _, side in { false, true } do for _, m in { 1, 2, 3 } do for ph = 0, 7 do table.insert(jobs, coyoteLane(side, m, ph, 8)) end end end
game.ReplicatedStorage.OKLog.Value = "parallel coyote/fps: " .. #jobs .. " bots at once (x 440+)"
local res = PAR.runAll(jobs)
-- merge
local merged = {}
for _, r in res do
	if type(r) == "table" then
		local key = (r.side and "sideways" or "forward") .. " " .. (60 / r.m) .. " fps"
		local g = merged[key] or { fired = -9, pressed = 0, lat = {} } merged[key] = g
		if r.best and r.best.fired > g.fired then g.fired, g.pressed = r.best.fired, r.best.pressed end
		for _, v in r.lat do table.insert(g.lat, v) end
	else table.insert(merged, r) end
end
local out = {}
for _, side in { "forward", "sideways" } do for _, fps in { 60, 30, 20 } do
	local g = merged[side .. " " .. fps .. " fps"]
	local s, mn, mx = 0, 99, 0 for _, v in g.lat do s += v mn = math.min(mn, v) mx = math.max(mx, v) end
	table.insert(out, string.format("%s %d fps: latest jump fired %.2f past the edge (pressed at %.2f); press-to-lift-off %d-%d frames (mean %.2f, %d jumps)", side, fps, g.fired, g.pressed, mn, mx, s / #g.lat, #g.lat))
end end
for _, l in out do _G.OKP.log(l) end
table.insert(out, 1, string.format("%d lanes in %.0f s", #jobs, os.clock() - t0))
return out
end

-- ===== run (each call must finish inside 900 s: split long lists over several calls) =====
-- parallel: return P.T.coyotepar()
return P.run({ "jump", "air", "walkspeed", "turn", "airturn", "stepup", "land", "coyote", "longjump" })
-- other batches used: { "settings", "edgestand", "tinypart", "stepslow", "wallslide", "slope", "material", "carry" }
--                     { "ledge" } { "thin", "bigfall", "kill", "headroom", "squeeze" }
--                     { "headhit", "wall", "wallfall", "rejump", "buffer", "truss" }
