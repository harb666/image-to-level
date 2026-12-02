-- Boba Tea Rush: points, combo streaks and stars for a served drink.
-- Pure logic.

local Scoring = {}

Scoring.PERFECT = 0.999 -- accuracy at or above this is a perfect drink
Scoring.MAX_COMBO_MULT = 3.0

-- Base value of an order: bigger drinks are worth more.
function Scoring.base(o)
	local b = 10 + 5 * #o.toppings
	if o.milk then
		b = b + 3
	end
	if o.ice ~= "Regular Ice" then
		b = b + 3
	end
	if o.sweet ~= 100 then
		b = b + 3
	end
	if o.vip then
		b = b * 2
	end
	return b
end

function Scoring.comboMult(combo)
	return math.min(Scoring.MAX_COMBO_MULT, 1 + 0.1 * combo)
end

-- Serve result. combo: the streak BEFORE this serve; timeFrac: patience left 0..1.
-- Returns points, newCombo, stars, perfect.
function Scoring.serve(o, accuracy, timeFrac, combo)
	local perfect = accuracy >= Scoring.PERFECT
	if accuracy < 0.5 then -- a bad drink: no points, the streak breaks
		return 0, 0, 0, false
	end
	local newCombo = perfect and (combo + 1) or 0
	local speed = 1 + 0.5 * math.max(0, math.min(1, timeFrac)) -- up to +50 % for a fast serve
	local pts = math.floor(Scoring.base(o) * accuracy * speed * Scoring.comboMult(perfect and combo or 0) + 0.5)
	local stars = 0
	if perfect then
		stars = 1
		if newCombo % 5 == 0 then -- streak bonus every 5 perfect drinks
			stars = stars + 2
		end
		if o.vip then
			stars = stars + 1
		end
	end
	return pts, newCombo, stars, perfect
end

-- A customer who ran out of patience.
function Scoring.walkout()
	return -5, 0 -- points, combo
end

return Scoring
