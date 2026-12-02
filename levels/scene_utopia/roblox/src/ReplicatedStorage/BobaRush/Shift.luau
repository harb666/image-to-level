-- Boba Tea Rush: one café shift as pure state + events. The server script (ServerScriptService/BobaRush.server.luau)
-- only binds the station prompts, walks the NPC customers, talks to clients and saves; everything that decides the
-- game is here so it runs (and is tested) outside Roblox. Times in seconds.
-- rng(n) -> 1..n and rand() -> [0, 1) are passed in (Random.new() in Roblox, a seeded stub in the tests).
-- Written in the Lua 5.1 compatible subset of Luau.

local Recipes = require(script.Parent.Recipes)
local Orders = require(script.Parent.Orders)
local Difficulty = require(script.Parent.Difficulty)
local Scoring = require(script.Parent.Scoring)

local Shift = {}

Shift.PEEK_SECONDS = 5 -- a peek at the order boards re-shows the tickets this long (and breaks the combo)
Shift.QUEUE_PATIENCE_RATE = 0.4 -- customers still in the line (not yet at the counter) lose patience slower
Shift.FIRST_CUSTOMER = 2.0 -- seconds before the first customer arrives

function Shift.new(startLevel, rng, rand)
	return {
		running = true,
		level = math.max(1, math.min(Difficulty.MAX_LEVEL, startLevel or 1)),
		timeLeft = Difficulty.SHIFT_SECONDS,
		score = 0,
		combo = 0,
		bestCombo = 0,
		stars = 0,
		served = 0,
		perfect = 0,
		perfectThisLevel = 0,
		walkouts = 0,
		nextId = 1,
		spawnIn = Shift.FIRST_CUSTOMER,
		queue = {}, -- customers in line order; the first `window` are at the counter
		workers = {}, -- [key] = { drink = nil | drink, served = n, perfect = n }
		nWorkers = 0,
		rng = rng,
		rand = rand,
	}
end

-- Co-op: anyone can clock in to a running shift; the café gets busier with more workers.
function Shift.join(s, key)
	if not s.workers[key] then
		s.workers[key] = { drink = nil, served = 0, perfect = 0 }
		s.nWorkers = s.nWorkers + 1
	end
	return s.workers[key]
end

function Shift.leave(s, key)
	if s.workers[key] then
		s.workers[key] = nil
		s.nWorkers = s.nWorkers - 1
	end
end

function Shift.diff(s)
	return Difficulty.forLevel(s.level, math.max(1, s.nWorkers))
end

-- Customers who reach the counter show their full ticket for `memorise` seconds, then only the drink's name.
local function updateWindow(s, d)
	for i, c in ipairs(s.queue) do
		if i <= d.window and c.shown == nil then
			c.shown = d.memorise
		end
	end
end

local function spawnCustomer(s, d)
	local vip = s.rand() < d.vipChance
	local o = Orders.generate(s.level, s.rng, d, s.nextId, vip)
	s.nextId = s.nextId + 1
	local c = { order = o, waited = 0, shown = nil }
	table.insert(s.queue, c)
	return c
end

-- Advance the shift by dt. Returns a list of events: {kind = "spawn" | "walkout" | "end", id = order id, vip = bool}.
function Shift.tick(s, dt)
	local ev = {}
	if not s.running then
		return ev
	end
	local d = Shift.diff(s)
	s.timeLeft = s.timeLeft - dt
	local i = 1
	while i <= #s.queue do
		local c = s.queue[i]
		local rate = (i <= d.window) and 1 or Shift.QUEUE_PATIENCE_RATE
		c.waited = c.waited + dt * rate
		if c.shown and c.shown > 0 then
			c.shown = math.max(0, c.shown - dt)
		end
		if c.waited >= c.order.patience then
			table.remove(s.queue, i)
			local pts, combo = Scoring.walkout()
			s.score = math.max(0, s.score + pts)
			s.combo = combo
			s.walkouts = s.walkouts + 1
			table.insert(ev, { kind = "walkout", id = c.order.id, vip = c.order.vip })
		else
			i = i + 1
		end
	end
	s.spawnIn = s.spawnIn - dt
	if s.spawnIn <= 0 then
		if #s.queue < d.maxQueue then
			local c = spawnCustomer(s, d)
			table.insert(ev, { kind = "spawn", id = c.order.id, vip = c.order.vip })
		end
		s.spawnIn = d.spawnInterval
	end
	updateWindow(s, d)
	if s.timeLeft <= 0 then
		s.timeLeft = 0
		s.running = false
		table.insert(ev, { kind = "end" })
	end
	return ev
end

-- A worker uses a station (ids from Recipes.Stations). Returns ok, message.
function Shift.use(s, key, stationId)
	local w = s.workers[key]
	if not (s.running and w) then
		return false, "Clock in first - start or join the shift at the counter"
	end
	local st = Recipes.station(stationId)
	if not st then
		return false, "Unknown station"
	end
	if st.kind == "cup" and w.drink == nil then
		w.drink = Orders.newDrink()
	end
	if w.drink == nil then
		return false, "Grab a cup first!"
	end
	return Orders.apply(w.drink, stationId)
end

function Shift.bin(s, key)
	local w = s.workers[key]
	if not (w and w.drink) then
		return false, "Nothing to bin"
	end
	w.drink = nil
	return true, "Binned - start again!"
end

-- Peek at the order boards: re-show the counter tickets for PEEK_SECONDS, at the cost of the combo streak.
function Shift.peek(s, key)
	if not (s.running and s.workers[key]) then
		return false, "Clock in first"
	end
	local d = Shift.diff(s)
	for i = 1, math.min(d.window, #s.queue) do
		s.queue[i].shown = Shift.PEEK_SECONDS
	end
	local lost = s.combo
	s.combo = 0
	return true, (lost > 0) and ("Peeked - combo x" .. lost .. " lost!") or "Peeked at the orders"
end

-- Serve the worker's sealed drink to the counter customer it matches best. Returns a result table or nil, message.
function Shift.serve(s, key)
	local w = s.workers[key]
	if not (s.running and w) then
		return nil, "Clock in first"
	end
	if not w.drink then
		return nil, "You're not holding a drink"
	end
	if not w.drink.sealed then
		return nil, "Seal the cup first!"
	end
	local d = Shift.diff(s)
	local bestI, bestAcc, bestM = nil, -1, nil
	for i = 1, math.min(d.window, #s.queue) do
		local a, m = Orders.check(w.drink, s.queue[i].order)
		if a > bestAcc then
			bestI, bestAcc, bestM = i, a, m
		end
	end
	if not bestI then
		return nil, "No one is waiting yet"
	end
	local c = table.remove(s.queue, bestI)
	local timeFrac = 1 - c.waited / c.order.patience
	local pts, combo, stars, perfect = Scoring.serve(c.order, bestAcc, timeFrac, s.combo)
	s.score = s.score + pts
	s.combo = combo
	s.bestCombo = math.max(s.bestCombo, combo)
	s.stars = s.stars + stars
	s.served = s.served + 1
	w.drink = nil
	w.served = w.served + 1
	local levelUp = false
	if perfect then
		s.perfect = s.perfect + 1
		w.perfect = w.perfect + 1
		s.perfectThisLevel = s.perfectThisLevel + 1
		if s.level < Difficulty.MAX_LEVEL and s.perfectThisLevel >= d.servesToNext then
			s.level = s.level + 1
			s.perfectThisLevel = 0
			levelUp = true
		end
	end
	updateWindow(s, Shift.diff(s))
	return {
		id = c.order.id,
		name = c.order.name,
		vip = c.order.vip,
		accuracy = bestAcc,
		mistakes = bestM,
		points = pts,
		combo = combo,
		stars = stars,
		perfect = perfect,
		levelUp = levelUp,
		level = s.level,
	}
end

-- The counter tickets as the clients see them: the recipe lines only while the ticket is showing (the server never
-- sends a hidden recipe, so it cannot be read off the network).
function Shift.tickets(s)
	local out = {}
	local d = Shift.diff(s)
	for i = 1, math.min(d.window, #s.queue) do
		local c = s.queue[i]
		local showing = c.shown ~= nil and c.shown > 0
		table.insert(out, {
			id = c.order.id,
			slot = i,
			name = c.order.name,
			vip = c.order.vip,
			patience = math.max(0, 1 - c.waited / c.order.patience),
			lines = showing and Orders.ticket(c.order) or nil,
			hideIn = showing and c.shown or 0,
		})
	end
	return out
end

-- What is in a drink, as lines for the HUD.
function Shift.drinkLines(drink)
	if not drink then
		return {}
	end
	local out = { "Cup" }
	if drink.tea then
		table.insert(out, drink.tea .. " Tea")
	end
	if drink.milk then
		table.insert(out, drink.milk)
	end
	for _, t in ipairs(drink.toppings) do
		table.insert(out, t)
	end
	if drink.ice then
		table.insert(out, drink.ice)
	end
	if drink.sweet ~= nil then
		table.insert(out, tostring(drink.sweet) .. "% Sweet")
	end
	if drink.sealed then
		table.insert(out, "Sealed")
	end
	return out
end

-- End-of-shift summary; every worker banks the shared stars (co-op), plus 1 bonus star per 100 points.
function Shift.summary(s)
	local bonus = math.floor(s.score / 100)
	return {
		score = s.score,
		stars = s.stars + bonus,
		bonusStars = bonus,
		served = s.served,
		perfect = s.perfect,
		walkouts = s.walkouts,
		bestCombo = s.bestCombo,
		level = s.level,
	}
end

return Shift
