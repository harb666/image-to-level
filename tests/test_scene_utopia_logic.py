"""Stage 192: Scene Utopia's Boba Tea Rush logic (ReplicatedStorage/BobaRush/*.luau), run outside Roblox: every Luau
file parses as Lua (they are written in the Lua 5.1-compatible subset of Luau), and the pure modules (Recipes, Orders,
Difficulty, Scoring, Progress) are executed with lupa (an embedded Lua) with `script.Parent` / `require` emulated."""
import glob, os, unittest
from _util import ROOT

SRC = os.path.join(ROOT, "levels", "scene_utopia", "roblox", "src")
MOD = os.path.join(SRC, "ReplicatedStorage", "BobaRush")

try:
    import lupa
    from lupa import LuaRuntime
except ImportError:  # pragma: no cover
    lupa = None
try:
    from luaparser import ast as luaast
except ImportError:  # pragma: no cover
    luaast = None


def boba():
    """A Lua runtime with the BobaRush modules loaded into one table (as require(script.Parent.X) sees them)."""
    L = LuaRuntime(unpack_returned_tuples=True)
    L.execute("BOBA = {} ; require = function(m) return m end")
    for name in ("Recipes", "Difficulty", "Scoring", "Progress", "Orders", "Shift", "Assets"):
        src = open(os.path.join(MOD, name + ".luau")).read()
        chunk = L.eval("function(src, name) local f = assert(load(src, name, 't', setmetatable({script = {Parent = BOBA}}, {__index = _G}))) ; return f() end")
        L.globals().BOBA[name] = chunk(src, name)
    L.execute("math.randomseed(7)")
    return L


@unittest.skipIf(luaast is None, "luaparser not installed")
class LuauSyntax(unittest.TestCase):
    def test_every_luau_file_parses(self):
        files = glob.glob(os.path.join(SRC, "**", "*.luau"), recursive=True); self.assertGreaterEqual(len(files), 5)
        for f in files:
            src = open(f).read()
            import re
            code = re.sub(r"--[^\n]*", "", src)  # comments may mention them
            code = re.sub(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'', '""', code)  # ... and so may strings ("Tap to continue")
            for bad in ("+=", "-=", "*=", "..=", "continue", "`", ": number", ": string", "export type", "goto", "//", ">>", "<<", "&", "|"):  # Luau-only (or Lua 5.3+-only) syntax kept out so this check means something
                self.assertNotIn(bad, code, f"{os.path.basename(f)} uses {bad}")
            self.assertIsNone(re.search(r"~(?!=)", code), f"{os.path.basename(f)} uses bitwise ~")
            try: luaast.parse(src)
            except Exception as e: self.fail(f"{os.path.relpath(f, SRC)}: {e}")


@unittest.skipIf(lupa is None, "lupa not installed")
class BobaLogic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.L = boba(); cls.B = cls.L.globals().BOBA

    def run_lua(self, code):
        return self.L.execute(code)

    def test_menu_unlocks(self):
        n1 = self.run_lua("return #BOBA.Recipes.unlocked(1)"); n6 = self.run_lua("return #BOBA.Recipes.unlocked(6)")
        self.assertEqual(n1, 2); self.assertEqual(n6, self.run_lua("return #BOBA.Recipes.Menu"))
        for st in self.run_lua("local o = {} for _, d in ipairs(BOBA.Recipes.Menu) do for _, t in ipairs(d.toppings) do o[#o+1] = t end table.insert(o, d.tea) end return table.concat(o, '|')").split("|"):
            self.assertTrue(self.run_lua(f"for _, s in ipairs(BOBA.Recipes.Stations) do if s.value == '{st}' then return true end end return false"), st)  # every menu item has a station

    def test_build_a_perfect_drink(self):
        acc, n = self.run_lua("""
            local O = BOBA.Orders ; local D = BOBA.Difficulty.forLevel(1, 1)
            local o = O.generate(1, function(n) return 1 end, D, 1, false)  -- Strawberry Milk Tea
            local d = O.newDrink()
            for _, st in ipairs({"Cup", "Tea_Strawberry", "Milk_Whole", "Top_Pearls", "Sealer"}) do assert(O.apply(d, st)) end
            local a, m = O.check(d, o) ; return a, #m""")
        self.assertEqual(acc, 1.0); self.assertEqual(n, 0)

    def test_station_rules(self):
        r = self.run_lua("""
            local O = BOBA.Orders ; local d = O.newDrink() ; local out = {}
            local function t(st) local ok, msg = O.apply(d, st) ; out[#out+1] = (ok and "ok" or "no") end
            t("Tea_Taro")          -- no cup yet
            t("Cup") t("Milk_Whole") -- milk before tea
            t("Tea_Taro") t("Tea_Mango") -- a second tea
            t("Top_Pearls") t("Top_Pearls") -- a duplicate topping
            t("Sealer") t("Top_Stars") -- nothing after sealing
            return table.concat(out, ",")""")
        self.assertEqual(r, "no,ok,no,ok,no,ok,no,ok,no")

    def test_mistakes_and_partial_credit(self):
        acc, m = self.run_lua("""
            local O = BOBA.Orders
            local o = {tea = "Taro", milk = "Milk", toppings = {"Boba Pearls", "Whipped Cream"}, ice = "Less Ice", sweet = 50}
            local d = O.newDrink()
            for _, st in ipairs({"Cup", "Tea_Taro", "Milk_Oat", "Top_Pearls", "Top_Stars", "Ice_Less", "Sweet_50", "Sealer"}) do assert(O.apply(d, st)) end
            local a, ms = O.check(d, o) ; return a, table.concat(ms, ";")""")
        self.assertIn("wrong milk", m); self.assertIn("missing Whipped Cream", m); self.assertIn("extra Star Sprinkles", m)
        self.assertGreater(acc, 0.5); self.assertLess(acc, 0.8)

    def test_orders_get_harder(self):
        out = self.run_lua("""
            local O, Df = BOBA.Orders, BOBA.Difficulty ; local seq = {} ; local k = 0
            local function rng(n) k = k + 1 ; return ((k * 7) % n) + 1 end
            local custom, sweetVar, iceVar = 0, 0, 0
            for i = 1, 400 do
              local o = O.generate(8, rng, Df.forLevel(8, 1), i, false)
              if string.sub(o.name, -1) == "+" then custom = custom + 1 end
              if o.sweet ~= 100 then sweetVar = sweetVar + 1 end
              if o.ice ~= "Regular Ice" then iceVar = iceVar + 1 end
            end
            local o1 = O.generate(1, rng, Df.forLevel(1, 1), 0, false)
            return custom, sweetVar, iceVar, o1.ice, o1.sweet""")
        self.assertGreater(out[0], 0); self.assertGreater(out[1], 0); self.assertGreater(out[2], 0); self.assertEqual(out[3], "Regular Ice"); self.assertEqual(out[4], 100)
        d1, d8 = self.run_lua("return BOBA.Difficulty.forLevel(1, 1), BOBA.Difficulty.forLevel(8, 1)")
        self.assertGreater(d1.patience, d8.patience); self.assertGreater(d1.spawnInterval, d8.spawnInterval); self.assertLess(d1.maxQueue, d8.maxQueue)
        d8x3 = self.run_lua("return BOBA.Difficulty.forLevel(8, 3)"); self.assertLess(d8x3.spawnInterval, d8.spawnInterval)  # co-op: a busier cafe
        self.assertEqual(self.run_lua("return BOBA.Difficulty.levelAfter(1, 0)"), 1); self.assertEqual(self.run_lua("return BOBA.Difficulty.levelAfter(1, 5)"), 2)
        self.assertEqual(self.run_lua("return BOBA.Difficulty.levelAfter(1, 999)"), 10)

    def test_vip_is_impatient_and_worth_more(self):
        p, pv, b, bv = self.run_lua("""
            local O, Df, S = BOBA.Orders, BOBA.Difficulty, BOBA.Scoring ; local D = Df.forLevel(3, 1)
            local a = O.generate(3, function(n) return 1 end, D, 1, false) ; local v = O.generate(3, function(n) return 1 end, D, 2, true)
            return a.patience, v.patience, S.base(a), S.base(v)""")
        self.assertLess(pv, p); self.assertEqual(bv, 2 * b)

    def test_combo_and_stars(self):
        res = self.run_lua("""
            local S = BOBA.Scoring ; local o = {toppings = {"Boba Pearls"}, milk = "Milk", ice = "Regular Ice", sweet = 100}
            local combo, pts, stars, log = 0, 0, 0, {}
            for i = 1, 6 do local p, c, s = S.serve(o, 1.0, 0.5, combo) ; combo = c ; pts = pts + p ; stars = stars + s ; log[#log+1] = p end
            local p_bad, c_bad, s_bad = S.serve(o, 0.4, 1.0, combo)   -- a bad drink
            local p_ok, c_ok = S.serve(o, 0.8, 1.0, 3)                 -- imperfect: no streak
            return combo, stars, log[1], log[6], p_bad, c_bad, c_ok""")
        combo, stars, first, sixth, p_bad, c_bad, c_ok = res
        self.assertEqual(combo, 6); self.assertEqual(stars, 6 + 2)  # 1 per perfect drink + 2 at a 5-streak
        self.assertGreater(sixth, first)  # the streak multiplies
        self.assertEqual((p_bad, c_bad, c_ok), (0, 0, 0))
        self.assertEqual(self.run_lua("return BOBA.Scoring.comboMult(100)"), 3.0)

    def test_progress_unlocks(self):
        r = self.run_lua("""
            local P = BOBA.Progress ; local p = P.sanitize({stars = "lots", owned = 5})  -- a corrupted save
            local a = {P.unlock(p, "HeartLamp")}
            P.endShift(p, 120, 12, 9) ; local b = {P.unlock(p, "HeartLamp")} ; local c = {P.unlock(p, "HeartLamp")}
            return a[1], b[1], c[1], p.stars, p.best, p.owned.HeartLamp""")
        self.assertEqual(r[:3], (False, True, False)); self.assertEqual(r[3], 12 - 5); self.assertEqual(r[4], 120); self.assertTrue(r[5])


SIM = """
Sh, R = BOBA.Shift, BOBA.Recipes  -- globals: the tests' chunks share them
local k = 0
function rng(n) k = k + 1 ; return ((k * 7919) % n) + 1 end
local r = 12345
function rand() r = (r * 16807) % 2147483647 ; return r / 2147483647 end
-- a ticket line back to the station that makes it (the round trip a player does in their head)
function stationFor(line)
  for _, st in ipairs(R.Stations) do
    if (st.kind == "tea" and st.value .. " Tea" == line) or ((st.kind == "milk" or st.kind == "topping" or st.kind == "ice") and st.value == line)
       or (st.kind == "sweet" and tostring(st.value) .. "% Sweet" == line) then return st.id end
  end
  error("no station for " .. line)
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class ShiftSim(unittest.TestCase):
    def setUp(self):
        self.L = boba(); self.L.execute(SIM)

    def test_coop_shift_with_two_bots(self):
        out = self.L.execute("""
            local s = Sh.new(1, rng, rand) ; Sh.join(s, "A") ; Sh.join(s, "B")
            local plan, claimed, ends, spawns, maxQ, peeks = {}, {}, 0, 0, 0, 0
            local t = 0
            while t < 200 do
              local ev = Sh.tick(s, 0.5) ; t = t + 0.5
              for _, e in ipairs(ev) do if e.kind == "end" then ends = ends + 1 elseif e.kind == "spawn" then spawns = spawns + 1 end end
              if #s.queue > maxQ then maxQ = #s.queue end
              if not s.running then break end
              for _, who in ipairs({"A", "B"}) do
                local p = plan[who]
                if p and not p.done then
                  if p.i <= #p.st then assert(Sh.use(s, who, p.st[p.i])) ; p.i = p.i + 1   -- one station per half second
                  else local res = Sh.serve(s, who) ; assert(res and res.perfect, "bot drink not perfect") ; p.done = true ; claimed[p.id] = nil end
                else
                  for _, tk in ipairs(Sh.tickets(s)) do
                    if not claimed[tk.id] then
                      if not tk.lines then Sh.peek(s, who) ; peeks = peeks + 1 ; break end
                      local st = {"Cup"} ; for _, ln in ipairs(tk.lines) do table.insert(st, stationFor(ln)) end ; table.insert(st, "Sealer")
                      plan[who] = {id = tk.id, st = st, i = 1, done = false} ; claimed[tk.id] = who ; break
                    end
                  end
                end
              end
            end
            local sum = Sh.summary(s)
            return ends, s.running, sum.served, sum.perfect, sum.level, sum.stars, sum.bonusStars, sum.score, s.walkouts, maxQ, spawns, peeks, sum.bestCombo""")
        ends, running, served, perfect, lvl, stars, bonus, score, walk, maxQ, spawns, peeks, best = out
        self.assertEqual(ends, 1); self.assertFalse(running)
        self.assertGreaterEqual(served, 12); self.assertEqual(perfect, served)
        self.assertGreaterEqual(lvl, 2)  # perfect serves level the shift up
        self.assertEqual(bonus, score // 100); self.assertGreaterEqual(stars, perfect + bonus)
        self.assertLessEqual(maxQ, 10); self.assertGreater(spawns, served // 2)
        self.assertGreater(best, 1)

    def test_idle_cafe_walkouts(self):
        out = self.L.execute("""
            local s = Sh.new(3, rng, rand) ; Sh.join(s, "A") ; local walk, maxQ = 0, 0
            for i = 1, 400 do
              for _, e in ipairs(Sh.tick(s, 0.5)) do if e.kind == "walkout" then walk = walk + 1 end end
              if #s.queue > maxQ then maxQ = #s.queue end
            end
            return walk, s.score, maxQ, Sh.diff(s).maxQueue, s.running""")
        walk, score, maxQ, cap, running = out
        self.assertGreater(walk, 3); self.assertEqual(score, 0); self.assertLessEqual(maxQ, cap); self.assertFalse(running)

    def test_tickets_hide_and_peek_costs_the_combo(self):
        out = self.L.execute("""
            local s = Sh.new(4, rng, rand) ; Sh.join(s, "A")
            Sh.tick(s, Sh.FIRST_CUSTOMER + 0.01)
            local t1 = Sh.tickets(s)[1] ; local shown = t1.lines ~= nil ; local mem = Sh.diff(s).memorise
            Sh.tick(s, mem + 0.1) ; local hidden = Sh.tickets(s)[1].lines == nil
            s.combo = 4 ; local ok, msg = Sh.peek(s, "A")
            return shown, hidden, ok, s.combo, Sh.tickets(s)[1].lines ~= nil, msg, mem, Sh.diff(s).memorise""")
        shown, hidden, ok, combo, again, msg, mem4, _ = out
        self.assertTrue(shown); self.assertTrue(hidden); self.assertTrue(ok); self.assertEqual(combo, 0); self.assertTrue(again); self.assertIn("x4", msg)
        m1, m10 = self.L.execute("return BOBA.Difficulty.forLevel(1, 1).memorise, BOBA.Difficulty.forLevel(10, 1).memorise")
        self.assertGreater(m1, mem4); self.assertGreater(mem4, m10); self.assertGreaterEqual(m10, 4)  # harder levels: less time to read

    def test_worker_rules(self):
        out = self.L.execute("""
            local s = Sh.new(1, rng, rand) ; local r = {}
            local ok, m = Sh.use(s, "A", "Cup") ; r[#r+1] = tostring(ok)          -- not clocked in
            Sh.join(s, "A") ; Sh.join(s, "A") ; r[#r+1] = tostring(s.nWorkers)   -- joining twice counts once
            ok, m = Sh.use(s, "A", "Tea_Taro") ; r[#r+1] = m                     -- no cup
            Sh.use(s, "A", "Cup") ; Sh.use(s, "A", "Tea_Taro")
            local res, m2 = Sh.serve(s, "A") ; r[#r+1] = m2                      -- not sealed
            Sh.use(s, "A", "Sealer") ; res, m2 = Sh.serve(s, "A") ; r[#r+1] = m2 -- nobody waiting
            Sh.bin(s, "A") ; r[#r+1] = tostring(s.workers.A.drink == nil)
            local i1 = Sh.diff(s).spawnInterval ; Sh.join(s, "B") ; r[#r+1] = tostring(Sh.diff(s).spawnInterval < i1)
            Sh.leave(s, "B") ; r[#r+1] = tostring(s.nWorkers)
            return table.concat(r, "|")""")
        self.assertEqual(out.split("|"), ["false", "1", "Grab a cup first!", "Seal the cup first!", "No one is waiting yet", "true", "true", "1"])

    def test_serve_goes_to_the_matching_counter_customer(self):
        out = self.L.execute("""
            local s = Sh.new(1, rng, rand) ; Sh.join(s, "A")
            local D = BOBA.Difficulty.forLevel(1, 1)
            for i = 1, 3 do table.insert(s.queue, {order = BOBA.Orders.generate(1, function(n) return ((i - 1) % n) + 1 end, D, 100 + i, false), waited = 0, shown = 5}) end
            local target = s.queue[2].order
            for _, st in ipairs({"Cup", "Tea_" .. (target.tea == "Taro" and "Taro" or "Strawberry"), "Milk_Whole", "Top_Pearls", "Sealer"}) do Sh.use(s, "A", st) end
            local res = Sh.serve(s, "A") ; return res.id, res.perfect, #s.queue""")
        self.assertEqual(out[0], 102); self.assertTrue(out[1]); self.assertEqual(out[2], 2)

    def test_drink_lines(self):
        out = self.L.execute("""
            local d = BOBA.Orders.newDrink() ; for _, st in ipairs({"Cup", "Tea_Mango", "Top_Stars", "Ice_Less", "Sweet_50", "Sealer"}) do BOBA.Orders.apply(d, st) end
            return table.concat(Sh.drinkLines(d), "|")""")
        self.assertEqual(out, "Cup|Mango Tea|Star Sprinkles|Less Ice|50% Sweet|Sealed")


if __name__ == "__main__":
    unittest.main()
