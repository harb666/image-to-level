-- Scene Utopia: the Boba Tea Rush HUD. UNTESTED in Roblox Studio (written and checked offline - see the README).
-- Built in code (no StarterGui assets) with scale-based sizes so it fits phones; it only shows what the server sends
-- (with StreamingEnabled the client never looks up level parts).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local player = Players.LocalPlayer
local remotes = ReplicatedStorage:WaitForChild("BobaRemotes")
local StateEvent = remotes:WaitForChild("State")
local ToastEvent = remotes:WaitForChild("Toast")
local ResultEvent = remotes:WaitForChild("Result")
local ProfileEvent = remotes:WaitForChild("Profile")
local RequestEvent = remotes:WaitForChild("Request")

local PINK = Color3.fromRGB(255, 79, 216)
local CYAN = Color3.fromRGB(0, 245, 255)
local VIOLET = Color3.fromRGB(184, 107, 255)
local INK = Color3.fromRGB(20, 10, 26)
local WHITE = Color3.fromRGB(255, 255, 255)
local GOLD = Color3.fromRGB(255, 215, 0)
local BAD = Color3.fromRGB(255, 79, 120)
local GOOD = Color3.fromRGB(120, 255, 170)

-- ------------------------------------------------------------------ small builders
local function corner(parent, px)
	local c = Instance.new("UICorner")
	c.CornerRadius = UDim.new(0, px or 12)
	c.Parent = parent
end

local function stroke(parent, color, th)
	local s = Instance.new("UIStroke")
	s.Color = color
	s.Thickness = th or 2
	s.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	s.Parent = parent
end

local function frame(parent, size, pos, color, alpha)
	local f = Instance.new("Frame")
	f.Size = size
	f.Position = pos
	f.BackgroundColor3 = color or INK
	f.BackgroundTransparency = alpha or 0.15
	f.BorderSizePixel = 0
	f.Parent = parent
	return f
end

local function text(parent, size, pos, str, color, font)
	local t = Instance.new("TextLabel")
	t.Size = size
	t.Position = pos
	t.BackgroundTransparency = 1
	t.Text = str
	t.TextColor3 = color or WHITE
	t.Font = font or Enum.Font.FredokaOne
	t.TextScaled = true
	t.TextXAlignment = Enum.TextXAlignment.Left
	t.Parent = parent
	local lim = Instance.new("UITextSizeConstraint")
	lim.MaxTextSize = 28
	lim.Parent = t
	return t
end

local function button(parent, size, pos, str, color)
	local b = Instance.new("TextButton")
	b.Size = size
	b.Position = pos
	b.BackgroundColor3 = color or PINK
	b.Text = str
	b.TextColor3 = WHITE
	b.Font = Enum.Font.FredokaOne
	b.TextScaled = true
	b.AutoButtonColor = true
	b.Parent = parent
	corner(b, 14)
	stroke(b, WHITE, 2)
	local lim = Instance.new("UITextSizeConstraint")
	lim.MaxTextSize = 30
	lim.Parent = b
	return b
end

-- ------------------------------------------------------------------ the screen
local gui = Instance.new("ScreenGui")
gui.Name = "BobaRushHUD"
gui.ResetOnSpawn = false
gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
gui.Parent = player:WaitForChild("PlayerGui")

-- top bar: timer, level, score, combo
local top = frame(gui, UDim2.new(0.5, 0, 0.075, 0), UDim2.new(0.25, 0, 0.015, 0), INK, 0.2)
corner(top, 16)
stroke(top, PINK, 2)
local timerT = text(top, UDim2.new(0.2, 0, 0.8, 0), UDim2.new(0.03, 0, 0.1, 0), "3:00", CYAN)
local levelT = text(top, UDim2.new(0.2, 0, 0.8, 0), UDim2.new(0.24, 0, 0.1, 0), "Lv 1", VIOLET)
local scoreT = text(top, UDim2.new(0.28, 0, 0.8, 0), UDim2.new(0.44, 0, 0.1, 0), "0 pts", WHITE)
local comboT = text(top, UDim2.new(0.24, 0, 0.8, 0), UDim2.new(0.74, 0, 0.1, 0), "", PINK)
top.Visible = false

-- tickets (the customers at the counter)
local ticketCol = frame(gui, UDim2.new(0.24, 0, 0.62, 0), UDim2.new(0.01, 0, 0.12, 0), INK, 1)
local list = Instance.new("UIListLayout")
list.Padding = UDim.new(0, 6)
list.SortOrder = Enum.SortOrder.LayoutOrder
list.Parent = ticketCol
local ticketCards = {}
for i = 1, 3 do
	local card = frame(ticketCol, UDim2.new(1, 0, 0.32, 0), UDim2.new(), Color3.fromRGB(255, 245, 252), 0.05)
	card.LayoutOrder = i
	corner(card, 12)
	stroke(card, PINK, 2)
	local title = text(card, UDim2.new(0.94, 0, 0.2, 0), UDim2.new(0.03, 0, 0.03, 0), "", INK)
	local body = text(card, UDim2.new(0.94, 0, 0.58, 0), UDim2.new(0.03, 0, 0.24, 0), "", Color3.fromRGB(80, 40, 90), Enum.Font.Gotham)
	body.TextYAlignment = Enum.TextYAlignment.Top
	local barBack = frame(card, UDim2.new(0.94, 0, 0.08, 0), UDim2.new(0.03, 0, 0.86, 0), Color3.fromRGB(220, 200, 230), 0)
	corner(barBack, 4)
	local bar = frame(barBack, UDim2.fromScale(1, 1), UDim2.new(), GOOD, 0)
	corner(bar, 4)
	card.Visible = false
	ticketCards[i] = { card = card, title = title, body = body, bar = bar }
end

-- what is in your cup
local drinkBox = frame(gui, UDim2.new(0.2, 0, 0.22, 0), UDim2.new(0.79, 0, 0.12, 0), INK, 0.2)
corner(drinkBox, 12)
stroke(drinkBox, CYAN, 2)
text(drinkBox, UDim2.new(0.9, 0, 0.18, 0), UDim2.new(0.05, 0, 0.03, 0), "Your cup", CYAN)
local drinkT = text(drinkBox, UDim2.new(0.9, 0, 0.74, 0), UDim2.new(0.05, 0, 0.23, 0), "(empty hands)", WHITE, Enum.Font.Gotham)
drinkT.TextYAlignment = Enum.TextYAlignment.Top
drinkBox.Visible = false

-- toast
local toastT = text(gui, UDim2.new(0.6, 0, 0.06, 0), UDim2.new(0.2, 0, 0.78, 0), "", WHITE)
toastT.TextXAlignment = Enum.TextXAlignment.Center
toastT.TextStrokeTransparency = 0.2
toastT.TextStrokeColor3 = INK
toastT.Visible = false

-- start / join + decor buttons
local startB = button(gui, UDim2.new(0.22, 0, 0.07, 0), UDim2.new(0.39, 0, 0.88, 0), "Start Boba Rush", PINK)
local decorB = button(gui, UDim2.new(0.13, 0, 0.06, 0), UDim2.new(0.86, 0, 0.015, 0), "Decor 0", VIOLET)

-- results panel
local results = frame(gui, UDim2.new(0.4, 0, 0.5, 0), UDim2.new(0.3, 0, 0.22, 0), INK, 0.05)
corner(results, 20)
stroke(results, PINK, 3)
local resTitle = text(results, UDim2.new(0.9, 0, 0.14, 0), UDim2.new(0.05, 0, 0.04, 0), "Shift over!", PINK)
resTitle.TextXAlignment = Enum.TextXAlignment.Center
local resBody = text(results, UDim2.new(0.9, 0, 0.58, 0), UDim2.new(0.05, 0, 0.2, 0), "", WHITE, Enum.Font.Gotham)
resBody.TextYAlignment = Enum.TextYAlignment.Top
local resClose = button(results, UDim2.new(0.4, 0, 0.13, 0), UDim2.new(0.3, 0, 0.82, 0), "Yay!", CYAN)
results.Visible = false
local ratio = Instance.new("UIAspectRatioConstraint")
ratio.AspectRatio = 1.25
ratio.Parent = results

-- decor shop
local shop = frame(gui, UDim2.new(0.42, 0, 0.66, 0), UDim2.new(0.29, 0, 0.17, 0), INK, 0.05)
corner(shop, 20)
stroke(shop, VIOLET, 3)
local shopTitle = text(shop, UDim2.new(0.9, 0, 0.1, 0), UDim2.new(0.05, 0, 0.03, 0), "Scene Utopia Decor", VIOLET)
shopTitle.TextXAlignment = Enum.TextXAlignment.Center
local shopList = Instance.new("ScrollingFrame")
shopList.Size = UDim2.new(0.92, 0, 0.7, 0)
shopList.Position = UDim2.new(0.04, 0, 0.15, 0)
shopList.BackgroundTransparency = 1
shopList.BorderSizePixel = 0
shopList.ScrollBarThickness = 6
shopList.AutomaticCanvasSize = Enum.AutomaticSize.Y
shopList.CanvasSize = UDim2.new()
shopList.Parent = shop
local shopLayout = Instance.new("UIListLayout")
shopLayout.Padding = UDim.new(0, 6)
shopLayout.SortOrder = Enum.SortOrder.LayoutOrder
shopLayout.Parent = shopList
local shopClose = button(shop, UDim2.new(0.3, 0, 0.09, 0), UDim2.new(0.35, 0, 0.88, 0), "Close", PINK)
shop.Visible = false

-- ------------------------------------------------------------------ behaviour
local toastSerial = 0
local function showToast(str, kind)
	toastSerial = toastSerial + 1
	local mine = toastSerial
	toastT.Text = str
	toastT.TextColor3 = (kind == "bad" and BAD) or (kind == "good" and GOOD) or (kind == "level" and GOLD) or WHITE
	toastT.TextTransparency = 0
	toastT.Visible = true
	task.delay(2.2, function()
		if mine == toastSerial then
			TweenService:Create(toastT, TweenInfo.new(0.4), { TextTransparency = 1 }):Play()
		end
	end)
end

local running, worker = false, false
local function refreshButtons()
	startB.Visible = not worker
	startB.Text = running and "Join the Shift" or "Start Boba Rush"
end

startB.Activated:Connect(function()
	RequestEvent:FireServer("start")
end)
resClose.Activated:Connect(function()
	results.Visible = false
end)
decorB.Activated:Connect(function()
	shop.Visible = not shop.Visible
	if shop.Visible then
		RequestEvent:FireServer("profile")
	end
end)
shopClose.Activated:Connect(function()
	shop.Visible = false
end)

StateEvent.OnClientEvent:Connect(function(st)
	running = st.running == true
	worker = running and st.worker == true
	refreshButtons()
	top.Visible = running
	drinkBox.Visible = worker
	if not running then
		for _, c in ipairs(ticketCards) do
			c.card.Visible = false
		end
		return
	end
	local t = math.max(0, math.floor(st.timeLeft or 0))
	timerT.Text = string.format("%d:%02d", math.floor(t / 60), t % 60)
	timerT.TextColor3 = (t <= 20) and BAD or CYAN
	levelT.Text = "Lv " .. tostring(st.level) .. (st.crew and st.crew > 1 and (" x" .. st.crew) or "")
	scoreT.Text = tostring(st.score) .. " pts"
	comboT.Text = (st.combo and st.combo > 1) and ("Combo x" .. st.combo) or ""
	local tickets = st.tickets or {}
	for i, c in ipairs(ticketCards) do
		local tk = tickets[i]
		c.card.Visible = tk ~= nil
		if tk then
			c.title.Text = (tk.vip and "VIP  " or "") .. tk.name
			c.title.TextColor3 = tk.vip and Color3.fromRGB(200, 140, 0) or INK
			if tk.lines then
				c.body.Text = table.concat(tk.lines, ", ") .. string.format("   (hides in %ds)", math.ceil(tk.hideIn))
			else
				c.body.Text = "??? Remember it! (peek at a board: -combo)"
			end
			c.bar.Size = UDim2.fromScale(tk.patience, 1)
			c.bar.BackgroundColor3 = BAD:Lerp(GOOD, tk.patience)
		end
	end
	if st.drink then
		drinkT.Text = (#st.drink > 0) and table.concat(st.drink, "\n") or "(grab a cup!)"
	end
end)

ToastEvent.OnClientEvent:Connect(function(str, kind)
	if type(str) == "string" then
		showToast(str, kind)
	end
end)

ResultEvent.OnClientEvent:Connect(function(kind, r)
	if kind == "serve" then
		if r.perfect then
			showToast(string.format("PERFECT +%d  (combo x%d)", r.points, r.combo), "good")
		elseif r.accuracy >= 0.5 then
			showToast(string.format("+%d - %s", r.points, table.concat(r.mistakes, ", ")), "info")
		else
			showToast("Wrong drink! " .. table.concat(r.mistakes, ", "), "bad")
		end
	elseif kind == "shift" then
		resTitle.Text = r.newBest and "NEW BEST!" or "Shift over!"
		resBody.Text = string.format(
			"Score: %d\nServed: %d (%d perfect)\nBest combo: x%d\nReached level %d\nWalkouts: %d\nStars earned: %d (+%d bonus)\nStars total: %d",
			r.score, r.served, r.perfect, r.bestCombo, r.level, r.walkouts, r.stars, r.bonusStars, r.totalStars)
		results.Visible = true
	end
end)

local shopRows = {}
ProfileEvent.OnClientEvent:Connect(function(p)
	decorB.Text = "Decor " .. tostring(p.stars)
	for _, row in ipairs(shopRows) do
		row:Destroy()
	end
	shopRows = {}
	for i, u in ipairs(p.unlockables or {}) do
		local row = frame(shopList, UDim2.new(1, -8, 0, 44), UDim2.new(), Color3.fromRGB(40, 22, 52), 0.1)
		row.LayoutOrder = i
		corner(row, 10)
		text(row, UDim2.new(0.6, 0, 0.7, 0), UDim2.new(0.03, 0, 0.15, 0), u.name, WHITE)
		if u.owned then
			text(row, UDim2.new(0.3, 0, 0.7, 0), UDim2.new(0.66, 0, 0.15, 0), "Owned", GOOD)
		else
			local b = button(row, UDim2.new(0.3, 0, 0.76, 0), UDim2.new(0.67, 0, 0.12, 0), tostring(u.cost) .. " stars", (p.stars >= u.cost) and PINK or Color3.fromRGB(90, 70, 100))
			b.Activated:Connect(function()
				RequestEvent:FireServer("buy", u.id)
			end)
		end
		table.insert(shopRows, row)
	end
end)

refreshButtons()
RequestEvent:FireServer("profile")
