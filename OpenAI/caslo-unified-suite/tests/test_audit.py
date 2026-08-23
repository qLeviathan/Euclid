from caslo_live.audit import AuditWriter, verify_audit
from caslo_live.events import TraceEvent, Rule

def test_chain_detects_edit(tmp_path):
    p=tmp_path/'a.ndjson'; w=AuditWriter(p)
    for i in range(3): w.write(TraceEvent(i,1,i,Rule.INJECT,i,0,1,0,0,1,i))
    w.close(); assert verify_audit(p)[0]
    s=p.read_text(); p.write_text(s.replace('"cycle":1','"cycle":9',1))
    assert not verify_audit(p)[0]

def test_new_capture_restarts_chain_cleanly(tmp_path):
    p=tmp_path/'repeat.ndjson'
    w=AuditWriter(p); w.write(TraceEvent(0,1,0,Rule.INJECT,0,0,1,0,0,1,1)); w.close()
    w=AuditWriter(p); w.write(TraceEvent(0,2,0,Rule.INJECT,1,0,1,0,0,1,2)); w.close()
    ok,count,err=verify_audit(p)
    assert ok and count==1 and err is None
