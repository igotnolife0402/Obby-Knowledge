--[[
Client half of studio/physics_suite.lua. Paste on the CLIENT datamodel during Play, after the server part.
Shows what the owner needs to watch the tests:
  * top bar: "TEST: <name> - <what it measures, in Roblox / obby terms>" (ReplicatedStorage.OKTestLabel)
  * bottom right, green: live Humanoid state, the last 6 states, forward / sideways / up speed, feet height above
    the start top, FloorMaterial and Humanoid.Jump (ReplicatedStorage.OKLive, written by the server every Heartbeat;
    the client cannot read a server-owned NPC's state reliably)
  * bottom right, white: the last 14 result lines, filled as each test finishes (ReplicatedStorage.OKLog)
  * camera: Scriptable, looking at workspace.OKBot from (-20, 8, -9) studs away (the -x side: test walls are on +x)
]]
local RS = game:GetService("RunService")
local Rep = game:GetService("ReplicatedStorage")
local lp = game.Players.LocalPlayer

local gui = lp.PlayerGui:FindFirstChild("OKLabel") or Instance.new("ScreenGui")
gui.Name = "OKLabel"
gui.ResetOnSpawn = false
gui.Parent = lp.PlayerGui

local title = gui:FindFirstChild("T") or Instance.new("TextLabel")
title.Name = "T"
title.Parent = gui
title.Size = UDim2.new(1, 0, 0, 70)
title.Position = UDim2.new(0, 0, 0, 10)
title.BackgroundColor3 = Color3.new(0, 0, 0)
title.BackgroundTransparency = 0.35
title.TextColor3 = Color3.new(1, 1, 1)
title.Font = Enum.Font.GothamBold
title.TextScaled = true
title.Text = "waiting for the next test..."

local function box(name, pos, size, alignY)
	local f = gui:FindFirstChild(name) or Instance.new("TextLabel")
	f.Name = name
	f.Parent = gui
	f.AnchorPoint = Vector2.new(1, 1)
	f.Position = pos
	f.Size = size
	f.BackgroundColor3 = Color3.new(0, 0, 0)
	f.BackgroundTransparency = 0.3
	f.TextColor3 = Color3.new(1, 1, 1)
	f.Font = Enum.Font.Code
	f.TextSize = 17
	f.TextWrapped = true
	f.TextXAlignment = Enum.TextXAlignment.Left
	f.TextYAlignment = alignY
	return f
end
local live = box("Live", UDim2.new(1, -10, 1, -10), UDim2.new(0, 520, 0, 120), Enum.TextYAlignment.Top)
live.TextColor3 = Color3.fromRGB(120, 255, 140)
local log = box("Log", UDim2.new(1, -10, 1, -140), UDim2.new(0, 520, 0, 330), Enum.TextYAlignment.Bottom)

local cam = workspace.CurrentCamera
pcall(function() RS:UnbindFromRenderStep("OKCam") end)
cam.CameraType = Enum.CameraType.Scriptable
RS:BindToRenderStep("OKCam", Enum.RenderPriority.Camera.Value + 1, function()
	local a, b, c = Rep:FindFirstChild("OKTestLabel"), Rep:FindFirstChild("OKLive"), Rep:FindFirstChild("OKLog")
	if a then title.Text = a.Value end
	if b then live.Text = b.Value end
	if c then log.Text = c.Value end
	local bot = workspace:FindFirstChild("OKBot")
	local r = bot and bot:FindFirstChild("HumanoidRootPart")
	if r then cam.CFrame = CFrame.lookAt(r.Position + Vector3.new(-20, 8, -9), r.Position) end
end)
return "label, live panel, log and camera on"
