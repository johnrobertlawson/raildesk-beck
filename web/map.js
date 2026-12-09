// The same renderer runs locally, in the preview, and in the CLI via Node.
'use strict';
const esc=x=>String(x??'').replace(/[<>&"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&apos;'}[c]));
const stroke=(a,b,color,width,extra='')=>`<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="${color}" stroke-width="${width}" ${extra}/>`;
const seg=(p,q)=>{let x=q[0]-p[0],y=q[1]-p[1],d=Math.min(Math.abs(x),Math.abs(y));return [p,[p[0]+Math.sign(x)*d,p[1]+Math.sign(y)*d],q].filter((v,i,a)=>!i||v[0]!==a[i-1][0]||v[1]!==a[i-1][1])};
function makeMap(P,proposals=true){
 let S=P.stations,L=P.lines,edges=new Map,seen=new Map,calls=new Map,parts=[],marks=[],zones=[],labels=[],places=new Map,stops=Object.values(S),rr=P.routes.filter(r=>proposals||r.status!=='proposal');
 let pos=id=>[+S[id].x,+S[id].y], color=l=>/^#[0-9a-f]{6}$/i.test(L[l]?.color)?L[l].color:'#26455b';
 for(let r of rr){r.stops.forEach(id=>{if(!seen.has(id))seen.set(id,new Set);seen.get(id).add(r.line);if(!r.skip?.includes(id)){if(!calls.has(id))calls.set(id,new Set);calls.get(id).add(r.line)}});
  for(let i=1;i<r.stops.length;i++){let [a,b]=r.stops.slice(i-1,i+1);if(a===b)continue;
   if(S[a].x>S[b].x||(S[a].x===S[b].x&&S[a].y>S[b].y))[a,b]=[b,a];let key=JSON.stringify([a,b]);
   if(!edges.has(key))edges.set(key,{a,b,lines:{}}); edges.get(key).lines[r.line]=r.status||'open';}}
 let active=stops.filter(s=>seen.has(s.id));if(!active.length)throw Error('At least one route is required.');
 let minX=Math.min(...active.map(s=>s.x))-130,maxX=Math.max(...active.map(s=>s.x))+150,minY=Math.min(...active.map(s=>s.y))-45,maxY=Math.max(...active.map(s=>s.y))+55;
 let W=Math.max(840,maxX-minX),H=Math.max(420,maxY-minY),scale=Math.max(.6,Math.min(1,W/2300)),f=15*scale,w=6*scale,R=7.6*scale;
 const txt=(x,y,t,size=f,bold=false,anchor='start',fill='#142f4b')=>`<text x="${x}" y="${y}" text-anchor="${anchor}" font-family="Helvetica,Arial,sans-serif" font-size="${size}" font-weight="${bold?'bold':'normal'}" fill="${fill}">${esc(t)}</text>`;
 const ring=(x,y)=>`<circle cx="${x}" cy="${y}" r="${R}" fill="white" stroke="#151b22" stroke-width="${2.6*scale}"/>`;
 const poly=(ps,c,width,more='')=>`<polyline points="${ps.map(p=>p.join(',')).join(' ')}" fill="none" stroke="${c}" stroke-width="${width}" stroke-linejoin="round" stroke-linecap="round" ${more}/>`;
 let tracks=[];
 for(const {a,b,lines} of edges.values()){
  let ps=seg(pos(a),pos(b)); if(ps.length<2)continue;
  let keys=Object.keys(lines).sort(),ns=ps.slice(1).map((v,i)=>{let x=v[0]-ps[i][0],y=v[1]-ps[i][1],d=Math.hypot(x,y);return [-y/d,x/d]});
  keys.forEach((l,j)=>{let off=(j-(keys.length-1)/2)*(w+1.4*scale),pts=ps.map((v,i)=>{let n=ns[Math.max(0,i-1)],m=ns[Math.min(i,ns.length-1)],k=1+n[0]*m[0]+n[1]*m[1];return [v[0]+(n[0]+m[0])*off/k,v[1]+(n[1]+m[1])*off/k]});
   let status=lines[l],dash=status==='limited'?`stroke-dasharray="${w*2.7} ${w*1.35}"`:status==='proposal'?`stroke-dasharray="0.5 ${w*1.7}"`:'';
   parts.push(poly(pts,color(l),status==='proposal'?w*.65:w,dash));pts.slice(1).forEach((p,i)=>tracks.push([pts[i],p]));
   for(let [id,v,n,dir] of [[a,pts[0],ns[0],pts[1]],[b,pts.at(-1),ns.at(-1),pts.at(-2)]]){if(!places.has(id))places.set(id,[]);places.get(id).push({l,v,n,off,bundle:keys.length,dir,status})}
  });
 }
 for(let [a,b,t] of P.links||[]){if(!seen.has(a)||!seen.has(b))continue;parts.push(stroke(pos(a),pos(b),'#181d24',t==='walk'?2.4*scale:8*scale,t==='walk'?'stroke-dasharray="4 4"':''));if(t!=='walk')parts.push(stroke(pos(a),pos(b),'white',3.6*scale))}
 let key=(s)=>s.kind==='ring'?0:s.kind==='arrow'?1:2;
 for(let s of active.sort((a,b)=>key(a)-key(b))){let id=s.id,p=pos(id),[x,y]=p,pr=places.get(id)||[],ent=pr.slice().sort((a,b)=>b.bundle-a.bundle),c=calls.get(id)||new Set,linked=(P.links||[]).some(e=>e[0]===id||e[1]===id),k=linked?'ring':s.kind;
   let g='';if(k==='arrow'&&ent.length){let d=ent[0].dir,ang=Math.atan2(y-d[1],x-d[0])*180/Math.PI;g=`<path d="M -13 -8 L 0 0 L -13 8" transform="translate(${x} ${y}) rotate(${ang}) scale(${scale})" fill="none" stroke="${color(ent[0].l)}" stroke-width="4"/>`}
   else if(k==='ring'||(k==='auto'&&c.size>1&&ent[0]?.bundle<2))g=ring(x,y);
   else if(c.size&&ent.length){let ref=ent[0],bundle=ent.filter(e=>e.bundle===ref.bundle&&Math.abs(e.n[0]-ref.n[0])<.001&&Math.abs(e.n[1]-ref.n[1])<.001),byLane=new Map(bundle.map(e=>[e.off,e])),lanes=[...byLane.values()].sort((a,b)=>a.off-b.off);
    for(let i=0;i<lanes.length;i++){if(!c.has(lanes[i].l))continue;let j=i;while(j+1<lanes.length&&c.has(lanes[j+1].l))j++;
     let lo=lanes[i].off,hi=lanes[j].off;if(i===0&&j<lanes.length-1)lo-=w+4*scale;else if(j===lanes.length-1)hi+=w+4*scale;
     else{lo-=w*.35;hi+=w*.35}let n=ref.n;g+=stroke([x+n[0]*lo,y+n[1]*lo],[x+n[0]*hi,y+n[1]*hi],i===j?color(lanes[i].l):'#162f48',3.3*scale);i=j}
   }
   marks.push(`<g data-station="${esc(id)}" style="cursor:grab"><title>${esc(s.name||s.id)}</title>${g}<circle cx="${x}" cy="${y}" r="${Math.max(10,R+2)}" fill="transparent" stroke="none"/></g>`);
   zones.push([x-R-2,y-R-2,x+R+2,y+R+2]);}
 const overlap=(a,b)=>Math.max(0,Math.min(a[2],b[2])-Math.max(a[0],b[0]))*Math.max(0,Math.min(a[3],b[3])-Math.max(a[1],b[1]));
 function hitsLine(box,p,q){let t0=0,t1=1;for(let i=0;i<2;i++){let d=q[i]-p[i];if(Math.abs(d)<.01){if(p[i]<box[i]||p[i]>box[i+2])return false;continue}let a=(box[i]-p[i])/d,b=(box[i+2]-p[i])/d;t0=Math.max(t0,Math.min(a,b));t1=Math.min(t1,Math.max(a,b))}return t1>=t0}
 for(let s of active){if(!s.name)continue;let bold=s.kind==='ring'||s.kind==='arrow',sz=s.kind==='arrow'?f*.91:f,len=s.name.length;
   let rows=[s.name];if(len>=17&&s.name.includes(' ')){let words=s.name.split(' '),i=1;while(i<words.length-1&&words.slice(0,i).join(' ').length<len/2-2)i++;rows=[words.slice(0,i).join(' '),words.slice(i).join(' ')]}
   let width=Math.max(...rows.map(t=>[...t].reduce((v,c)=>v+(('ilj.,: '.includes(c))?.29:('MWm'.includes(c)?.85:.57)),0)))*sz*(bold?1.07:1),ht=sz*rows.length*1.08,x=s.x,y=s.y;
   let best=null,choice=s.label||'auto',dirs=['NE','SE','NW','SW','E','W','N','S'];
   for(let dist of [12,20,30,44].map(x=>x*scale))for(let dir of choice==='auto'?dirs:[choice]){let dx=dir.includes('E')?dist:dir.includes('W')?-dist-width:-width/2,dy=dir.includes('N')?-dist-ht:dir.includes('S')?dist:-ht/2;
    let b=[x+dx-1.6,y+dy-1.6,x+dx+width+1.6,y+dy+ht+1.6],cost=dist*1.7+dirs.indexOf(dir)*.9;
    for(let z of zones)cost+=overlap(b,z)*6;for(let [p,q] of tracks)if(hitsLine(b,p,q))cost+=380;
    if(b[0]<minX||b[1]<minY||b[2]>minX+W||b[3]>minY+H)cost+=5000;
    if(!best||cost<best.cost)best={cost,b,lx:x+dx,ly:y+dy+sz*.83};}
   zones.push(best.b);labels.push(`<g data-station="${esc(s.id)}" style="cursor:grab">${rows.map((t,i)=>txt(best.lx,best.ly+i*sz*1.08,t,sz,bold)).join('')}</g>`);}
 let activeLines=Object.keys(L).filter(l=>rr.some(r=>r.line===l));let columns=Math.min(5,Math.max(2,Math.floor(W/(300*scale)))),legendH=88*scale+Math.ceil(activeLines.length/columns)*34*scale;
 let top=112*scale,fullH=H+top+legendH+50*scale,header=txt(30*scale,50*scale,P.title,43*scale,true)+txt(32*scale,83*scale,P.subtitle||'Schematic network',19*scale);
 let ly=top+H+29*scale,legend=txt(32*scale,ly,'Key to lines',21*scale,true);
 activeLines.forEach((l,i)=>{let x=32*scale+(i%columns)*((W-60*scale)/columns),y=ly+(32+34*Math.floor(i/columns))*scale;legend+=stroke([x,y-4*scale],[x+38*scale,y-4*scale],color(l),w,rr.filter(r=>r.line===l).every(r=>r.status==='proposal')?'stroke-dasharray="1 9"':'')+txt(x+50*scale,y,L[l].name,17*scale)});
 let symbolNames=['Shared stop','Interchange','Internal transfer','Street walk','Restricted service','Proposed link','Continues off sheet'],symCols=W/scale>1800?7:4,rows=Math.ceil(symbolNames.length/symCols),foot='';fullH+=rows*34*scale;
 symbolNames.forEach((v,i)=>{let x=32*scale+(i%symCols)*(W-60*scale)/symCols,y=fullH-(rows-Math.floor(i/symCols))*32*scale-22*scale;
  let g='';if(i===0){g=stroke([0,-3],[32,-3],'#237cab',4)+stroke([0,3],[32,3],'#24866a',4)+stroke([16,-4],[16,10],'#142f4b',2.4)}
  if(i===1)g='<circle cx="16" r="6" fill="white" stroke="#151b22" stroke-width="2.4"/>';
  if(i===2||i===3){g=stroke([4,0],[28,0],'#151b22',i===2?6:2,i===3?'stroke-dasharray="3 3"':'')+(i===2?stroke([4,0],[28,0],'white',2):'')+[4,28].map(cx=>`<circle cx="${cx}" r="5" fill="white" stroke="#151b22" stroke-width="2"/>`).join('')}
  if(i===4||i===5)g=stroke([0,0],[33,0],i===4?'#17678a':'#80678a',4,i===4?'stroke-dasharray="8 4"':'stroke-dasharray="1 5" stroke-linecap="round"');
  if(i===6)g=poly([[0,0],[32,0]],'#17678a',3)+poly([[24,-6],[32,0],[24,6]],'#17678a',3);
  foot+=`<g transform="translate(${x} ${y}) scale(${scale})">${g}</g>`+txt(x+43*scale,y+5*scale,v,15*scale);});
 foot+=txt(32*scale,fullH-12*scale,'Schematic diagram  /  not to scale',13*scale);
 return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${fullH}" viewBox="0 0 ${W} ${fullH}" role="img" aria-label="${esc(P.title)}"><rect width="${W}" height="${fullH}" fill="white"/>${header}${stroke([0,top-5],[W,top-5],'#587c97',1)}<g id="drawing" transform="translate(${-minX} ${top-minY})">${parts.join('')}${marks.join('')}${labels.join('')}</g>${stroke([0,ly-24*scale],[W,ly-24*scale],'#587c97',1)}${legend}${foot}</svg>`;
}
if(typeof module!=='undefined')module.exports={makeMap};
