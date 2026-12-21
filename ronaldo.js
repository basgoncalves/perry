/* Ronaldo sheet (Games tab, ronaldo.html): every senior career goal, filterable, with video links.
   Data: ronaldo/goals.json, rows of [n, date, team, opponent, competition, venue, score after goal, result, minute, type,
   YouTube id, start second, how sure: 1 time listed by the uploader, 2 later goal of the same match (spread evenly), 3 estimate, 4 match highlights from the start]. */
(()=>{
  const tab=document.getElementById('tab-ronaldo');if(!tab)return;
  const $=id=>document.getElementById(id),PAGE=60;
  const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const plain=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  const day=d=>new Date(d+'T12:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'});
  const month=d=>new Date(d+'T12:00:00').toLocaleDateString('en-GB',{month:'long',year:'numeric'});
  const search=g=>'https://www.youtube.com/results?search_query='+encodeURIComponent(`Cristiano Ronaldo goal ${g[2]} vs ${g[3]} ${g[6].replace('–','-')} ${month(g[1])} ${g[4]}`);
  /* Marks: the user taps "Goal is here"; we keep that moment minus 3 seconds, per goal, on this device.
     Estimated goals (kind 3) in the same video shift by the marks around them. */
  const KEY='perry.ronaldo.marks';let marks={};
  try{marks=JSON.parse(localStorage.getItem(KEY))||{}}catch{}
  const keep=()=>{try{localStorage.setItem(KEY,JSON.stringify(marks));return true}catch{return false}};
  function start(g){
    if(marks[g[0]]!=null)return marks[g[0]];
    if(g[12]!==3)return g[11];
    let lo=null,hi=null;
    for(const m of G)if(m[10]===g[10]&&marks[m[0]]!=null){if(m[0]<g[0])lo=m;else{hi=m;break}}
    const off=m=>marks[m[0]]-m[11];
    const d=lo&&hi?off(lo)+(off(hi)-off(lo))*(g[11]-lo[11])/((hi[11]-lo[11])||1):lo?off(lo):hi?off(hi):0;
    const end=Math.max(...G.filter(m=>m[10]===g[10]).map(m=>m[11]))+10; // never start past the video's last goal
    return Math.min(end,Math.max(0,Math.round(g[11]+d)));
  }
  const direct=g=>g[10]?`https://www.youtube.com/watch?v=${g[10]}&t=${start(g)}s`:'';
  const mmss=t=>`${Math.floor(t/60)}:${String(Math.floor(t%60)).padStart(2,'0')}`;
  let G=null,hits=[],shown=PAGE,busy=false;
  const row=g=>`<div class="cr-row"><b class="cr-n">${g[0]}</b><div class="cr-i"><b>${esc(g[2])} v ${esc(g[3])}</b>
    <small>${day(g[1])} · ${esc(g[4])} · ${g[5]}</small><small>Made it ${g[6]} · final ${esc(g[7])}${g[8]?` · ${g[8]}'`:''}${g[9]?` · ${g[9]}`:''}</small>${marks[g[0]]!=null?'<small class="cr-set">✓ starts 3 s before the goal</small>':g[12]>2?`<small class="cr-est">${g[12]===3?'≈ start time estimated':'Match highlights'}</small>`:''}</div>
    <div class="cr-l"><a class="${direct(g)?'':'alt'}" href="${esc(direct(g)||search(g))}" target="_blank" rel="noopener" aria-label="${direct(g)?'Watch':'Search YouTube for'} goal ${g[0]}">${direct(g)?'▶ Video':'Search'}</a><button type="button" class="alt" data-set="${g[0]}" aria-label="Set the start for goal ${g[0]}">Set start</button></div></div>`;
  function draw(){
    $('cr-list').innerHTML=hits.slice(0,shown).map(row).join('')||'<p class="hint">No goals match those filters.</p>';
    $('cr-count').textContent=`${hits.length} goal${hits.length===1?'':'s'}`;
    $('cr-more').hidden=shown>=hits.length;
  }
  function filter(){
    if(!G)return;
    const q=plain($('cr-q').value.trim()),t=$('cr-team').value,y=$('cr-year').value,c=$('cr-comp').value,num=/^#?\d{1,4}$/.test(q)?+q.replace('#',''):0;
    hits=G.filter(g=>(!t||g[2]===t)&&(!y||g[1].startsWith(y))&&(!c||g[4]===c)&&(!q||(num?(q.length===4?g[1].startsWith(q):g[0]===num):plain(g.slice(0,10).join(' ')).includes(q))));
    if($('cr-sort').value==='new')hits.reverse();
    shown=PAGE;draw();
  }
  /* ---- Set start: player with a "Goal is here" button ---- */
  const box=$('cr-set'),say=t=>$('cr-set-msg').textContent=t;let cur=null,player=null,ready=false,api=null;
  const loadApi=()=>api||(api=new Promise((ok,no)=>{if(window.YT?.Player)return ok();
    window.onYouTubeIframeAPIReady=ok;const x=document.createElement('script');x.src='https://www.youtube.com/iframe_api';x.onerror=()=>{api=null;no()};document.head.append(x)}));
  const typed=()=>{const m=$('cr-set-time').value.trim().match(/^(?:(\d+):)?(\d+):(\d{1,2})$/);return m?(+m[1]||0)*3600+ +m[2]*60+ +m[3]:null};
  const NOPLAY='This video can\'t play here. Open it in YouTube, note the time of the goal, and type it below.';
  async function open(n){
    cur=G[n-1];ready=false;const t=start(cur);
    $('cr-set-title').textContent=`Goal ${n} · ${cur[2]} v ${cur[3]}`;$('cr-set-yt').href=direct(cur);$('cr-set-time').value='';
    $('cr-set-undo').hidden=marks[n]==null;say('Tap “Goal is here” as the ball goes in.');
    $('cr-player').innerHTML='<div id="cr-yt"></div>';box.hidden=false;history.pushState({crSet:1},'');
    try{await loadApi()}catch{return say(NOPLAY)}
    if(box.hidden||cur[0]!==n)return;
    player=new YT.Player('cr-yt',{videoId:cur[10],playerVars:{start:t,autoplay:1,playsinline:1,rel:0},events:{onReady:()=>{ready=true},onError:()=>{ready=false;say(NOPLAY)}}});
  }
  function hide(){if(box.hidden)return;box.hidden=true;try{player?.destroy()}catch{}player=null;ready=false;$('cr-player').innerHTML='';draw()}
  const close=()=>{history.state?.crSet?history.back():hide()};
  addEventListener('popstate',hide);
  function mark(t){
    marks[cur[0]]=Math.max(0,Math.floor(t)-3);const ok=keep();$('cr-set-undo').hidden=false;$('cr-set-yt').href=direct(cur);
    say(ok?`Saved. The video now starts at ${mmss(marks[cur[0]])}.`:'Set for now, but this browser would not save it.');
  }
  $('cr-set-here').onclick=()=>{if(!ready)return say('The video isn\'t playing here. Type the time of the goal below.');mark(player.getCurrentTime())};
  $('cr-set-save').onclick=()=>{const t=typed();t==null?say('Type the time like 5:09.'):mark(t)};
  $('cr-set-back').onclick=()=>{if(ready)player.seekTo(Math.max(0,player.getCurrentTime()-10),true)};
  $('cr-set-fwd').onclick=()=>{if(ready)player.seekTo(player.getCurrentTime()+10,true)};
  $('cr-set-undo').onclick=()=>{delete marks[cur[0]];keep();$('cr-set-undo').hidden=true;$('cr-set-yt').href=direct(cur);say('Mark removed.')};
  $('cr-set-close').onclick=close;box.addEventListener('click',e=>{if(e.target===box)close()});
  addEventListener('keydown',e=>{if(e.key==='Escape'&&!box.hidden)close()});
  $('cr-list').addEventListener('click',e=>{const b=e.target.closest('[data-set]');if(b)open(+b.dataset.set)});
  $('cr-copy').onclick=async()=>{const n=Object.keys(marks).length,t=JSON.stringify(marks);if(!n)return $('cr-copy-msg').textContent='No starts set yet.';
    try{await navigator.clipboard.writeText(t);$('cr-copy-msg').textContent=`Copied ${n}. Paste them to Claude to fix them for every device.`}catch{$('cr-copy-msg').textContent=t}};
  async function load(){
    if(G||busy)return;busy=true;$('cr-count').textContent='Loading goals…';
    try{
      const r=await fetch('ronaldo/goals.json');if(!r.ok)throw Error(r.status);G=await r.json();
      const opts=(id,vals)=>$(id).insertAdjacentHTML('beforeend',vals.map(v=>`<option>${esc(v)}</option>`).join(''));
      opts('cr-team',[...new Set(G.map(g=>g[2]))]);opts('cr-year',[...new Set(G.map(g=>g[1].slice(0,4)))].reverse());opts('cr-comp',[...new Set(G.map(g=>g[4]))].sort());
      const last=G[G.length-1];$('cr-total').textContent=G.length;$('cr-left').textContent=Math.max(0,1000-G.length);$('cr-last').textContent=day(last[1]).replace(/ \d{4}$/,'');
      $('cr-bar').style.width=Math.min(100,G.length/10)+'%';filter();
    }catch(e){$('cr-count').textContent='Could not load the goals. Check the connection and open it again.'}
    busy=false;
  }
  $('cr-q').addEventListener('input',filter);
  ['cr-team','cr-year','cr-comp','cr-sort'].forEach(i=>$(i).addEventListener('change',filter));
  $('cr-more').onclick=()=>{shown+=PAGE;draw()};
  $('cr-rand').onclick=()=>{if(!G)return;hits=[G[Math.floor(Math.random()*G.length)]];shown=PAGE;draw()};
  $('cr-clear').onclick=()=>{['cr-q','cr-team','cr-year','cr-comp'].forEach(i=>$(i).value='');$('cr-sort').value='new';filter()};
  new MutationObserver(()=>{if(tab.classList.contains('active'))load()}).observe(tab,{attributes:true,attributeFilter:['class']});
  if(tab.classList.contains('active'))load();
})();
