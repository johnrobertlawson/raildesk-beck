#!/usr/bin/env python3
"""Local Raildesk editor and portable source-file workflow. Python 3.10+."""
import argparse, csv, functools, io, json, math, sys, threading, webbrowser
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT=Path(__file__).resolve().parent
WEB=ROOT/'web'
CSV_FIELDS='station_id name lat lon x y kind label'.split()
def write_json(path,obj):
    Path(path).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def load(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def unpack(p,d):
    d=Path(d);d.mkdir(exist_ok=True,parents=True)
    with (d/'stations.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(CSV_FIELDS)
        for k,s in p['stations'].items():w.writerow([k]+[s.get(x,'') for x in CSV_FIELDS[1:]])
    rr=[]
    for r in p['routes']:
        l=p['lines'][r['line']];rr.append(' | '.join([r['line'],l['name'],l['color'],r.get('status','open')])+' : '+' > '.join(('~' if k in r.get('skip',[]) else '')+k for k in r['stops']))
    (d/'routes.txt').write_text('\n'.join(rr)+'\n',encoding='utf-8')
    (d/'links.txt').write_text(''.join(f'{a} > {b} | {t}\n' for a,b,t in p.get('links',[])),encoding='utf-8')
    write_json(d/'metadata.json',{k:v for k,v in p.items() if k not in ('stations','lines','routes','links')})
def build(d):
    import re
    d=Path(d);p=load(d/'metadata.json') if (d/'metadata.json').exists() else {}
    p.setdefault('title',d.name);p.setdefault('subtitle','Custom network  /  schematic study');p.update(version=1,stations={},lines={},routes=[],links=[])
    S=p['stations'];L=p['lines']
    if (d/'stations.csv').exists():
        with (d/'stations.csv').open(encoding='utf-8-sig',newline='') as f:
            for row in csv.DictReader(f):
                k=(row.get('station_id') or row.get('id') or '').strip()
                if not k or k in S:raise ValueError(f'Missing or duplicate station ID: {k}')
                S[k]=dict(id=k,name=row.get('name',k),kind=row.get('kind') or 'auto',label=row.get('label') or 'auto')
                for v in ['lat','lon','x','y']:
                    if row.get(v):S[k][v]=float(row[v])
    strict=bool(S)
    for raw in (d/'routes.txt').read_text(encoding='utf-8-sig').splitlines():
        if not raw.strip() or raw.lstrip().startswith('//'):continue
        h,body=raw.split(':',1);spec=[t.strip() for t in h.split('|')]
        if len(spec)==4:k,name,color,status=spec
        elif 1<=len(spec)<=3:k=name=spec[0];color=spec[1] if len(spec)>1 else '#17678a';status=spec[2] if len(spec)>2 else 'open'
        else:raise ValueError(f'Bad route header: {h}')
        if not re.fullmatch(r'#[\da-fA-F]{6}',color) or status not in ('open','limited','proposal'):raise ValueError(f'Bad colour/status: {h}')
        if k in L and L[k]!={'name':name,'color':color}:raise ValueError(f'Inconsistent family {k}')
        L[k]=dict(name=name,color=color);ids=[];skip=[]
        for tok in body.split('>'):
            tok=tok.strip();v=tok.lstrip('~').strip()
            if not v or (strict and v not in S):raise ValueError(f'Missing station: {v!r}')
            if tok.startswith('~'):skip.append(v)
            S.setdefault(v,dict(id=v,name=v,kind='auto'));ids.append(v)
        if len(ids)<2:raise ValueError('Each route needs at least two stops')
        p['routes'].append(dict(line=k,stops=ids,skip=skip,status=status))
    if not p['routes']:raise ValueError('No route sections in routes.txt')
    geo=[s for s in S.values() if 'lat' in s and 'lon' in s]
    if geo:
        lat=sum(s['lat'] for s in geo)/len(geo);lon=sum(s['lon'] for s in geo)/len(geo)
        xy=[((s['lon']-lon)*math.cos(math.radians(lat)),lat-s['lat']) for s in geo]
        sc=1200/max(.001,max(max(abs(x),abs(y))*2 for x,y in xy))
        for s,(x,y) in zip(geo,xy):
            if 'x' not in s or 'y' not in s:s.update(x=round(x*sc/5)*5,y=round(y*sc/5)*5)
    occupied={(s['x'],s['y']) for s in S.values() if 'x' in s and 'y' in s}
    for j,r in enumerate(p['routes']):
        for i,k in enumerate(r['stops']):
            s=S[k]
            if 'x' in s and 'y' in s:continue
            prev=S[r['stops'][i-1]] if i else None;x,y=(prev['x']+95,prev['y']) if prev else (90,70+j*92)
            while (x,y) in occupied:y+=65
            s.update(x=x,y=y);occupied.add((x,y))
    if (d/'links.txt').exists():
        for row in (d/'links.txt').read_text(encoding='utf-8-sig').splitlines():
            if not row.strip():continue
            pair,_,t=row.partition('|');a,b=[x.strip() for x in pair.split('>')];t=t.strip() or 'internal'
            if a==b or a not in S or b not in S or t not in ('internal','walk'):raise ValueError(f'Bad link: {row}')
            p['links'].append([a,b,t])
    if any(not all(math.isfinite(s.get(k,float('nan'))) for k in ('x','y')) for s in S.values()):raise ValueError('Missing or non-finite position; unplaced stations must be on a route.')
    return p
def server(project=None):
    class Handler(SimpleHTTPRequestHandler):
        def do_GET(self):
            if project and self.path.split('?')[0]=='/local-project.json':
                b=json.dumps(project).encode();self.send_response(200);self.send_header('Content-type','application/json');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
            else:super().do_GET()
        def log_message(self,*a):pass
    return ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(WEB)))
def main():
    a=argparse.ArgumentParser(description=__doc__);cmd=a.add_subparsers(dest='cmd',required=True)
    e=cmd.add_parser('edit');e.add_argument('project',nargs='?');e.add_argument('--no-browser',action='store_true')
    u=cmd.add_parser('unpack');u.add_argument('project');u.add_argument('folder')
    b=cmd.add_parser('build');b.add_argument('folder');b.add_argument('output')
    r=cmd.add_parser('render');r.add_argument('project');r.add_argument('output');r.add_argument('--no-proposals',action='store_true')
    args=a.parse_args()
    if args.cmd=='unpack':unpack(load(args.project),args.folder);return
    if args.cmd=='build':write_json(args.output,build(args.folder));return
    project=load(args.project) if args.project else None
    with server(project) as http:
        url=f'http://127.0.0.1:{http.server_port}/'+('?project=local' if project else '')
        if args.cmd=='edit':
            print(url,flush=True)
            if not args.no_browser:webbrowser.open_new_tab(url)
            try:http.serve_forever()
            except KeyboardInterrupt:pass
        else:
            try:from playwright.sync_api import sync_playwright
            except ImportError:sys.exit('CLI rendering only: python -m pip install playwright && python -m playwright install chromium. The editor exports PDF without this.')
            threading.Thread(target=http.serve_forever,daemon=True).start()
            with sync_playwright() as pw:
                browser=pw.chromium.launch();page=browser.new_page();page.goto(url);page.evaluate('() => window.ready')
                page.evaluate('(p)=>railAPI.set(p)',project)
                if args.no_proposals:page.locator('#proposed').uncheck()
                out=Path(args.output)
                if out.suffix.lower()=='.svg':out.write_text(page.locator('#paper').inner_html(),encoding='utf-8')
                elif out.suffix.lower()=='.pdf':out.write_bytes(bytes(page.evaluate('async()=>Array.from(new Uint8Array(await railAPI.exportPDF(false)))')))
                else:raise ValueError('Output must end in .pdf or .svg')
                browser.close()
            http.shutdown()
if __name__=='__main__':main()
