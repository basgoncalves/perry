import * as brain from './brain.js';
/* Perry Online — personal finance assistant. All data stays in this browser (localStorage). */
'use strict';
const $ = s => document.querySelector(s);
const KEY = 'perry.v1';
const CATS = ['Groceries','Eating out','Transport','Housing','Bills','Shopping','Health','Entertainment','Travel','Subscriptions','Income','Transfers','Other'];
const RULES = [
  ['Groceries', /continente|pingo doce|lidl|aldi|billa|spar|hofer|mercadona|carrefour|intermarch|auchan|rewe|penny|minipre|supermarket|grocer/i],
  ['Eating out', /restaur|caf[eé]|bar |pizza|burger|mcdonald|kfc|uber ?eats|glovo|bolt food|wolt|lieferando|starbucks|sushi|padaria|pastelaria/i],
  ['Transport', /uber|bolt|taxi|cp |comboio|metro|carris|wiener linien|[öo]bb|galp|repsol|bp |shell|fuel|parking|via verde|bus|train/i],
  ['Housing', /rent|renda|miete|landlord|mortgage|hipoteca/i],
  ['Bills', /edp|endesa|wien energie|electric|water|[áa]gua|gas |internet|meo|nos |vodafone|a1 |magenta|insurance|seguro|versicherung/i],
  ['Subscriptions', /netflix|spotify|disney|hbo|apple\.com|icloud|google|youtube|amazon prime|chatgpt|anthropic|claude|patreon|github/i],
  ['Shopping', /amazon|zalando|ikea|fnac|worten|primark|zara|h&m|decathlon|mediamarkt|aliexpress|shein/i],
  ['Health', /farm[áa]cia|pharm|apotheke|clinic|doctor|dentist|hospital|gym|ginásio/i],
  ['Entertainment', /cinema|steam|playstation|xbox|nintendo|ticket|concert|museum/i],
  ['Travel', /booking|airbnb|ryanair|tap |easyjet|lufthansa|austrian|hotel|wizz/i],
  ['Income', /salary|sal[áa]rio|gehalt|payroll|universit|vencimento/i],
  ['Transfers', /transfer|transf|mb way|revolut|wise|paypal|sepa/i],
];
// Rates checked 2026-10-30. r = gross %/yr. Edit in-app; user overrides saved locally.
const INVEST = [
  {id:'pt-bk',  g:'PT', n:'Bankinter BK Mini (12m)',          r:5.00, risk:'Very low', d:'Term deposit, min €100. New clients & new money only — promo, not renewable at this rate.'},
  {id:'pt-bai', g:'PT', n:'BAI Europa Não Mobilizável (12m)', r:3.05, risk:'Very low', d:'Term deposit, min €1,000. Cannot withdraw early.'},
  {id:'pt-nb',  g:'PT', n:'Novo Banco Novos Recursos (12m)',  r:3.00, risk:'Very low', d:'Term deposit, min €100, new money only.'},
  {id:'pt-bis', g:'PT', n:'Bison Bank Rendimento Premium (12m)',r:3.00,risk:'Very low', d:'Term deposit, min €5,000, new money only.'},
  {id:'pt-big', g:'PT', n:'Big-bank standard deposit (CGD/BCP/BPI/Santander)', r:1.50, risk:'Very low', d:'Typical untargeted rate at the large banks is well below the promo offers — estimate; check your bank.'},
  {id:'pt-ca',  g:'PT', n:'Certificados de Aforro Série F',   r:2.50, risk:'Very low', d:'State savings certificates (via CTT/AforroNet). Base rate 2.5% (Oct 2026), tied to 3m Euribor, plus small permanence bonuses. Redeemable after 3 months.'},
  {id:'pt-ot',  g:'PT', n:'Obrigações do Tesouro 10y (OT)',   r:3.15, risk:'Low',      d:'Portuguese government bonds via a broker. ~2.75% (2y), ~2.9% (5y), ~3.15% (10y). Price moves if sold before maturity.'},
  {id:'pt-otrv',g:'PT', n:'OTRV retail floating bonds',       r:3.80, risk:'Low',      d:'Retail government bonds paying 6m Euribor + spread (~3.8% gross recently). Only when a new series is issued.'},
  {id:'at-bs1', g:'AT', n:'Bundesschatz 12 months',           r:2.85, risk:'Very low', d:'Austrian Treasury direct savings (bundesschatz.at), free, from €100. Sep 2026 rate.'},
  {id:'at-bs10',g:'AT', n:'Bundesschatz 10 years',            r:3.40, risk:'Very low', d:'Fixed 10 years with the Republic of Austria. 4y: 3.00%, 6m: 2.60%.'},
  {id:'at-big', g:'AT', n:'Bigbank Festgeld (12m+)',          r:3.50, risk:'Very low', d:'Top Festgeld in Austria (Oct 2026), 12–120 months. Covered by Estonian deposit guarantee.'},
  {id:'at-kk',  g:'AT', n:'Kommunalkredit Invest (5–10y)',    r:3.40, risk:'Very low', d:'Austrian bank, Festgeld 3.00% (12m) up to 3.40% (60–120m).'},
  {id:'at-sant',g:'AT', n:'Santander BestFix (24–36m)',       r:3.00, risk:'Very low', d:'Santander Consumer Bank AT, 2.90% for 12m, 3.00% for 24–36m.'},
  {id:'at-tg',  g:'AT', n:'Bigbank Tagesgeld (promo)',        r:4.00, risk:'Very low', d:'Instant-access savings, 4.00% promo for 4 months only, then lower.'},
  {id:'mk-world',g:'MK',n:'Global stocks ETF (MSCI World)',   r:13.1, risk:'High',     d:'+13.1% over the last 12 months (to 28 Oct 2026). Long-run average closer to 7–8%; falls of 30%+ happen.'},
  {id:'mk-sp',  g:'MK', n:'US stocks ETF (S&P 500)',          r:13.7, risk:'High',     d:'+13.7% year-to-date 2026 (USD). Euro returns differ with the exchange rate.'},
  {id:'mk-gold',g:'MK', n:'Gold',                             r:-5,   risk:'Medium–high',d:'Among 2026\'s weakest assets (negative YTD). Set your own estimate — rate is a placeholder.'},
  {id:'mk-btc', g:'MK', n:'Bitcoin',                          r:-10,  risk:'Very high', d:'Among 2026\'s weakest assets (negative YTD). Extremely volatile — placeholder rate, edit it.'},
];
const FLAG={PT:'🇵🇹',AT:'🇦🇹',MK:'🌍'};
function rateOf(o){return (S.rates&&S.rates[o.id]!=null)?S.rates[o.id]:o.r}
function onChart(o){return S.inv&&S.inv[o.id]!=null?S.inv[o.id]:['pt-bk','pt-ca','pt-ot','at-bs10','at-big','mk-world'].includes(o.id)}

let S = load();
function blank(){return {tx:[],budgets:{},holdings:[],goals:[],settings:{key:'',voice:true}}}
function load(){try{return Object.assign(blank(),JSON.parse(localStorage.getItem(KEY))||{})}catch{return blank()}}
function save(){try{localStorage.setItem(KEY,JSON.stringify(S))}catch{}}
const eur = n => (n<0?'−':'')+'€'+Math.abs(n).toLocaleString('en-IE',{maximumFractionDigits:0});
const eur2 = n => (n<0?'−':'')+'€'+Math.abs(n).toLocaleString('en-IE',{minimumFractionDigits:2,maximumFractionDigits:2});
const ym = d => d.slice(0,7);
const thisMonth = () => new Date().toISOString().slice(0,7);
const categorise = desc => (RULES.find(([,re])=>re.test(desc))||['Other'])[0];
const esc = s => String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

/* ---------- tabs ---------- */
(()=>{const o=document.getElementById('orbit');if(!o)return;const items=[...document.querySelectorAll('.tabs button')].filter(b=>b.dataset.tab!=='home');
  items.forEach((b,i)=>{const a=-Math.PI/2+i*2*Math.PI/items.length,el=document.createElement('button');el.className='bub';el.dataset.go=b.dataset.tab;
    el.style.left=(50+40*Math.cos(a))+'%';el.style.top=(50+40*Math.sin(a))+'%';el.style.animationDelay=(-i*.6)+'s';
    el.innerHTML=`<b>${b.childNodes[0].textContent.trim()}</b>${b.querySelector('span').textContent}`;o.appendChild(el)});
  o.addEventListener('click',e=>{const t=e.target.closest('[data-go]');if(t)show(t.dataset.go)})})();
document.querySelectorAll('.tabs button').forEach(b=>b.onclick=()=>{window._finClick=!!b.dataset.group;show(b.dataset.tab)});
const FINT=['spend','port','goals','invest','plan'];let lastFin='spend';
document.querySelectorAll('#finnav button').forEach(b=>b.onclick=()=>show(b.dataset.f));
function show(t){
  if(t==='spend'&&FINT.includes(lastFin)&&window._finClick){t=lastFin}window._finClick=false;
  if(FINT.includes(t))lastFin=t;const fn=document.getElementById('finnav');if(fn){fn.hidden=!FINT.includes(t);fn.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.f===t))}
  document.querySelectorAll('.tabs button').forEach(b=>b.classList.toggle('on',b.dataset.tab===t||(b.dataset.group||'').split(' ').includes(t)));
  document.querySelectorAll('.tab').forEach(s=>s.classList.toggle('active',s.id==='tab-'+t));
  document.querySelectorAll('#tab-'+t+' iframe[data-src]').forEach(f=>{if(!f.src)f.src=f.dataset.src});
  // Each page gets its own history entry, so the phone's back button returns to the previous page.
  // (A #stock=… link belongs to Market and keeps its own address.)
  if(location.hash!=='#'+t&&!(t==='market'&&location.hash.startsWith('#stock=')))history.pushState(null,'','#'+t);
  render();
  window.renderMarket?.();
}

/* ---------- CSV import ---------- */
function parseCSV(text){
  const sep = (text.split('\n')[0].match(/;/g)||[]).length > (text.split('\n')[0].match(/,/g)||[]).length ? ';' : ',';
  const rows=[];let row=[],cur='',q=false;
  for(let i=0;i<text.length;i++){const c=text[i];
    if(q){if(c=='"'&&text[i+1]=='"'){cur+='"';i++}else if(c=='"')q=false;else cur+=c}
    else if(c=='"')q=true;else if(c==sep){row.push(cur);cur=''}
    else if(c=='\n'||c=='\r'){if(c=='\r'&&text[i+1]=='\n')i++;row.push(cur);rows.push(row);row=[];cur=''}
    else cur+=c}
  if(cur||row.length){row.push(cur);rows.push(row)}
  return rows.filter(r=>r.some(x=>x.trim()));
}
function num(s){if(s==null)return NaN;s=String(s).replace(/[€\s]/g,'');
  if(/,\d{1,2}$/.test(s))s=s.replace(/\./g,'').replace(',','.');else s=s.replace(/,/g,'');return parseFloat(s)}
function toISO(s){s=String(s).trim();let m;
  if(m=s.match(/^(\d{4})-(\d{2})-(\d{2})/))return m.slice(1).join('-');
  if(m=s.match(/^(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})/)){let y=m[3].length==2?'20'+m[3]:m[3];return `${y}-${m[2].padStart(2,'0')}-${m[1].padStart(2,'0')}`}
  const d=new Date(s);return isNaN(d)?null:d.toISOString().slice(0,10)}
function importCSV(text){
  const rows=parseCSV(text);if(rows.length<2)return 0;
  const h=rows[0].map(x=>x.toLowerCase().trim());
  const find=re=>h.findIndex(x=>re.test(x));
  const iD=find(/date|data|datum|booking/), iDesc=find(/desc|merchant|name|payee|details|text|movimento|buchung|verwendung/);
  const iAmt=find(/^amount|montante|valor|betrag|^value/), iOut=find(/debit|débito|out|soll|withdraw/), iIn=find(/credit|crédito|^in$|haben|deposit/);
  let n=0;
  for(const r of rows.slice(1)){
    const date=toISO(r[iD>=0?iD:0]);if(!date)continue;
    let amt=iAmt>=0?num(r[iAmt]):(num(r[iIn])||0)-(Math.abs(num(r[iOut]))||0);
    if(isNaN(amt)||amt===0)continue;
    const desc=(r[iDesc>=0?iDesc:1]||'').trim()||'—';
    if(S.tx.some(t=>t.date==date&&t.amt==amt&&t.desc==desc))continue;
    S.tx.push({id:Date.now()+Math.random(),date,desc,amt,cat:amt>0&&categorise(desc)==='Other'?'Income':categorise(desc)});n++}
  save();return n;
}
$('#csv').onchange=async e=>{const f=e.target.files[0];if(!f)return;
  const n=importCSV(await f.text());say(`Imported ${n} new transactions from ${f.name}.`,true);e.target.value='';render()};

/* ---------- spending ---------- */
function monthTx(m){return S.tx.filter(t=>ym(t.date)===m)}
function catTotals(m){const o={};monthTx(m).filter(t=>t.amt<0&&t.cat!=='Transfers').forEach(t=>o[t.cat]=(o[t.cat]||0)-t.amt);return o}
let charts={};
function chart(id,cfg){charts[id]?.destroy();if(window.Chart)charts[id]=new Chart($(id),cfg)}
window.Chart && (Chart.defaults.color='#7d97ab', Chart.defaults.borderColor='#16314a');
const PAL=['#3fd8ff','#3ee59a','#ffc24a','#ff5a6a','#b48cff','#ff8fd1','#6fa8ff','#9be15d','#ff9f43','#54e0c7','#c0c9d4','#8a7dff','#e0e070'];

function renderSpend(){
  const months=[...new Set([thisMonth(),...S.tx.map(t=>ym(t.date))])].sort().reverse();
  const sel=$('#month'),cur=sel.value||months[0];
  sel.innerHTML=months.map(m=>`<option ${m==cur?'selected':''}>${m}</option>`).join('');
  const tx=monthTx(cur).filter(t=>t.cat!=='Transfers');
  const out=-tx.filter(t=>t.amt<0).reduce((a,t)=>a+t.amt,0), inc=tx.filter(t=>t.amt>0).reduce((a,t)=>a+t.amt,0);
  $('#k-out').textContent=eur(out);$('#k-in').textContent=eur(inc);
  $('#k-net').textContent=eur(inc-out);$('#k-net').className=inc-out>=0?'pos':'neg';
  const ct=catTotals(cur),labels=Object.keys(ct).sort((a,b)=>ct[b]-ct[a]);
  chart('#c-cat',{type:'doughnut',data:{labels,datasets:[{data:labels.map(l=>ct[l]),backgroundColor:PAL,borderWidth:0}]},options:{plugins:{legend:{position:'right',labels:{boxWidth:10}}}}});
  const opts=CATS.map(c=>`<option>${c}</option>`).join('');
  $('#b-cat').innerHTML=CATS.filter(c=>!['Income','Transfers'].includes(c)).map(c=>`<option>${c}</option>`).join('');
  if(!$('#t-cat').options.length)$('#t-cat').innerHTML=opts;
  $('#budgets').innerHTML=Object.entries(S.budgets).map(([c,b])=>{const s=ct[c]||0,p=Math.min(100,s/b*100);
    return `<div class="item"><span>${esc(c)}</span><span class="${s>b?'neg':''}">${eur(s)} / ${eur(b)} <button class="x" data-b="${esc(c)}">×</button></span></div><div class="bar"><i class="${s>b?'over':''}" style="width:${p}%"></i></div>`}).join('')||'<p class="hint">No budgets yet.</p>';
  $('#txlist').innerHTML=monthTx(cur).sort((a,b)=>b.date.localeCompare(a.date)).map(t=>
    `<div class="item"><span>${esc(t.desc)}<small>${t.date} · <select data-c="${t.id}" style="width:auto;padding:2px;font-size:11px">${CATS.map(c=>`<option ${c==t.cat?'selected':''}>${c}</option>`).join('')}</select></small></span><span class="${t.amt<0?'':'pos'}">${eur2(t.amt)} <button class="x" data-t="${t.id}">×</button></span></div>`).join('')||'<p class="hint">Import a bank CSV or add a transaction.</p>';
}
$('#month').onchange=render;
$('#budgets').onclick=e=>{if(e.target.dataset.b){delete S.budgets[e.target.dataset.b];save();render()}};
$('#txlist').onclick=e=>{if(e.target.dataset.t){S.tx=S.tx.filter(t=>t.id!=e.target.dataset.t);save();render()}};
$('#txlist').onchange=e=>{const t=S.tx.find(t=>t.id==e.target.dataset.c);if(t){t.cat=e.target.value;save();render()}};
$('#f-budget').onsubmit=e=>{e.preventDefault();const a=+$('#b-amt').value;if(a>0){S.budgets[$('#b-cat').value]=a;save();$('#b-amt').value='';render()}};
$('#t-date').value=new Date().toISOString().slice(0,10);
$('#f-tx').onsubmit=e=>{e.preventDefault();const desc=$('#t-desc').value;
  S.tx.push({id:Date.now(),date:$('#t-date').value,desc,amt:+$('#t-amt').value,cat:$('#t-cat').value});
  save();$('#t-desc').value=$('#t-amt').value='';render()};
$('#t-desc').oninput=e=>{$('#t-cat').value=categorise(e.target.value)};

/* ---------- portfolio ---------- */
function portTotals(){let v=0,c=0;S.holdings.forEach(h=>{v+=h.qty*(h.price||h.cost);c+=h.qty*h.cost});return{v,c,g:v-c}}
function renderPort(){
  const {v,c,g}=portTotals();
  $('#p-val').textContent=eur(v);$('#p-cost').textContent=eur(c);
  $('#p-gain').textContent=eur(g)+(c?` (${(g/c*100).toFixed(1)}%)`:'');$('#p-gain').className=g>=0?'pos':'neg';
  chart('#c-port',{type:'doughnut',data:{labels:S.holdings.map(h=>h.sym),datasets:[{data:S.holdings.map(h=>h.qty*(h.price||h.cost)),backgroundColor:PAL,borderWidth:0}]},options:{plugins:{legend:{position:'right',labels:{boxWidth:10}}}}});
  $('#holdings').innerHTML=S.holdings.map((h,i)=>{const p=h.price||h.cost,gg=(p-h.cost)*h.qty;
    return `<div class="item"><span><b>${esc(h.sym)}</b><small>${h.qty} × ${eur2(p)} · bought ${eur2(h.cost)}${h.at?' · '+new Date(h.at).toLocaleString():''}</small></span><span class="${gg>=0?'pos':'neg'}">${eur2(gg)} <button class="x" data-h="${i}">×</button></span></div>`}).join('')||'<p class="hint">No holdings yet.</p>';
  $('#price-hint').textContent=S.settings.key?'Live prices via Finnhub (US tickers work best; EU tickers may need manual prices).':'Add a free Finnhub key in Settings for live prices, or enter prices manually.';
}
$('#holdings').onclick=e=>{if(e.target.dataset.h){S.holdings.splice(+e.target.dataset.h,1);save();render()}};
$('#f-hold').onsubmit=e=>{e.preventDefault();
  S.holdings.push({sym:$('#h-sym').value.trim().toUpperCase(),qty:+$('#h-qty').value,cost:+$('#h-cost').value,price:+$('#h-price').value||0});
  save();e.target.reset();render()};
async function refreshPrices(){
  if(!S.settings.key){say('I need a Finnhub API key in Settings to fetch live prices.',true);return}
  let ok=0;
  for(const h of S.holdings){try{const r=await fetch(`https://finnhub.io/api/v1/quote?symbol=${encodeURIComponent(h.sym)}&token=${encodeURIComponent(S.settings.key)}`);
    const j=await r.json();if(j.c>0){h.price=j.c;h.at=Date.now();ok++}}catch{}}
  save();render();say(`Updated ${ok} of ${S.holdings.length} prices.`,true);
}
$('#refresh').onclick=refreshPrices;

/* ---------- goals ---------- */
function goalETA(g){if(g.saved>=g.target)return'Reached 🎉';if(!g.month)return'Add a monthly amount to project';
  const m=Math.ceil((g.target-g.saved)/g.month),d=new Date();d.setMonth(d.getMonth()+m);
  return `~${m} months · ${d.toLocaleDateString('en-GB',{month:'short',year:'numeric'})}`}
function renderGoals(){
  $('#goals').innerHTML=S.goals.map((g,i)=>{const p=Math.min(100,g.saved/g.target*100);
    return `<div class="item"><span><b>${esc(g.name)}</b><small>${eur(g.saved)} of ${eur(g.target)} · +${eur(g.month)}/mo · ${goalETA(g)}</small></span><span><button class="btn small ghost" data-add="${i}">+ add</button> <button class="x" data-g="${i}">×</button></span></div><div class="bar"><i style="width:${p}%"></i></div>`}).join('')||'<p class="hint">No goals yet.</p>';
}
$('#goals').onclick=e=>{const d=e.target.dataset;
  if(d.g){S.goals.splice(+d.g,1);save();render()}
  if(d.add){const v=+prompt('Add how much (€)?');if(v){S.goals[+d.add].saved+=v;save();render()}}};
$('#f-goal').onsubmit=e=>{e.preventDefault();
  S.goals.push({name:$('#g-name').value,target:+$('#g-target').value,saved:+$('#g-saved').value,month:+$('#g-month').value});save();e.target.reset();render()};

/* ---------- invest ---------- */
function project(start,month,years,rate){const r=rate/100/12;let v=start,out=[start];
  for(let i=1;i<=years*12;i++){v=v*(1+r)+month;if(i%12==0)out.push(v)}return out}
// Annual average consumer inflation (%): Portugal INE IPC, Austria Statistik Austria VPI.
const INFL={PT:{2015:0.5,2016:0.6,2017:1.4,2018:1.0,2019:0.3,2020:0.0,2021:1.3,2022:7.8,2023:4.3,2024:2.4,2025:2.3},
            AT:{2015:0.9,2016:0.9,2017:2.1,2018:2.0,2019:1.5,2020:1.4,2021:2.8,2022:8.6,2023:7.8,2024:2.9,2025:3.6}};
(function(){const avg=(c,n)=>{const ys=Object.keys(INFL[c]).slice(-n);return ys.reduce((a,y)=>a+INFL[c][y],0)/ys.length};
  const grp=(c,name)=>`<optgroup label="${name}">`+[5,10].map(n=>`<option value="${avg(c,n).toFixed(2)}">${c} ${n}-yr average (${avg(c,n).toFixed(1)}%)</option>`).join('')+
    Object.keys(INFL[c]).reverse().map(y=>`<option value="${INFL[c][y]}">${c} ${y} (${INFL[c][y]}%)</option>`).join('')+'</optgroup>';
  $('#i-infl').innerHTML=`<option value="2" selected>ECB target (2.0%)</option><option value="0">No inflation (0%)</option>`+grp('PT','🇵🇹 Portugal')+grp('AT','🇦🇹 Austria');
  try{const v=localStorage.getItem('perry.infl');if(v)$('#i-infl').value=v}catch{}
  $('#i-infl').addEventListener('change',e=>{try{localStorage.setItem('perry.infl',e.target.value)}catch{}});
})();
function renderInvest(){
  const st=+$('#i-start').value||0,mo=+$('#i-month').value||0,y=Math.max(1,Math.min(60,+$('#i-years').value||1)),inf=+$('#i-infl').value||0;
  const tx=$('#i-tax').value==='PT'?.28:$('#i-tax').value==='AT'?.275:0,reg=$('#i-region').value;
  $('#i-yl').textContent=y;
  const list=INVEST.filter(o=>reg==='all'||o.g===reg);
  const net=o=>rateOf(o)>0?rateOf(o)*(1-tx):rateOf(o); // tax only on gains
  const labels=[...Array(y+1).keys()].map(i=>'Y'+i),paid=st+mo*12*y;
  const shown=list.filter(onChart);
  chart('#c-grow',{type:'line',data:{labels,datasets:[{label:'Paid in',data:labels.map((_,i)=>st+mo*12*i),borderColor:'#7d97ab',borderDash:[4,4],pointRadius:0},
    ...shown.map((o,i)=>({label:o.n.replace(/ \(.*\)/,''),data:project(st,mo,y,net(o)),borderColor:PAL[i%PAL.length],pointRadius:0,tension:.2}))]},
    options:{plugins:{legend:{labels:{boxWidth:10,font:{size:10}}}},scales:{y:{ticks:{callback:v=>'€'+(v/1000).toFixed(0)+'k'}}}}});
  const res=list.map(o=>({o,f:project(st,mo,y,net(o)).at(-1)})).sort((a,b)=>b.f-a.f);
  $('#grow-out').innerHTML=res.map(({o,f})=>`<div class="item"><span>${FLAG[o.g]} ${esc(o.n)}<small>${rateOf(o)}% gross · ${net(o).toFixed(2)}% after tax · risk ${o.risk}</small></span><span class="${f>=paid?'pos':'neg'}">${eur(f)}<small>gain ${eur(f-paid)} · ${eur(f/Math.pow(1+inf/100,y))} today</small></span></div>`).join('')+
    `<div class="item"><span>Total paid in</span><span>${eur(paid)}</span></div>`;
  $('#options').innerHTML=['PT','AT','MK'].filter(g=>reg==='all'||g===reg).map(g=>`<h3>${FLAG[g]} ${{PT:'Portugal',AT:'Austria',MK:'Markets (last 12 months)'}[g]}</h3>`+
    INVEST.filter(o=>o.g===g).map(o=>`<div class="opt"><label class="check"><input type="checkbox" data-on="${o.id}" ${onChart(o)?'checked':''}> <b>${esc(o.n)}</b></label>
      <div><span class="tag">Risk: ${o.risk}</span><span class="tag">Rate <input data-r="${o.id}" type="number" step="0.05" value="${rateOf(o)}" style="width:62px;padding:2px 4px;font-size:11px;display:inline">%</span></div><p>${esc(o.d)}</p></div>`).join('')).join('');
}
$('#options').addEventListener('change',e=>{const d=e.target.dataset;
  if(d.on){S.inv=S.inv||{};S.inv[d.on]=e.target.checked}
  if(d.r){S.rates=S.rates||{};S.rates[d.r]=+e.target.value}
  save();renderInvest()});
$('#i-reset').onclick=()=>{S.rates={};S.inv={};save();renderInvest()};
['#i-start','#i-month','#i-years','#i-infl','#i-tax','#i-region'].forEach(s=>$(s).oninput=$(s).onchange=renderInvest);

/* ---------- investment plan (what-if planner; shows outcomes, recommends nothing) ---------- */
const PLAN_DEF={amt:30000,years:3,dep:2.5,tax:28,share:33,sc:[-14.5,0,10,15],q:{},auto:true,lim:0};
// S&P 500 total return, every rolling holding period 1975–2025 (Clark.com, NYU Stern data): [years, worst %/yr, best %/yr, % of periods that lost money]
const PLAN_HIST=[[1,-36.55,37.2,18],[3,-14.47,30.85,12],[5,-2.32,28.3,11],[10,-1.36,19.05,5],[15,4.19,18.8,0],[20,5.57,17.7,0],[30,9.55,13.62,0]];
function planHist(y){const H=PLAN_HIST;if(y<=H[0][0])return H[0];if(y>=H.at(-1)[0])return H.at(-1);const i=H.findIndex(r=>r[0]>=y),a=H[i-1],b=H[i],f=(y-a[0])/(b[0]-a[0]);
  return [y,a[1]+(b[1]-a[1])*f,a[2]+(b[2]-a[2])*f,a[3]+(b[3]-a[3])*f]}
function planOpt(amt,y,dep,tax,sc,lim){const D=planEnd(1,y,dep,tax,0,0).total,B=planEnd(1,y,dep,tax,100,sc[0]).total,A=planEnd(1,y,dep,tax,100,sc[2]).total,fl=1-lim/100;
  if(A<=D)return {s:0,why:'In your Average scenario the deposit ends ahead of the market, so more market adds risk without adding expected return.'};
  if(B>=fl)return {s:100,why:'Even the worst scenario for these years stays inside your limit, so nothing caps the market share.'};
  if(D<=fl)return {s:100,why:'Your limit is wider than the worst scenario allows for.'};
  return {s:Math.max(0,Math.min(100,Math.floor(100*(D-fl)/(D-B)+1e-9))),why:''}}
const PLAN_SC=['Bad (like 2000–02)','Flat','Average','Strong (like 2024–26)'];
const PLAN_Q=['Could I watch the market part fall by a third and not sell?','Do I need all of it back on a fixed date, or could I wait longer?','Is my emergency money kept separate from this?','Does my money count as "new money" for the promotional deposit?','Have I confirmed today\'s rates in the bank app?'];
function planS(){S.plan=Object.assign({},PLAN_DEF,S.plan||{});S.plan.sc=(S.plan.sc||PLAN_DEF.sc).slice(0,4);S.plan.q=S.plan.q||{};return S.plan}
function planEnd(amt,years,dep,tax,share,m){const t=tax/100,mk=amt*share/100,dp=amt-mk;
  const d=dp*Math.pow(1+dep/100*(dep>0?1-t:1),years),g=mk*Math.pow(1+m/100,years),gn=g>mk?g-(g-mk)*t:g;return {d,m:gn,total:d+gn}}
function renderPlan(){if(!$('#p-amt'))return;const P=planS(),foc=document.activeElement;
  [['#p-amt','amt'],['#p-years','years'],['#p-dep','dep'],['#p-tax','tax'],['#p-share','share']].forEach(([s,k])=>{if($(s)!==foc)$(s).value=P[k]});
  const y=Math.max(1,Math.min(30,+P.years||1)),amt=Math.max(0,+P.amt||0),H=planHist(y);
  if(P.auto){P.sc[0]=+H[1].toFixed(2);P.sc[3]=+H[2].toFixed(2)}
  const SC=P.auto?[`Worst ${y}-yr stretch`,'Flat','Average',`Best ${y}-yr stretch`]:PLAN_SC;
  $('#p-auto').checked=!!P.auto;if($('#p-lim')!==foc)$('#p-lim').value=P.lim;
  $('#p-hist').textContent=`History for ${y} year${y>1?'s':''} (S&P 500, 1975–2025${PLAN_HIST.some(r=>r[0]===y)?'':', interpolated'}): worst ${H[1].toFixed(1)}%/yr, best +${H[2].toFixed(1)}%/yr, about ${Math.round(H[3])}% of periods ended with a loss.`;
  $('#p-yl').textContent=y;$('#p-share-l').textContent=`${P.share}% · ${eur(amt*P.share/100)} market, ${eur(amt*(100-P.share)/100)} deposit`;
  if(!$('#p-scen').children.length)$('#p-scen').innerHTML=PLAN_SC.map((n,i)=>`<label><span></span><input data-sc="${i}" type="number" step="0.5"></label>`).join('');
  $('#p-scen').querySelectorAll('input').forEach(e=>{const i=+e.dataset.sc;if(e!==foc)e.value=P.sc[i];e.disabled=!!P.auto&&(i===0||i===3);e.previousElementSibling.textContent=SC[i]});
  const run=sh=>P.sc.map(m=>planEnd(amt,y,+P.dep||0,+P.tax||0,sh,+m||0));
  const mine=run(P.share),dep0=run(0),mk100=run(100);
  $('#p-kpis').innerHTML=[[P.auto?'Worst':'Bad',0],['Average',2],[P.auto?'Best':'Strong',3]].map(([n,i])=>{const g=mine[i].total-amt;return `<div><b class="${g>=0?'pos':'neg'}">${g>=0?'+':''}${eur(g)}</b><span>${n}</span></div>`}).join('');
  chart('#c-plan',{type:'bar',data:{labels:SC.map((n,i)=>n.replace(/ \(.*/,'')+' '+(P.sc[i]>0?'+':'')+P.sc[i]+'%'),datasets:[
    {label:'All deposit',data:dep0.map(r=>r.total),backgroundColor:'#7d97ab'},
    {label:`Your split (${P.share}% market)`,data:mine.map(r=>r.total),backgroundColor:'#3fd8ff'},
    {label:'All market',data:mk100.map(r=>r.total),backgroundColor:'#ffc24a'},
    {type:'line',label:'Put in',data:P.sc.map(()=>amt),borderColor:'#d8ecf7',borderDash:[4,4],pointRadius:0}]},
    options:{plugins:{legend:{labels:{boxWidth:10,font:{size:10}}}},scales:{y:{beginAtZero:false,ticks:{callback:v=>'€'+(v/1000).toFixed(0)+'k'}},x:{ticks:{font:{size:10}}}}}});
  const cell=r=>{const g=r.total-amt;return `<span class="${g>=0?'pos':'neg'}">${eur(r.total)}<small>${g>=0?'+':''}${eur(g)} · ${(100*(Math.pow(r.total/(amt||1),1/y)-1)).toFixed(1)}%/yr</small></span>`};
  $('#p-out').innerHTML=SC.map((n,i)=>`<div class="item"><span><b>${n}</b><small>market ${P.sc[i]>0?'+':''}${P.sc[i]}%/yr · deposit part ${eur(mine[i].d)} · market part ${eur(mine[i].m)}</small></span>${cell(mine[i])}</div>`).join('')+
    `<div class="item"><span>All in the deposit<small>same in every scenario</small></span>${cell(dep0[0])}</div>`+
    `<div class="item"><span>All in the market<small>bad → strong</small></span><span>${eur(mk100[0].total)} → ${eur(mk100[3].total)}</span></div>`;
  const inf=+($('#i-infl')?.value||2),need=amt*Math.pow(1+inf/100,y);
  $('#p-infl').textContent=`at ${inf}% a year (set in the Invest tab), ${eur(amt)} today needs to be ${eur(need)} in ${y} years just to buy the same.`;
  const dep=+P.dep||0,tax=+P.tax||0,sc=P.sc.map(v=>+v||0),lim=Math.max(0,Math.min(100,+P.lim||0)),O=planOpt(amt,y,dep,tax,sc,lim),r=sc.map(m=>planEnd(amt,y,dep,tax,O.s,m));
  window._planOpt=O.s;
  $('#p-opt-k').innerHTML=`<div><b>${O.s}%</b><span>market · ${eur(amt*O.s/100)}</span></div><div><b>${100-O.s}%</b><span>deposit · ${eur(amt*(100-O.s)/100)}</span></div>`;
  $('#p-opt').innerHTML=(O.why?`<p class="hint" style="margin:0 0 6px">${O.why}</p>`:'')+SC.map((n,i)=>`<div class="item"><span>${n}<small>market ${sc[i]>0?'+':''}${sc[i]}%/yr</small></span>${cell(r[i])}</div>`).join('');
  $('#p-opt-t').innerHTML=[0,5,10,20,30].map(L=>{const o=planOpt(amt,y,dep,tax,sc,L),w=planEnd(amt,y,dep,tax,o.s,sc[0]).total,av=planEnd(amt,y,dep,tax,o.s,sc[2]).total;
    return `<div class="item"><span>Lose at most ${L}%<small>${o.s}% market · worst ${eur(w)}</small></span><span class="${av>=amt?'pos':'neg'}">${eur(av)}<small>in Average</small></span></div>`}).join('');
  $('#p-q').innerHTML=PLAN_Q.map((q,i)=>`<label class="check item" style="justify-content:flex-start"><input type="checkbox" data-q="${i}" ${P.q[i]?'checked':''}> ${q}</label>`).join('');
}
(()=>{if(!$('#tab-plan'))return;const t=$('#tab-plan');
  t.addEventListener('input',e=>{const P=planS(),id=e.target.id,d=e.target.dataset;
    const k={'p-amt':'amt','p-years':'years','p-dep':'dep','p-tax':'tax','p-share':'share'}[id];
    if(k)P[k]=+e.target.value;else if(id==='p-lim')P.lim=+e.target.value;else if(id==='p-auto')P.auto=e.target.checked;else if(d.sc!=null)P.sc[+d.sc]=+e.target.value;else if(d.q!=null)P.q[d.q]=e.target.checked;else return;
    save();renderPlan()});
  $('#p-use').onclick=()=>{planS().share=window._planOpt||0;save();renderPlan();t.scrollIntoView({behavior:'smooth'})};
  $('#p-reset').onclick=()=>{S.plan=null;save();renderPlan()};
  $('#i-infl')?.addEventListener('change',renderPlan)})();

/* ---------- settings ---------- */
$('#s-key').value=S.settings.key;if(S.settings.voice===undefined)S.settings.voice=true;$('#s-voice').checked=S.settings.voice;
$('#s-key').onchange=e=>{S.settings.key=e.target.value.trim();save();render()};
$('#s-voice').onchange=e=>{S.settings.voice=e.target.checked;save()};
$('#export').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(S,null,1)],{type:'application/json'}));
  a.download=`perry-backup-${new Date().toISOString().slice(0,10)}.json`;a.click()};
$('#import').onchange=async e=>{try{S=Object.assign(blank(),JSON.parse(await e.target.files[0].text()));save();render();say('Backup restored.',true)}catch{alert('Not a valid Perry backup.')}};
$('#wipe').onclick=()=>{if(confirm('Erase all Perry data on this device?')){S=blank();save();render()}};
$('#demo').onclick=()=>{const m=thisMonth(),p=new Date();p.setMonth(p.getMonth()-1);const pm=p.toISOString().slice(0,7);
  const d=[['01','Salary University',2900],['02','Renda Lisboa',-950],['03','Continente',-84.2],['05','Uber',-12.4],['06','Netflix',-13.99],['08','Pingo Doce',-46.1],['09','Restaurante O Zé',-32],['11','EDP',-61.3],['12','Zara',-59.9],['14','Lidl',-38.7],['15','Spotify',-10.99],['16','Galp',-55],['18','Cinema NOS',-14]];
  for(const mm of [pm,m])d.forEach(([dd,desc,amt])=>S.tx.push({id:Math.random(),date:`${mm}-${dd}`,desc,amt:amt*(mm==pm?0.9+Math.random()*.2:1),cat:categorise(desc)}));
  S.budgets={Groceries:250,'Eating out':120,Shopping:100};
  S.holdings=[{sym:'VWCE.DE',qty:20,cost:105,price:122},{sym:'AAPL',qty:5,cost:170,price:0}];
  S.goals=[{name:'Emergency fund',target:6000,saved:2400,month:300},{name:'Trip to Japan',target:3500,saved:900,month:150}];
  save();render();say('Demo data loaded. Try asking me something.',true)};

/* ---------- Perry brain ---------- */
const log=$('#log');
function add(text,who){const d=document.createElement('div');d.className='msg '+who;d.textContent=text;log.appendChild(d);d.scrollIntoView({behavior:'smooth'})}
// Pick the voice once the browser has loaded its list (on Android it arrives late).
let VOICE=null;function pickVoice(){const vs=window.speechSynthesis?speechSynthesis.getVoices():[];
  VOICE=vs.find(v=>/en-GB/i.test(v.lang)&&/male|daniel|george|arthur|rjs/i.test(v.name))||vs.find(v=>/en-GB|en_GB/i.test(v.lang))||vs.find(v=>/^en/i.test(v.lang))||null}
if(window.speechSynthesis){pickVoice();speechSynthesis.onvoiceschanged=pickVoice}
function speak(t){const on=window.speechSynthesis&&(S.settings.voice||live);
  if(!on){if(live)setTimeout(listen,400);return}
  const u=new SpeechSynthesisUtterance(t.replace(/€/g,' euros ').replace(/−/g,'minus ').replace(/—\s*Wikipedia:.*$/s,'').replace(/[•\n]+/g,'. '));
  u.lang='en-GB';u.rate=1.02;if(!VOICE)pickVoice();if(VOICE)u.voice=VOICE;
  let done=false,started=false,poll=null;
  const fin=()=>{if(done)return;done=true;clearInterval(poll);$('#core').classList.remove('talk');if(live)setTimeout(listen,350)};
  u.onstart=()=>{started=true;$('#core').classList.add('talk')};u.onend=fin;u.onerror=fin;
  speechSynthesis.cancel();speechSynthesis.resume();
  // Chrome drops an utterance queued in the same tick as cancel(), so wait a beat.
  setTimeout(()=>{speechSynthesis.speak(u);
    // Android Chrome sometimes never fires onend — poll, but only after speech actually began (or 4 s passed).
    const t0=Date.now();poll=setInterval(()=>{if((started||Date.now()-t0>4000)&&!speechSynthesis.speaking&&!speechSynthesis.pending)fin()},400)},120)}
function say(t,quiet){add(t,'p');if(!quiet)speak(t);$('#status').textContent=t.split('\n')[0].slice(0,60)}
function monthFrom(q){const names=['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec'];
  if(/last month/.test(q)){const d=new Date();d.setMonth(d.getMonth()-1);return d.toISOString().slice(0,7)}
  const i=names.findIndex(n=>q.includes(n));if(i>=0){const y=new Date().getFullYear();return `${i>new Date().getMonth()?y-1:y}-${String(i+1).padStart(2,'0')}`}
  return thisMonth()}
const FIN=/\b(spen[dt]|spending|budgets?|portfolio|holdings?|my (stocks|shares|money|savings|finances|business)|etfs?|goals?|invest\w*|deposits?|bonds?|aforro|bundesschatz|festgeld|income|expens\w*|earn(ed|ings)?|transactions?|groceries|eating out|biz|business plan|coaching|the market|stock market|heat ?map|daddy'?s home|help|what can you do|\d+ (a|per|each) month)\b/;
const WMO={0:'clear sky',1:'mainly clear',2:'partly cloudy',3:'overcast',45:'fog',48:'fog',51:'light drizzle',53:'drizzle',55:'heavy drizzle',61:'light rain',63:'rain',65:'heavy rain',71:'light snow',73:'snow',75:'heavy snow',80:'showers',81:'showers',82:'heavy showers',95:'thunderstorms',96:'thunderstorms with hail',99:'thunderstorms with hail'};
function here(){return new Promise(ok=>{if(!navigator.geolocation)return ok(null);
  navigator.geolocation.getCurrentPosition(p=>ok({lat:p.coords.latitude,lon:p.coords.longitude,name:''}),()=>ok(null),{timeout:8000,maximumAge:6e5})})}
async function weather(q){try{
  const tmq=/tomorrow/.test(q);q=q.replace(/\s*tomorrow\s*/,' ').trim();const city=(q.match(/\bin ([a-zà-ÿ .'-]+?)(?: today| tomorrow| now| this week)?\??$/)||[])[1];let loc=null;
  if(city){const g=await (await fetch('https://geocoding-api.open-meteo.com/v1/search?count=1&name='+encodeURIComponent(city))).json();
    const r=g.results&&g.results[0];if(r){loc={lat:r.latitude,lon:r.longitude,name:r.name};LASTCITY=r.name}}
  loc??=await here();if(!loc)return "I need your location for the weather, my lord — allow location, or ask e.g. \"weather in Vienna\".";
  const d=await (await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${loc.lat}&longitude=${loc.lon}&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code&timezone=auto&forecast_days=2`)).json();
  const tm=tmq,i=tm?1:0,c=d.current,dl=d.daily,w=WMO[dl.weather_code[i]]||'mixed weather',where=loc.name?` in ${loc.name}`:'';
  return tm?`Tomorrow${where}: ${w}, ${Math.round(dl.temperature_2m_min[1])} to ${Math.round(dl.temperature_2m_max[1])}°C, ${dl.precipitation_probability_max[1]}% chance of rain, my lord.`
    :`Right now${where} it's ${Math.round(c.temperature_2m)}°C (feels like ${Math.round(c.apparent_temperature)}°C), ${WMO[c.weather_code]||w}. Today ${Math.round(dl.temperature_2m_min[0])} to ${Math.round(dl.temperature_2m_max[0])}°C, ${dl.precipitation_probability_max[0]}% chance of rain.`+(dl.precipitation_probability_max[0]>=50?' Take an umbrella, my lord.':'')
}catch(e){return "I couldn't reach the weather service, my lord."}}
let LAST='',LASTCITY='';
function answer(raw){
  const q=raw.toLowerCase().replace(/^(hey |ok )?perry[, ]*/,'').trim();const m=monthFrom(q);
  if(/daddy'?s home/.test(q))return "Welcome home, my lord. Session restore runs on the desktop Perry — open it on your PC with Ctrl+Alt+P. Here, all financial systems are online.";
  if(!q||/^(hi|hello|hey|yo)\W*$/.test(q))return "At your service, my lord. Ask me anything — the weather, a question, an idea — or about your money.";
  const tz=q.match(/\b(?:what time|time is it|the time|current time|time)\b.*?\bin (?!the (?:morning|afternoon|evening)\b)([a-zà-ÿ .'-]+?)(?: right now| now| today)?\W*$/);
  if(tz&&!FIN.test(q)&&window.PerryClock)return window.PerryClock.say(tz[1]);
  if(/\b(world (clock|map)|time ?zones?)\b/.test(q)){show('clock');return 'Opening the world clock, my lord.'}
  if(/\b(time is it|the time|what'?s the date|today'?s date|what day is)\b/.test(q))return new Date().toLocaleString('en-GB',{weekday:'long',hour:'2-digit',minute:'2-digit',day:'numeric',month:'long'});
  // Follow-ups: "in Toronto", "and tomorrow?", "what about Paris" right after a weather answer stay on weather.
  const follow=LAST==='weather'&&/^(and |what about |how about |ok |now )?(in [a-zà-ÿ .'-]+|tomorrow|today|there|[a-zà-ÿ'-]+( [a-zà-ÿ'-]+)?)\??$/.test(q)&&!FIN.test(q);
  if(follow||/\b(weather|temperature|rain|raining|forecast|umbrella|sunny|cold outside|hot outside)\b/.test(q)){LAST='weather';
    let w=q.replace(/^(and |what about |how about |ok |now )/,'');if(follow&&!/^in |tomorrow|today|there/.test(w))w='in '+w;
    if(/\bthere\b/.test(w)&&LASTCITY)w=w.replace(/\bthere\b/,'in '+LASTCITY);
    if(follow&&!/\bin /.test(w)&&LASTCITY)w=w.replace(/\?$/,'')+' in '+LASTCITY;
    return weather(w)}
  LAST='';
  // Anything that isn't plainly about the user's own money goes to the general brain.
  if(!FIN.test(q)){window.wakeBrain&&window.wakeBrain();return brain.think(raw.replace(/^(hey |ok )?perry[, ]*/i,'').trim(), financeContext());}
  if(/^help$|what can you do/.test(q))return "Try:\n• How much did I spend this month?\n• Spending on groceries last month\n• Am I over budget?\n• How's my portfolio?\n• How are my goals?\n• If I invest 200 a month for 20 years?\n• Compare investment options";
  const inv=q.match(/(\d[\d.,]*)\D+(?:a |per |each )?month\D+(\d+)\s*year/);
  if(inv){const mo=num(inv[1]),y=+inv[2];return `Investing ${eur(mo)} a month for ${y} years (${eur(mo*12*y)} paid in) could grow to roughly:\n`+
    [...INVEST].map(o=>({o,f:project(0,mo,y,rateOf(o)>0?rateOf(o)*0.72:rateOf(o)).at(-1)})).sort((a,b)=>b.f-a.f).slice(0,5).map(({o,f})=>`• ${o.n}: ${eur(f)}`).join('\n')+'\n(after 28% tax, using current rates)'+"\nIllustrative only — not a forecast."}
  const cat=CATS.find(c=>q.includes(c.toLowerCase())||(c=='Eating out'&&/restaurant|food out|eat/.test(q))||(c=='Groceries'&&/food|supermarket/.test(q)));
  if(/\bspen|\bcost|\bpaid\b|expens/.test(q)&&cat){const v=catTotals(m)[cat]||0,b=S.budgets[cat];
    return `You spent ${eur2(v)} on ${cat.toLowerCase()} in ${m}.`+(b?` That's ${Math.round(v/b*100)}% of your ${eur(b)} budget.`:'')}
  if(/\bbudget/.test(q)){const ct=catTotals(m),over=Object.entries(S.budgets).filter(([c,b])=>(ct[c]||0)>b);
    if(!Object.keys(S.budgets).length)return "You haven't set any budgets yet, my lord. Add some in the Spend tab.";
    return over.length?`Over budget in ${over.map(([c,b])=>`${c} (${eur(ct[c])} of ${eur(b)})`).join(', ')}.`:`All budgets on track for ${m}. Well done, my lord.`}
  if(/(biggest|top|most)\b.*(spen|expens|categor|cost)/.test(q)){const ct=catTotals(m),top=Object.entries(ct).sort((a,b)=>b[1]-a[1]).slice(0,3);
    return top.length?`Top spending in ${m}: `+top.map(([c,v])=>`${c} ${eur(v)}`).join(', ')+'.':'No spending recorded for that month.'}
  if(/\bspen|\bincome\b|\bearn(ed|ing)?\b|\bnet\b|\bsav(e|ed|ing)\b|this month|last month/.test(q)&&!/goal|invest/.test(q)){const tx=monthTx(m).filter(t=>t.cat!=='Transfers');
    const out=-tx.filter(t=>t.amt<0).reduce((a,t)=>a+t.amt,0),inc=tx.filter(t=>t.amt>0).reduce((a,t)=>a+t.amt,0);
    if(!tx.length)return `No transactions for ${m} yet. Import a bank CSV in the Spend tab.`;
    return `In ${m}: spent ${eur(out)}, income ${eur(inc)}, net ${eur(inc-out)}${inc?` (saving ${Math.round((inc-out)/inc*100)}%)`:''}.`}
  if(/\b(my business|biz|coaching|business plan)\b/.test(q)){show('biz');return 'Opening the business plan, my lord.';}
  if(/\b(the market|stock market|markets?\b.*today|heat ?map|is it over)\b|how'?s the market/.test(q)){show('market');return window.marketSummary?window.marketSummary():'Opening the market map, my lord.'}
  if(/\b(portfolio|my stocks|holdings?|my shares|etfs?)\b/.test(q)){if(!S.holdings.length)return "No holdings yet. Add them in the Portfolio tab.";
    const {v,c,g}=portTotals(),best=[...S.holdings].sort((a,b)=>((b.price||b.cost)/b.cost)-((a.price||a.cost)/a.cost))[0];
    return `Portfolio is worth ${eur(v)}, ${g>=0?'up':'down'} ${eur(Math.abs(g))} (${(g/c*100).toFixed(1)}%). Best performer: ${best.sym}.`}
  if(/\b(goals?|savings target)\b/.test(q)){if(!S.goals.length)return "No savings goals yet. Add one in the Goals tab.";
    return S.goals.map(g=>`${g.name}: ${Math.round(g.saved/g.target*100)}% — ${goalETA(g)}`).join('\n')}
  if(/best (rate|deposit)|deposit|bond|aforro|bundesschatz|festgeld/.test(q)){const t=[...INVEST].filter(o=>o.g!=='MK').sort((a,b)=>rateOf(b)-rateOf(a)).slice(0,4);show('invest');return 'Top safe rates right now:\n'+t.map(o=>`• ${FLAG[o.g]} ${o.n}: ${rateOf(o)}%`).join('\n')+'\nCheck conditions — the highest are often promos for new clients.'}
  if(/\binvest|where.*(put|park).*money|compare (investment|option)/.test(q)){show('invest');return "Here are the main options with risk, access and typical long-run returns. It's general information, not advice for your situation — a licensed advisor can tailor it to you."}
  if(/\b(buy|sell)\b.*\b(stock|share|etf|crypto|bitcoin|fund)/.test(q)||/should i (buy|sell|invest)/.test(q))return "I can't tell you what to buy or sell, my lord — I'm not a licensed advisor. I can show your numbers, compare options and project growth so you can decide.";
  if(/\b(what time|the time|what'?s the date|today'?s date|what day)\b/.test(q))return new Date().toLocaleString('en-GB',{weekday:'long',hour:'2-digit',minute:'2-digit',day:'numeric',month:'long'});
  return brain.think(raw.replace(/^(hey |ok )?perry[, ]*/i,'').trim(), financeContext());
}
function financeContext(){try{const m=thisMonth(),tx=monthTx(m).filter(t=>t.cat!=='Transfers');
  const out=-tx.filter(t=>t.amt<0).reduce((a,t)=>a+t.amt,0);const {v}=portTotals();
  return `this month spent ${eur(out)} over ${tx.length} transactions; portfolio ${eur(v)}; ${S.goals.length} savings goals.`}catch{return ''}}
function ask(t){if(!t.trim())return;add(t,'u');$('#core').classList.add('think');setTimeout(()=>Promise.resolve(answer(t)).then(say).finally(()=>$('#core').classList.remove('think')),250)}
$('#ask').onsubmit=e=>{e.preventDefault();ask($('#q').value);$('#q').value=''};
const CHIPS=['What\'s the weather?','Tell me a joke','Spending this month','Am I over budget?','How\'s my portfolio?','How\'s the market?','How are my goals?','200 a month for 20 years','Compare investment options'];
$('#chips').innerHTML=CHIPS.map(c=>`<button>${c}</button>`).join('');
$('#chips').onclick=e=>{if(e.target.tagName=='BUTTON')ask(e.target.textContent)};

// inside the desktop app, PerrySpeech listens through Perry's own microphone
const speechRec=()=>window.PerrySpeech||window.SpeechRecognition||window.webkitSpeechRecognition;
let live=false,rec=null,silent=0;
function setLive(on){live=on;$('#live').classList.toggle('on',on);
  if(!on){silent=0;try{rec&&rec.abort()}catch{}}}
function listen(){const SR=speechRec();if(!SR){setLive(false);say('Voice input is not supported in this browser. Chrome works best.',true);return}
  if(rec)return;
  const r=new SR();rec=r;r.lang='en-GB';r.interimResults=true;let heard='';
  $('#mic').classList.add('on');$('#core').classList.add('listen');
  r.onresult=e=>{const res=e.results[e.results.length-1];$('#q').value=res[0].transcript;if(res.isFinal)heard=res[0].transcript};
  r.onerror=e=>{if(e.error==='muted'){setLive(false);say('I am muted on this PC, my lord. Press Unmute on my wheel first.',true)}else if(e.error==='perry-off'){setLive(false);say('Start Perry on this PC first (his icon on the desktop), my lord. I listen through his microphone.',true)}else if(e.error==='not-allowed'||e.error==='service-not-allowed'){setLive(false);say('I need microphone permission for live mode, my lord.',true)}};
  r.onend=()=>{rec=null;$('#mic').classList.remove('on');$('#core').classList.remove('listen');$('#q').value='';
    if(heard.trim()){silent=0;
      if(live&&/^(stop|bye|goodbye|that'?s all|end (live|conversation)|thanks?,? perry|thank you,? perry)\b/i.test(heard.trim())){add(heard,'u');setLive(false);say('Standing by, my lord.');return}
      ask(heard)}
    else if(live){if(++silent>=3){setLive(false);say('Live mode off — I heard nothing, my lord.',true)}else setTimeout(listen,300)}};
  try{r.start()}catch{rec=null}}
$('#live').onclick=()=>{if(live){setLive(false);speechSynthesis&&speechSynthesis.cancel();say('Live mode off, my lord.',true);return}
  setLive(true);window.wakeBrain&&window.wakeBrain();say(brain.smartReady()?'Live mode on, my lord. Talk to me — say "stop" when you are done.':'Live mode on, my lord. Tip: turn on Smart Perry in Settings for real conversation. Say "stop" to end.')};
$('#mic').onclick=listen;$('#core').onclick=listen;

/* ---------- free AI model storage (keeps your finance data) ---------- */
async function aiStorage(){try{const e=await navigator.storage.estimate();return Math.round((e.usage||0)/1e6)}catch{return null}}
(async()=>{const b=$('#s-freeai'),st=$('#s-freeai-st');if(!b)return;const u=await aiStorage();if(u!=null)st.textContent=`Perry is using ${u>1000?(u/1000).toFixed(1)+' GB':u+' MB'} on this phone.`;
  b.onclick=async()=>{st.textContent='Deleting…';let n=0;
    try{for(const k of await caches.keys())if(/webllm|mlc|tvmjs/i.test(k)){await caches.delete(k);n++}}catch{}
    try{for(const d of (await indexedDB.databases?.())||[])if(/webllm|mlc|tvmjs/i.test(d.name||'')){indexedDB.deleteDatabase(d.name);n++}}catch{}
    S.settings.smart=false;save();const box=$('#s-smart');if(box)box.checked=false;
    const u2=await aiStorage();st.textContent=`Done — removed ${n} store(s). Now using ${u2??'?'} MB. Smart Perry is off; reload the page to free its memory.`}})();
/* ---------- boot ---------- */
// One-tap holdings import: ?h=SYM,qty,avgCost,price;SYM,... (replaces holdings with the same ticker)
(()=>{const h=new URLSearchParams(location.search).get('h');if(!h)return;
  h.split(';').map(x=>x.split(',')).filter(a=>a[0]&&+a[1]).forEach(([sym,qty,cost,price])=>{sym=sym.toUpperCase();
    S.holdings=S.holdings.filter(x=>x.sym!==sym);S.holdings.push({sym,qty:+qty,cost:+cost||0,price:+price||0})});
  save();history.replaceState(null,'',location.pathname);setTimeout(()=>say('Holdings imported, my lord.',true),600)})();
function render(){renderSpend();renderPort();renderGoals();renderInvest();renderPlan()}
render();
const h=new Date().getHours();
say(`Good ${h<12?'morning':h<18?'afternoon':'evening'}, my lord. Perry online.`+(S.tx.length?'':' No data yet — load demo data in Settings or import a bank CSV.'),true);
if('serviceWorker' in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});
// Version label: click to fetch the newest Perry Online and reload.
(()=>{const v=document.getElementById('ver');if(!v)return;const cur=v.textContent;
 v.onclick=async()=>{v.textContent='Checking…';
  try{const t=await (await fetch('index.html?'+Date.now(),{cache:'no-store'})).text();
   const m=t.match(/id="ver"[^>]*>([^<]+)</);const latest=m?m[1]:cur;
   if(latest===cur){v.textContent=cur+' ✓ latest';setTimeout(()=>v.textContent=cur,2500);return}
   v.textContent='Updating to '+latest.split(' ')[0]+'…';
   if('caches' in window)for(const k of await caches.keys())await caches.delete(k);
   const r=await navigator.serviceWorker?.getRegistration();if(r)await r.update();
   location.reload();
  }catch(e){v.textContent=cur+' (offline)';setTimeout(()=>v.textContent=cur,2500)}}})();

/* deep links: #spend, #port, #market... (used by desktop Perry) */
(()=>{const go=()=>{const t=location.hash.slice(1)||'home';if(document.getElementById('tab-'+t))show(t)};window.addEventListener('hashchange',go);
  // Opened straight on a page (#spend): put Home underneath it, so back goes Home first.
  const first=location.hash;
  if(!first)history.replaceState(history.state,'','#home');
  else if(history.length===1&&first!=='#home'&&(first.startsWith('#stock=')||document.getElementById('tab-'+first.slice(1)))){history.replaceState(null,'','#home');history.pushState(null,'',first)}
  go();})();

/* back button closes an open Office desk before leaving the Office */
(()=>{const DESKS='#dog-desk,#news-desk,#cyber-desk,#fly-desk';let syncing=false;
  const isOpen=d=>d.getAttribute('aria-expanded')==='true';
  document.addEventListener('click',e=>{const d=e.target.closest?.(DESKS);if(!d||syncing)return;
    const was=history.state?.desks||[];
    if(isOpen(d))history.pushState({desks:[...was.filter(x=>x!==d.id),d.id]},'','#office');
    else if(was[was.length-1]===d.id)history.back();
    else if(was.includes(d.id))history.replaceState({desks:was.filter(x=>x!==d.id)},'','#office')});
  addEventListener('popstate',()=>{document.getElementById('dl-sheet')?.setAttribute('hidden','');
    if(location.hash!=='#office')return;const keep=history.state?.desks||[];syncing=true;
    document.querySelectorAll(DESKS).forEach(d=>{if(isOpen(d)&&!keep.includes(d.id))d.click()});syncing=false})})();

/* get-the-app button: phone → install Perry (PWA); computer → desktop zip */
(()=>{
  const dl=document.getElementById('dl'), lab=document.getElementById('dl-l'), sheet=document.getElementById('dl-sheet');
  if(!dl)return;
  const ua=navigator.userAgent, ios=/iPhone|iPad|iPod/.test(ua), android=/Android/.test(ua);
  const phone=ios||android||matchMedia('(pointer:coarse) and (max-width:900px)').matches;
  const installed=matchMedia('(display-mode: standalone)').matches||navigator.standalone;
  if(!phone)return;                       // desktop keeps the Windows installer download
  if(installed){dl.remove();return}       // already running as the app
  let ev=null;
  addEventListener('beforeinstallprompt',e=>{e.preventDefault();ev=e});
  addEventListener('appinstalled',()=>dl.remove());
  dl.removeAttribute('download');dl.href='#';dl.title='Install Perry on this phone';lab.textContent='Install Perry app';document.getElementById('dl-s').textContent='free · on your phone';
  const how=document.getElementById('dl-how');
  document.getElementById('dl-ok').onclick=()=>sheet.hidden=true;
  sheet.onclick=e=>{if(e.target===sheet)sheet.hidden=true};
  dl.onclick=async e=>{
    e.preventDefault();
    if(ev){ev.prompt();const r=await ev.userChoice;ev=null;if(r.outcome==='accepted')dl.remove();return}
    how.innerHTML=ios
      ?'Tap the <b>Share</b> button (□↑) in Safari, then <b>Add to Home Screen</b>. Perry opens full-screen like a normal app.'
      :'Open the browser menu <b>⋮</b> and tap <b>Install app</b> (or <b>Add to Home screen</b>). Perry gets his own icon and opens full-screen.';
    sheet.hidden=false;
  };
})();

/* ---------- Smart Perry (on-device AI) ---------- */
(()=>{const box=$('#s-smart'),st=$('#s-smart-st');if(!box)return;
  if(!brain.smartSupported()){box.disabled=true;st.textContent="Not available in this browser (needs WebGPU — recent Chrome on Android/desktop).";return}
  const go=()=>{st.textContent='Loading model… 0%';brain.loadSmart((p,t)=>st.textContent=`Loading model… ${p}%`)
    .then(()=>{st.textContent='Smart Perry is ready — running on this device.';say('Smart mode online, my lord.',true)})
    .catch(e=>{st.textContent='Could not load: '+e.message;box.checked=false;S.settings.smart=false;save()})};
  box.checked=!!S.settings.smart;
  box.onchange=()=>{S.settings.smart=box.checked;save();if(box.checked)go();else st.textContent='Off. Reload the page to free the memory.'};
  // Don't load the model at start-up (slow, ~1.6 GB of memory). Load it the first time it's needed.
  window.wakeBrain=()=>{if(S.settings.smart&&!brain.smartReady()&&!st.textContent.startsWith('Loading'))go()};
  if(S.settings.smart)st.textContent='On — loads the first time you ask a general question or tap LIVE.';
})();

// always open on Home unless a #tab link was used
if(!document.querySelector('.tab.active'))show('home');
