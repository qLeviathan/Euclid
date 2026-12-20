from experiments.unified_live_language import run

def test_reference_to_device_protocol_parity(tmp_path):
    out=run('data/alice_sample.txt','Alice ',max_new=8,max_context=8,width=256,base=24,audit=tmp_path/'trace.ndjson')
    assert out['ok']
    assert out['parity_failures']==0
    assert out['device_audit_ok']
