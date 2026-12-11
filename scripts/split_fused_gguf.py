"""Make a phone-compatible copy of our GGUF: split the two fused Qwen3.5 tensors back into their halves.

Why: the llama.cpp b12843 converter writes, per linear-attention layer, `attn_qkv_gate` = [attn_qkv | attn_gate]
and `ssm_beta_alpha` = [ssm_beta | ssm_alpha] (torch.cat on dim 0, i.e. output rows; see conversion/qwen.py
`_SHARED_INPUT_MERGES`). Older llama.cpp builds (e.g. b12292 in PocketPal 1.25.1) expect the separate tensors and fail
with "tensor 'blk.0.ssm_beta.weight' not found". In GGUF every quantized row (Q4_K / Q6_K) is stored on its own, so
splitting along rows is a byte-exact copy: no weight changes, no re-quantization. All metadata is copied unchanged.

  .venv-app/Scripts/python -s scripts/split_fused_gguf.py models/aushadhi-r1-qwen2pre-Q4_K_M.gguf \
      models/aushadhi-r1-qwen2pre-split-Q4_K_M.gguf
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "llama.cpp-b12843", "gguf-py"))
import gguf  # noqa: E402

# fused name -> (first half name, second half name); first half size = rows of the first part
SPLITS = {"attn_qkv_gate": ("attn_qkv", "attn_gate"), "ssm_beta_alpha": ("ssm_beta", "ssm_alpha")}


def first_rows(fused, hp):
    if fused == "attn_qkv_gate":  # q, k (n_k_heads * d_k each) + v (n_v_heads * d_v); gate = n_v_heads * d_v
        return 2 * hp["ssm.group_count"] * hp["ssm.state_size"] + hp["ssm.inner_size"]
    if fused == "ssm_beta_alpha":  # one beta and one alpha per v head
        return hp["ssm.time_step_rank"]
    raise KeyError(fused)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    a = ap.parse_args()
    r = gguf.GGUFReader(a.src)
    arch = r.fields["general.architecture"].contents()
    hp = {k[len(arch) + 1:]: r.fields[k].contents() for k in r.fields if k.startswith(arch + ".")}
    w = gguf.GGUFWriter(a.dst, arch=arch, endianess=r.endianess)
    for f in r.fields.values():
        if f.name == gguf.Keys.General.ARCHITECTURE or f.name.startswith("GGUF."):
            continue
        vt = f.types[0]
        st = f.types[-1] if vt == gguf.GGUFValueType.ARRAY else None
        w.add_key_value(f.name, f.contents(), vt, sub_type=st)

    out = []  # (name, data array, tensor type)
    n_split = 0
    for t in r.tensors:
        parts = t.name.split(".")  # blk.N.<name>.weight
        if len(parts) == 4 and parts[0] == "blk" and parts[2] in SPLITS:
            k = first_rows(parts[2], hp)
            rows = t.data.shape[0]
            assert 0 < k < rows, (t.name, k, rows)
            a_name, b_name = SPLITS[parts[2]]
            out.append((f"blk.{parts[1]}.{a_name}.weight", t.data[:k], t.tensor_type))
            out.append((f"blk.{parts[1]}.{b_name}.weight", t.data[k:], t.tensor_type))
            n_split += 1
        else:
            out.append((t.name, t.data, t.tensor_type))
    for name, d, tt in out:
        w.add_tensor_info(name, d.shape, d.dtype, d.nbytes, tt)
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_ti_data_to_file()
    for _, d, _ in out:
        w.write_tensor_data(d, tensor_endianess=r.endianess)
    w.close()
    print(f"split {n_split} fused tensors; {len(r.tensors)} -> {len(out)} tensors -> {a.dst}")


if __name__ == "__main__":
    main()
