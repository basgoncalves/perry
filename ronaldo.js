/* Ronaldo sheet (Games tab, ronaldo.html): every senior career goal, filterable, with video links.
   Data: ronaldo/goals.json, rows of [n, date, team, opponent, competition, venue, score after goal, result, minute, type,
   YouTube id, start second, how sure: 1 time listed by the uploader, 2 later goal of the same match (spread evenly), 3 estimate, 4 match highlights from the start]. */
(()=>{
  const tab=document.getElementById('tab-ronaldo');if(!tab)return;
  const $=id=>document.getElementById(id),PAGE=60,LAST_PAGE=985; // 1000cristiano.com has pages for goals 1–985
  const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const plain=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  const day=d=>new Date(d+'T12:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'});
  const month=d=>new Date(d+'T12:00:00').toLocaleDateString('en-GB',{month:'long',year:'numeric'});
  const page=g=>g[0]<=LAST_PAGE?`https://1000cristiano.com/en/goal/${g[0]}/`:'';
  const search=g=>'https://www.youtube.com/results?search_query='+encodeURIComponent(`Cristiano Ronaldo goal ${g[2]} vs ${g[3]} ${g[6].replace('–','-')} ${month(g[1])} ${g[4]}`);
  const direct=g=>g[10]?`https://www.youtube.com/watch?v=${g[10]}&t=${g[11]}s`:'';
  let G=null,hits=[],shown=PAGE,busy=false;
  const row=g=>`<div class="cr-row"><b class="cr-n">${g[0]}</b><div class="cr-i"><b>${esc(g[2])} v ${esc(g[3])}</b>
    <small>${day(g[1])} · ${esc(g[4])} · ${g[5]}</small><small>Made it ${g[6]} · final ${esc(g[7])}${g[8]?` · ${g[8]}'`:''}${g[9]?` · ${g[9]}`:''}</small>${g[12]>2?`<small class="cr-est">${g[12]===3?'≈ start time estimated':'Match highlights'}</small>`:''}</div>
    <div class="cr-l"><a class="${direct(g)?'':'alt'}" href="${esc(direct(g)||search(g))}" target="_blank" rel="noopener" aria-label="${direct(g)?'Watch':'Search YouTube for'} goal ${g[0]}">${direct(g)?'▶ Video':'Search'}</a>${page(g)?`<a class="alt" href="${page(g)}" target="_blank" rel="noopener" aria-label="Goal ${g[0]} page">Goal page</a>`:''}</div></div>`;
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
