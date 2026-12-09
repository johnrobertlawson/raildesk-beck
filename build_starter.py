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
 ["Clyde Metro · emerging findings, City Region Cabinet, 17 Nov 2026, section 3.13","https://onlineservices.glasgow.gov.uk/councillorsandcommittees/viewSelectedDocument.asp?c=P62AFQDNUT81NTZL0G"],
 ["Design reference: February 2000 pocket map","https://foi.tfl.gov.uk/FOI-3352-2425/Pocket%20Tube%20Map%20-%20February%202000.pdf"]]
palette={'NC':('North Clyde','#1665ab'),'AR':('Argyle','#078669'),'SU':('Subway','#ee841c'),'IC':('Inverclyde','#674495'),'AC':('Ayrshire Coast','#bf3d62'),'CA':('Cathcart, Newton & Neilston','#994409'),'SW':('Barrhead & Kilmarnock','#587a20'),'EK':('East Kilbride','#05869c'),'PC':('Paisley Canal','#c83d42'),'MA':('Maryhill','#71634d'),'CU':('Cumbernauld','#935b84'),'LA':('Lanark & Shotts','#4260a3'),'EG':('Falkirk & Stirling corridors','#556472'),'WH':('West Highland','#35797b'),
 'XA':('Clyde Metro · airport LRT corridor','#7b5aa6'),'XR':('Clyde Metro · riverside corridor','#d2691e'),'XN':('Clyde Metro · north-east corridor','#a0522d')}
nodes={};routes=[]
def sid(s):return re.sub(r'[^a-z0-9]+','-',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()).strip('-')
def section(line,seq,status='open'):
    """Name@x,y anchors a station; +x,y is an invisible bend point; ~Name runs through without a call.
    Consecutive anchors must lie on one horizontal, vertical or 45-degree line, so every edge is straight."""
    a=[];skip=[]
    for token in seq.split('|'):
        token=token.strip()
        if token.startswith('+'):
            x,y=map(int,token[1:].split(','));k=f'bend-{x}-{y}'
            nodes.setdefault(k,dict(id=k,name='',kind='via',x=x,y=y));a.append(k);continue
        name,_,xy=token.partition('@');pas=name.startswith('~');name=name.lstrip('~')
        k=sid(name);s=nodes.setdefault(k,dict(id=k,name=name,kind='auto'))
        if xy:s['x'],s['y']=map(int,xy.split(','))
        a.append(k)
        if pas:skip.append(k)
    anchors=[i for i,k in enumerate(a) if 'x' in nodes[k]]
    assert anchors and anchors[0]==0 and anchors[-1]==len(a)-1,(line,seq)
    for l,r in zip(anchors,anchors[1:]):
        p,q=nodes[a[l]],nodes[a[r]];dx,dy=q['x']-p['x'],q['y']-p['y']
        assert dx==0 or dy==0 or abs(dx)==abs(dy),('not octilinear',line,p['id'],q['id'],dx,dy)
        for i in range(l+1,r):
            t=(i-l)/(r-l);nodes[a[i]].update(x=round(p['x']+dx*t),y=round(p['y']+dy*t))
    routes.append(dict(line=line,stops=a,skip=skip,status=status))

# North bank, west: two parallel routes Dalmuir to Hyndland, joined at Hyndland.
section('NC','Helensburgh Central@200,380|Craigendoran@280,380|+340,380|Cardross@400,380|Dalreoch@460,380')
section('NC','Balloch@460,200|Alexandria|Renton|Dalreoch')
section('NC','Dalreoch|Dumbarton Central@520,380|Dumbarton East|Bowling|Kilpatrick|Dalmuir@760,380')
for l in ('NC','AR'):
    section(l,'Dalmuir|Singer|Drumry@880,380|Drumchapel@940,380|Westerton@1000,380|Anniesland@1060,440|Hyndland@1120,500|Partick@1180,560')
    section(l,'Dalmuir|Clydebank@820,440|+880,500|Yoker@940,500|Garscadden@1000,500|Scotstounhill@1040,500|Jordanhill@1080,500|Hyndland')
    section(l,'Milngavie@1000,200|Hillfoot|Bearsden|Westerton')
section('NC','Partick|Charing Cross@1340,560|Queen Street LL@1620,560|High Street@1720,560|Bellgrove@1780,560|Carntyne@1860,560|Shettleston@1940,560|Garrowhill@2020,560|Easterhouse@2100,560|Blairhill@2200,560|Coatbridge Sunnyside@2400,560|Coatdyke@2460,560|Airdrie@2520,560|Drumgelloch@2580,560|Edinburgh via Bathgate@2680,560')
section('NC','Bellgrove|Duke Street|Alexandra Parade|Barnhill|Springburn@1780,340')
section('MA','Anniesland|Kelvindale|+1120,380|Maryhill@1200,380|Summerston|Gilshochill|Possilpark & Parkhouse|Ashfield@1440,380|+1500,380|Queen Street HL@1620,500')
section('WH','Queen Street HL|+1500,380|~Ashfield|~Possilpark & Parkhouse|~Gilshochill|~Summerston|~Maryhill|+1120,380|Westerton|~Drumchapel|~Drumry|~Singer|Dalmuir|~Kilpatrick|~Bowling|~Dumbarton East|Dumbarton Central|~Dalreoch|~Cardross|+340,380|Helensburgh Upper@280,320|+220,260|Garelochhead@220,190|Oban and Fort William@220,110')
section('CU','Queen Street HL|+1720,400|Springburn|Robroyston@1870,340|Stepps@1990,340|Gartcosh@2120,340|Greenfaulds@2340,340|Cumbernauld@2430,340|Falkirk Grahamston@2500,270')
section('EG','Queen Street HL|+1720,400|Bishopbriggs@1720,300|Lenzie@1720,230|Croy@1800,150|Edinburgh via Falkirk High@1960,150')
section('EG','Croy|Stirling and the north@1800,70')
# Argyle through the low-level tunnels, then the Lanarkshire web.
section('AR','Partick|Exhibition Centre@1270,650|Anderston@1360,740|+1420,800|Central LL@1560,800|Argyle Street@1620,800|Bridgeton@1760,800|Dalmarnock@1840,800|Rutherglen@1920,800')
section('AR','Rutherglen|+1990,870|Cambuslang@2040,870|+2120,950|Newton@2120,1150|Blantyre|Hamilton West|Hamilton Central@2120,1330|Airbles@2180,1330|+2220,1330|Motherwell@2340,1210')
section('AR','Hamilton Central|Chatelherault|Merryton|Larkhall@2120,1510')
section('AR','Rutherglen|+2000,720|Carmyle@2060,720|Mount Vernon@2120,720|Baillieston@2180,720|Bargeddie@2240,720|Kirkwood@2290,720|Whifflet@2340,720|+2340,1030|Motherwell')
section('AR','Whifflet|Coatbridge Central@2340,640|Greenfaulds')
section('LA','Central HL@1560,870|+1700,870|+1990,870|Cambuslang|Uddingston@2110,870|Bellshill@2180,870|+2340,1030|Motherwell')
section('LA','Motherwell|Shieldmuir|Wishaw|Carluke@2460,1330|Lanark@2560,1430')
section('LA','Carluke|Carstairs@2560,1330|Edinburgh via Carstairs@2660,1330','limited')
section('LA','Bellshill|Holytown@2400,870|Carfin|Cleland|Hartwood|Shotts@2640,870|Edinburgh via Shotts@2740,870')
# Subway: a soft-cornered octagon around the centre, sharing Partick's ring.
section('SU','Partick|Kelvinhall@1240,500|+1300,440|Hillhead@1360,440|Kelvinbridge@1430,440|St George’s Cross@1500,440|Cowcaddens@1600,440|+1640,440|+1680,480|Buchanan Street@1680,510|St Enoch@1680,720|+1680,920|+1640,960|Bridge Street@1500,960|West Street@1410,960|Shields Road@1320,960|Kinning Park@1220,960|+1160,960|+1120,920|Cessnock@1120,820|Ibrox@1120,740|Govan@1120,660|+1120,620|Partick')
# South-west and the coast.
for l in ('IC','AC'):
    section(l,'Central HL|'+('~' if l=='AC' else '')+'Cardonald@1050,870|'+('~' if l=='AC' else '')+'Hillington East@990,870|'+('~' if l=='AC' else '')+'Hillington West@920,870|Paisley Gilmour Street@860,870'.replace('Central HL|','Central HL|+1080,870|'))
section('IC','Paisley Gilmour Street|Paisley St James|+730,740|Bishopton@670,740|Langbank|Woodhall|Port Glasgow@480,740|Bogston|Cartsdyke|Greenock Central|Greenock West|Fort Matilda|Gourock@120,740')
section('IC','Port Glasgow|Whinhill|Drumfrochar|+360,860|Branchton|Inverkip|Wemyss Bay@140,860')
section('AC','Paisley Gilmour Street|Johnstone|Milliken Park|Howwood|Lochwinnoch|Glengarnock|Dalry|Kilwinning@480,1250')
section('AC','Kilwinning|Stevenston|Saltcoats|Ardrossan South Beach@290,1250|Ardrossan Town|Ardrossan Harbour@150,1250')
section('AC','Ardrossan South Beach|West Kilbride|Fairlie|Largs@290,1070')
section('AC','Kilwinning|Irvine|Barassie|Troon@480,1430|Prestwick International Airport|Prestwick Town|Newton-on-Ayr|Ayr@480,1670|Girvan and Stranraer@480,1750')
section('PC','Central HL|+1080,870|Dumbreck@1080,930|Corkerhill@1080,990|+1080,1050|Mosspark@1020,1050|Crookston@960,1050|Hawkhead@900,1050|Paisley Canal@840,1050')
for l in ('EK','SW'):section(l,'Central HL|+1560,1000|Crossmyloof@1500,1060|Pollokshaws West@1440,1120')
section('EK','Pollokshaws West|Thornliebank|Giffnock|Clarkston|Busby|Thorntonhall|Hairmyres|East Kilbride@1440,1600')
section('SW','Pollokshaws West|Kennishead|Priesthill & Darnley|Nitshill|Barrhead@1240,1320|Dunlop|Stewarton|Kilmaurs|Kilmarnock@1040,1520|Dumfries and Carlisle@960,1600')
section('SW','Kilmarnock|+570,1520|Troon','limited')
section('CA','Central HL|+1700,870|Pollokshields East@1750,920|+1800,970|Queens Park@1800,1030|Crosshill@1800,1090|Mount Florida@1800,1150|+1800,1290|Cathcart@1720,1290|Langside@1640,1290|+1560,1290|Pollokshaws East@1560,1230|Shawlands@1560,1170|Maxwell Park@1560,1110|Pollokshields West@1560,1050|+1560,1000|Central HL')
section('CA','Mount Florida|Kings Park@1870,1150|Croftfoot|Burnside|Kirkhill@2050,1150|Newton')
section('CA','Cathcart|Muirend@1720,1350|Williamwood|Whitecraigs|Patterton|Balgray|Neilston@1720,1660')
# Clyde Metro, SPT Option C (= STPR2 indicative network). Places, not designed stops.
section('XA','Glenburn@860,1000|Royal Alexandra Hospital@860,940|Paisley Gilmour Street|Glasgow Airport@860,790|GAIA@900,750|Renfrew Riverside@940,710|Yoker|Old Drumchapel@940,420|Drumchapel','proposal')
section('XR','Park Mains@870,640|Renfrew Riverside|Braehead@1010,710|QEUH@1070,710|Plantation@1230,710|+1470,710|Central LL','proposal')
section('XN','Kirkintilloch North@2060,110|Kirkintilloch@2060,170|Stobhill Hospital@2060,250|Barmulloch North@2060,410|Barmulloch South@2060,470','proposal')

def update(key,**kw):nodes[sid(key)].update(**kw)
for n in ['Edinburgh via Carstairs','Edinburgh via Bathgate','Oban and Fort William','Edinburgh via Shotts','Edinburgh via Falkirk High','Falkirk Grahamston','Stirling and the north','Girvan and Stranraer','Dumfries and Carlisle']:update(n,kind='arrow')
for n in ['Partick','Queen Street HL','Queen Street LL','Central HL','Central LL','Buchanan Street','Hyndland','Dalmuir','Westerton','Anniesland','Springburn','Bellgrove','Dalreoch','Port Glasgow','Paisley Gilmour Street','Kilwinning','Ardrossan South Beach','Troon','Rutherglen','Newton','Motherwell','Bellshill','Mount Florida','Pollokshaws West','Hamilton Central','Dumbarton Central','Croy','Kilmarnock','Cambuslang','Whifflet','Greenfaulds','Cathcart','Carluke','Yoker','Drumchapel','Renfrew Riverside','QEUH','Govan']:update(n,kind='ring')
for n,s in {'Helensburgh Central':'W','Craigendoran':'S','Cardross':'S','Dumbarton Central':'S','Dumbarton East':'N','Bowling':'S','Kilpatrick':'N','Dalmuir':'N','Singer':'N','Drumry':'S','Drumchapel':'N','Westerton':'NE','Clydebank':'SW','Yoker':'SW','Garscadden':'S','Scotstounhill':'N','Jordanhill':'S','Anniesland':'E','Hyndland':'NE','Partick':'W','Kelvinhall':'E','Charing Cross':'S','Exhibition Centre':'W','Anderston':'W','Queen Street LL':'SW','Queen Street HL':'SW','High Street':'N','Bellgrove':'S','Buchanan Street':'E','St Enoch':'E','Cowcaddens':'N','Hillhead':'S','Kelvinbridge':'N','St George’s Cross':'S','Bridge Street':'S','West Street':'S','Shields Road':'S','Kinning Park':'S','Cessnock':'E','Ibrox':'E','Govan':'E','Cardonald':'N','Hillington East':'S','Hillington West':'N','Paisley Gilmour Street':'SE','Central LL':'NE','Central HL':'SE','Argyle Street':'N','Bridgeton':'S','Dalmarnock':'N','Rutherglen':'SW','Maryhill':'NW','Summerston':'N','Gilshochill':'S','Possilpark & Parkhouse':'N','Ashfield':'S','Kelvindale':'E','Pollokshields East':'E','Langside':'S','Cathcart':'N','Pollokshaws East':'E','Shawlands':'E','Maxwell Park':'E','Pollokshields West':'E','Crossmyloof':'W','Pollokshaws West':'W','Dumbreck':'E','Corkerhill':'E','Mosspark':'S','Crookston':'N','Hawkhead':'S','Paisley Canal':'S','Mount Florida':'W','Queens Park':'E','Crosshill':'E','Kings Park':'S','Croftfoot':'N','Burnside':'S','Kirkhill':'N','Newton':'E','Cambuslang':'N','Uddingston':'S','Bellshill':'N','Carmyle':'S','Mount Vernon':'N','Baillieston':'S','Bargeddie':'N','Kirkwood':'S','Whifflet':'E','Coatbridge Central':'E','Greenfaulds':'N','Gartcosh':'N','Stepps':'S','Robroyston':'N','Springburn':'NW','Cumbernauld':'S','Blairhill':'N','Easterhouse':'S','Garrowhill':'N','Shettleston':'S','Carntyne':'N','Coatbridge Sunnyside':'N','Coatdyke':'S','Airdrie':'N','Drumgelloch':'S','Holytown':'N','Carfin':'S','Cleland':'N','Hartwood':'S','Shotts':'N','Motherwell':'E','Airbles':'S','Shieldmuir':'E','Wishaw':'E','Carluke':'SW','Carstairs':'N','Lanark':'E','Glasgow Airport':'E','GAIA':'E','Renfrew Riverside':'E','Park Mains':'W','Braehead':'S','QEUH':'S','Plantation':'S','Old Drumchapel':'W','Royal Alexandra Hospital':'SE','Glenburn':'E','Kilwinning':'E','Ardrossan South Beach':'S','Stevenston':'N','Saltcoats':'S','Ardrossan Town':'N','Ardrossan Harbour':'S','Troon':'E','Port Glasgow':'N','Bishopton':'N','Langbank':'S','Woodhall':'N','Bogston':'S','Cartsdyke':'N','Greenock Central':'S','Greenock West':'N','Fort Matilda':'S','Gourock':'N','Branchton':'S','Inverkip':'N','Wemyss Bay':'S','Paisley St James':'SW','Whinhill':'E','Drumfrochar':'E','Barrhead':'E','Kilmarnock':'E','Helensburgh Upper':'W','Croy':'W','Hamilton Central':'W','Garelochhead':'W'}.items():update(n,label=s)
links=[[sid(a),sid(b),t] for a,b,t in [('Central HL','Central LL','internal'),('Queen Street HL','Queen Street LL','internal'),('Queen Street LL','Buchanan Street','walk'),('QEUH','Govan','walk')]]
notes=[
 'Scope: principal suburban corridors and local termini, not a timetable. Colours are editorial families; branch-to-branch through running is not implied. Not every regional train, call or variant is shown.',
 'Balgray is open. From 13 December 2026 the 08:08 Neilston to Glasgow Central is scheduled to call there too; this is a change to one train, not a new branch.',
 'Broken line beyond Carluke: only selected Glasgow-Edinburgh trains run via Carstairs. Consult the May 2026 Shotts / Carstairs timetable.',
 'Broken line from Kilmarnock to Troon: the May 2026 coastal timetable specifies no Sunday service from Kilmarnock on this route. The broken segment is not a proposed railway.',
 'Clyde Metro (hollow lines): corridors and place names follow SPT Option C, which SPT describes as the STPR2 indicative network (Clyde Metro stakeholder engagement, Jan-Feb 2025, fig. 9). SPT states that routes and stops were not established at that stage. Hollow ticks are places to connect, not designed stations.',
 'The 17 November 2026 Cabinet paper confirms only that every network option includes a fixed LRT link between Paisley Gilmour Street and Glasgow Airport. Glenburn, Royal Alexandra Hospital, GAIA, Renfrew Riverside, Yoker and Drumchapel on that corridor are Option C places, not an approved alignment.',
 'Riverside corridor beyond QEUH and the north-east corridor south of Barmulloch are drawn only as far as the option map makes clear; city-centre alignments are not defined.',
 'HL / LL = high / low level. Linked rings identify separate station groups, not measured walking distances. Arrows show selected onward destinations. Long-distance trains and short-term disruption are outside scope. Use operator timetables for travel.']
sources.insert(-1,["Clyde Metro stakeholder engagement (SPT, 2025), Option C schematic","https://www.spt.co.uk/media/u52hrta3/clydemetro_stakeholderengagement.pdf"])
project=dict(version=1,title='Strathclyde rail',subtitle='Regional service families  /  9 December 2026',stations=nodes,lines={k:dict(name=v[0],color=v[1]) for k,v in palette.items()},routes=routes,links=links,sources=sources,notes=notes)
if __name__=='__main__':
    (ROOT/'web'/'strathclyde.json').write_text(json.dumps(project,indent=2,ensure_ascii=False)+'\n')
