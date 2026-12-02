-- Boba Tea Rush: saved progress - stars, best score, unlocked Scene Utopia decorations.
-- Pure logic; the server saves / loads the table with DataStoreService.

local Progress = {}

-- Decorations players unlock with stars; the server shows a model named "Unlock_<id>" when it is owned.
Progress.Unlockables = {
	{ id = "HeartLamp", name = "Neon Heart Lamp", cost = 5 },
	{ id = "CheckerRug", name = "Checkerboard Rug", cost = 10 },
	{ id = "StarCurtain", name = "Star String Lights", cost = 15 },
	{ id = "BeanBag", name = "Fluffy Bean Bag", cost = 20 },
	{ id = "BatPlush", name = "Boba Bat Plushie", cost = 30 },
	{ id = "DiscoBall", name = "Holo Disco Ball", cost = 45 },
	{ id = "GoldCup", name = "Golden Boba Cup", cost = 75 },
}

function Progress.new()
	return { version = 1, stars = 0, best = 0, shifts = 0, served = 0, owned = {} }
end

-- Fill in anything an older save is missing (never trust stored data).
function Progress.sanitize(p)
	local d = Progress.new()
	if type(p) ~= "table" then
		return d
	end
	for k, v in pairs(d) do
		if type(p[k]) ~= type(v) then
			p[k] = v
		end
	end
	p.stars = math.max(0, math.floor(p.stars))
	return p
end

function Progress.find(id)
	for _, u in ipairs(Progress.Unlockables) do
		if u.id == id then
			return u
		end
	end
	return nil
end

-- Spend stars on a decoration. Returns ok, message.
function Progress.unlock(p, id)
	local u = Progress.find(id)
	if not u then
		return false, "Unknown decoration"
	end
	if p.owned[id] then
		return false, "Already unlocked"
	end
	if p.stars < u.cost then
		return false, "Need " .. tostring(u.cost - p.stars) .. " more stars"
	end
	p.stars = p.stars - u.cost
	p.owned[id] = true
	return true, "Unlocked " .. u.name .. "!"
end

-- End of a shift: bank stars and records.
function Progress.endShift(p, score, stars, served)
	p.stars = p.stars + math.max(0, stars)
	p.served = p.served + math.max(0, served)
	p.shifts = p.shifts + 1
	if score > p.best then
		p.best = score
		return true -- a new best
	end
	return false
end

return Progress
