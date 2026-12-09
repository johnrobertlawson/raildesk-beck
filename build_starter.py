"""Compile hand-edited route sections into an ordinary, portable project.
@ is a layout anchor, ~ means runs through without a depicted call; neither
coordinates nor branch joins assert that every train makes the same journey.
"""
import json, math, re, unicodedata
from pathlib import Path

ROOT=Path(__file__).parent
sources=[
 ["Regional topology","https://www.scotrail.co.uk/plan-your-journey/our-routes"],
 ["Operating timetables (May / September 2026)","https://www.scotrail.co.uk/plan-your-journey/timetables"],
 ["Ayrshire, Inverclyde and Stranraer: see Sunday Kilmarnock note","https://www.scotrail.co.uk/media/108626/download"],
 ["Edinburgh via Shotts or Carstairs: stopping patterns","https://www.scotrail.co.uk/media/86909/download"],
 ["Subway stations and connections","https://www.spt.co.uk/travel-with-spt/subway/maps-stations/"],
 ["Balgray: opening and project history","https://scotlandsrailway.com/projects/balgray-station"],
 ["December timetable changes","https://www.scotrail.co.uk/about-scotrail/news/scotrails-december-timetable-improves-connections-across-scotland"],
 ["Clyde Metro: emerging findings, City Region Cabinet, 17 Nov 2026, section 3.13","https://onlineservices.glasgow.gov.uk/councillorsandcommittees/viewSelectedDocument.asp?c=P62AFQDNUT81NTZL0G"],
 ["Design reference: February 2000 pocket map","https://foi.tfl.gov.uk/FOI-3352-2425/Pocket%20Tube%20Map%20-%20February%202000.pdf"]]
palette={'NC':('North Clyde','#1665ab'),'AR':('Argyle','#078669'),'SU':('Subway','#ee841c'),'IC':('Inverclyde','#674495'),'AC':('Ayrshire Coast','#bf3d62'),'CA':('Cathcart, Newton & Neilston','#994409'),'SW':('Barrhead & Kilmarnock','#587a20'),'EK':('East Kilbride','#05869c'),'PC':('Paisley Canal','#c83d42'),'MA':('Maryhill','#71634d'),'CU':('Cumbernauld','#935b84'),'LA':('Lanark & Shotts','#4260a3'),'EG':('Falkirk & Stirling corridors','#556472'),'WH':('West Highland','#35797b'),'CM':('Clyde Metro option','#7c638c')}
nodes={};routes=[]
def sid(s):return re.sub(r'[^a-z0-9]+','-',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()).strip('-')
def section(line,seq,status='open'):
    a=[]; skip=[]
    for token in seq.split('|'):
        name,_,xy=token.partition('@');pas=name.startswith('~');name=name.lstrip('~')
        k=sid(name);s=nodes.setdefault(k,dict(id=k,name=name,kind='auto'))
        if xy:s['x'],s['y']=map(int,xy.split(','))
        a.append(k)
        if pas:skip.append(k)
    anchors=[i for i,k in enumerate(a) if 'x' in nodes[k]]
    assert anchors and anchors[0]==0 and anchors[-1]==len(a)-1,(line,seq)
    for l,r in zip(anchors,anchors[1:]):
        p,q=nodes[a[l]],nodes[a[r]]
        for i in range(l+1,r):
            t=(i-l)/(r-l);s=nodes[a[i]]
            dx,dy=q['x']-p['x'],q['y']-p['y'];d=min(abs(dx),abs(dy));dist=t*(max(abs(dx),abs(dy))-d+math.sqrt(2)*d)
            diag=min(d,dist/math.sqrt(2));tail=max(0,dist-d*math.sqrt(2))
            s.update(x=round(p['x']+math.copysign(diag+(tail if abs(dx)>abs(dy) else 0),dx)),y=round(p['y']+math.copysign(diag+(tail if abs(dy)>abs(dx) else 0),dy)))
    routes.append(dict(line=line,stops=a,skip=skip,status=status))

section('NC','Helensburgh Central@140,130|Craigendoran|Cardross|Dalreoch@440,280')
section('NC','Balloch@465,100|Alexandria|Renton|Dalreoch')
section('NC','Dalreoch|Dumbarton Central@530,280|Dumbarton East|Bowling|Kilpatrick|Dalmuir@800,280')
section('NC','Dalmuir|Singer|Drumry|Drumchapel|Westerton@1090,280|Anniesland@1160,350|Hyndland@1160,420|Partick rail@1230,490')
section('AR','Dalmuir|Singer|Drumry|Drumchapel|Westerton|Anniesland|Hyndland|Partick rail')
section('NC','Dalmuir|Clydebank|Yoker|Garscadden|Scotstounhill|Jordanhill@1065,420|Hyndland')
section('AR','Dalmuir|Clydebank|Yoker|Garscadden|Scotstounhill|Jordanhill|Hyndland')
section('NC','Milngavie@1090,75|Hillfoot|Bearsden|Westerton')
section('AR','Milngavie|Hillfoot|Bearsden|Westerton')
section('NC','Partick rail|Charing Cross@1420,490|Queen Street low level@1580,490|High Street|Bellgrove@1810,490|Carntyne|Shettleston|Garrowhill|Easterhouse|Blairhill|Coatbridge Sunnyside|Coatdyke|Airdrie|Drumgelloch@2440,490|Edinburgh via Bathgate@2510,420')
section('NC','Bellgrove|Duke Street|Alexandra Parade|Barnhill|Springburn@1810,250')
section('MA','Anniesland|Kelvindale|Maryhill|Summerston|Gilshochill|Possilpark & Parkhouse|Ashfield@1490,185|Queen Street high level@1580,430')
section('CU','Queen Street high level|Springburn|Robroyston|Stepps|Gartcosh@2080,250|Greenfaulds|Cumbernauld@2260,250|Falkirk Grahamston and beyond@2390,120')
section('EG','Queen Street high level|Bishopbriggs@1680,175|Lenzie|Croy@1880,75|Edinburgh via Falkirk High@2150,75')
section('EG','Croy|Stirling and the north@1930,25')
section('WH','Queen Street high level|~Ashfield|~Possilpark & Parkhouse|~Gilshochill|~Summerston|~Maryhill|~Westerton|~Drumchapel|~Drumry|~Singer|Dalmuir|~Kilpatrick|~Bowling|~Dumbarton East|Dumbarton Central|Helensburgh Upper@610,165|Garelochhead@700,75|Oban and Fort William@780,75')
section('AR','Partick rail|Exhibition Centre|Anderston@1430,690|Central low level@1580,690|Argyle Street|Bridgeton|Dalmarnock|Rutherglen@1900,690')
section('AR','Rutherglen|Cambuslang|Newton@2020,810|Blantyre|Hamilton West|Hamilton Central@2170,960|Airbles@2260,870|Motherwell@2260,790')
section('AR','Hamilton Central|Chatelherault|Merryton|Larkhall@2200,1170')
section('AR','Rutherglen|Carmyle|Mount Vernon|Baillieston|Bargeddie|Kirkwood|Whifflet@2330,595|Motherwell')
section('AR','Motherwell|Whifflet|Coatbridge Central@2330,375|Greenfaulds|Cumbernauld')
section('LA','Central high level@1570,755|Cambuslang|Uddingston@2010,700|Bellshill|Motherwell')
section('LA','Motherwell|Shieldmuir|Wishaw@2370,900|Carluke|Lanark@2460,1080')
section('LA','Carluke|Carstairs@2520,980|Edinburgh via Carstairs@2590,910','limited')
section('LA','Bellshill|Holytown@2200,635|Carfin|Cleland|Hartwood|Shotts@2470,635|Edinburgh via Shotts@2520,585')
section('SU','Partick Subway@1210,510|Kelvinhall@1250,470|Hillhead@1290,430|Kelvinbridge@1360,430|St George’s Cross@1430,430|Cowcaddens@1500,430|Buchanan Street@1540,470|St Enoch@1540,620|Bridge Street@1490,670|West Street@1410,670|Shields Road@1330,670|Kinning Park@1250,670|Cessnock@1190,610|Ibrox@1190,570|Govan@1190,530|Partick Subway')
section('IC','Central high level|Cardonald|Hillington East|Hillington West|Paisley Gilmour Street@880,755|Paisley St James|Bishopton|Langbank|Woodhall|Port Glasgow@530,620|Bogston|Cartsdyke|Greenock Central|Greenock West|Fort Matilda|Gourock@95,620')
section('AC','Central high level|~Cardonald|~Hillington East|~Hillington West|Paisley Gilmour Street|Johnstone|Milliken Park|Howwood|Lochwinnoch|Glengarnock|Dalry|Kilwinning@470,1165')
section('IC','Port Glasgow|Whinhill|Drumfrochar|Branchton|Inverkip|Wemyss Bay@130,820')
section('CM','Paisley Gilmour Street|Glasgow Airport@955,680','proposal')
section('AC','Kilwinning|Stevenston|Saltcoats|Ardrossan South Beach@260,1165|Ardrossan Town|Ardrossan Harbour@105,1165')
section('AC','Ardrossan South Beach|West Kilbride|Fairlie|Largs@125,1030')
section('AC','Kilwinning|Irvine|Barassie|Troon|Prestwick International Airport|Prestwick Town|Newton-on-Ayr|Ayr@470,1460|Girvan and Stranraer@540,1530')
section('PC','Central high level|Dumbreck@1460,815|Corkerhill|Mosspark|Crookston|Hawkhead|Paisley Canal@920,815')
section('EK','Central high level|Crossmyloof@1450,875|Pollokshaws West@1380,945|Thornliebank|Giffnock|Clarkston|Busby|Thorntonhall|Hairmyres|East Kilbride@1620,1400')
section('SW','Central high level|Crossmyloof|Pollokshaws West|Kennishead|Priesthill & Darnley|Nitshill|Barrhead@1140,1185|Dunlop|Stewarton|Kilmaurs|Kilmarnock@990,1420|Dumfries and Carlisle@1080,1510')
section('SW','Kilmarnock|Troon','limited')
section('CA','Central high level|Pollokshields East@1660,845|Queens Park|Crosshill|Mount Florida@1765,950|Cathcart@1765,1060|Langside|Pollokshaws East|Shawlands|Maxwell Park|Pollokshields West@1550,845|Central high level')
section('CA','Mount Florida|Kings Park@1840,950|Croftfoot|Burnside|Kirkhill|Newton')
section('CA','Mount Florida|Muirend@1765,1140|Williamwood|Whitecraigs|Patterton|Balgray|Neilston@1910,1430')
section('CA','Langside|Muirend')

def update(key,**kw):nodes[sid(key)].update(**kw)
for n in ['Edinburgh via Carstairs','Edinburgh via Bathgate','Oban and Fort William','Edinburgh via Shotts','Edinburgh via Falkirk High','Falkirk Grahamston and beyond','Stirling and the north','Girvan and Stranraer','Dumfries and Carlisle']:update(n,kind='arrow')
for n in ['Partick rail','Partick Subway','Queen Street high level','Queen Street low level','Central high level','Central low level','Buchanan Street']:update(n,kind='ring')
for n in ['Hyndland','Dalmuir','Westerton','Anniesland','Springburn','Bellgrove','Dalreoch','Port Glasgow','Paisley Gilmour Street','Kilwinning','Ardrossan South Beach','Troon','Rutherglen','Newton','Motherwell','Bellshill','Mount Florida','Pollokshaws West','Hamilton Central','Dumbarton Central','Croy','Kilmarnock']:update(n,kind='ring')
update('Partick rail',name='Partick');update('Partick Subway',name='')
for n in ['Queen Street','Central']:
    update(n+' high level',name=n+' HL');update(n+' low level',name=n+' LL')
update('Partick Subway',x=1195,y=505)
update('Govan',x=1155,y=545);update('Ibrox',x=1155,y=590);update('Cessnock',x=1190,y=625)
update('Hillhead',x=1280,y=420);update('Kelvinhall',x=1225,y=475)
update('Buchanan Street',x=1510,y=485);update('St Enoch',x=1510,y=600)
update('St George’s Cross',label='N');update('Cowcaddens',label='S')
update('Bridge Street',x=1460,y=650);update('West Street',x=1390,y=650);update('Shields Road',x=1320,y=650);update('Kinning Park',x=1240,y=650)
update('Langside',x=1685,y=1080);update('Pollokshaws East',x=1615,y=1080);update('Shawlands',x=1550,y=1015);update('Maxwell Park',x=1530,y=955)
update('Muirend',x=1825,y=1130)
update('Carluke',kind='ring')
update('Paisley Gilmour Street',label='SE');update('Cardonald',label='N')
update('Corkerhill',x=1360,y=840,label='S');update('Mosspark',x=1250,y=840,label='S')
update('Crookston',x=1140,y=840,label='S');update('Hawkhead',x=1030,y=840,label='S');update('Paisley Canal',x=920,y=840,label='S')
update('Dumbreck',x=1460,y=840,label='N');update('Crossmyloof',label='SE')
links=[[sid(a),sid(b),t] for a,b,t in [('Partick rail','Partick Subway','internal'),('Central high level','Central low level','internal'),('Queen Street high level','Queen Street low level','internal'),('Queen Street low level','Buchanan Street','walk')]]
notes=[
 'Scope: principal suburban corridors and local termini, not a timetable. Colours are editorial families; branch-to-branch through running is not implied. Not every regional train, call or variant is shown.',
 'Balgray is open. From 13 December 2026 the 08:08 Neilston to Glasgow Central is scheduled to call there too; this is a change to one train, not a new branch.',
 'Broken line beyond Carluke: only selected Glasgow-Edinburgh trains run via Carstairs. Do not confuse this with the separate Edinburgh route via Shotts. Consult the May 2026 Shotts / Carstairs timetable.',
 'Broken line from Kilmarnock to Troon: the May 2026 coastal timetable specifies no Sunday service from Kilmarnock on this route. Trains can continue along the coast; the broken segment is not a proposed railway.',
 'From 13 December the 07:45 Edinburgh to Glasgow and 17:45 Glasgow to Edinburgh via Falkirk High are scheduled to call at Lenzie instead of two Alloa services. This changes stopping patterns, not the route geometry.',
 'Clyde Metro: Paisley Gilmour Street to Glasgow Airport is a connection examined in the Case for Investment. The dotted line represents endpoints only, not a selected alignment, intermediate stops, funding or an opening date.',
 'HL / LL = high / low level. Linked rings identify separate station groups, not measured walking distances. Shared ticks denote depicted calls by the adjacent route families, not a guarantee of platform assignment.',
 'Arrows show selected onward destinations. Long-distance trains and short-term disruption are outside scope. Use operator timetables for travel.']
project=dict(version=1,title='Strathclyde rail',subtitle='Regional service families  /  9 December 2026',stations=nodes,lines={k:dict(name=v[0],color=v[1]) for k,v in palette.items()},routes=routes,links=links,sources=sources,notes=notes)
if __name__=='__main__':
    (ROOT/'web'/'strathclyde.json').write_text(json.dumps(project,indent=2,ensure_ascii=False)+'\n')
