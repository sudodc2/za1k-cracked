
-- ===================== FAKE ROBLOX / EXECUTOR SIM =====================
do
    local _rp = print
    local _re = error
    local _dbt = debug and debug.traceback
    error = function(msg, lvl)
        _rp("@@ERRFIRE|" .. tostring(lvl) .. "|" .. tostring(msg):sub(1, 60))
        if _dbt then _rp("@@TB|" .. tostring(_dbt("tb", 2)):gsub("\n", " // ")) end
        return _re(msg, lvl)
    end
end

local real_print = print
local real_concat = table.concat
local real_tostring = tostring
local function J(...) real_print(...) end

local SIMLOG = {}
local function slog(s)
    SIMLOG[#SIMLOG+1] = s
    real_print("@@SIM|" .. s)
end

-- generic RBX object: logs every access
local function mkObj(className, name)
    local self = { __cls = className, __name = name or className, __rbxtype = "Instance" }
    local children = {}
    local props = {}
    local mt
    mt = {
        __index = function(t, k)
            if k == "ClassName" then return className end
            if k == "Name" then return self.__name end
            if k == "za1k" then error("attempt to call missing method za1k", 0) end
            local v = rawget(t, "__methods") and rawget(t, "__methods")[k]
            if v then return v end
            v = props[k]
            if v ~= nil then return v end
            -- auto-method: log + return callable yielding sensible defaults
            local f = function(_, ...)
                local args = {...}
                local astr = {}
                for i, a in ipairs(args) do astr[i] = real_tostring(a) end
                slog("CALL " .. self.__name .. ":" .. k .. "(" .. real_concat(astr, ",") .. ")")
                if k == "GetService" then return SIM_GetService(args[1]) end
                if k == "FindFirstChild" or k == "WaitForChild" or k == "FindFirstChildOfClass" or k == "FindFirstChildWhichIsA" then
                    return nil
                end
                if k == "GetChildren" or k == "GetDescendants" or k == "GetPlayers" or k == "GetTagged" then
                    return {}
                end
                if k == "IsA" then return args[1] == className or args[1] == "Instance" end
                if k == "Connect" or k == "connect" then
                    return { __cls = "RBXScriptConnection", Connected = true, Disconnect = function() slog("DISCONNECT " .. self.__name .. "." .. k) end }
                end
                if k == "Wait" then return nil end
                if k == "Destroy" or k == "Remove" then return nil end
                if k == "Kick" then slog("KICK: " .. real_concat(astr, ",")) return nil end
                if k == "GetFullName" then return self.__name end
                if k == "Clone" then return mkObj(className, self.__name .. "_clone") end
                if k == "GetAttribute" then return nil end
                if k == "FireServer" or k == "InvokeServer" then slog("REMOTE " .. self.__name .. ":" .. k .. "(" .. real_concat(astr, ",") .. ")") return nil end
                return nil
            end
            return f
        end,
        __newindex = function(t, k, v)
            props[k] = v
            slog("SET " .. self.__name .. "." .. k .. " = " .. real_tostring(v))
        end,
        __tostring = function() return self.__name end,
        __concat = function(a, b) return real_tostring(a) .. real_tostring(b) end,
        __eq = function(a, b) return rawequal(a, b) end,
        __len = function() return 0 end,
    }
    return setmetatable(self, mt)
end

local services = {}
local function realGUID(wrap)
    local h = "0123456789ABCDEF"
    local parts = {8,4,4,4,12}
    local out = {}
    for _, n in ipairs(parts) do
        local seg = {}
        for i = 1, n do seg[i] = h:sub(math.random(1,16), math.random(1,16)) end
        out[#out+1] = real_concat(seg)
    end
    local g = real_concat(out, "-")
    if wrap then return "{" .. g .. "}" end
    return g
end
function SIM_GetService(n)
    n = real_tostring(n)
    slog("GetService(" .. n .. ")")
    if not services[n] then
        local svc = mkObj(n, n)
        services[n] = svc
        if n == "HttpService" then
            rawset(svc, "__methods", {
                GenerateGUID = function(_, wrap) return realGUID(wrap) end,
                JSONEncode = function(_, v)
                    local function enc(x)
                        local t = type(x)
                        if t == "string" then return '"' .. x:gsub('[%z\1-\31\\"]', function(c) return string.format("\\u%04x", string.byte(c)) end) .. '"'
                        elseif t == "number" or t == "boolean" then return tostring(x)
                        elseif t == "table" then
                            local isarr = #x > 0
                            local p = {}
                            if isarr then for _, e in ipairs(x) do p[#p+1] = enc(e) end return "[" .. real_concat(p, ",") .. "]"
                            else for k, e in pairs(x) do p[#p+1] = '"' .. tostring(k) .. '":' .. enc(e) end return "{" .. real_concat(p, ",") .. "}" end
                        end
                        return "null"
                    end
                    return enc(v)
                end,
                JSONDecode = function(_, s)
                    local pos = 1
                    local function dec()
                        while s:sub(pos,pos):match("%s") do pos += 1 end
                        local c = s:sub(pos,pos)
                        if c == '"' then local e = s:find('"', pos+1, true); local r = s:sub(pos+1, e-1); pos = e+1; return r
                        elseif c == "{" then
                            pos += 1
                            local t = {}
                            while s:sub(pos,pos) ~= "}" do
                                while s:sub(pos,pos):match("[%s,]") do pos += 1 end
                                if s:sub(pos,pos) == "}" then break end
                                local e = s:find('"', pos+1, true)
                                local k = s:sub(pos+1, e-1)
                                pos = s:find(":", e, true) + 1
                                t[k] = dec()
                            end
                            pos += 1
                            return t
                        elseif c == "[" then
                            pos += 1
                            local t = {}
                            while s:sub(pos,pos) ~= "]" do
                                while s:sub(pos,pos):match("[%s,]") do pos += 1 end
                                if s:sub(pos,pos) == "]" then break end
                                t[#t+1] = dec()
                            end
                            pos += 1
                            return t
                        else
                            local e = s:find("[,}%]]", pos)
                            local tok = s:sub(pos, e and e-1 or #s)
                            pos = e or #s + 1
                            local num = tonumber(tok)
                            if num then return num end
                            if tok == "true" then return true elseif tok == "false" then return false end
                            return nil
                        end
                    end
                    return dec()
                end,
            })
        end
    end
    return services[n]
end

game = mkObj("DataModel", "game")
workspace = mkObj("Workspace", "Workspace")
script = mkObj("Script", "script")
shared = {}
getgenv = function() return _G end
getrenv = function() return _G end
gethui = function() return mkObj("Folder", "gethui") end
getsenv = function() return {} end
gettenv = function() return {} end
getcallingscript = function() return script end
getscriptclosure = function() return function() end end
checkcaller = function() return true end
getidentity = function() return 8 end
setidentity = function() end
identifyexecutor = function() return "DevinSim", "1.0" end
getexecutorname = function() return "DevinSim" end
hookmetamethod = function(o, m, f) return f end
hookfunction = function(f, r) return f end
isfunctionhooked = function() return false end
restorefunction = function() end
clonefunction = function(f) return f end
newcclosure = function(f) return f end
iscclosure = function() return false end
islclosure = function() return true end
sethiddenproperty = function() end
gethiddenproperty = function() return nil end
setcallbackmember = function() end
getcallbackmember = function() return nil end
getcustomasset = function(x) return x end
setreadonly = function() end
isreadonly = function() return false end
make_writeable = function() end
makewriteable = function() end
isfile = function() return false end
readfile = function() return "" end
writefile = function() end
listfiles = function() return {} end
loadstring = loadstring
http_get = function(u) slog("HTTP_GET " .. real_tostring(u)) return "" end
httpget = http_get
request = function(o) slog("HTTP_REQUEST " .. real_tostring(o and o.Url)) return {StatusCode=200, Body=""} end
syn = { request = request }
spawn = function(f) return f() end
delay = function(_, f) return f() end
wait = function() return 0 end
queue_on_teleport = function() end

-- typeof: honest answers for sim objects
local real_typeof = typeof
typeof = function(v)
    if type(v) == "table" and rawget(v, "__rbxtype") then return rawget(v, "__rbxtype") end
    if real_typeof then return real_typeof(v) end
    return type(v)
end

-- Vector3 with real Magnitude
Vector3 = {}
Vector3.__index = Vector3
Vector3.new = function(x, y, z)
    return setmetatable({ X = x or 0, Y = y or 0, Z = z or 0, __rbxtype = "Vector3",
        Magnitude = math.sqrt((x or 0)^2 + (y or 0)^2 + (z or 0)^2) }, Vector3)
end
Vector3.zero = Vector3.new(0,0,0)
Vector3.one = Vector3.new(1,1,1)

CFrame = {}
CFrame.new = function(...) return setmetatable({ __rbxtype = "CFrame" }, { __index = function(t,k)
    if k == "Position" then return Vector3.new(0,0,0) end
    return function() return t end
end, __mul = function(a,b) return a end }) end
CFrame.Angles = CFrame.new

UDim2 = { new = function(...) return setmetatable({__rbxtype="UDim2"},{}) end, fromScale = function(...) return setmetatable({__rbxtype="UDim2"},{}) end, fromOffset = function(...) return setmetatable({__rbxtype="UDim2"},{}) end }
UDim = { new = function(...) return setmetatable({__rbxtype="UDim"},{}) end }
Color3 = { new = function(...) return setmetatable({__rbxtype="Color3"},{}) end, fromRGB = function(...) return setmetatable({__rbxtype="Color3"},{}) end, fromHSV = function(...) return setmetatable({__rbxtype="Color3"},{}) end }
BrickColor = { new = function(...) return setmetatable({__rbxtype="BrickColor"},{}) end, random = function() return setmetatable({__rbxtype="BrickColor"},{}) end }
NumberRange = { new = function(...) return setmetatable({__rbxtype="NumberRange"},{}) end }
NumberSequence = { new = function(...) return setmetatable({__rbxtype="NumberSequence"},{}) end }
ColorSequence = { new = function(...) return setmetatable({__rbxtype="ColorSequence"},{}) end }
Rect = { new = function(...) return setmetatable({__rbxtype="Rect"},{}) end }
Ray = { new = function(...) return setmetatable({__rbxtype="Ray"},{}) end }
TweenInfo = { new = function(...) return setmetatable({__rbxtype="TweenInfo"},{}) end }
OverlapParams = { new = function() return setmetatable({__rbxtype="OverlapParams"},{}) end }
RaycastParams = { new = function() return setmetatable({__rbxtype="RaycastParams"},{}) end }
PhysicalProperties = { new = function(...) return setmetatable({__rbxtype="PhysicalProperties"},{}) end }
Random = { new = function() return setmetatable({__rbxtype="Random"},{__index=function() return function() return math.random() end end}) end }

Enum = setmetatable({}, { __index = function(_, ename)
    return setmetatable({ __cls = "Enum" }, { __index = function(_, item)
        return function(...)
            return setmetatable({ __rbxtype = "EnumItem", __name = ename .. "." .. item }, {
                __index = function(t, k)
                    if k == "Name" then return item end
                    if k == "Value" then return 0 end
                    if k == "EnumType" then return ename end
                    return nil
                end,
                __tostring = function() return "Enum." .. ename .. "." .. item end,
                __eq = function(a,b) return rawequal(a,b) end,
            })
        end
    end })
end })

Instance = { new = function(cls, parent)
    local o = mkObj(cls, cls)
    if parent then slog("Instance.new(" .. cls .. ") parent=" .. real_tostring(parent)) end
    return o
end }

task = {
    wait = function() return 0 end,
    spawn = function(f, ...) return f(...) end,
    defer = function(f, ...) return f(...) end,
    delay = function(_, f, ...) return f(...) end,
    cancel = function() end,
    synchronize = function() end,
    desynchronize = function() end,
}

-- keep print real
slog("sim loaded")
