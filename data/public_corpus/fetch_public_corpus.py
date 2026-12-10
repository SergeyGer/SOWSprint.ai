#!/usr/bin/env python3
"""Acquire source files for local review; never automatically publish or index."""
import argparse, datetime, hashlib, json, pathlib, shutil, sys, urllib.request, zipfile
HERE=pathlib.Path(__file__).resolve().parent
MANIFEST=json.loads((HERE/'manifest.json').read_text(encoding='utf-8'))
MAX_BYTES=256*1024*1024

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()

def validate(path, suffix):
    with path.open('rb') as f: head=f.read(4096)
    if not head: raise ValueError('empty response')
    if suffix=='.docx':
        with zipfile.ZipFile(path) as z:
            if 'word/document.xml' not in z.namelist(): raise ValueError('not a DOCX')
    elif suffix=='.pdf' and not head.startswith(b'%PDF-'): raise ValueError('not a PDF')
    elif suffix=='.json':
        data=json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data,dict) or not isinstance(data.get('data'),list) or not data['data']: raise ValueError('unexpected CUAD schema')
    elif suffix=='.html' and b'<html' not in head.lower() and b'<!doctype html' not in head.lower(): raise ValueError('not HTML')

def run():
    p=argparse.ArgumentParser(); a=p.add_mutually_exclusive_group(required=True)
    a.add_argument('--list',action='store_true'); a.add_argument('--fetch',action='store_true'); a.add_argument('--verify',action='store_true')
    p.add_argument('--out',type=pathlib.Path,default=HERE/'raw_review'); args=p.parse_args()
    if args.list:
        for s in MANIFEST['sources']: print(s['id'],s['title'],s['download_url'])
        return 0
    out=args.out.resolve(); out.mkdir(parents=True,exist_ok=True); report=out/'download_report.json'
    if args.verify:
        previous={r['id']:r for r in json.loads(report.read_text())['results']} if report.exists() else {}
        errors=0
        for s in MANIFEST['sources']:
            f=out/s['path']; r=previous.get(s['id'],{})
            try:
                if r.get('state')!='DOWNLOADED': raise ValueError('not downloaded')
                if digest(f)!=r['sha256']: raise ValueError('hash differs from report')
                if s.get('expected_sha256') and digest(f)!=s['expected_sha256']: raise ValueError('publisher hash mismatch')
                validate(f,f.suffix.lower()); print('OK',s['id'])
            except Exception as e: errors+=1; print('FAIL',s['id'],e,file=sys.stderr)
        return int(errors>0)
    if report.exists() or any((out/s['path']).exists() for s in MANIFEST['sources']):
        print('Existing acquisition detected; use a new --out folder to preserve snapshots.',file=sys.stderr); return 2
    results=[]
    for s in MANIFEST['sources']:
        f=out/s['path']; f.parent.mkdir(parents=True,exist_ok=True); tmp=f.with_name(f.name+'.part')
        r={'id':s['id'],'path':s['path'],'source_url':s['source_url'],'download_url':s['download_url'],'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'state':'FAILED'}
        try:
            req=urllib.request.Request(s['download_url'],headers={'User-Agent':'SOWSprint-corpus-research/1.0'})
            with urllib.request.urlopen(req,timeout=60) as response, tmp.open('wb') as dest:
                r['final_url']=response.geturl(); total=0
                while True:
                    chunk=response.read(1024*1024)
                    if not chunk: break
                    total+=len(chunk)
                    if total>MAX_BYTES: raise ValueError('download limit exceeded')
                    dest.write(chunk)
            validate(tmp,f.suffix.lower()); sha=digest(tmp)
            if s.get('expected_sha256') and sha!=s['expected_sha256']: raise ValueError('publisher hash mismatch: '+sha)
            tmp.replace(f); r.update(state='DOWNLOADED',bytes=total,sha256=sha,license_review='PENDING')
        except Exception as e: r['error']=str(e); tmp.unlink(missing_ok=True)
        results.append(r); print(r['state'],s['id'])
    report.write_text(json.dumps({'results':results},indent=2),encoding='utf-8')
    return int(any(r['state']!='DOWNLOADED' for r in results))
if __name__=='__main__': sys.exit(run())
