from pathlib import Path

from caslo_lm.corpus.natural import ExactLexicalTokenizer, prepare_document
from caslo_lm.memory.natural_hierarchy import NaturalHierarchyMemory
from caslo_lm.memory.compact_ngram import CompactNGramMemory
from caslo_lm.generation.natural_model import NaturalHierarchicalCASLOModel


def test_exact_lexical_roundtrip_and_hierarchy_recall():
    text = "Alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu.\n\nSecond paragraph is here."
    filler = "Unrelated prose moves through the machine. Another sentence follows."
    tok = ExactLexicalTokenizer().fit([text, filler]).freeze()
    assert tok.decode(tok.encode(text)) == text
    source = prepare_document("src", "source", text, tok)
    fd = prepare_document("fill", "fill", filler, tok)
    h = NaturalHierarchyMemory(tok, anchor_len=8)
    h.observe_document(source)
    for _ in range(20):
        h.observe_document(fd)
    para = next(n for n in h.nodes.values() if n.kind == "paragraph" and n.template_id == "src")
    seq = h.record_tokens(para.node_id)
    lookup = h.lookup_anchor(seq[:8], prefer=("paragraph",))
    assert lookup.found
    assert lookup.node_id == para.node_id
    assert lookup.distance and lookup.distance > len(seq)


def test_natural_model_hierarchy_beats_local_control():
    source_text = "Alice was beginning to get very tired of sitting by her sister on the bank, and of having nothing to do."
    filler = "Hardware scheduling exposes physical work. Structural memory retrieves context."
    tok = ExactLexicalTokenizer().fit([source_text, filler]).freeze()
    src = prepare_document("alice", "Alice", source_text, tok)
    fd = prepare_document("fill", "Filler", filler, tok)
    h = NaturalHierarchyMemory(tok, anchor_len=15)
    local = CompactNGramMemory(3)
    local.observe(fd.token_ids)
    m = NaturalHierarchicalCASLOModel(tok, h, local, width=256, temporal_base=12)
    m.observe_document(src)
    for _ in range(30):
        m.observe_document(fd)
    para = next(n for n in h.nodes.values() if n.kind == "paragraph" and n.template_id == "alice")
    seq = h.record_tokens(para.node_id)
    prompt = tok.decode(seq[:15])
    ids = m.append_prompt(prompt)
    lk = m.activate_recall(ids, prefer=("paragraph",))
    assert lk.found
    expected = seq[15]
    got, rec = m.generate_step(capture_cascades=True)
    assert got == expected
    assert rec["retrieval"]["hierarchy_followed"] is True
    assert rec["winner"]["source"] == "hierarchy"
    assert rec["cascade_candidates"]
