-- Scene Utopia: the Boba Tea Rush server. UNTESTED in Roblox Studio (written and checked offline - see the README).
-- Server-authoritative: every station use, serve and purchase is decided here (BobaRush/Shift + Progress); clients
-- only receive state and may ask to start a shift or buy a decoration (validated, rate-limited).
-- The level parts it drives are found by name anywhere under workspace.Level: Station_<id>, ServePoint, Station_Bin,
-- OrderBoard_N, QueueSpot_NN, NPCSpawn, NPCExit, Unlock_<id>[_part], and *_Foam_N / *_Bloom_N for ambient particles.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local DataStoreService = game:GetService("DataStoreService")

local BobaRush = ReplicatedStorage:WaitForChild("BobaRush")
local Recipes = require(BobaRush:WaitForChild("Recipes"))
local Progress = require(BobaRush:WaitForChild("Progress"))
local Shift = require(BobaRush:WaitForChild("Shift"))
local Assets = require(BobaRush:WaitForChild("Assets"))

local LEVEL = workspace:WaitForChild("Level")

local function findPart(name)
	local p = LEVEL:FindFirstChild(name, true)
	if p and p:IsA("BasePart") then
		return p
	end
	return nil
end

-- ------------------------------------------------------------------ remotes (created at runtime)
local remotes = Instance.new("Folder")
remotes.Name = "BobaRemotes"
local function remote(name)
	local r = Instance.new("RemoteEvent")
	r.Name = name
	r.Parent = remotes
	return r
end
local StateEvent = remote("State") -- server -> client: shift HUD state
local ToastEvent = remote("Toast") -- server -> client: short message
local ResultEvent = remote("Result") -- server -> client: end-of-shift results / a serve result
local ProfileEvent = remote("Profile") -- server -> client: stars, best, owned decorations
local RequestEvent = remote("Request") -- client -> server: "start" | "buy" <id> | "profile"
remotes.Parent = ReplicatedStorage

-- ------------------------------------------------------------------ saves
local store = nil
do
	local ok, res = pcall(function()
		return DataStoreService:GetDataStore("BobaTeaRush_v1")
	end)
	if ok then
		store = res
	else
		warn("[BobaRush] DataStore unavailable (enable Studio API access to test saving): " .. tostring(res))
	end
end

local profiles = {} -- [player] = Progress table
local loaded = {} -- [player] = true once the save was read (never overwrite a save we failed to read)

local function saveKey(player)
	return "p_" .. tostring(player.UserId)
end

local function save(player)
	local p = profiles[player]
	if not (store and p and loaded[player]) then
		return
	end
	local ok, err = pcall(function()
		store:UpdateAsync(saveKey(player), function()
			return p
		end)
	end)
	if not ok then
		warn("[BobaRush] save failed for " .. player.Name .. ": " .. tostring(err))
	end
end

local function updateLeaderstats(player)
	local p = profiles[player]
	local ls = player:FindFirstChild("leaderstats")
	if not (p and ls) then
		return
	end
	ls.Stars.Value = p.stars
	ls.Best.Value = p.best
end

local function sendProfile(player)
	local p = profiles[player]
	if not p then
		return
	end
	local list = {}
	for _, u in ipairs(Progress.Unlockables) do
		table.insert(list, { id = u.id, name = u.name, cost = u.cost, owned = p.owned[u.id] == true })
	end
	ProfileEvent:FireClient(player, { stars = p.stars, best = p.best, shifts = p.shifts, served = p.served, unlockables = list })
	updateLeaderstats(player)
end

-- ------------------------------------------------------------------ unlockable decorations
-- Shared world, per-player ownership: a decoration is shown while anyone in the server owns it.
local unlockParts = {} -- [id] = { {part, transparency, canCollide} }
for _, d in ipairs(LEVEL:GetDescendants()) do
	if d:IsA("BasePart") then
		local id = string.match(d.Name, "^Unlock_(%w+)")
		if id then
			unlockParts[id] = unlockParts[id] or {}
			table.insert(unlockParts[id], { part = d, transparency = d.Transparency, canCollide = d.CanCollide })
		end
	end
end
for _, u in ipairs(Progress.Unlockables) do
	if not unlockParts[u.id] then
		warn("[BobaRush] no Unlock_" .. u.id .. " parts in workspace.Level")
	end
end

local function refreshUnlocks()
	for id, list in pairs(unlockParts) do
		local shown = false
		for _, pl in ipairs(Players:GetPlayers()) do
			local p = profiles[pl]
			if p and p.owned[id] then
				shown = true
			end
		end
		for _, e in ipairs(list) do
			e.part.Transparency = shown and e.transparency or 1
			e.part.CanCollide = shown and e.canCollide or false
			for _, g in ipairs(e.part:GetChildren()) do
				if g:IsA("SurfaceGui") or g:IsA("Light") then
					g.Enabled = shown
				end
			end
		end
	end
end

-- ------------------------------------------------------------------ the held cup (visible to everyone)
local cups = {} -- [player] = Part

local function teaColor(tea)
	for _, st in ipairs(Recipes.Stations) do
		if st.kind == "tea" and st.value == tea and st.color then
			return Color3.fromRGB(st.color[1], st.color[2], st.color[3])
		end
	end
	return Color3.fromRGB(235, 235, 245)
end

local function updateCup(player, drink)
	local cup = cups[player]
	if not drink then
		if cup then
			cup:Destroy()
			cups[player] = nil
		end
		return
	end
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart")
	if not root then
		return
	end
	if not cup or not cup.Parent then
		cup = Instance.new("Part")
		cup.Name = "BobaCup"
		cup.Shape = Enum.PartType.Cylinder
		cup.Size = Vector3.new(1.3, 0.8, 0.8) -- a cylinder's axis is its X size
		cup.CanCollide = false
		cup.CanQuery = false
		cup.CanTouch = false
		cup.Massless = true
		cup.Anchored = false
		cup.CFrame = root.CFrame * CFrame.new(0.9, 0.1, -0.9) * CFrame.Angles(0, 0, math.rad(90))
		local weld = Instance.new("WeldConstraint")
		weld.Part0 = root
		weld.Part1 = cup
		weld.Parent = cup
		cup.Parent = char
		cups[player] = cup
	end
	if drink.tea then
		cup.Color = teaColor(drink.tea)
		cup.Material = Enum.Material.SmoothPlastic
		cup.Transparency = 0
	else
		cup.Color = Color3.fromRGB(235, 235, 245)
		cup.Material = Enum.Material.Glass
		cup.Transparency = 0.4
	end
	if drink.sealed then
		cup.Material = Enum.Material.Neon
	end
end

-- ------------------------------------------------------------------ NPC customers
local npcFolder = Instance.new("Folder")
npcFolder.Name = "Customers"
npcFolder.Parent = workspace

local spots = {}
for i = 1, 99 do
	local p = findPart(string.format("QueueSpot_%02d", i))
	if not p then
		break
	end
	table.insert(spots, p.Position - Vector3.new(0, p.Size.Y / 2, 0))
end
local spawnPart, exitPart = findPart("NPCSpawn"), findPart("NPCExit")
local spawnPos = spawnPart and spawnPart.Position or (spots[#spots] or Vector3.new())
local exitPos = exitPart and exitPart.Position or spawnPos
if #spots == 0 then
	warn("[BobaRush] no QueueSpot_NN parts - customers will not queue")
end

local SCENE_COLORS = {
	Color3.fromRGB(255, 79, 216), Color3.fromRGB(0, 245, 255), Color3.fromRGB(184, 107, 255),
	Color3.fromRGB(20, 16, 28), Color3.fromRGB(255, 230, 60), Color3.fromRGB(120, 255, 170),
}
local SKIN = { Color3.fromRGB(255, 220, 200), Color3.fromRGB(230, 180, 140), Color3.fromRGB(170, 120, 90), Color3.fromRGB(110, 75, 55) }
local NPC_SPEED = 14 -- studs per second
local npcs = {} -- [order id] = { model, root, k (spot index it stands at / walks towards), leaving, label, bar }
local rng = Random.new()

local function npcPart(model, name, size, offset, color, shape)
	local p = Instance.new("Part")
	p.Name = name
	p.Size = size
	p.Color = color
	p.Material = Enum.Material.SmoothPlastic
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	if shape then
		p.Shape = shape
	end
	p.CFrame = CFrame.new(offset)
	p.Parent = model
	return p
end

local function makeNpc(id, vip, name)
	local m = Instance.new("Model")
	m.Name = "Customer_" .. id
	local root = npcPart(m, "Root", Vector3.new(1, 0.2, 1), Vector3.new(0, 0.1, 0), Color3.new(), nil)
	root.Transparency = 1
	local outfit = SCENE_COLORS[rng:NextInteger(1, #SCENE_COLORS)]
	local hair = SCENE_COLORS[rng:NextInteger(1, #SCENE_COLORS)]
	local skin = SKIN[rng:NextInteger(1, #SKIN)]
	npcPart(m, "LegL", Vector3.new(0.7, 2, 0.8), Vector3.new(-0.45, 1.0, 0), Color3.fromRGB(20, 16, 28), nil)
	npcPart(m, "LegR", Vector3.new(0.7, 2, 0.8), Vector3.new(0.45, 1.0, 0), Color3.fromRGB(20, 16, 28), nil)
	npcPart(m, "Torso", Vector3.new(1.9, 1.9, 1.0), Vector3.new(0, 2.95, 0), outfit, nil)
	npcPart(m, "Belt", Vector3.new(1.95, 0.25, 1.05), Vector3.new(0, 2.1, 0), Color3.fromRGB(255, 255, 255), nil)
	local head = npcPart(m, "Head", Vector3.new(1.5, 1.5, 1.5), Vector3.new(0, 4.65, 0), skin, Enum.PartType.Ball)
	npcPart(m, "Hair", Vector3.new(1.6, 0.6, 1.6), Vector3.new(0, 5.3, 0.05), hair, nil)
	npcPart(m, "Fringe", Vector3.new(1.0, 0.9, 0.25), Vector3.new(0.25, 4.9, -0.72), hair, nil) -- the side-swept scene fringe
	if vip then
		local crown = npcPart(m, "Crown", Vector3.new(0.9, 0.5, 0.9), Vector3.new(0, 5.85, 0), Color3.fromRGB(255, 215, 0), nil)
		crown.Material = Enum.Material.Neon
	end
	m.PrimaryPart = root
	local bb = Instance.new("BillboardGui")
	bb.Name = "Bubble"
	bb.Size = UDim2.fromOffset(140, 46)
	bb.StudsOffset = Vector3.new(0, 2.2, 0)
	bb.MaxDistance = 80
	bb.Adornee = head
	local bg = Instance.new("Frame")
	bg.Size = UDim2.fromScale(1, 1)
	bg.BackgroundColor3 = Color3.fromRGB(20, 10, 26)
	bg.BackgroundTransparency = 0.25
	bg.Parent = bb
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, 10)
	corner.Parent = bg
	local label = Instance.new("TextLabel")
	label.Size = UDim2.new(1, -8, 0.62, 0)
	label.Position = UDim2.fromOffset(4, 2)
	label.BackgroundTransparency = 1
	label.Font = Enum.Font.FredokaOne
	label.TextScaled = true
	label.TextColor3 = vip and Color3.fromRGB(255, 215, 0) or Color3.fromRGB(255, 255, 255)
	label.Text = (vip and "VIP - " or "") .. name
	label.Parent = bg
	local barBack = Instance.new("Frame")
	barBack.Size = UDim2.new(1, -12, 0.2, 0)
	barBack.Position = UDim2.new(0, 6, 0.72, 0)
	barBack.BackgroundColor3 = Color3.fromRGB(60, 40, 70)
	barBack.BorderSizePixel = 0
	barBack.Parent = bg
	local bar = Instance.new("Frame")
	bar.Size = UDim2.fromScale(1, 1)
	bar.BackgroundColor3 = Color3.fromRGB(120, 255, 170)
	bar.BorderSizePixel = 0
	bar.Parent = barBack
	bb.Parent = m
	m:PivotTo(CFrame.new(spawnPos))
	m.Parent = npcFolder
	return { model = m, root = root, k = math.min(#spots + 1, 99), leaving = false, label = label, bar = bar, bob = rng:NextNumber() * 6 }
end

local function sayNpc(id, text, color)
	local n = npcs[id]
	if n then
		n.label.Text = text
		n.label.TextColor3 = color
	end
end

local function sendAway(id, delaySeconds)
	local n = npcs[id]
	if not n then
		return
	end
	npcs[id] = nil
	task.delay(delaySeconds or 0.8, function()
		n.leaving = true
		n.k = nil
		local target = exitPos
		local t0 = os.clock()
		while n.model.Parent and os.clock() - t0 < 12 do
			local dt = task.wait()
			local pos = n.model:GetPivot().Position
			local d = Vector3.new(target.X - pos.X, 0, target.Z - pos.Z)
			if d.Magnitude < 0.5 then
				break
			end
			local step = math.min(d.Magnitude, NPC_SPEED * dt)
			local np = pos + d.Unit * step
			n.model:PivotTo(CFrame.lookAt(np, np + d.Unit))
		end
		n.model:Destroy()
	end)
end

-- Every frame: each waiting customer walks spot by spot (along the switchback) to its place in the line.
local function moveNpcs(queue, dt, t)
	for i, c in ipairs(queue) do
		local n = npcs[c.order.id]
		if n and #spots > 0 then
			local want = math.min(i, #spots)
			if n.k == nil or n.k > #spots then
				n.k = math.min(#spots, want + 2) -- walk in from the spawn to near its place, then along the line
			end
			local target = spots[n.k]
			local pos = n.model:GetPivot().Position
			local d = Vector3.new(target.X - pos.X, 0, target.Z - pos.Z)
			if d.Magnitude < 0.3 then
				if n.k > want then
					n.k = n.k - 1
				end
				local face = (i <= 3) and Vector3.new(0, 0, -1) or nil -- at the counter: face the café
				if face then
					n.model:PivotTo(CFrame.lookAt(Vector3.new(target.X, target.Y, target.Z), Vector3.new(target.X, target.Y, target.Z) + face))
				end
			else
				local step = math.min(d.Magnitude, NPC_SPEED * dt)
				local np = pos + d.Unit * step
				local bob = math.abs(math.sin((t + n.bob) * 10)) * 0.25
				n.model:PivotTo(CFrame.lookAt(Vector3.new(np.X, target.Y + bob, np.Z), Vector3.new(np.X, target.Y + bob, np.Z) + d.Unit))
			end
			local frac = math.max(0, 1 - c.waited / c.order.patience)
			n.bar.Size = UDim2.fromScale(frac, 1)
			n.bar.BackgroundColor3 = Color3.fromRGB(255, 79, 120):Lerp(Color3.fromRGB(120, 255, 170), frac)
		end
	end
end

-- ------------------------------------------------------------------ the shift
local shift = nil
local function rngInt(n)
	return rng:NextInteger(1, n)
end
local function rand()
	return rng:NextNumber()
end

local function toast(player, text, kind)
	ToastEvent:FireClient(player, text, kind or "info")
end

local function workerPlayers()
	local out = {}
	if shift then
		for _, pl in ipairs(Players:GetPlayers()) do
			if shift.workers[pl.UserId] then
				table.insert(out, pl)
			end
		end
	end
	return out
end

local function playSound(id, parent)
	if id == nil or id == "" then
		return
	end
	local s = Instance.new("Sound")
	s.SoundId = id
	s.Volume = 0.6
	s.Parent = parent or workspace
	s:Play()
	task.delay(4, function()
		s:Destroy()
	end)
end

local function endShift()
	if not shift then
		return
	end
	local sum = Shift.summary(shift)
	for _, pl in ipairs(workerPlayers()) do
		local p = profiles[pl]
		local w = shift.workers[pl.UserId]
		if p then
			local newBest = Progress.endShift(p, sum.score, sum.stars, w and w.served or 0)
			local mine = { score = sum.score, stars = sum.stars, bonusStars = sum.bonusStars, served = sum.served, perfect = sum.perfect,
				walkouts = sum.walkouts, bestCombo = sum.bestCombo, level = sum.level, newBest = newBest, totalStars = p.stars,
				yourServes = w and w.served or 0, crew = shift.nWorkers }
			ResultEvent:FireClient(pl, "shift", mine)
			sendProfile(pl)
			task.spawn(save, pl)
		end
		updateCup(pl, nil)
	end
	for id, _ in pairs(npcs) do
		sayNpc(id, "Closing time!", Color3.fromRGB(184, 107, 255))
		sendAway(id, 0.3)
	end
	shift = nil
	StateEvent:FireAllClients({ running = false })
end

local function startOrJoin(player)
	if not profiles[player] then
		return
	end
	if not shift then
		shift = Shift.new(1, rngInt, rand)
		for _, pl in ipairs(Players:GetPlayers()) do
			if pl ~= player then
				toast(pl, player.DisplayName .. " opened Boba Tea Utopia - come help!", "info")
			end
		end
	end
	if not shift.workers[player.UserId] then
		Shift.join(shift, player.UserId)
		toast(player, "Clocked in! Read the tickets fast - they hide!", "good")
	end
end

-- ------------------------------------------------------------------ prompts on the café parts
local function prompt(part, action, object, hold, reach)
	local pp = Instance.new("ProximityPrompt")
	pp.ActionText = action
	pp.ObjectText = object or ""
	pp.HoldDuration = hold or 0
	pp.MaxActivationDistance = reach or 8
	pp.RequiresLineOfSight = false
	pp.KeyboardKeyCode = Enum.KeyCode.E
	pp.Parent = part
	return pp
end

local function guarded(player)
	-- one action per 0.15 s per player (prompt spam / exploit guard)
	local last = player:GetAttribute("BobaLast") or 0
	local now = os.clock()
	if now - last < 0.15 then
		return false
	end
	player:SetAttribute("BobaLast", now)
	return true
end

for _, st in ipairs(Recipes.Stations) do
	local part = findPart("Station_" .. st.id)
	if part then
		prompt(part, st.label, "Boba Tea Utopia").Triggered:Connect(function(player)
			if not (shift and guarded(player)) then
				if not shift then
					toast(player, "Start a shift at the counter first!", "bad")
				end
				return
			end
			local ok, msg = Shift.use(shift, player.UserId, st.id)
			toast(player, msg, ok and "good" or "bad")
			local w = shift.workers[player.UserId]
			updateCup(player, w and w.drink)
		end)
	else
		warn("[BobaRush] missing station part Station_" .. st.id)
	end
end

local binPart = findPart("Station_Bin")
if binPart then
	prompt(binPart, "Bin Drink", "Boba Tea Utopia").Triggered:Connect(function(player)
		if shift and guarded(player) then
			local ok, msg = Shift.bin(shift, player.UserId)
			toast(player, msg, ok and "info" or "bad")
			updateCup(player, nil)
		end
	end)
end

local servePart = findPart("ServePoint")
local servePrompt = nil
if servePart then
	servePrompt = prompt(servePart, "Start Boba Rush", "Counter", 0.4)
	servePrompt.Triggered:Connect(function(player)
		if not guarded(player) then
			return
		end
		if not (shift and shift.workers[player.UserId]) then
			startOrJoin(player)
			return
		end
		local res, msg = Shift.serve(shift, player.UserId)
		if not res then
			toast(player, msg, "bad")
			return
		end
		updateCup(player, nil)
		ResultEvent:FireClient(player, "serve", res)
		if res.perfect then
			sayNpc(res.id, "PERFECT! <3", Color3.fromRGB(255, 79, 216))
			playSound(Assets.PerfectSound, servePart)
		elseif res.accuracy >= 0.5 then
			sayNpc(res.id, "Hmm, close enough", Color3.fromRGB(255, 230, 60))
			playSound(Assets.ServeSound, servePart)
		else
			sayNpc(res.id, "That's not my order!", Color3.fromRGB(255, 79, 120))
		end
		sendAway(res.id, 1.0)
		if res.levelUp then
			for _, pl in ipairs(workerPlayers()) do
				toast(pl, "LEVEL " .. res.level .. "! New drinks on the menu", "level")
			end
			playSound(Assets.LevelUpSound, servePart)
		end
	end)
else
	warn("[BobaRush] missing ServePoint - the shift cannot start")
end

for i = 1, 9 do
	local board = findPart("OrderBoard_" .. i)
	if not board then
		break
	end
	-- the boards hang high on the back wall: a longer reach than the stations
	prompt(board, "Peek Orders", "Breaks your combo", 0.6, 16).Triggered:Connect(function(player)
		if shift and guarded(player) then
			local ok, msg = Shift.peek(shift, player.UserId)
			toast(player, msg, ok and "info" or "bad")
		end
	end)
end

-- ------------------------------------------------------------------ client requests (validated)
RequestEvent.OnServerEvent:Connect(function(player, action, arg)
	if type(action) ~= "string" or not guarded(player) then
		return
	end
	if action == "start" then
		startOrJoin(player)
	elseif action == "profile" then
		sendProfile(player)
	elseif action == "buy" then
		local p = profiles[player]
		if type(arg) ~= "string" or #arg > 40 or not p then
			return
		end
		local ok, msg = Progress.unlock(p, arg)
		toast(player, msg, ok and "good" or "bad")
		if ok then
			refreshUnlocks()
			sendProfile(player)
			task.spawn(save, player)
		end
	end
end)

-- ------------------------------------------------------------------ the main loop
local acc, sendAcc, clock = 0, 0, 0
RunService.Heartbeat:Connect(function(dt)
	clock = clock + dt
	if not shift then
		return
	end
	acc = acc + dt
	if acc >= 0.1 then
		local events = Shift.tick(shift, acc)
		acc = 0
		for _, e in ipairs(events) do
			if e.kind == "spawn" then
				local name = "Boba please!"
				for _, c in ipairs(shift.queue) do
					if c.order.id == e.id then
						name = c.order.name
					end
				end
				npcs[e.id] = makeNpc(e.id, e.vip, name)
			elseif e.kind == "walkout" then
				sayNpc(e.id, "Too slow! Bye!", Color3.fromRGB(255, 79, 120))
				sendAway(e.id, 0.6)
				for _, pl in ipairs(workerPlayers()) do
					toast(pl, "A customer walked out! Combo lost", "bad")
				end
				playSound(Assets.WalkoutSound, servePart)
			elseif e.kind == "end" then
				endShift()
				return
			end
		end
	end
	moveNpcs(shift.queue, dt, clock)
	sendAcc = sendAcc + dt
	if sendAcc >= 0.25 then
		sendAcc = 0
		local d = Shift.diff(shift)
		local base = { running = true, level = shift.level, timeLeft = shift.timeLeft, score = shift.score, combo = shift.combo,
			crew = shift.nWorkers, toNext = d.servesToNext - shift.perfectThisLevel, queue = #shift.queue }
		local tickets = Shift.tickets(shift)
		for _, pl in ipairs(Players:GetPlayers()) do
			local w = shift.workers[pl.UserId]
			local st = table.clone(base)
			st.worker = w ~= nil
			if w then
				st.tickets = tickets
				st.drink = Shift.drinkLines(w.drink)
			end
			StateEvent:FireClient(pl, st)
		end
	end
end)

-- ------------------------------------------------------------------ players
local function onPlayerAdded(player)
	local ls = Instance.new("Folder")
	ls.Name = "leaderstats"
	local stars = Instance.new("IntValue")
	stars.Name = "Stars"
	stars.Parent = ls
	local best = Instance.new("IntValue")
	best.Name = "Best"
	best.Parent = ls
	ls.Parent = player
	local data, ok = nil, (store == nil)
	if store then
		for attempt = 1, 3 do
			local s, res = pcall(function()
				return store:GetAsync(saveKey(player))
			end)
			if s then
				data, ok = res, true
				break
			end
			task.wait(attempt * 1.5)
		end
	end
	if not player.Parent then
		return
	end
	profiles[player] = Progress.sanitize(data)
	loaded[player] = ok and store ~= nil
	if store and not ok then
		toast(player, "Couldn't load your save - progress this visit won't be saved", "bad")
	end
	sendProfile(player)
	refreshUnlocks()
	player.CharacterAdded:Connect(function()
		cups[player] = nil
	end)
end

Players.PlayerAdded:Connect(onPlayerAdded)
for _, pl in ipairs(Players:GetPlayers()) do
	task.spawn(onPlayerAdded, pl)
end

Players.PlayerRemoving:Connect(function(player)
	if shift then
		Shift.leave(shift, player.UserId)
		if shift.nWorkers <= 0 then
			endShift()
		end
	end
	save(player)
	profiles[player] = nil
	loaded[player] = nil
	cups[player] = nil
	refreshUnlocks()
end)

game:BindToClose(function()
	for _, pl in ipairs(Players:GetPlayers()) do
		save(pl)
	end
end)

-- the counter prompt reads "Start Boba Rush" / "Join Shift" / "Serve Drink" per player (prompts are shared, so
-- the label follows the shift state; the client HUD says the rest)
task.spawn(function()
	while true do
		if servePrompt then
			servePrompt.ActionText = shift and "Serve / Join Shift" or "Start Boba Rush"
		end
		task.wait(0.5)
	end
end)

-- ------------------------------------------------------------------ ambience: waterfall mist, petals, music
local function emitter(part, color, rate, size, speed, life, texture, accel)
	local pe = Instance.new("ParticleEmitter")
	pe.Color = ColorSequence.new(color)
	pe.Rate = rate
	pe.Size = NumberSequence.new(size, size * 2.5)
	pe.Transparency = NumberSequence.new(0.35, 1)
	pe.Speed = NumberRange.new(speed * 0.5, speed)
	pe.Lifetime = NumberRange.new(life * 0.6, life)
	pe.SpreadAngle = Vector2.new(35, 35)
	pe.LightEmission = 0.3
	pe.Acceleration = accel or Vector3.new(0, 0, 0)
	if texture and texture ~= "" then
		pe.Texture = texture
	end
	pe.Parent = part
	return pe
end

local mist, petals = 0, 0
for _, d in ipairs(LEVEL:GetDescendants()) do
	if d:IsA("BasePart") then
		if mist < 8 and string.match(d.Name, "_Foam_%d+$") then
			mist = mist + 1
			emitter(d, Color3.fromRGB(235, 250, 255), 5, 3, 6, 3, Assets.MistTexture, Vector3.new(0, 2, 0))
		elseif petals < 10 and string.match(d.Name, "^Terrace.*_Bloom_1") then
			petals = petals + 1
			emitter(d, Color3.fromRGB(255, 170, 215), 2, 0.4, 2, 6, Assets.PetalTexture, Vector3.new(0.6, -1.2, 0))
		end
	end
end

if Assets.Music ~= "" then
	local music = Instance.new("Sound")
	music.Name = "SceneUtopiaMusic"
	music.SoundId = Assets.Music
	music.Looped = true
	music.Volume = Assets.MusicVolume
	music.Parent = workspace
	music:Play()
end
