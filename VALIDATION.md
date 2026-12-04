# validation proof — per layer, byte-exact

method: hooked the obfuscator's OWN runtime decode site (inside both interpreters)
so it printed the op+operands IT computed at run time, then compared against
the fully-static Python decode of the same instructions. no trust needed — his
own code is the oracle.

| layer | what was checked | result |
|---|---|---|
| stream decrypt (kz9/d6h) | deserializer header checksums + structural checksum verified by his own code at load — a single wrong byte = z5i/ux0 kill. file ran to completion | PASS — both streams byte-exact |
| proto deserialize | per-instruction FNV checksum `_pc` + final structural mix, enforced in-file | PASS — 189 protos, his checksums pass |
| instruction decode (this pipeline) | 4,608 runtime-decoded (op,A,B,C) tuples vs static decode | 4,429/4,608 byte-identical; all 179 deltas share identical op+A — the residue is za1k's OPMUTATE self-modifying instructions rewriting operand fields at runtime, which by definition differ from the serialized bytes |
| opcode map | 123/123 ops per layer solved; 100% of decoded instructions map to a real handler | PASS — zero unmapped |
| behavior | original runs to `wassup boi`x100 + `burgerrr` under lune and under the fake-Roblox sim | confirmed identical on both |

everything below the lifted-source stage is mechanical and verifiable;
the source reconstruction in 07 is labeled reconstructed logic (per honest
deobf practice) — it is not claimed to be the literal original file.
