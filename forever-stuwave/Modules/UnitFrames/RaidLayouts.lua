-- Forever STUwave: Raid layouts (group 10 of the unit frame options)
-- How the raid grid is arranged. RaidFrames.lua draws and seats the cells; this file only answers where each one goes, as
-- plain numbers, so it holds no frame and reads nothing secret (roles and names arrive as plain strings from the roster).
--   raid.arrange   "columns" (today: one column per group), "grid" (today: rows of Frames per row, Sort by order),
--                  "lanes" (tanks, healers and damage each on their own rows, a label to the left of each lane),
--                  "strip" (names with a 2 px health line, Frames per row to a row)
--   raid.perRow    Frames per row, grid, lanes and strip
--   raid.sort      group, role, class, name (lanes sort inside each lane; Role there is the lane itself, so it reads as group)
--   raid.meFirst   false (today) or true: the player's own cell is first in its column or row order
-- Seats are set before combat, as the raid grid does today: role is plain roster data, so lanes rebuild when a role changes
-- out of combat, and a member who joins in combat lands in the parked cells to the right.

local _, FS = ...

local Config = FS.Config

local Layouts = {}
FS.RaidLayouts = Layouts

Layouts.ARRANGE = {
    { "columns", "Columns" }, { "grid", "Grid" }, { "lanes", "Lanes" }, { "strip", "Strip" },
}
Layouts.LANES = {
    { role = "TANK", label = "TANKS" }, { role = "HEALER", label = "HEAL" }, { role = "DAMAGER", label = "DAMAGE" },
}
Layouts.LABEL_W = 40   -- design px of the lane labels' column

Config.RegisterDefault("raid.meFirst", false)

function Layouts.Arrange()
    local mode = Config.Get("raid.arrange")
    for _, item in ipairs(Layouts.ARRANGE) do
        if item[1] == mode then return mode end
    end
    return "columns"
end

-- True for the arrangements that use Frames per row (everything but the group columns).
function Layouts.UsesPerRow(mode)
    mode = mode or Layouts.Arrange()
    return mode ~= "columns"
end

-- `list` (member indexes) with `own` moved to the front; the same table when nothing moves.
function Layouts.OwnFirst(list, own)
    if not own or list[1] == own then return list end
    local at
    for k, index in ipairs(list) do
        if index == own then at = k; break end
    end
    if not at then return list end
    local out = { own }
    for k, index in ipairs(list) do
        if k ~= at then out[#out + 1] = index end
    end
    return out
end

function Layouts.MeFirst()
    return Config.Get("raid.meFirst") == true
end

-- Which lane a role is in: damage takes everything that is not a tank or a healer (no role assigned too).
local function LaneOf(role)
    for k, lane in ipairs(Layouts.LANES) do
        if lane.role == role then return k end
    end
    return #Layouts.LANES
end
Layouts.LaneOf = LaneOf

-- The seats of a plan. mode lanes or strip; `order` the member indexes in the order the Sort setting names (the own cell
-- already first when that is on); roleOf(i) the member's role string or nil; perRow the Frames per row.
-- Returns { cells = { { index, col, row } ... }, labels = { { text, row } ... }, cols, rows, labelW } with 0 based col and
-- row, `cols` the widest row and `rows` the rows in all.
function Layouts.Plan(mode, order, roleOf, perRow)
    perRow = math.max(1, math.floor(tonumber(perRow) or 5))
    local plan = { cells = {}, labels = {}, cols = 0, rows = 0, labelW = 0 }
    if mode == "lanes" then
        local lanes = {}
        for k = 1, #Layouts.LANES do lanes[k] = {} end
        for _, index in ipairs(order) do
            local lane = lanes[LaneOf(roleOf and roleOf(index) or nil)]
            lane[#lane + 1] = index
        end
        plan.labelW = Layouts.LABEL_W
        local row = 0
        for k, lane in ipairs(lanes) do
            if #lane > 0 then
                plan.labels[#plan.labels + 1] = { text = Layouts.LANES[k].label, row = row }
                for at, index in ipairs(lane) do
                    plan.cells[#plan.cells + 1] = { index = index, col = (at - 1) % perRow, row = row + math.floor((at - 1) / perRow) }
                end
                plan.cols = math.max(plan.cols, math.min(#lane, perRow))
                row = row + math.ceil(#lane / perRow)
            end
        end
        plan.rows = row
        return plan
    end
    for at, index in ipairs(order) do
        plan.cells[#plan.cells + 1] = { index = index, col = (at - 1) % perRow, row = math.floor((at - 1) / perRow) }
    end
    plan.cols = math.min(#order, perRow)
    plan.rows = math.ceil(#order / perRow)
    return plan
end
