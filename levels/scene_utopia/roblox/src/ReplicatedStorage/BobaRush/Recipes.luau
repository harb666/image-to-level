-- Boba Tea Rush: the ingredient catalogue and the menu.
-- Pure data + lookups (no Roblox globals) so it runs and is tested outside Roblox.
-- Written in the Lua 5.1 compatible subset of Luau (no type annotations / compound assignment / continue).

local Recipes = {}

-- Every station a player can use, in the order a drink is usually built.
-- kind: "cup" | "tea" | "milk" | "topping" | "ice" | "sweet" | "seal"
Recipes.Stations = {
	{ id = "Cup", kind = "cup", label = "Grab a Cup" },
	{ id = "Tea_Strawberry", kind = "tea", value = "Strawberry", label = "Strawberry Tea", color = { 255, 120, 180 } },
	{ id = "Tea_Taro", kind = "tea", value = "Taro", label = "Taro Tea", color = { 190, 140, 255 } },
	{ id = "Tea_Matcha", kind = "tea", value = "Matcha", label = "Matcha Tea", color = { 170, 230, 110 } },
	{ id = "Tea_Mango", kind = "tea", value = "Mango", label = "Mango Tea", color = { 255, 180, 60 } },
	{ id = "Tea_BrownSugar", kind = "tea", value = "Brown Sugar", label = "Brown Sugar Tea", color = { 190, 120, 70 } },
	{ id = "Milk_Whole", kind = "milk", value = "Milk", label = "Milk" },
	{ id = "Milk_Oat", kind = "milk", value = "Oat Milk", label = "Oat Milk" },
	{ id = "Top_Pearls", kind = "topping", value = "Boba Pearls", label = "Boba Pearls", color = { 40, 20, 30 } },
	{ id = "Top_Popping", kind = "topping", value = "Popping Boba", label = "Strawberry Popping Boba", color = { 255, 60, 120 } },
	{ id = "Top_Lychee", kind = "topping", value = "Lychee Jelly", label = "Lychee Jelly", color = { 240, 255, 220 } },
	{ id = "Top_Rainbow", kind = "topping", value = "Rainbow Jelly", label = "Rainbow Jelly", color = { 0, 245, 255 } },
	{ id = "Top_Whipped", kind = "topping", value = "Whipped Cream", label = "Whipped Cream", color = { 255, 250, 250 } },
	{ id = "Top_Stars", kind = "topping", value = "Star Sprinkles", label = "Star Sprinkles", color = { 255, 230, 60 } },
	{ id = "Ice_None", kind = "ice", value = "No Ice", label = "No Ice" },
	{ id = "Ice_Less", kind = "ice", value = "Less Ice", label = "Less Ice" },
	{ id = "Ice_Regular", kind = "ice", value = "Regular Ice", label = "Regular Ice" },
	{ id = "Sweet_0", kind = "sweet", value = 0, label = "0% Sweet" },
	{ id = "Sweet_50", kind = "sweet", value = 50, label = "50% Sweet" },
	{ id = "Sweet_100", kind = "sweet", value = 100, label = "100% Sweet" },
	{ id = "Sealer", kind = "seal", label = "Seal the Cup" },
}

-- Menu drinks: name, base tea, milk (or nil), toppings, the level they unlock at.
Recipes.Menu = {
	{ name = "Strawberry Milk Tea", tea = "Strawberry", milk = "Milk", toppings = { "Boba Pearls" }, unlock = 1 },
	{ name = "Classic Taro", tea = "Taro", milk = "Milk", toppings = { "Boba Pearls" }, unlock = 1 },
	{ name = "Matcha Cloud", tea = "Matcha", milk = "Oat Milk", toppings = { "Whipped Cream" }, unlock = 2 },
	{ name = "Mango Pop", tea = "Mango", milk = nil, toppings = { "Popping Boba" }, unlock = 2 },
	{ name = "Tiger Sugar", tea = "Brown Sugar", milk = "Milk", toppings = { "Boba Pearls", "Whipped Cream" }, unlock = 3 },
	{ name = "Lychee Dream", tea = "Strawberry", milk = nil, toppings = { "Lychee Jelly", "Popping Boba" }, unlock = 4 },
	{ name = "Scene Queen Special", tea = "Taro", milk = "Oat Milk", toppings = { "Rainbow Jelly", "Star Sprinkles", "Whipped Cream" }, unlock = 5 },
	{ name = "Utopia Galaxy", tea = "Matcha", milk = "Milk", toppings = { "Boba Pearls", "Rainbow Jelly", "Star Sprinkles" }, unlock = 6 },
}

Recipes.IceOptions = { "No Ice", "Less Ice", "Regular Ice" }
Recipes.SweetOptions = { 0, 50, 100 }

function Recipes.station(id)
	for _, s in ipairs(Recipes.Stations) do
		if s.id == id then
			return s
		end
	end
	return nil
end

-- Menu drinks available at a shift level.
function Recipes.unlocked(level)
	local out = {}
	for _, d in ipairs(Recipes.Menu) do
		if d.unlock <= level then
			table.insert(out, d)
		end
	end
	return out
end

return Recipes
