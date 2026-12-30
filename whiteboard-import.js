/* PowerPoint -> Perry Whiteboard. Reads a .pptx in the browser; nothing is uploaded.
   PerryImport.read(File) -> Promise<{slides:[{kind,bg:{c1,c2?},nodes,images,strokes}],notes:[...]}>
   Coordinates are on a 1280 x 720 slide. images carry src (a data URL). */
window.PerryImport=(()=>{
'use strict';
const W=1280,H=720,NS_R='http://schemas.openxmlformats.org/officeDocument/2006/relationships';
/* ---- zip ---- */
async function unzip(buf){const v=new DataView(buf),u=new Uint8Array(buf);let e=u.length-22;while(e>=0&&v.getUint32(e,true)!==0x06054b50)e--;if(e<0)throw new Error('this is not a .pptx file');
  const n=v.getUint16(e+10,true),files=new Map();let p=v.getUint32(e+16,true),total=0;
  for(let i=0;i<n&&v.getUint32(p,true)===0x02014b50;i++){const m=v.getUint16(p+10,true),cs=v.getUint32(p+20,true),us=v.getUint32(p+24,true),nl=v.getUint16(p+28,true),xl=v.getUint16(p+30,true),cl=v.getUint16(p+32,true),off=v.getUint32(p+42,true);
    const name=new TextDecoder().decode(u.subarray(p+46,p+46+nl));total+=us;files.set(name,{m,cs,off});p+=46+nl+xl+cl}
  if(total>1.5e9)throw new Error('the file is too large');
  const bytes=async name=>{const f=files.get(name);if(!f)return null;const s=f.off+30+v.getUint16(f.off+26,true)+v.getUint16(f.off+28,true),d=u.subarray(s,s+f.cs);if(f.m===0)return d;
    return new Uint8Array(await new Response(new Blob([d]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer())};
  return{bytes,has:n=>files.has(n)}}
/* ---- xml helpers (by local name: prefixes differ between writers) ---- */
const kids=(el,n)=>el?[...el.children].filter(c=>!n||c.localName===n):[],kid=(el,...path)=>{for(const n of path){el=el&&[...el.children].find(c=>c.localName===n);if(!el)return null}return el};
const all=(el,n)=>el?[...el.getElementsByTagNameNS('*',n)]:[],num=(el,a,d=0)=>{const v=el&&el.getAttribute(a);return v==null||v===''||isNaN(+v)?d:+v};
const join=(base,t)=>{if(t.startsWith('/'))return t.slice(1);const o=base.split('/').slice(0,-1);for(const s of t.split('/'))s==='..'?o.pop():s!=='.'&&o.push(s);return o.join('/')};
/* ---- colour ---- */
const PR={black:'000000',white:'FFFFFF',red:'FF0000',green:'008000',blue:'0000FF',yellow:'FFFF00',orange:'FFA500',gray:'808080',grey:'808080',purple:'800080'};
const rgb=h=>[0,2,4].map(i=>parseInt(h.slice(i,i+2),16)),hx=a=>'#'+a.map(q=>Math.max(0,Math.min(255,Math.round(q))).toString(16).padStart(2,'0')).join('');
function hsl([r,g,b]){r/=255;g/=255;b/=255;const M=Math.max(r,g,b),m=Math.min(r,g,b),l=(M+m)/2,d=M-m;if(!d)return[0,0,l];const s=l>.5?d/(2-M-m):d/(M+m);return[(M===r?(g-b)/d+(g<b?6:0):M===g?(b-r)/d+2:(r-g)/d+4)/6,s,l]}
function unhsl([h,s,l]){const q=l<.5?l*(1+s):l+s-l*s,p=2*l-q,f=t=>{t=(t+1)%1;return t<1/6?p+(q-p)*6*t:t<.5?q:t<2/3?p+(q-p)*(2/3-t)*6:p};return s?[f(h+1/3)*255,f(h)*255,f(h-1/3)*255]:[l*255,l*255,l*255]}
function color(box,X,ph){ // box holds one of the colour elements
  const c=box&&[...box.children].find(q=>/Clr$/.test(q.localName));if(!c)return null;let h;const val=c.getAttribute('val');
  if(c.localName==='srgbClr')h=val;else if(c.localName==='sysClr')h=c.getAttribute('lastClr')||(val==='window'?'FFFFFF':'000000');else if(c.localName==='prstClr')h=PR[val]||'808080';
  else if(c.localName==='schemeClr'){if(val==='phClr')h=ph?ph.c.slice(1):'808080';else h=X.theme[X.map[val]||val]||'808080'}else h='808080';
  if(!/^[0-9a-f]{6}$/i.test(h||''))h='808080';let a=rgb(h),al=1;
  for(const m of c.children){const v=num(m,'val',100000)/100000;if(m.localName==='lumMod'||m.localName==='lumOff'){const q=hsl(a);q[2]=Math.max(0,Math.min(1,m.localName==='lumMod'?q[2]*v:q[2]+v));a=unhsl(q)}else if(m.localName==='tint')a=a.map(q=>255-(255-q)*v);else if(m.localName==='shade')a=a.map(q=>q*v);else if(m.localName==='alpha')al=v}
  return{c:hx(a),a:al}}
const over=(c,under)=>{if(c.a>=.995)return c.c;const f=rgb(c.c.slice(1)),b=rgb(under.slice(1));return hx(f.map((q,i)=>q*c.a+b[i]*(1-c.a)))};
function fillOf(pr,X,ph){if(!pr)return undefined;for(const c of pr.children){if(c.localName==='noFill')return null;if(c.localName==='solidFill')return color(c,X,ph);
    if(c.localName==='gradFill'){const g=all(c,'gs').sort((a,b)=>num(a,'pos')-num(b,'pos')).map(q=>color(q,X,ph)).filter(Boolean);return g.length?{...g[0],c2:g[g.length-1].c}:null}
    if(c.localName==='pattFill')return color(kid(c,'fgClr'),X,ph);if(c.localName==='blipFill')return{blip:c,c:'#808080',a:1}}return undefined}
/* ---- pictures ---- */
const MIME={png:'image/png',jpg:'image/jpeg',jpeg:'image/jpeg',gif:'image/gif',svg:'image/svg+xml',webp:'image/webp',bmp:'image/bmp'};
async function picture(path,crop,Z){const m=MIME[(path||'').split('.').pop().toLowerCase()],b=m&&await Z.bytes(path);if(!b)return null;
  const url=URL.createObjectURL(new Blob([b],{type:m}));try{const im=new Image();im.src=url;await im.decode();const iw=im.naturalWidth||800,ih=im.naturalHeight||600,[l,t,r,bt]=crop||[0,0,0,0],sw=iw*(1-l-r),sh=ih*(1-t-bt);if(sw<1||sh<1)return null;
    const k=Math.min(1,1400/Math.max(sw,sh)),c=document.createElement('canvas');c.width=Math.max(1,Math.round(sw*k));c.height=Math.max(1,Math.round(sh*k));const g=c.getContext('2d');g.drawImage(im,iw*l,ih*t,sw,sh,0,0,c.width,c.height);
    let clear=m!=='image/jpeg';if(clear){const d=g.getImageData(0,0,c.width,c.height).data;clear=false;for(let i=3;i<d.length;i+=4)if(d[i]<250){clear=true;break}}
    const png=c.toDataURL('image/png');if(clear)return png;const jpg=c.toDataURL('image/jpeg',.88);return jpg.length<png.length?jpg:png}catch(e){return null}finally{URL.revokeObjectURL(url)}}
const SHAPE={ellipse:'ellipse',roundRect:'round',triangle:'tri',rtTriangle:'tri',diamond:'diamond',flowChartDecision:'diamond',star5:'star',hexagon:'hex',homePlate:'chev',chevron:'chev',rightArrow:'arrow',flowChartTerminator:'pill',round2SameRect:'round',flowChartAlternateProcess:'round',wedgeRoundRectCallout:'round',wedgeEllipseCallout:'ellipse'};
const LINES=/^(line|straightConnector|bentConnector|curvedConnector)/;

async function read(file){
  const Z=await unzip(await file.arrayBuffer()),cache=new Map(),warn=new Map(),note=t=>warn.set(t,(warn.get(t)||0)+1);
  const xml=async p=>{if(cache.has(p))return cache.get(p);const b=await Z.bytes(p);let d=null;if(b){d=new DOMParser().parseFromString(new TextDecoder().decode(b),'application/xml');if(d.getElementsByTagName('parsererror').length)d=null;else d=d.documentElement}cache.set(p,d);return d};
  const rels=async p=>{const i=p.lastIndexOf('/'),d=await xml(p.slice(0,i+1)+'_rels/'+p.slice(i+1)+'.rels'),m={};for(const r of kids(d))if(r.getAttribute('TargetMode')!=='External')m[r.getAttribute('Id')]={t:r.getAttribute('Type').split('/').pop(),p:join(p,r.getAttribute('Target'))};return m};
  const byType=(m,t)=>(Object.values(m).find(r=>r.t===t)||{}).p;
  const root=await rels('x').then(()=>xml('_rels/.rels')),main=join('',((kids(root).find(r=>/officeDocument$/.test(r.getAttribute('Type'))))||{getAttribute:()=>'ppt/presentation.xml'}).getAttribute('Target')),pres=await xml(main);if(!pres)throw new Error('this is not a PowerPoint file');
  const prel=await rels(main),sz=kid(pres,'sldSz'),cw=num(sz,'cx',12192000),ch=num(sz,'cy',6858000),K=Math.min(W/cw,H/ch),OX=(W-cw*K)/2,OY=(H-ch*K)/2,PX=12700*K;
  const ids=kids(kid(pres,'sldIdLst')).map(e=>prel[e.getAttributeNS(NS_R,'id')]).filter(Boolean),out=[];

  for(const {p} of ids.slice(0,300)){
    const sld=await xml(p);if(!sld)continue;const sr=await rels(p),lp=byType(sr,'slideLayout'),lay=lp&&await xml(lp),lr=lp?await rels(lp):{},mp=byType(lr,'slideMaster'),mas=mp&&await xml(mp),mr=mp?await rels(mp):{},th=byType(mr,'theme')&&await xml(byType(mr,'theme'));
    const X={theme:{},map:{}};for(const c of kids(kid(th,'themeElements','clrScheme')))X.theme[c.localName]=(c.firstElementChild?.getAttribute('lastClr')||c.firstElementChild?.getAttribute('val')||'808080');
    const cm=kid(sld,'clrMapOvr','overrideClrMapping')||kid(lay,'clrMapOvr','overrideClrMapping')||kid(mas,'clrMap');for(const a of cm?cm.attributes:[])X.map[a.name]=a.value;
    const S={kind:/^(title|ctrTitle)$/.test(lay?.getAttribute('type')||'')?'title':'blank',bg:{c1:'#ffffff'},nodes:[],images:[],strokes:[]};
    /* background: the slide's own, else its layout's, else its master's */
    for(const [d,r] of [[sld,sr],[lay,lr],[mas,mr]]){const b=kid(d,'cSld','bg');if(!b)continue;const pr=kid(b,'bgPr'),f=pr?fillOf(pr,X):color(kid(b,'bgRef'),X);
      if(f&&f.blip){const src=await picture((r[kid(f.blip,'blip')?.getAttributeNS(NS_R,'embed')]||{}).p,null,Z);if(src)S.images.push({src,x:W/2,y:H/2,w:W,h:H,rot:0,z:-1})}else if(f){S.bg={c1:f.c};if(f.c2&&f.c2!==f.c)S.bg.c2=f.c2}break}
    const phOf=sp=>all(kid(sp,'nvSpPr')||kid(sp,'nvPicPr')||sp,'ph')[0]||null,norm=t=>t==='ctrTitle'?'title':t==='subTitle'||!t||t==='obj'?'body':t;
    const findPh=(d,ph,byIdx)=>{const T=norm(ph.getAttribute('type')),I=ph.getAttribute('idx')||'0',L=all(kid(d,'cSld','spTree'),'sp').map(s=>[s,phOf(s)]).filter(q=>q[1]);
      return((byIdx&&L.find(([,q])=>(q.getAttribute('idx')||'0')===I&&(I!=='0'||norm(q.getAttribute('type'))===T)))||L.find(([,q])=>norm(q.getAttribute('type'))===T)||[])[0]||null};
    const xfOf=el=>{const x=kid(el,'spPr','xfrm')||kid(el,'grpSpPr','xfrm')||kid(el,'xfrm');if(!x)return null;const o=kid(x,'off'),e=kid(x,'ext');return o&&e?{x:num(o,'x'),y:num(o,'y'),w:num(e,'cx'),h:num(e,'cy'),rot:num(x,'rot')/60000,fh:x.getAttribute('flipH')==='1',fv:x.getAttribute('flipV')==='1',el:x}:null};

    const text=(sp,chain,kind)=>{const tb=kid(sp,'txBody');if(!tb)return null;const bodies=[tb,...chain.map(c=>kid(c,'txBody'))].filter(Boolean),bp=n=>{for(const b of bodies){const v=kid(b,'bodyPr')?.getAttribute(n);if(v!=null)return v}return null};
      const styles=kid(mas,'txStyles',kind==='title'?'titleStyle':kind==='body'?'bodyStyle':'otherStyle'),lists=[...bodies.map(b=>kid(b,'lstStyle')),styles,kid(pres,'defaultTextStyle')].filter(Boolean);
      const lines=[],R={fs:null,bold:null,tc:null,align:null};let auto=0;
      for(const para of kids(tb,'p')){const pp=kid(para,'pPr'),lv=num(pp,'lvl'),lvl=lists.map(l=>kid(l,`lvl${lv+1}pPr`)||kid(l,'defPPr')).filter(Boolean),pps=[pp,...lvl].filter(Boolean);let t='';
        for(const r of para.children){if(r.localName==='br')t+='\n';if(r.localName!=='r'&&r.localName!=='fld')continue;const s=kid(r,'t')?.textContent||'';t+=s;
          if(s.trim()&&R.fs==null){const rs=[kid(r,'rPr'),...lvl.map(q=>kid(q,'defRPr'))].filter(Boolean),g=n=>{for(const q of rs){const v=q.getAttribute(n);if(v!=null)return v}return null};
            R.fs=(+g('sz')||1800)/100*PX;R.bold=g('b')==='1'||g('b')==='true';const own=[kid(r,'rPr'),kid(kid(kid(tb,'lstStyle'),`lvl${lv+1}pPr`),'defRPr')];for(const q of rs){const f=fillOf(q,X);if(f){R.tc=f.c;R.own=own.includes(q);break}}
            for(const q of pps){const a=q.getAttribute('algn');if(a){R.align=a;break}}}}
        let mark='';if(t.trim())for(const q of pps){if(kid(q,'buNone')){auto=0;break}if(kid(q,'buChar')||kid(q,'buBlip')){mark='- ';break}if(kid(q,'buAutoNum')){mark=`${++auto}. `;break}}
        const m='  '.repeat(mark==='- '?lv:0)+mark;lines.push(m+t.replace(/\u000b/g,'\n').replace(/\s+$/,''))}
      while(lines.length&&!lines[lines.length-1].trim())lines.pop();const s=lines.join('\n');if(!s.trim())return null;
      const nf=kid(kid(tb,'bodyPr'),'normAutofit');if(nf)R.fs*=num(nf,'fontScale',100000)/100000;const an=bp('anchor');
      return{text:s,fs:Math.max(6,R.fs),bold:!!R.bold,tc:R.tc,own:!!R.own,align:R.align==='ctr'?'center':'left',va:an==='ctr'?'m':an==='b'?'b':'t',nowrap:bp('wrap')==='none'}};

    /* T maps EMU of the current group to slide pixels */
    const walk=async(tree,rel,T,deco,depth)=>{for(let el of tree?tree.children:[]){
      if(el.localName==='AlternateContent'){const f=kid(el,'Fallback')||kid(el,'Choice');if(f)await walk(f,rel,T,deco,depth);continue}
      const tag=el.localName;if(!['sp','pic','grpSp','cxnSp','graphicFrame'].includes(tag))continue;
      if(all(el,'cNvPr')[0]?.getAttribute('hidden')==='1')continue;
      const ph=tag==='sp'||tag==='pic'?phOf(el):null;if(deco&&ph)continue;
      const chain=ph?[findPh(lay,ph,true),findPh(mas,ph,false)].filter(Boolean):[];let g=xfOf(el);for(const c of chain)g=g||xfOf(c);
      if(tag==='grpSp'){if(depth>8)continue;const x=g&&g.el,co=kid(x,'chOff'),ce=kid(x,'chExt');if(g&&co&&ce){const sx=num(ce,'cx')?g.w/num(ce,'cx'):1,sy=num(ce,'cy')?g.h/num(ce,'cy'):1,cx=num(co,'x'),cy=num(co,'y');await walk(el,rel,{sx:T.sx*sx,sy:T.sy*sy,ox:T.ox+T.sx*(g.x-cx*sx),oy:T.oy+T.sy*(g.y-cy*sy)},deco,depth+1)}else await walk(el,rel,T,deco,depth+1);continue}
      if(!g)continue;const x=T.ox+T.sx*g.x,y=T.oy+T.sy*g.y,w=T.sx*g.w,h=T.sy*g.h,mx=x+w/2,my=y+h/2,rot=g.rot*Math.PI/180;
      if(tag==='pic'){const bf=kid(el,'blipFill'),sr0=kid(bf,'srcRect'),crop=sr0?['l','t','r','b'].map(a=>Math.max(0,num(sr0,a)/100000)):null,src=await picture((rel[kid(bf,'blip')?.getAttributeNS(NS_R,'embed')]||{}).p,crop,Z);
        if(src)S.images.push({src,x:mx,y:my,w:Math.max(1,w),h:Math.max(1,h),rot,fx:g.fh,fy:g.fv});else{note('picture in a format browsers can\'t show');S.nodes.push(box(mx,my,w,h,'Picture (format not supported)'))}continue}
      if(tag==='graphicFrame'){const tbl=all(el,'tbl')[0];if(!tbl){const kindOf=all(el,'graphicData')[0]?.getAttribute('uri')||'';const nm=/chart/.test(kindOf)?'Chart':/diagram/.test(kindOf)?'SmartArt':'Embedded object';note(nm);S.nodes.push(box(mx,my,w,h,nm+' (not imported)'));continue}
        const cols=kids(kid(tbl,'tblGrid'),'gridCol').map(c=>num(c,'w')*T.sx);let ty=y;const head=kid(tbl,'tblPr')?.getAttribute('firstRow')==='1',ac=color2(X,'accent1');
        kids(tbl,'tr').forEach((tr,ri)=>{const rh=num(tr,'h')*T.sy;let tx=x;kids(tr,'tc').forEach((tc,ci)=>{const span=num(tc,'gridSpan',1),cwid=cols.slice(ci,ci+span).reduce((a,b)=>a+b,0);
            if(tc.getAttribute('hMerge')!=='1'&&tc.getAttribute('vMerge')!=='1'){const t=text(tc,[],'other')||{text:'',fs:14*PX,align:'left'},f=fillOf(kid(tc,'tcPr'),X),hd=head&&ri===0,fc=f?over(f,S.bg.c1):hd?ac:null;
              S.nodes.push({x:tx+cwid/2,y:ty+rh/2,text:t.text,shape:'rect',fs:t.fs,bw:cwid,bh:rh,bold:t.bold||hd,align:t.align,va:'m',fc,lc:'#9aa3b2',lw:1,tc:t.own?t.tc:hd&&!f?'#ffffff':t.tc||(fc?null:lum(S.bg.c1)>.5?'#16182a':'#f2f3fa')})}tx+=cols[ci]||0});ty+=rh});continue}
      const sp=kid(el,'spPr'),geo=kid(sp,'prstGeom')?.getAttribute('prst')||(chain.map(c=>kid(c,'spPr','prstGeom')?.getAttribute('prst')).find(Boolean)),cg=kid(sp,'custGeom'),st=kid(el,'style');
      let f=fillOf(sp,X);if(f===undefined)for(const c of chain){f=fillOf(kid(c,'spPr'),X);if(f!==undefined)break}if(f===undefined&&num(kid(st,'fillRef'),'idx')>0)f=color(kid(st,'fillRef'),X);
      const lnE=kid(sp,'ln');let l=lnE?fillOf(lnE,X):undefined;if(l===undefined&&num(kid(st,'lnRef'),'idx')>0)l=color(kid(st,'lnRef'),X);const lw=Math.max(.75,num(lnE,'w',9525)/12700*PX);
      if(tag==='cxnSp'||LINES.test(geo||'')){if(!l)continue;let q=[[-w/2,-h/2],[w/2,h/2]];if(/^bent/.test(geo))q=[[-w/2,-h/2],[0,-h/2],[0,h/2],[w/2,h/2]];if(/^curved/.test(geo)){q=[];for(let i=0;i<=16;i++){const t=i/16,u=1-t;q.push([(1.5*u*u*t+1.5*u*t*t+t*t*t)*w-w/2,(3*u*t*t+t*t*t)*h-h/2])}}
        q=q.map(([a,b])=>{if(g.fh)a=-a;if(g.fv)b=-b;return[mx+a*Math.cos(rot)-b*Math.sin(rot),my+a*Math.sin(rot)+b*Math.cos(rot)]});
        const tip=(a,b)=>{const an=Math.atan2(b[1]-a[1],b[0]-a[0]),L=7+lw*3;return[[b[0]-L*Math.cos(an-.45),b[1]-L*Math.sin(an-.45)],b,[b[0]-L*Math.cos(an+.45),b[1]-L*Math.sin(an+.45)]]},hasTip=n=>{const t=kid(lnE,n)?.getAttribute('type');return t&&t!=='none'};
        poly(q,l,lw);if(hasTip('tailEnd'))poly(tip(q[q.length-2],q[q.length-1]),l,lw);if(hasTip('headEnd'))poly(tip(q[1],q[0]),l,lw);continue}
      const t=text(el,chain,ph?(norm(ph.getAttribute('type'))==='title'?'title':'body'):'other');
      if(cg){ // free drawing: a line stays a line; a filled one becomes a picture
        for(const pa of all(cg,'path')){const pw=num(pa,'w')||g.w,phh=num(pa,'h')||g.h,pt=e=>[num(e,'x')/(pw||1)*w-w/2,num(e,'y')/(phh||1)*h-h/2],subs=[];let cu=null;
          for(const c of pa.children){const P=all(c,'pt').map(pt),n=c.localName;if(n==='moveTo'){cu=[P[0]];subs.push(cu)}else if(!cu)continue;else if(n==='lnTo')cu.push(P[0]);else if(n==='close')cu.push(cu[0].slice());
            else if(n==='cubicBezTo'||n==='quadBezTo'){const a=cu[cu.length-1],[b,c1,d]=n==='quadBezTo'?[P[0],P[0],P[1]]:P,k2=n==='quadBezTo';for(let i=1;i<=6;i++){const s=i/6,u=1-s;cu.push(k2?[u*u*a[0]+2*u*s*b[0]+s*s*d[0],u*u*a[1]+2*u*s*b[1]+s*s*d[1]]:[u*u*u*a[0]+3*u*u*s*b[0]+3*u*s*s*c1[0]+s*s*s*d[0],u*u*u*a[1]+3*u*u*s*b[1]+3*u*s*s*c1[1]+s*s*s*d[1]])}}}
          const place=([a,b])=>{if(g.fh)a=-a;if(g.fv)b=-b;return[mx+a*Math.cos(rot)-b*Math.sin(rot),my+a*Math.sin(rot)+b*Math.cos(rot)]};
          if(f&&!f.blip&&pa.getAttribute('fill')!=='none'&&w>1&&h>1){const k=Math.min(2,1200/Math.max(w,h)),c=document.createElement('canvas');c.width=Math.ceil(w*k)+4;c.height=Math.ceil(h*k)+4;const G=c.getContext('2d');G.translate(c.width/2,c.height/2);G.scale(k,k);G.beginPath();for(const s of subs){G.moveTo(...s[0]);s.slice(1).forEach(q=>G.lineTo(...q))}G.globalAlpha=f.a;G.fillStyle=f.c;G.fill('evenodd');
            S.images.push({src:c.toDataURL('image/png'),x:mx,y:my,w:c.width/k,h:c.height/k,rot,fx:g.fh,fy:g.fv})}
          if(l)for(const s of subs)if(s.length>1){const pts=s.map(place);l.a<.6?S.strokes.push({pts:pts.map(q=>[...q,null]),color:l.c,w:lw,hl:true,under:true}):subs.length===1&&s.length>12?S.strokes.push({pts:pts.map(q=>[...q,null]),color:l.c,w:lw}):poly(pts,l,lw)}}
        if(!t)continue;f=null}
      if(f&&f.blip){const src=await picture((rel[kid(f.blip,'blip')?.getAttributeNS(NS_R,'embed')]||{}).p,null,Z);if(src)S.images.push({src,x:mx,y:my,w,h,rot});f=null}
      if(!t&&!(f||(l&&!cg)))continue;
      let nw=w,nh=h;const q=((g.rot%360)+360)%360;if(Math.abs(q-90)<20||Math.abs(q-270)<20)[nw,nh]=[h,w];else if(q>5&&q<355&&Math.abs(q-180)>5)note('tilted text box or shape (straightened)');
      const plain=!f&&!l||cg,ty=ph&&norm(ph.getAttribute('type')),n={x:mx,y:my,text:t?t.text:'',shape:plain?'none':SHAPE[geo]||'rect',fs:t?t.fs:18*PX,bw:Math.max(8,nw),bh:Math.max(2,nh),bold:!!t&&t.bold,align:t?t.align:'center',va:t?t.va:'m'};
      if(!plain){n.fc=f?over(f,S.bg.c1):null;n.lc=l?l.c:null;n.lw=lw}
      const fr=t&&!t.own&&st?color(kid(st,'fontRef'),X):null;n.tc=(fr?fr.c:null)||t&&t.tc||(n.fc?null:lum(S.bg.c1)>.5?'#16182a':'#f2f3fa');
      if(t&&t.nowrap&&n.align==='left')n.bw*=1.08,n.x+=n.bw*.037;
      if(ty==='title'&&t&&!S.nodes.some(m=>m.role==='title'))n.role='title';else if(ty==='body'&&t&&S.nodes.filter(m=>m.role==='body').length<2)n.role='body';S.nodes.push(n)}};
    const box=(x,y,w,h,t)=>({x,y,text:t,shape:'rect',fs:18,bw:Math.max(40,w),bh:Math.max(30,h),align:'center',va:'m',fc:null,lc:'#9aa3b2',lw:1.5,tc:lum(S.bg.c1)>.5?'#4a5266':'#c3cbdb'});
    const poly=(q,l,lw)=>S.strokes.push({pts:q.flatMap(a=>[[a[0],a[1],null],[a[0],a[1],null]]),color:l.c,w:lw}); // doubled points keep corners sharp
    const T={sx:K,sy:K,ox:OX,oy:OY};
    if(sld.getAttribute('showMasterSp')!=='0'){if(lay?.getAttribute('showMasterSp')!=='0')await walk(kid(mas,'cSld','spTree'),mr,T,true,0);await walk(kid(lay,'cSld','spTree'),lr,T,true,0)}
    await walk(kid(sld,'cSld','spTree'),sr,T,false,0);
    if(byType(sr,'notesSlide'))note('speaker notes');if(kid(sld,'timing'))note('animations');
    if(S.kind!=='title'&&S.nodes.some(n=>n.role==='title'))S.kind='content';out.push(S)}
  if(ids.length>300)warn.set('slides after number 300',ids.length-300);
  if(!out.length)throw new Error('no slides found in this file');return{slides:out,notes:[...warn].map(([t,n])=>({what:t,n}))}}
const lum=h=>{const [r,g,b]=rgb(h.slice(1));return(.299*r+.587*g+.114*b)/255},color2=(X,n)=>'#'+(X.theme[n]||'4472C4');
return{read}})();
