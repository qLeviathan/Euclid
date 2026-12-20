import time
from caslo_live.transport import SimulatedDevice
from caslo_live.runtime import HarnessRuntime

def test_end_to_end_simulated_device(tmp_path):
    d=SimulatedDevice(); d.start(); r=HarnessRuntime(d,tmp_path/'trace.ndjson')
    r.inject_token(42,32); commit=False; deadline=time.monotonic()+2
    while time.monotonic()<deadline and not commit:
        for e in r.poll_once(.05): commit |= e.rule.name=='COMMIT'
    r.close(); assert commit; assert r.stats.crc_errors==0; assert r.stats.seq_gaps==0
