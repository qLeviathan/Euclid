from caslo_lm.generation.long_model import HierarchicalCASLOModel, AssociativeProtocol
from caslo_lm.memory.store import LanguageMemory


def test_hierarchical_model_generates_distant_context_value():
    protocol = AssociativeProtocol()
    m = LanguageMemory(max_context=4)
    # Give local memory a valid fallback language; hierarchical query must override it.
    m.observe([1, 2, 3, 9, 1, 2, 3, 9])
    key = (701, 733); value = 82
    def stream():
        yield protocol.fact_marker; yield key[0]; yield key[1]; yield value
        for i in range(100000):
            yield (i * 73 + 19) % 256
        yield protocol.query_marker; yield key[0]; yield key[1]
    model = HierarchicalCASLOModel(m, protocol=protocol, block_size=256, fanout=16)
    model.prime_stream(stream())
    tok, rec = model.generate_step()
    assert tok == value
    assert rec["retrieval"]["source"] == "hierarchy"
    assert rec["retrieval"]["distance"] > 99900
    assert rec["retrieval"]["found"] is True
