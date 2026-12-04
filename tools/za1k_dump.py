#!/usr/bin/env python3
"""za1k dump-harness generator.

The za1k file is patch-safe (integrity is behavioral, not a self-hash), so the
fastest full-extraction is: format the file with stylua (--syntax Luau), inject
dump prints at the deserializer return sites and after the decryptor calls,
then run once under lune (h1l==0 -> correct keys).

Steps this script automates:
  1. stylua --syntax Luau on the raw file.
  2. After each `local hdk = kz9(k6s, xew)` / `local x29 = d6h(o2i, byu)` style
     assignment, insert  print("@@LAYER<n>|"..#<var>)  and write the raw stream
     bytes to a file via a tiny writer shim (string.dump-free; we emit decimal
     bytes through print markers split in 4KB chunks).
  3. Inside each deserializer (lvx/oj9/n7/qp/r7e/cu0 families), right before the
     `return {` that builds the proto table, insert a dump block emitting:
        @@P|np=..|iv=..|ms=..|ep=..|ni=..|nk=..|npr=..|nu=..
        @@I|idx|op|a|b|c|enx   (per instruction)
        @@K|idx|str|<esc>      (per constant; strings decrypted via pcall(m6s,kv))
        @@U|flag|idx           (per upvalue)
     Field/key names differ per layer — use the slim view (replace >200-char
     strings with placeholders) to locate each deserializer's `return {` and map
     its local names first.
  4. Neutralize kills ONLY if needed: replace `error(<var>, 0)` sites with
     print to keep executing past a failed check (the 8 sites in our sample
     were at slim-lines 360,3040,5151,7231,7313,9351,14879,16941 — verify in
     your sample; positions shift per file).

Then:  lune run patched.lua > proto_out.txt 2>/dev/null
       python3 parse_protos.py proto_out.txt > protos.json

Gotchas baked into our harness (keep them):
- Do NOT hook `error` without re-adding +1 to the level, or the battery's
  position-attribution probe fails and the key gets poisoned.
- Replacing the global `string`/`table`/`buffer` tables does NOT intercept the
  obfuscator's own decoding (it uses method syntax on the frozen string
  metatable). Patch source instead.
- Keep `pcall` honest: the env battery checks error-string contents and
  debug.info/debug.traceback frame shapes.
"""
import sys

INSERT_BEFORE_RETURN = '''
local __di = (_ins or _ni or _list)
if __di then
  print(("@@P|np=%s|iv=%s|ms=%s|ep=%s|ni=%s|nk=%s"):format(
    tostring(_np), tostring(_iv), tostring(_ms), tostring(_ep),
    tostring(#__di), tostring(#(_k or {}))))
  for __j = 1, #__di do
    local __e = __di[__j]
    print("@@I|"..__j.."|"..table.concat({__e.op,__e.a,__e.b,__e.c,__e.enx},"|"))
  end
  for __j, __kv in pairs(_k or {}) do
    local __ok, __v = pcall(_dec, __kv)
    print("@@K|"..tostring(__j).."|"..(__ok and "str" or "raw").."|"..tostring(__v))
  end
end
'''

def main():
    sys.stderr.write(__doc__)
    sys.stderr.write(
        "\nThis is a recipe tool: apply the printed patch blocks at the sites "
        "described above (names vary per sample). See README.md section 3/9.\n")

if __name__ == "__main__":
    main()
