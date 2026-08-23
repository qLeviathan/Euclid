from caslo_live.canonicalizer import Canonicalizer
from caslo_live.trace_replay import verify_trace_events

def test_trace_replay_exact():
    c=Canonicalizer(); events=[]
    for ps in ([4,7],[5],[4,6,9],[7,10,12]): events.extend(c.inject_positions(list(ps)).events)
    result=verify_trace_events([e.to_dict() for e in events])
    assert result['ok'], result['errors']
    assert result['final_state']==c.snapshot()
