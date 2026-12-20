#!/usr/bin/env python3
from __future__ import annotations
import argparse, json
from pathlib import Path

from caslo_lm.corpus.shards import load_manifest
from caslo_lm.qa import CASLOQuestionAnswerer


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--manifest',default='data/qa_available_manifest.json')
    ap.add_argument('--no-physical',action='store_true')
    ap.add_argument('--top-k',type=int,default=5)
    a=ap.parse_args()
    root=Path(__file__).resolve().parents[1]
    records=load_manifest(root/a.manifest)
    qa=CASLOQuestionAnswerer(records)
    print(json.dumps({'ready':True,'corpus':qa.stats()},indent=2))
    print('Ask a question. Enter :quit to exit; :sources to show shard IDs.')
    while True:
        try: q=input('caslo> ').strip()
        except EOFError: break
        if not q: continue
        if q in {':quit',':q','quit','exit'}: break
        if q==':sources':
            print('\n'.join(qa.stats()['shard_ids'])); continue
        r=qa.ask(q,top_k=a.top_k,physicalize=not a.no_physical)
        print(r.answer)
        if r.evidence:
            print('evidence:')
            for e in r.evidence[:3]:
                print(f'  [{e.rank}] {e.template_id} / {e.kind} score={e.score} shard={e.shard_id}')
                print(f'      {e.text[:220].replace(chr(10)," ")}')
        print(f'supported={r.supported} reason={r.reason}')

if __name__=='__main__': main()
