-- Boba Tea Rush: how hard a shift is at each level (and with how many players working it together).
-- Pure logic. Times in seconds.

local Difficulty = {}

Difficulty.SHIFT_SECONDS = 180 -- time attack: one shift
Difficulty.MAX_LEVEL = 10

function Difficulty.forLevel(level, players)
	level = math.max(1, math.min(Difficulty.MAX_LEVEL, level))
	players = math.max(1, players or 1)
	return {
		level = level,
		patience = math.max(20, 62 - 5 * (level - 1)), -- seconds a customer waits
		spawnInterval = math.max(3.5, (13 - 1.0 * level) / (1 + 0.35 * (players - 1))), -- more workers, busier cafe
		maxQueue = math.min(10, 3 + level + (players - 1)),
		vipChance = math.min(0.35, 0.05 * (level - 1)), -- impatient VIP customers
		vipPatienceMult = 0.6,
		servesToNext = 3 + 2 * level, -- perfect serves to reach the next level this shift
		memorise = math.max(4, 16 - 1.5 * (level - 1)), -- seconds a ticket shows its full recipe before you must remember it
		window = 3, -- customers at the counter (their tickets are on the order boards)
	}
end

-- The level a shift reaches after `perfect` perfect serves, starting at `start`.
function Difficulty.levelAfter(start, perfect)
	local level, need = start, 0
	local left = perfect
	while level < Difficulty.MAX_LEVEL do
		need = Difficulty.forLevel(level, 1).servesToNext
		if left < need then
			break
		end
		left = left - need
		level = level + 1
	end
	return level
end

return Difficulty
