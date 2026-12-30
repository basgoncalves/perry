/* Perry Whiteboard -> PowerPoint. Writes the .pptx itself: no library, works offline.
   PerryPptx.build(deck) -> Promise<Blob>
   deck = {name, bg:'#rrggbb', dark:bool, lstyle, slides:[{kind,x,y,w,h,images,strokes,edges,nodes}]}  (board coordinates, back to front) */
window.PerryPptx=(()=>{
'use strict';
const CX=12192000,CY=6858000,PT=12700;
const esc=s=>String(s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/g,'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const X='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n';
const NS='xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"';
const RT='http://schemas.openxmlformats.org/officeDocument/2006/relationships/';
const rels=a=>X+'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+a.map(([id,t,g])=>`<Relationship Id="${id}" Type="${t.includes('://')?t:RT+t}" Target="${g}"/>`).join('')+'</Relationships>';
const hex=c=>{c=String(c||'').replace('#','');if(c.length===3)c=[...c].map(q=>q+q).join('');return/^[0-9a-f]{6}$/i.test(c)?c.toUpperCase():'808080'};
const fill=(c,a)=>`<a:solidFill><a:srgbClr val="${hex(c)}">${a==null?'':`<a:alpha val="${Math.round(a*1000)*100}"/>`}</a:srgbClr></a:solidFill>`;
const I=Math.round;

/* ---- zip ---- */
const CRC=(()=>{const t=new Uint32Array(256);for(let n=0;n<256;n++){let c=n;for(let k=0;k<8;k++)c=c&1?0xEDB88320^(c>>>1):c>>>1;t[n]=c>>>0}return t})();
function crc(b){let c=~0;for(let i=0;i<b.length;i++)c=CRC[(c^b[i])&255]^(c>>>8);return~c>>>0}
async function deflate(b){if(typeof CompressionStream==='undefined')return null;try{return new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new CompressionStream('deflate-raw'))).arrayBuffer())}catch(e){return null}}
async function zip(files){const out=[],dir=[];let off=0;
  for(const [name,data] of files){const nb=new TextEncoder().encode(name),raw=typeof data==='string'?new TextEncoder().encode(data):data,z=typeof data==='string'?await deflate(raw):null,body=z&&z.length<raw.length?z:raw,m=body===raw?0:8,c=crc(raw);
    const h=(sig,cen)=>{const v=new DataView(new ArrayBuffer(cen?46:30));let p=0;const w2=x=>{v.setUint16(p,x,true);p+=2},w4=x=>{v.setUint32(p,x,true);p+=4};
      w4(sig);if(cen)w2(20);w2(20);w2(0);w2(m);w2(0);w2(0x21);w4(c);w4(body.length);w4(raw.length);w2(nb.length);w2(0);if(cen){w2(0);w2(0);w2(0);w4(0);w4(off)}return new Uint8Array(v.buffer)};
    dir.push(h(0x02014b50,true),nb);out.push(h(0x04034b50,false),nb,body);off+=30+nb.length+body.length}
  const size=dir.reduce((s,b)=>s+b.length,0),e=new DataView(new ArrayBuffer(22));e.setUint32(0,0x06054b50,true);e.setUint16(8,files.length,true);e.setUint16(10,files.length,true);e.setUint32(12,size,true);e.setUint32(16,off,true);
  return new Blob([...out,...dir,new Uint8Array(e.buffer)],{type:'application/vnd.openxmlformats-officedocument.presentationml.presentation'})}

/* ---- pictures: PowerPoint takes PNG, JPEG and GIF; anything else becomes PNG ---- */
async function picture(src){let m=/^data:image\/(png|jpeg|gif);base64,/.exec(src);
  if(!m){const el=new Image();el.src=src;await el.decode();const c=document.createElement('canvas');c.width=el.naturalWidth||800;c.height=el.naturalHeight||600;c.getContext('2d').drawImage(el,0,0,c.width,c.height);src=c.toDataURL('image/png');m=[,'png']}
  const s=atob(src.split(',')[1]),b=new Uint8Array(s.length);for(let i=0;i<s.length;i++)b[i]=s.charCodeAt(i);return{b,ext:m[1]}}

/* ---- the four frames a slide can sit on ---- */
const U=CX/1280,LAY=[
  ['Title slide','title',[['ctrTitle',0,140,210,1000,140,56,'ctr','Title'],['subTitle',1,240,390,800,80,28,'ctr','Subtitle']]],
  ['Title and content','obj',[['title',0,80,50,1120,90,44,'l','Title'],['body',1,80,180,1120,460,28,'l','Text']]],
  ['Two columns','twoObj',[['title',0,80,50,1120,90,44,'l','Title'],['body',1,80,180,540,460,28,'l','Text'],['body',2,660,180,540,460,28,'l','Text']]],
  ['Title only','titleOnly',[['title',0,80,50,1120,90,44,'l','Title']]],
  ['Blank','blank',[]]];
const phTag=(t,i)=>`<p:ph type="${t}"${i?` idx="${i}"`:''}/>`;
const TREE='<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>';
const phShape=([t,i,x,y,w,h,fs,al,txt],n)=>`<p:sp><p:nvSpPr><p:cNvPr id="${n+2}" name="${txt} ${n+1}"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr>${phTag(t,i)}</p:nvPr></p:nvSpPr><p:spPr><a:xfrm><a:off x="${I(x*U)}" y="${I(y*U)}"/><a:ext cx="${I(w*U)}" cy="${I(h*U)}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr lIns="0" tIns="0" rIns="0" bIns="0" anchor="t"/><a:lstStyle><a:lvl1pPr marL="0" indent="0" algn="${al}"><a:buNone/><a:defRPr sz="${I(fs*75)}"/></a:lvl1pPr></a:lstStyle><a:p><a:r><a:rPr lang="en-US"/><a:t>${txt}</a:t></a:r></a:p></p:txBody></p:sp>`;

/* ---- one slide ---- */
function slideXml(S,deck,media){
  const k=CX/S.w,ex=x=>I((x-S.x)*k),ey=y=>I((y-S.y)*k),L=v=>Math.max(1,I(v*k)),pt=v=>Math.max(100,I(v*k/PT*100));
  const ids=new Map(),out=[],rl=[];let id=2;
  const nv=(name,tag='sp',extra='',descr='')=>`<p:nv${tag==='sp'?'Sp':tag==='pic'?'Pic':'CxnSp'}Pr><p:cNvPr id="${id++}" name="${esc(name)}"${descr?` descr="${esc(descr)}"`:''}/>${extra}<p:nvPr/></p:nv${tag==='sp'?'Sp':tag==='pic'?'Pic':'CxnSp'}Pr>`;
  const xf=(x,y,w,h,a='')=>`<a:xfrm${a}><a:off x="${x}" y="${y}"/><a:ext cx="${w}" cy="${h}"/></a:xfrm>`;
  const line=(c,w,a,tail)=>`<a:ln w="${L(w)}" cap="rnd">${fill(c,a)}<a:round/>${tail?'<a:tailEnd type="triangle" w="med" len="med"/>':''}</a:ln>`;
  let titled=false;const bodies=S.nodes.filter(n=>n.role==='body').slice(0,2),hasT=S.nodes.some(n=>n.role==='title'&&n.text.trim());
  const lay=S.kind==='title'?1:bodies.length>1?3:bodies.length?2:hasT?4:5;
  for(const n of S.nodes)ids.set(n.id,0);

  for(const im of S.images){const m=media(im.key);if(!m)continue;const rid='rId'+(rl.length+2);rl.push([rid,'image','../media/'+m]);
    const a=(im.rot?` rot="${((I(im.rot*180/Math.PI*60000)%21600000)+21600000)%21600000}"`:'')+(im.fx?' flipH="1"':'')+(im.fy?' flipV="1"':'');
    out.push(`<p:pic>${nv('Picture '+(id-1),'pic','<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>',im.scene?'3D view':'Picture')}<p:blipFill><a:blip r:embed="${rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr>${xf(ex(im.x-im.w/2),ey(im.y-im.h/2),L(im.w),L(im.h),a)}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>`)}

  const ink=s=>{const p=s.pts,al=s.hl?.35:null,q=p.map(r=>r[2]==null?1:.35+r[2]*1.3),w=s.w*(s.hl?1:q.reduce((a,b)=>a+b,0)/q.length),name=s.hl?'Highlight':'Ink';
    if(p.length===1){const r=w/2;out.push(`<p:sp>${nv(name,'sp','<p:cNvSpPr/>')}<p:spPr>${xf(ex(p[0][0]-r),ey(p[0][1]-r),L(w),L(w))}<a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom>${fill(s.color,al)}<a:ln><a:noFill/></a:ln></p:spPr></p:sp>`);return}
    const xs=p.map(r=>ex(r[0])),ys=p.map(r=>ey(r[1])),x0=xs.reduce((a,b)=>Math.min(a,b)),y0=ys.reduce((a,b)=>Math.min(a,b)),w0=Math.max(1,xs.reduce((a,b)=>Math.max(a,b))-x0),h0=Math.max(1,ys.reduce((a,b)=>Math.max(a,b))-y0);
    const P=(x,y)=>`<a:pt x="${I(x)-x0}" y="${I(y)-y0}"/>`;let d=`<a:moveTo>${P(xs[0],ys[0])}</a:moveTo>`;
    for(let i=1;i<p.length-1;i++)d+=`<a:quadBezTo>${P(xs[i],ys[i])}${P((xs[i]+xs[i+1])/2,(ys[i]+ys[i+1])/2)}</a:quadBezTo>`;
    d+=`<a:lnTo>${P(xs[p.length-1],ys[p.length-1])}</a:lnTo>`;
    out.push(`<p:sp>${nv(name,'sp','<p:cNvSpPr/>')}<p:spPr>${xf(x0,y0,w0,h0)}<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/><a:rect l="0" t="0" r="r" b="b"/><a:pathLst><a:path w="${w0}" h="${h0}" fill="none">${d}</a:path></a:pathLst></a:custGeom><a:noFill/>${line(s.color,w,al)}</p:spPr></p:sp>`)};

  const VA={t:'t',m:'ctr',b:'b'},PG={tri:'triangle',diamond:'diamond',star:'star5',hex:'hexagon',chev:'homePlate',arrow:'rightArrow',ellipse:'ellipse'};
  const nodeXml=n=>{const me=id;ids.set(n.id,me);const x=ex(n.x-n.w/2),y=ey(n.y-n.h/2),w=L(n.w),h=L(n.h),box=!!n.bw,al=n.align==='left'?'l':'ctr';
    let ph='';if(n.role==='title'&&!titled&&n.text.trim()){titled=true;ph=phTag(S.kind==='title'?'ctrTitle':'title',0)}
    else if(n.role==='body'&&lay===1&&n===bodies[0])ph=phTag('subTitle',1);else if(n.role==='body'&&lay!==1&&bodies.includes(n))ph=phTag('body',bodies.indexOf(n)+1);
    const rp=`lang="en-US" sz="${pt(n.fs)}" b="${n.bold?1:0}" dirty="0"`,sp=`<a:lnSpc><a:spcPts val="${pt(n.fs*1.25)}"/></a:lnSpc><a:spcBef><a:spcPts val="0"/></a:spcBef>`,ind=L(n.fs*1.1);
    const paras=n.text.split('\n').map(t=>{const b=box&&/^\s*[-•*]\s+/.exec(t);const lv=b?Math.floor(/^ */.exec(t)[0].length/2):0,mar=ind*(lv+1);if(b)t=t.slice(b[0].length);
      return`<a:p><a:pPr marL="${b?mar:0}" indent="${b?-ind:0}" algn="${al}">${sp}${b?'<a:buFont typeface="Arial"/><a:buChar char="•"/>':'<a:buNone/>'}</a:pPr>`+(t?`<a:r><a:rPr ${rp}>${fill(n.ink)}</a:rPr><a:t>${esc(t)}</a:t></a:r>`:`<a:endParaRPr ${rp}/>`)+'</a:p>'}).join('');
    const g=PG[n.shape]?[PG[n.shape],'']:n.shape==='pill'?['roundRect','<a:gd name="adj" fmla="val 50000"/>']:n.shape==='round'?['roundRect',`<a:gd name="adj" fmla="val ${Math.min(50000,I(12/Math.min(n.w,n.h)*100000))}"/>`]:['rect',''];
    const pad=box?L(n.fs*.35):0,name=n.role==='title'?'Title':(n.text.trim().split('\n')[0]||'Shape').slice(0,40);
    const nvx=nv(name,'sp',ph?'<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>':n.shape==='none'?'<p:cNvSpPr txBox="1"/>':'<p:cNvSpPr/>');
    out.push(`<p:sp>${ph?nvx.replace('<p:nvPr/>',`<p:nvPr>${ph}</p:nvPr>`):nvx}<p:spPr>${xf(x,y,w,h)}<a:prstGeom prst="${g[0]}"><a:avLst>${g[1]}</a:avLst></a:prstGeom>${n.shape==='none'?'<a:noFill/>':n.fc!==undefined?(n.fc?fill(n.fc):'<a:noFill/>')+(n.lc?line(n.lc,n.lw||1.5):'<a:ln><a:noFill/></a:ln>'):fill(n.color,S.dark?.22:.16)+line(n.color,2.2)}</p:spPr><p:txBody><a:bodyPr wrap="${box?'square':'none'}" lIns="${pad}" tIns="0" rIns="${pad}" bIns="0" anchor="${box?(n.bh?VA[n.va||'m']:'t'):'ctr'}"><a:noAutofit/></a:bodyPr><a:lstStyle/>${paras}</p:txBody></p:sp>`)};

  const edgeXml=e=>{const P=e.path,p1=[ex(P.p1[0]),ey(P.p1[1])],p2=[ex(P.p2[0]),ey(P.p2[1])],dx=p2[0]-p1[0],dy=p2[1]-p1[1],hz=e.horiz;
    // glue the ends to the boxes, so the line follows when a box is moved in PowerPoint
    const site=(n,sx,sy)=>{const el=n.shape==='ellipse';return hz?(sx>0?(el?6:3):(el?2:1)):(sy>0?(el?4:2):0)},glue=(t,nid,n,s)=>ids.get(nid)?`<a:${t} id="${ids.get(nid)}" idx="${site(n,dx*s,dy*s)}"/>`:'';
    const kind=P.t==='l'?'line':P.t==='e'?'bentConnector3':'curvedConnector3';let a='',X0=Math.min(p1[0],p2[0]),Y0=Math.min(p1[1],p2[1]),w=Math.abs(dx),h=Math.abs(dy);
    if(P.t==='l'||hz)a=(dx<0?' flipH="1"':'')+(dy<0?' flipV="1"':'');
    else{const mx=X0+w/2,my=Y0+h/2;[w,h]=[h,w];X0=I(mx-w/2);Y0=I(my-h/2);a=' rot="5400000"'+(dy<0?' flipH="1"':'')+(dx>0?' flipV="1"':'')}
    return`<p:cxnSp>${nv('Connector','cxn',`<p:cNvCxnSpPr>${e.na?glue('stCxn',e.a,e.na,1):''}${e.nb?glue('endCxn',e.b,e.nb,-1):''}</p:cNvCxnSpPr>`)}<p:spPr>${xf(X0,Y0,w,h,a)}<a:prstGeom prst="${kind}"><a:avLst/></a:prstGeom>${line(e.color,e.w||2.2,null,e.arrow)}</p:spPr></p:cxnSp>`};

  S.strokes.filter(s=>s.under).forEach(ink);
  const at=out.length;S.nodes.filter(n=>n.text.trim()||n.shape!=='none').forEach(nodeXml);
  out.splice(at,0,...S.edges.map(edgeXml));                    // drawn under the boxes, but needs their ids first
  S.strokes.filter(s=>!s.under).forEach(ink);
  return{xml:X+`<p:sld ${NS}><p:cSld>${S.bg?`<p:bg><p:bgPr>${S.bg.c2?`<a:gradFill rotWithShape="1"><a:gsLst><a:gs pos="0"><a:srgbClr val="${hex(S.bg.c1)}"/></a:gs><a:gs pos="100000"><a:srgbClr val="${hex(S.bg.c2)}"/></a:gs></a:gsLst><a:lin ang="2700000" scaled="1"/></a:gradFill>`:fill(S.bg.c1)}<a:effectLst/></p:bgPr></p:bg>`:''}<p:spTree>${TREE}${out.join('')}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>${{fade:'<p:transition spd="med"><p:fade/></p:transition>',push:'<p:transition spd="med"><p:push dir="l"/></p:transition>',wipe:'<p:transition spd="med"><p:wipe dir="r"/></p:transition>'}[S.tr]||''}</p:sld>`,rels:rels([['rId1','slideLayout',`../slideLayouts/slideLayout${lay}.xml`],...rl])}}

function theme(){const c=(n,v)=>`<a:${n}><a:srgbClr val="${v}"/></a:${n}>`,f='<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>',ln=w=>`<a:ln w="${w}">${f}</a:ln>`,ef='<a:effectStyle><a:effectLst/></a:effectStyle>',ft='<a:latin typeface="Segoe UI"/><a:ea typeface=""/><a:cs typeface=""/>';
  return X+`<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Perry"><a:themeElements><a:clrScheme name="Perry">${c('dk1','16182A')}${c('lt1','FFFFFF')}${c('dk2','1B1D2A')}${c('lt2','F2F3FA')}${c('accent1','38D39F')}${c('accent2','4FC3F7')}${c('accent3','7C8CFF')}${c('accent4','FFB347')}${c('accent5','FF5C5C')}${c('accent6','D77BFF')}${c('hlink','4FC3F7')}${c('folHlink','D77BFF')}</a:clrScheme><a:fontScheme name="Perry"><a:majorFont>${ft}</a:majorFont><a:minorFont>${ft}</a:minorFont></a:fontScheme><a:fmtScheme name="Perry"><a:fillStyleLst>${f+f+f}</a:fillStyleLst><a:lnStyleLst>${ln(6350)+ln(12700)+ln(19050)}</a:lnStyleLst><a:effectStyleLst>${ef+ef+ef}</a:effectStyleLst><a:bgFillStyleLst>${f+f+f}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>`}

async function build(deck){
  const files=[],pics=new Map(),exts=new Set();
  for(const S of deck.slides)for(const im of S.images)if(im.src&&!pics.has(im.key)){const p=await picture(im.src).catch(()=>null);if(p){const n=`image${pics.size+1}.${p.ext}`;pics.set(im.key,n);exts.add(p.ext);files.push(['ppt/media/'+n,p.b])}}
  const slides=deck.slides.map(S=>slideXml(S,deck,k=>pics.get(k)));
  const ov=(p,t)=>`<Override PartName="/${p}" ContentType="application/vnd.openxmlformats-${t}+xml"/>`,PM='officedocument.presentationml.';
  const ct=X+`<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>${[...exts].map(e=>`<Default Extension="${e}" ContentType="image/${e}"/>`).join('')}${ov('ppt/presentation.xml',PM+'presentation.main')}${ov('ppt/slideMasters/slideMaster1.xml',PM+'slideMaster')}${LAY.map((_,i)=>ov(`ppt/slideLayouts/slideLayout${i+1}.xml`,PM+'slideLayout')).join('')}${slides.map((_,i)=>ov(`ppt/slides/slide${i+1}.xml`,PM+'slide')).join('')}${ov('ppt/theme/theme1.xml','officedocument.theme')}${ov('docProps/core.xml','package.core-properties')}${ov('docProps/app.xml','officedocument.extended-properties')}</Types>`;
  const lvl=(sz,b)=>[1,2,3,4,5,6,7,8,9].map(i=>`<a:lvl${i}pPr marL="0" indent="0" algn="l"><a:buNone/><a:defRPr sz="${sz}" b="${b}"><a:solidFill><a:schemeClr val="tx1"/></a:solidFill><a:latin typeface="+m${b?'j':'n'}-lt"/></a:defRPr></a:lvl${i}pPr>`).join('');
  const map=deck.dark?'bg1="dk1" tx1="lt1" bg2="dk2" tx2="lt2"':'bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2"',now=new Date().toISOString().slice(0,19)+'Z';
  const main=[['[Content_Types].xml',ct],
    ['_rels/.rels',rels([['rId1','officeDocument','ppt/presentation.xml'],['rId2','http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties','docProps/core.xml'],['rId3','extended-properties','docProps/app.xml']])],
    ['docProps/core.xml',X+`<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>${esc(deck.name)}</dc:title><dc:creator>Perry Whiteboard</dc:creator><dcterms:created xsi:type="dcterms:W3CDTF">${now}</dcterms:created><dcterms:modified xsi:type="dcterms:W3CDTF">${now}</dcterms:modified></cp:coreProperties>`],
    ['docProps/app.xml',X+`<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>Perry Whiteboard</Application><Slides>${slides.length}</Slides></Properties>`],
    ['ppt/presentation.xml',X+`<p:presentation ${NS}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>${slides.map((_,i)=>`<p:sldId id="${256+i}" r:id="rId${i+3}"/>`).join('')}</p:sldIdLst><p:sldSz cx="${CX}" cy="${CY}"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>`],
    ['ppt/_rels/presentation.xml.rels',rels([['rId1','slideMaster','slideMasters/slideMaster1.xml'],['rId2','theme','theme/theme1.xml'],...slides.map((_,i)=>['rId'+(i+3),'slide',`slides/slide${i+1}.xml`])])],
    ['ppt/theme/theme1.xml',theme()],
    ['ppt/slideMasters/slideMaster1.xml',X+`<p:sldMaster ${NS}><p:cSld><p:bg><p:bgPr>${fill(deck.bg)}<a:effectLst/></p:bgPr></p:bg><p:spTree>${TREE}${LAY[1][2].map(phShape).join('')}</p:spTree></p:cSld><p:clrMap ${map} accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/><p:sldLayoutIdLst>${LAY.map((_,i)=>`<p:sldLayoutId id="${2147483649+i}" r:id="rId${i+1}"/>`).join('')}</p:sldLayoutIdLst><p:txStyles><p:titleStyle>${lvl(3300,1)}</p:titleStyle><p:bodyStyle>${lvl(2100,0)}</p:bodyStyle><p:otherStyle>${lvl(1800,0)}</p:otherStyle></p:txStyles></p:sldMaster>`],
    ['ppt/slideMasters/_rels/slideMaster1.xml.rels',rels([...LAY.map((_,i)=>['rId'+(i+1),'slideLayout',`../slideLayouts/slideLayout${i+1}.xml`]),['rId'+(LAY.length+1),'theme','../theme/theme1.xml']])]];
  LAY.forEach(([n,t,ph],i)=>main.push([`ppt/slideLayouts/slideLayout${i+1}.xml`,X+`<p:sldLayout ${NS} type="${t}" preserve="1"><p:cSld name="${n}"><p:spTree>${TREE}${ph.map(phShape).join('')}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>`],[`ppt/slideLayouts/_rels/slideLayout${i+1}.xml.rels`,rels([['rId1','slideMaster','../slideMasters/slideMaster1.xml']])]));
  slides.forEach((s,i)=>main.push([`ppt/slides/slide${i+1}.xml`,s.xml],[`ppt/slides/_rels/slide${i+1}.xml.rels`,s.rels]));
  return zip([...main,...files])}
return{build}})();
