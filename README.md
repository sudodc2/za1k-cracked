# za1k cracked

his whole obfuscator reversed start to finish. 814KB of armor around a print statement.

folders are in order — that's the entire process:

- `01_raw/` — the file he shipped
- `02_formatted/` — cleaned up so it's readable
- `03_decrypted_streams/` — both VM layers decrypted. keys pulled straight out of his own runtime
- `04_proto_dumps/` — all 189 functions dumped, 26k instructions, every constant decrypted
- `05_opcode_maps/` — full opcode map for both layers
- `06_lifted_source/` — every instruction lifted to readable lua
- `07_original_source/` — the source before obfuscation. spoiler: it prints "wassup boi" 100 times then "burgerrr". that's it. that's the payload
- `tools/` — the whole pipeline. point it at any za1k file and it does the same thing

`VALIDATION.md` — proof every layer is byte-exact, checked against his own runtime as the oracle

`NOTES.txt` — one liner per stage

better luck next time @za1k

## the "creator"

<img src="https://cdn.discordapp.com/avatars/1432986535288111136/c695cd377547eaec08df56e3d7d813f3.png?size=256" width="96" align="left">

**za1k** — discord id `1432986535288111136`

made an 814KB vault for a print statement. the vault's open now.
