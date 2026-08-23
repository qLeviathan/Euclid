from caslo_live.events import TraceEvent, Rule
from caslo_live.protocol import encode_trace, FrameParser, decode_trace

def test_stream_chunks_and_crc_recovery():
    a=TraceEvent(0,1,2,Rule.SPLIT,17,2,0,18,15,3,123)
    b=TraceEvent(1,1,3,Rule.CARRY,18,1,0,20,0,2,456)
    good1=encode_trace(a); bad=bytearray(encode_trace(a)); bad[-1]^=0xFF; good2=encode_trace(b)
    stream=b'garbage'+good1+bytes(bad)+good2
    p=FrameParser(); frames=[]
    for i in range(0,len(stream),7): frames+=p.feed(stream[i:i+7])
    assert [decode_trace(x) for x in frames]==[a,b]
    assert p.crc_errors==1
