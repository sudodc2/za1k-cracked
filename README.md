# za1k — fully cracked & open sourced

814KB "military grade" matryoshka VM-packer by @za1k on dc.
Every layer decoded, every instruction lifted, source reconstructed.
Go through the folders in order — that's literally the whole process start to finish.

- `01_raw/` — the file as shipped. `-- meow @za1k on dc`, we noticed you
- `02_formatted/` — stylua'd. 19k lines of pain, now readable
- `03_decrypted_streams/` — both matryoshka layers out of his custom base85→rc4-clone→diffusion→lz77 stack. keys recovered from his own runtime
- `04_proto_dumps/` — 189 function protos: 26,023 instructions + all constants decrypted. his entire program on paper
- `05_opcode_maps/` — all ~123 opcodes solved out of the flattened dispatch, both layers
- `06_lifted_source/` — every instruction lifted to readable pseudo-lua, control flow order
- `07_original_source/` — the reconstructed pre-obfuscation source. spoiler: it's a joke script
- `tools/` — the whole pipeline. point it at any za1k file, get the same output
