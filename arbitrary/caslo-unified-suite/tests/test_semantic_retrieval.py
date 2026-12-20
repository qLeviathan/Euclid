from caslo_lm.corpus.natural import ExactLexicalTokenizer, prepare_document
from caslo_lm.memory.natural_hierarchy import NaturalHierarchyMemory
from caslo_lm.memory.semantic_retrieve import StructuralSemanticIndex


def test_semantic_paraphrase_not_exact_anchor():
    rows = [
        {
            "id": "target",
            "title": "Rover note",
            "text": "Mira Chen moved the cobalt rover through the northern tunnel. Moments later, the rover switched to reserve power.",
        },
        {
            "id": "distractor",
            "title": "Harbor note",
            "text": "Jon Vale inspected the eastern harbor crane. The maintenance team replaced a worn cable before noon.",
        },
    ]
    query = "What happened after Mira Chen took the rover through the northern tunnel?"
    tok = ExactLexicalTokenizer().fit([r["text"] for r in rows] + [query]).freeze()
    hierarchy = NaturalHierarchyMemory(tok, anchor_len=8)
    for row in rows:
        hierarchy.observe_document(prepare_document(row["id"], row["title"], row["text"], tok))

    assert not hierarchy.lookup_anchor(tok.encode(query)).found
    index = StructuralSemanticIndex(hierarchy).build()
    lookup, _ = index.retrieve(query)
    assert lookup.found
    assert hierarchy.nodes[lookup.node_id].template_id == "target"
    continuation = index.continuation_after_match(lookup)
    assert tok.decode(continuation).startswith("Moments later")
