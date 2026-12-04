#!/usr/bin/env python3
"""Verify the completion_spans.py coalescing patch on synthetic & all 360 real appsec_sft_v3 rows."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import types
from pathlib import Path

try:
    import torch  # noqa: F401
except ModuleNotFoundError:
    _torch = types.ModuleType("torch")
    _torch.Tensor = object
    _torch.set_num_threads = lambda *_args, **_kwargs: None
    sys.modules["torch"] = _torch
try:
    import transformers  # noqa: F401
except ModuleNotFoundError:
    _tf = types.ModuleType("transformers")
    _tf.PreTrainedTokenizerBase = object
    _tf.logging = types.SimpleNamespace(set_verbosity_info=lambda: None)
    sys.modules["transformers"] = _tf

sys.path.insert(0, "/home/simsies/work/persona-moe/halo-private")

SRC = Path("/home/simsies/work/persona-moe/halo-private/halo/data/completion_spans.py").read_text(encoding="utf-8")

OLD_BLOCK = """        marker_ends = filter_eos_after_responses(marker_starts, eos_positions, uppers)
        # Shift after pairing so the bounds stay anchored on marker positions.
        offset = 0 if include_marker else len(response_token_ids)
        response_starts, eos_ends = [], []
        for marker, end, upper in zip(marker_starts, marker_ends, uppers, strict=True):"""

NEW_BLOCK = """        marker_ends = filter_eos_after_responses(marker_starts, eos_positions, uppers)
        # Coalesce adjacent same-turn model blocks (e.g. <|message_model|>thinking then <|message_model|>text).
        paired = [[m, e, u] for m, e, u in zip(marker_starts, marker_ends, uppers, strict=True)]
        for k in range(len(paired) - 2, -1, -1):
            if (
                paired[k][1] == -1
                and paired[k][2] == paired[k + 1][0]
                and paired[k + 1][1] != -1
                and not any(t in (200000, 200002) for t in sequence[paired[k][0] : paired[k + 1][0]])
            ):
                paired[k][1] = paired[k + 1][1]
                paired[k][2] = paired[k + 1][2]
                del paired[k + 1]
        # Shift after pairing so the bounds stay anchored on marker positions.
        offset = 0 if include_marker else len(response_token_ids)
        response_starts, eos_ends = [], []
        for marker, end, upper in paired:"""


def _load_mod(code: str, name: str):
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as tf:
        tf.write(code)
        p = Path(tf.name)
    try:
        spec = importlib.util.spec_from_file_location(name, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod
    finally:
        p.unlink(missing_ok=True)


def main() -> int:
    assert SRC.count(OLD_BLOCK) == 1, f"Expected 1 occurrence of OLD_BLOCK, found {SRC.count(OLD_BLOCK)}"
    patched_src = SRC.replace(OLD_BLOCK, NEW_BLOCK, 1)

    orig_mod = _load_mod(SRC, "_halo_cs_orig")
    patch_mod = _load_mod(patched_src, "_halo_cs_patched")

    # Synthetic token IDs:
    # 1 = system, 2 = user (turn_opener), 3 = model, 4 = thinking, 5 = text, 6 = end_message, 7 = eos
    MODEL = [3]
    EOS = frozenset({7})
    bounds = patch_mod.SpanBounds(turn_opener=2)

    # 1. Single-turn Inkling
    seq1 = [1, 10, 11, 6, 2, 20, 21, 22, 6, 3, 4, 30, 31, 32, 6, 3, 5, 40, 41, 42, 6, 7]
    o_s1, o_e1 = orig_mod.resolve_completion_spans(seq1, MODEL, EOS, span_bounds=bounds)
    assert o_e1[0] == -1, f"Expected unpatched bug, got {(o_s1, o_e1)}"

    p_s1, p_e1 = patch_mod.resolve_completion_spans(seq1, MODEL, EOS, span_bounds=bounds)
    assert p_s1 == [9] and p_e1 == [21], f"Unexpected single-turn spans: {(p_s1, p_e1)}"

    p_s1b, p_e1b = patch_mod.resolve_completion_spans(seq1, MODEL, EOS, include_marker=False, span_bounds=bounds)
    assert p_s1b == [10] and p_e1b == [21], f"Unexpected include_marker=False spans: {(p_s1b, p_e1b)}"

    # 2. Multi-turn Inkling
    seq2 = [
        2, 20, 21, 6,
        3, 4, 30, 6, 3, 5, 40, 7,
        2, 22, 23, 6,
        3, 4, 31, 6, 3, 5, 41, 6, 7,
    ]
    p_s2, p_e2 = patch_mod.resolve_completion_spans(seq2, MODEL, EOS, span_bounds=bounds)
    assert p_s2 == [4, 16] and p_e2 == [11, 24], f"Unexpected multi-turn spans: {(p_s2, p_e2)}"

    # 3a. Abandoned model block BEFORE a user turn (with turn_opener=2 AND real Inkling 200000/200001 guard)
    seq3a = [2, 20, 6, 3, 4, 30, 6, 2, 21, 6, 3, 5, 40, 7]
    p_s3a, p_e3a = patch_mod.resolve_completion_spans(seq3a, MODEL, EOS, span_bounds=bounds)
    assert p_s3a == [3, 10] and p_e3a == [-1, 13], f"Abandoned block leaked (turn_opener=2): {(p_s3a, p_e3a)}"

    # 3b. Abandoned model block with real Inkling turn_opener=200001 (user=200000 not turn_opener!)
    seq3b = [200000, 20, 200010, 200001, 200008, 30, 200010, 200000, 21, 200010, 200001, 200004, 40, 200006]
    sb_real_like = patch_mod.SpanBounds(turn_opener=200001)
    p_s3b, p_e3b = patch_mod.resolve_completion_spans(seq3b, [200001], frozenset({200006}), span_bounds=sb_real_like)
    assert p_s3b == [3, 10] and p_e3b == [-1, 13], f"Abandoned block leaked across 200000: {(p_s3b, p_e3b)}"

    # 4. Truncated both blocks stay masked!
    seq4 = [2, 20, 6, 3, 4, 30, 6, 3, 5, 40]
    p_s4, p_e4 = patch_mod.resolve_completion_spans(seq4, MODEL, EOS, span_bounds=bounds)
    assert p_s4 == [3, 7] and p_e4 == [-1, -1], f"Truncated turn unmasked unexpectedly: {(p_s4, p_e4)}"

    # 5. Real Inkling-2-Mini tokenizer check across all 360 rows of appsec_sft_v3.jsonl + packed concat!
    from transformers import AutoTokenizer
    from halo.data.turn_markers import resolve_eos_token_ids, tokenize_response_template

    tok = AutoTokenizer.from_pretrained("/home/simsies/work/halo-inkling-guard/checkpoints/sft_ep3", trust_remote_code=True)
    real_eos = resolve_eos_token_ids(tok)
    real_resp = tokenize_response_template("<|message_model|>", tok)
    real_sb = patch_mod.resolve_span_bounds(tok, "<|message_model|>", real_eos)

    rows = [json.loads(line) for line in Path("/home/simsies/work/halo-inkling-guard/data/appsec_sft_v3.jsonl").read_text().splitlines() if line.strip()]
    total_tokens = 0
    total_unmasked = 0
    packed_seqs: list[list[int]] = []

    for i, row in enumerate(rows):
        enc = tok.apply_chat_template(row["messages"], tokenize=True)
        ids = list(enc["input_ids"]) if not isinstance(enc, list) else enc
        if i < 3:
            packed_seqs.append(ids)
        spans = patch_mod.resolve_spans_or_warn(
            ids,
            real_resp,
            real_eos,
            train_on_last_assistant_only=False,
            span_policy=patch_mod.PACKED_SPAN_POLICY,
            response_prompt_template="<|message_model|>",
            tokenizer=tok,
            row_label=f"row_{i}",
            span_bounds=real_sb,
        )
        assert spans is not None, f"Row {i} returned None spans!"
        labels = patch_mod.build_span_labels(ids, ids, spans)
        role = "prompt"
        for pos, (tok_id, lbl) in enumerate(zip(ids, labels)):
            if tok_id in (200000, 200002):
                role = "prompt"
            elif tok_id == 200001:
                role = "assistant"
            if role == "prompt":
                assert lbl == -100, f"Row {i} pos {pos}: leaked prompt token {tok_id}!"
            else:
                assert lbl == tok_id, f"Row {i} pos {pos}: failed to unmask assistant token {tok_id}!"
        total_tokens += len(ids)
        total_unmasked += sum(1 for l in labels if l != -100)

    # Check packed concatenation of first 3 rows
    packed_ids = packed_seqs[0] + packed_seqs[1] + packed_seqs[2]
    p_spans = patch_mod.resolve_spans_or_warn(
        packed_ids,
        real_resp,
        real_eos,
        train_on_last_assistant_only=False,
        span_policy=patch_mod.PACKED_SPAN_POLICY,
        response_prompt_template="<|message_model|>",
        tokenizer=tok,
        row_label="packed_3",
        span_bounds=real_sb,
    )
    assert p_spans is not None and len(p_spans[0]) == 3, f"Packed 3 rows should yield 3 spans, got {p_spans}"
    p_labels = patch_mod.build_span_labels(packed_ids, packed_ids, p_spans)
    role = "prompt"
    for pos, (tok_id, lbl) in enumerate(zip(packed_ids, p_labels)):
        if tok_id in (200000, 200002):
            role = "prompt"
        elif tok_id == 200001:
            role = "assistant"
        if role == "prompt":
            assert lbl == -100, f"Packed pos {pos}: leaked prompt token {tok_id}!"
        else:
            assert lbl == tok_id, f"Packed pos {pos}: missed assistant token {tok_id}!"

    ratio = 100.0 * total_unmasked / total_tokens
    print(f"ALL 5 COMPLETION_SPANS PATCH TESTS PASSED (360 real rows: {total_unmasked}/{total_tokens} tokens unmasked = {ratio:.2f}%).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
