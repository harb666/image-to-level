-- Boba Tea Rush: customer orders, the drink a player builds at the stations, and how well it matches.
-- Pure logic (no Roblox globals except require(script.Parent...)); randomness is passed in as rng(n) -> 1..n.

local Recipes = require(script.Parent.Recipes)

local Orders = {}
local MAX_TOPPINGS = 4

local function copy(t)
	local out = {}
	for i, v in ipairs(t) do
		out[i] = v
	end
	return out
end

local function has(list, v)
	for _, x in ipairs(list) do
		if x == v then
			return true
		end
	end
	return false
end

-- A customer order for this shift level. diff: Difficulty.forLevel(...) (patience etc.); vip: impatient customer.
function Orders.generate(level, rng, diff, id, vip)
	local menu = Recipes.unlocked(level)
	local d = menu[rng(#menu)]
	local o = {
		id = id,
		name = d.name,
		tea = d.tea,
		milk = d.milk,
		toppings = copy(d.toppings),
		ice = "Regular Ice",
		sweet = 100,
		vip = vip and true or false,
	}
	if level >= 2 then
		o.ice = Recipes.IceOptions[rng(#Recipes.IceOptions)]
	end
	if level >= 3 then
		o.sweet = Recipes.SweetOptions[rng(#Recipes.SweetOptions)]
	end
	if level >= 4 and rng(3) == 1 and #o.toppings < MAX_TOPPINGS then -- a custom extra topping
		local pool = {}
		for _, s in ipairs(Recipes.Stations) do
			if s.kind == "topping" and not has(o.toppings, s.value) then
				table.insert(pool, s.value)
			end
		end
		if #pool > 0 then
			table.insert(o.toppings, pool[rng(#pool)])
			o.name = o.name .. " +"
		end
	end
	o.patience = diff.patience * (o.vip and diff.vipPatienceMult or 1)
	return o
end

-- Lines a customer says / the ticket shows, in build order.
function Orders.ticket(o)
	local lines = { o.tea .. " Tea" }
	if o.milk then
		table.insert(lines, o.milk)
	end
	for _, t in ipairs(o.toppings) do
		table.insert(lines, t)
	end
	table.insert(lines, o.ice)
	table.insert(lines, tostring(o.sweet) .. "% Sweet")
	return lines
end

function Orders.newDrink()
	return { cup = false, tea = nil, milk = nil, toppings = {}, ice = nil, sweet = nil, sealed = false }
end

-- Use a station on a drink. Returns ok, message.
function Orders.apply(drink, stationId)
	local s = Recipes.station(stationId)
	if not s then
		return false, "Unknown station"
	end
	if s.kind == "cup" then
		if drink.cup then
			return false, "You already have a cup"
		end
		drink.cup = true
		return true, "Cup ready"
	end
	if not drink.cup then
		return false, "Grab a cup first!"
	end
	if drink.sealed then
		return false, "The cup is sealed - serve it or bin it"
	end
	if s.kind == "tea" then
		if drink.tea then
			return false, "There's already tea in it"
		end
		drink.tea = s.value
	elseif s.kind == "milk" then
		if not drink.tea then
			return false, "Pour the tea first"
		end
		if drink.milk then
			return false, "Milk's already in"
		end
		drink.milk = s.value
	elseif s.kind == "topping" then
		if has(drink.toppings, s.value) then
			return false, "Already added " .. s.value
		end
		if #drink.toppings >= MAX_TOPPINGS then
			return false, "No room for more toppings"
		end
		table.insert(drink.toppings, s.value)
	elseif s.kind == "ice" then
		if drink.ice then
			return false, "Ice is already in"
		end
		drink.ice = s.value
	elseif s.kind == "sweet" then
		if drink.sweet ~= nil then
			return false, "Sweetness is already set"
		end
		drink.sweet = s.value
	elseif s.kind == "seal" then
		if not drink.tea then
			return false, "It's empty!"
		end
		drink.sealed = true
		return true, "Sealed!"
	end
	return true, s.label
end

-- How well a (sealed) drink matches an order: accuracy 0..1 and the list of mistakes.
function Orders.check(drink, o)
	local mistakes, total, right = {}, 0, 0
	local function part(ok, what)
		total = total + 1
		if ok then
			right = right + 1
		else
			table.insert(mistakes, what)
		end
	end
	part(drink.sealed, "not sealed")
	part(drink.tea == o.tea, "wrong tea")
	part(drink.milk == o.milk, "wrong milk")
	part((drink.ice or "Regular Ice") == o.ice, "wrong ice")
	part((drink.sweet == nil and 100 or drink.sweet) == o.sweet, "wrong sweetness")
	for _, t in ipairs(o.toppings) do
		part(has(drink.toppings, t), "missing " .. t)
	end
	for _, t in ipairs(drink.toppings) do
		if not has(o.toppings, t) then
			total = total + 1
			table.insert(mistakes, "extra " .. t)
		end
	end
	return right / total, mistakes
end

return Orders
