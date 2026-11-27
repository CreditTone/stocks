const $ = s => document.querySelector(s);
const esc = v => String(v ?? '—').replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
const fmt = v => typeof v === 'number' ? (Math.abs(v)>=100 ? v.toFixed(0) : v.toFixed(1)) : esc(v);
const pct = v => v == null ? '—' : `${v>=0?'+':''}${(Number(v)*100).toFixed(1)}%`;
const apiDate = (v,dateOnly=false) => { const d=new Date(v); return Number.isNaN(d.getTime()) ? String(v||'—').replace('T',' ') : d.toISOString().slice(0,dateOnly?10:19).replace('T',' '); };
function color(score){return score>=25?'#45d6a5':score<=-25?'#ff756d':'#f4b860'}
function toast(msg){const el=$('#toast');el.textContent=msg;el.classList.add('show');setTimeout(()=>el.classList.remove('show'),2400)}
function render(data){
  $('#reportDate').textContent=data.report_date; $('#regimeName').textContent=data.regime.name;
  $('#regimeName').style.color=data.regime.color; $('#summary').textContent=data.summary;
  $('#confidenceValue').textContent=`${data.confidence.label} · ${data.confidence.score}`;
  $('#confidenceMeta').textContent=`${data.confidence.evidence_count} 项证据 / ${data.confidence.stale_sources} 个过期源`;
  $('#systemStatus').textContent=`已更新 ${data.generated_at.replace('T',' ')}`;
  const dot=$('#regimeDot'), x=50+data.regime.growth*.38, y=50-data.regime.inflation*.38;
  dot.style.left=`${Math.max(10,Math.min(90,x))}%`;dot.style.top=`${Math.max(10,Math.min(90,y))}%`;dot.style.borderColor=data.regime.color;dot.querySelector('span').style.background=data.regime.color;
  $('#dimensionGrid').innerHTML=Object.values(data.dimensions).map(d=>{
    const ev=d.evidence.slice(0,2).map(e=>`<div>${esc(e.label)} <b>${fmt(e.value)}</b></div>`).join('');
    return `<article class="dimension-card" style="--accent:${color(d.score)};--strength:${Math.max(.08,Math.abs(d.score)/100)}"><div class="dim-name">${esc(d.name)}</div><div class="dim-score">${d.score>0?'+':''}${fmt(d.score)}</div><div class="dim-state">${esc(d.state)}</div><div class="dim-bar"><i style="left:${50+d.score/2}%"></i></div><div class="dim-evidence">${ev||'等待更多数据'}</div></article>`}).join('');
  const groups={long:[],neutral:[],short:[]}; data.asset_views.forEach(a=>(a.score>=12?groups.long:a.score<=-12?groups.short:groups.neutral).push(a));
  const assetHtml=a=>`<div class="asset-row"><h3>${esc(a.name)}</h3><span class="score" style="color:${color(a.score)}">${a.score>0?'+':''}${fmt(a.score)}</span><p>${esc(a.thesis)}</p><small>CFTC修正 ${a.positioning_adjustment>0?'+':''}${a.positioning_adjustment}</small></div>`;
  ['long','neutral','short'].forEach(k=>{$(`#${k}Assets`).innerHTML=groups[k].length?groups[k].map(assetHtml).join(''):'<div class="empty">当前没有达到阈值的资产</div>'});
  $('#freshnessGrid').innerHTML=data.freshness.map(f=>`<div class="freshness-item"><span>${esc(f.source_name)}</span><b>${esc(f.data_date)}</b></div>`).join('');
  renderChanges(data.changes);
  renderAiAnalysis(data.ai_analysis);
}

function renderAiAnalysis(ai){
  const macro=$('#aiMacroAnalysis'), direction=$('#aiOperationDirection'), meta=$('#aiAnalysisMeta');
  if(!ai){macro.textContent='尚未生成。需要时运行AI周期分析Skill。';direction.textContent='尚未生成。需要时运行AI周期分析Skill。';meta.textContent='AI内容按需更新，不参与自动下单。';return}
  macro.textContent=ai.ai_macro_analysis||'本期尚未生成AI宏观分析。';
  direction.textContent=ai.ai_operation_direction||'本期尚未生成AI操作方向。';
  meta.textContent=`分析日期 ${apiDate(ai.report_date,true)} · ${ai.ai_model||'未记录模型'} · 生成于 ${apiDate(ai.ai_generated_at)} · 仅作解释层，不直接触发交易`;
}

function renderChanges(changes){
  if(!changes){$('#changeHeadline').textContent='暂无变化解释';return}
  $('#changeHeadline').textContent=changes.headline+(changes.previous_date?`（对比 ${changes.previous_date}）`:'');
  $('#changeList').innerHTML=changes.items?.length?changes.items.map(x=>`<div class="change-item ${esc(x.direction)}"><i class="change-mark"></i><div><div class="change-title">${esc(x.title)}</div><div class="change-detail">${esc(x.detail)}</div></div></div>`).join(''):`<div class="empty">${changes.baseline?'保存下一份日报后即可开始边际比较':'主要判断保持稳定'}</div>`;
}
async function loadPrice(){
  try{const res=await fetch('/api/price-confirmation');if(!res.ok)throw new Error(await res.text());const data=await res.json();
    $('#priceSource').textContent=`数据源：${data.source==='twelve_data'?'Twelve Data 实时接口':'本地历史行情'} · ${data.interval}${data.warning?' · '+data.warning:''}`;
    $('#priceConfirmation').innerHTML=data.assets.map(a=>{if(a.status!=='ok')return `<article class="price-card unavailable"><div class="price-name">${esc(a.name)}</div><div class="price-symbol">${esc(a.symbol)}</div><div class="empty">暂无行情</div></article>`;return `<article class="price-card"><div class="price-top"><div><div class="price-name">${esc(a.name)}</div><div class="price-symbol">${esc(a.symbol)}${a.proxy_symbol?`（代理 ${esc(a.proxy_symbol)}）`:''} · ${esc(a.date)}</div></div><div class="price-score" style="color:${color(a.confirmation_score)}">${a.confirmation_score>0?'+':''}${fmt(a.confirmation_score)}</div></div><div class="price-close">${fmt(a.close)}</div><div class="price-metrics"><div><span>日K RSI</span><b>${fmt(a.rsi)}</b></div><div><span>周K RSI</span><b>${fmt(a.weekly?.rsi)}</b></div><div><span>20日</span><b>${a.change_20d==null?'—':`${a.change_20d>0?'+':''}${fmt(a.change_20d)}%`}</b></div></div><div class="week-trend">周K：${esc(a.weekly?.trend||'—')} · 综合 ${a.combined_score>0?'+':''}${fmt(a.combined_score)}</div><div class="price-trend" style="color:${color(a.confirmation_score)}">${esc(a.trend)}</div></article>`}).join('');
    const setupHtml=a=>{const s=a.setup;return `<article class="setup-card ${s.direction}"><div class="setup-top"><div><b>${esc(a.name)}</b><span>${esc(a.proxy_symbol||a.symbol)}</span></div><strong>${fmt(s.quality_score)}</strong></div><div class="setup-status">${esc(s.status)} · 距当前 ${fmt(s.distance_pct)}% · 基准 ${esc(s.entry_basis)}</div><div class="levels"><div><span>EMA结构候选区</span><b>${fmt(s.entry_low)}–${fmt(s.entry_high)}</b></div><div><span>失效/止损</span><b>${fmt(s.stop)}</b></div><div><span>2R目标</span><b>${fmt(s.target_2r)}</b></div></div><div class="cross-levels"><div><span>日K</span><b>${esc(s.levels?.daily_macd_state)}</b><small>EMA20 ${fmt(s.levels?.daily_ema20)} / EMA50 ${fmt(s.levels?.daily_ema50)}</small><small>MACD交叉估算 ${fmt(s.levels?.daily_macd_trigger)}</small></div><div><span>周K</span><b>${esc(s.levels?.weekly_macd_state)}</b><small>EMA20 ${fmt(s.levels?.weekly_ema20)} / EMA50 ${fmt(s.levels?.weekly_ema50)}</small><small>MACD交叉估算 ${fmt(s.levels?.weekly_macd_trigger)}</small></div></div><p>${esc(s.reason)}</p></article>`};
    ['long','short'].forEach(side=>{const rows=data.setups?.[side]||[];$(`#${side}Setups`).innerHTML=rows.length?rows.map(setupHtml).join(''):'<div class="empty">暂无达到顺周期共振条件的候选</div>'});
  }catch(e){console.error(e);$('#priceSource').textContent='价格确认读取失败';$('#priceConfirmation').innerHTML='<div class="empty">请检查行情数据或接口配置</div>'}
}
const assetNames={nasdaq100:'纳指100',sp500:'标普500',gold:'黄金',oil:'原油',copper:'铜',usd:'美元',long_treasury:'美国长债',vix:'VIX'};
const regimeNames={goldilocks:'金发姑娘',reflation:'再通胀',stagflation:'滞胀',deflation:'通缩放缓'};
async function loadBacktest(horizon=63){
  $('#backtestGrid').innerHTML='<div class="empty">正在读取回测结果</div>';
  try{const res=await fetch(`/api/backtest?horizon=${horizon}`);if(!res.ok)throw new Error(await res.text());const data=await res.json();$('#backtestWarning').textContent=data.warning;
    if(!data.results.length){$('#backtestGrid').innerHTML='<div class="empty">尚无回测数据，请先运行 tools/run_cycle_backtest.py</div>';return}
    const grouped={};data.results.forEach(r=>(grouped[r.regime_code]??=[]).push(r));
    $('#backtestGrid').innerHTML=Object.entries(grouped).map(([regime,rows])=>`<article class="backtest-regime"><h3>${esc(regimeNames[regime]||regime)}</h3><table class="backtest-table"><thead><tr><th>资产</th><th>平均</th><th>中位</th><th>胜率</th><th>样本</th></tr></thead><tbody>${rows.map(r=>`<tr><td>${esc(assetNames[r.asset_code]||r.asset_code)}</td><td class="${Number(r.average_return)>=0?'positive':'negative'}">${pct(Number(r.average_return))}</td><td>${pct(Number(r.median_return))}</td><td>${(Number(r.positive_ratio)*100).toFixed(0)}%</td><td>${r.sample_count}</td></tr>`).join('')}</tbody></table></article>`).join('');
  }catch(e){console.error(e);$('#backtestGrid').innerHTML='<div class="empty">回测结果读取失败</div>'}
}
async function load(refresh=false){const btn=$('#refreshBtn');btn.classList.add('loading');if(refresh){btn.disabled=true;$('#systemStatus').textContent='正在检查最新业务数据并生成报告'}try{const res=await fetch(refresh?'/api/report/refresh':'/api/report/current',{method:refresh?'POST':'GET'});const data=await res.json().catch(()=>({message:'服务器返回异常'}));if(!res.ok)throw new Error(data.detail||data.message||'请求失败');render(data);if(refresh){await loadPrice();const seconds=data.business_refresh?.elapsed_seconds;toast(`已读取爬虫更新后的业务数据，今日报告已生成${seconds!=null?`（${seconds}秒）`:''}`)}}catch(e){console.error(e);$('#systemStatus').textContent='刷新失败';toast(`刷新失败：${e.message}`)}finally{btn.classList.remove('loading');btn.disabled=false}}
$('#refreshBtn').addEventListener('click',()=>load(true));
$('#horizonTabs').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;document.querySelectorAll('#horizonTabs button').forEach(x=>x.classList.toggle('active',x===b));loadBacktest(Number(b.dataset.horizon))});
load();loadPrice();loadBacktest();
function money(v){const n=Number(v||0);return new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0}).format(n)}
function renderPaper(data){
  const e=data.equity||{}, ret=Number(data.return_pct||0);
  $('#paperKpis').innerHTML=[['总权益',money(e.total_equity)],['累计收益',`${ret>=0?'+':''}${ret.toFixed(2)}%`],['已实现盈亏',money(e.realized_pnl)],['浮动盈亏',money(e.unrealized_pnl)],['总敞口',money(e.gross_exposure)]].map(([k,v],i)=>`<div class="paper-kpi"><span>${k}</span><b class="${i>0&&Number(String(v).replace(/[^0-9.-]/g,''))<0?'paper-loss':i>0?'paper-profit':''}">${v}</b></div>`).join('');
  const positions=(data.positions||[]).filter(x=>x.status==='open');
  $('#paperPositions').innerHTML=positions.length?positions.map(x=>`<div class="paper-row"><div><b>${esc(x.asset_name)}</b><small>${esc(x.symbol)}</small></div><div><span>入场 / 最新</span><div class="mono">${fmt(Number(x.entry_price))} / ${fmt(Number(x.last_price))}</div></div><div><span>数量 / 止损</span><div class="mono">${fmt(Number(x.open_quantity))} / ${fmt(Number(x.stop_price))}</div></div><span class="paper-badge ${esc(x.direction)}">${x.direction==='long'?'做多':'做空'}</span></div>`).join(''):'<div class="empty">尚无持仓，等待价格进入挂单区</div>';
  const orders=(data.orders||[]).filter(x=>x.status==='pending');
  $('#paperOrders').innerHTML=orders.length?orders.map(x=>`<div class="paper-row"><div><b>${esc(x.asset_name)}</b><small>${esc(x.setup_basis)}</small></div><div><span>挂单区</span><div class="mono">${fmt(Number(x.entry_low))}–${fmt(Number(x.entry_high))}</div></div><div><span>止损 / 数量</span><div class="mono">${fmt(Number(x.stop_price))} / ${fmt(Number(x.quantity))}</div></div><span class="paper-badge ${esc(x.direction)}">${x.direction==='long'?'做多':'做空'}</span></div>`).join(''):'<div class="empty">暂无活动挂单</div>';
  const fills=data.fills||[];
  $('#paperFills').innerHTML=fills.length?fills.map(x=>`<div class="paper-row"><div><b>${esc(x.asset_name)}</b><small>${esc(x.filled_at)}</small></div><div class="mono">${esc(x.fill_type)}</div><div class="mono">${fmt(Number(x.price))} × ${fmt(Number(x.quantity))}</div><div class="mono ${x.realized_pnl==null?'':Number(x.realized_pnl)>=0?'paper-profit':'paper-loss'}">${x.realized_pnl==null?'由Alpaca计入账户':money(x.realized_pnl)}</div></div>`).join(''):'<div class="empty">尚无成交记录</div>';
}
async function loadPaper(){try{const r=await fetch('/api/paper-trading');if(!r.ok)throw new Error(await r.text());renderPaper(await r.json())}catch(e){console.error(e);$('#paperWarning').textContent='Alpaca模拟账户读取失败，请检查密钥并执行数据库迁移015'}}
async function paperAction(url,msg){try{const r=await fetch(url,{method:'POST'});if(!r.ok)throw new Error(await r.text());const data=await r.json();toast(msg+(data.created!=null?`：新增 ${data.created} 笔`:''));await loadPaper()}catch(e){console.error(e);toast('模拟交易操作失败')}}
$('#paperOrderBtn').addEventListener('click',()=>paperAction('/api/paper-trading/orders','今日挂单已提交至Alpaca'));
$('#paperPollBtn').addEventListener('click',()=>paperAction('/api/paper-trading/poll','Alpaca状态同步完成'));
loadPaper();setInterval(loadPaper,60000);
