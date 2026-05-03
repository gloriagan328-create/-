
const SPRITE_SHEET = '/static/unnamed.png';
const IMG_W = 4096;
const IMG_H = 2236;
const SPRITE_XS = [0, 256, 512, 768, 1024, 1280, 1536, 1792, 2048, 2304, 2560, 2816, 3072, 3328, 3584, 3840];
const SPRITE_WS = [256, 256, 256, 256, 256, 256, 256, 256, 256, 256, 256, 256, 256, 256, 256, 256];
const SPRITE_YS = [0, 186, 372, 558, 744, 930, 1116, 1302, 1488, 1674, 1860, 2046];
const SPRITE_HS = [186, 186, 186, 186, 186, 186, 186, 186, 186, 186, 186, 190];
const SPRITE_COLS = 16;
const SPRITE_ROWS = 12;
const SPRITE_TOTAL = 192;

function getSpritePos(idx) {
  const col = idx % SPRITE_COLS;
  const row = Math.floor(idx / SPRITE_COLS);
  return { x: SPRITE_XS[col], y: SPRITE_YS[row], w: SPRITE_WS[col], h: SPRITE_HS[row] };
}

function randomSpriteIdx() {
  return Math.floor(Math.random() * SPRITE_TOTAL);
}

function makeSheepSprite(idx) {
  // clamp idx to valid range to prevent split/render errors
  const safeIdx = (idx == null || isNaN(idx)) ? 0 : Math.max(0, Math.min(idx, SPRITE_TOTAL - 1));
  const pos = getSpritePos(safeIdx);
  const scale = 0.35;
  const div = document.createElement('div');
  div.style.cssText = `
    display:block;
    width:${pos.w * scale}px;
    height:${pos.h * scale}px;
    background-image: url('${SPRITE_SHEET}');
    background-position: -${pos.x * scale}px -${pos.y * scale}px;
    background-size: ${IMG_W * scale}px ${IMG_H * scale}px;
    background-repeat: no-repeat;
    image-rendering: pixelated;
  `;
  return div;
}
const API = (location.protocol === 'file:') ? 'http://127.0.0.1:8000' : `${location.protocol}//${location.host}`;
const MAX_SHEEP = 10;
const BREED_DEMO_SECS = 30;

const BREEDS = {
  white:{ name:'白绵羊', icon:'🐑', basePrice:80,  sellBase:120 },
  black:{ name:'黑山羊', icon:'🐐', basePrice:150, sellBase:220 }
};
const GRADE_MULT  = { A1:2.0, A2:1.6, B1:1.2, B2:1.0, C1:0.7 };
const GRADE_COLOR = { A1:'#f5c842', A2:'#e0a030', B1:'#90cc40', B2:'#60aa60', C1:'#888' };
const MOOD_ICONS  = { happy:'❤️', thirsty:'💧', hungry:'🌿', tired:'💤', sleeping:'💤', thinking:'💭' };
const DECOR_PRICES = { water_trough:60 };
const WATER_TROUGHS = []; // 存储已渲染的饮水槽 DOM 引用

let G = {
  player:null, coins:0, sheep:[],
  shopStock:[],
  breedSlot:{ male:null, female:null },
  breedFinishAt:null,
  _breedCountdown:null,
  decorations:[],
};

let RW=0, RH=0;
const sheepPos = {};

// ── SIZING ──────────────────────────────
function sizeRanch() {
  const vw=window.innerWidth, vh=window.innerHeight;
  const ellipseW = Math.min(vw*0.90, vh*1.3);
  const ellipseH = ellipseW*0.52;
  const sideH    = ellipseH*0.28;

  document.getElementById('cyl-top').style.cssText  = `width:${ellipseW}px;height:${ellipseH}px;`;
  document.getElementById('cyl-side').style.cssText = `width:${ellipseW}px;height:${sideH}px;top:${ellipseH-sideH*0.18}px;position:absolute;left:50%;transform:translateX(-50%);border-radius:0 0 50% 50%/0 0 100% 100%;background:linear-gradient(180deg,#8B6340 0%,#5c3d1e 60%,#2a1a08 100%);box-shadow:inset -20px 0 40px rgba(0,0,0,0.35),inset 20px 0 20px rgba(255,255,255,0.06),0 20px 60px rgba(0,0,0,0.5);`;
  document.getElementById('ranch-scene').style.cssText = `width:${ellipseW}px;height:${ellipseH+sideH}px;position:absolute;left:50%;top:50%;transform:translate(-50%,-46%);z-index:10;`;

  RW = ellipseW/2; RH = ellipseH/2;

  const fr=0.88;
  const fence=document.getElementById('fence-ring');
  fence.style.cssText=`position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);border-radius:50%;width:${ellipseW*fr}px;height:${ellipseH*fr}px;left:${ellipseW*(1-fr)/2}px;top:${ellipseH*(1-fr)/2}px;border:3px solid rgba(180,130,70,0.7);box-shadow:0 0 0 1px rgba(255,255,255,0.1),inset 0 0 0 1px rgba(0,0,0,0.3);pointer-events:none;z-index:3;`;

  document.querySelectorAll('.fence-post').forEach(e=>e.remove());
  for(let i=0;i<16;i++){
    const a=(i/16)*Math.PI*2;
    const post=document.createElement('div');
    post.className='fence-post';
    post.style.left=(RW+Math.cos(a)*RW*fr*0.99)+'px';
    post.style.top =(RH+Math.sin(a)*RH*fr*0.99)+'px';
    document.getElementById('cyl-top').appendChild(post);
  }
}
window.addEventListener('resize',()=>{sizeRanch();renderSheepOnRanch();});

// ── API ──────────────────────────────────
async function api(method,path,body){
  const opts={method,headers:{'Content-Type':'application/json'}};
  if(body) opts.body=JSON.stringify(body);
  const r=await fetch(API+path,opts);
  const data=await r.json();
  if(!r.ok) throw new Error(data.detail||'请求失败');
  return data;
}

// ── LOGIN ────────────────────────────────
document.getElementById('name-input').addEventListener('keydown',e=>{if(e.key==='Enter')doLogin();});

async function doLogin(){
  const name=document.getElementById('name-input').value.trim();
  if(!name){showLoginErr('请输入名字！');return;}
  showLoginErr('');
  try{await api('POST','/player/create',{name});}catch(e){}
  try{
    const data=await api('GET',`/sheep/${name}`);
    G.player=name;G.coins=data.coins;
    G.sheep=(data.sheep||[]).map(s=>{
      const idx=(s.sprite_idx!=null&&!isNaN(s.sprite_idx))
        ?Number(s.sprite_idx)
        :(s.breed==='black'?6:4);
      return{...s,sprite_idx:idx};
    });
    startGame();
  }catch(e){showLoginErr('无法连接服务器，请确认后端已启动');}
}
function showLoginErr(msg){
  const el=document.getElementById('login-err');
  el.textContent=msg;el.style.display=msg?'block':'none';
}

// ── START ────────────────────────────────
function startGame(){
  document.getElementById('login-screen').style.display='none';
  document.getElementById('game').classList.add('active');
  sizeRanch();
  refreshShopStock();
  loadDecorations().then(()=>{
    sizeRanch(); // 确保尺寸在装饰渲染前就绪
    renderSheepOnRanch();
  });
  updateHUD();
  startMoodLoop();
  setInterval(moveSheep,140);
  setTimeout(()=>toast('🌾 欢迎来到草原牧场！点击左上角 🌿 开始游戏'),700);
}

async function loadDecorations(){
  if(!G.player) return;
  try{
    const decs = await api('GET',`/decorations/${G.player}`);
    G.decorations = decs || [];
  }catch(e){
    G.decorations = [];
  }
}

async function syncData(){
  try{
    const data=await api('GET',`/sheep/${G.player}`);
    G.coins=data.coins;
    G.sheep=data.sheep.map(s=>{
      // 优先用 spriteMap（新生小羊），其次用服务器返回的 sprite_idx，最后 fallback
      let idx = G.spriteMap?.[s.code];
      if (idx == null || isNaN(idx)) {
        idx = (s.sprite_idx != null && !isNaN(s.sprite_idx))
          ? Number(s.sprite_idx)
          : (s.breed === 'black' ? 6 : 4); // 旧羊兜底
      }
      return { ...s, sprite_idx: idx };
    });
    // 同步繁殖时间
    if(data.breed_finish_at) G.breedFinishAt = data.breed_finish_at;
    // 同步装饰
    try{
      const decs = await api('GET',`/decorations/${G.player}`);
      G.decorations = decs || [];
    }catch(e){ G.decorations = []; }
    updateHUD();renderSheepOnRanch();checkBreedDone();
  }catch(e){
    toast('⚠️ 数据同步失败，请检查网络');
  }
}

// ── HUD ──────────────────────────────────
function updateHUD(){
  document.getElementById('hud-player-name').textContent='👤 '+G.player;
  document.getElementById('hud-coin-val').textContent='🪙 '+G.coins;
  document.getElementById('hud-sheep-count').textContent=`🐑 ${G.sheep.length}/${MAX_SHEEP}`;
  checkBreedDone();
}

// ── MENU ─────────────────────────────────
let menuOpen=false;
function toggleMenu(){
  menuOpen=!menuOpen;
  document.getElementById('menu-wrap').classList.toggle('open',menuOpen);
  document.getElementById('menu-toggle').classList.toggle('open',menuOpen);
}
function closeMenu(){
  menuOpen=false;
  document.getElementById('menu-wrap').classList.remove('open');
  document.getElementById('menu-toggle').classList.remove('open');
}

// ── DRAW SHEEP (Canvas) ───────────────────
function drawSheep(canvas,breed,gender,isLamb,isPregnant){
  const s=isLamb?0.72:1;
  canvas.width=44*s; canvas.height=36*s;
  const ctx=canvas.getContext('2d');
  ctx.scale(s,s);
  const bc=breed==='black'?'#4a4a4a':'#ede8d8';
  const fc=breed==='black'?'#383838':'#c8905a';
  const lc=breed==='black'?'#383838':'#b07840';
  const hc='#a08040';

  // shadow
  ctx.beginPath();ctx.ellipse(18,33,14,4,0,0,Math.PI*2);
  ctx.fillStyle='rgba(0,0,0,0.2)';ctx.fill();

  // legs
  [[10,24],[16,24],[22,24],[28,24]].forEach(([x,y])=>{
    ctx.fillStyle=lc;ctx.fillRect(x,y,4,9);
  });

  // body
  ctx.beginPath();ctx.ellipse(18,20,isPregnant?16:13,10,0,0,Math.PI*2);
  ctx.fillStyle=bc;ctx.fill();
  // wool bumps
  ctx.globalAlpha=0.15;
  for(let i=0;i<7;i++){ctx.beginPath();ctx.arc(7+i*3.5,17+(i%2)*3,3,0,Math.PI*2);ctx.fillStyle='#fff';ctx.fill();}
  ctx.globalAlpha=1;

  // head
  ctx.beginPath();ctx.ellipse(30,15,7,6,0.2,0,Math.PI*2);
  ctx.fillStyle=fc;ctx.fill();

  // eye
  ctx.beginPath();ctx.arc(33,13,1.5,0,Math.PI*2);ctx.fillStyle='#222';ctx.fill();
  ctx.beginPath();ctx.arc(33.5,12.5,0.5,0,Math.PI*2);ctx.fillStyle='rgba(255,255,255,0.7)';ctx.fill();

  // nose
  ctx.beginPath();ctx.arc(36,16,1,0,Math.PI*2);ctx.fillStyle='#a06858';ctx.fill();

  // horns
  if(gender==='male'){
    ctx.strokeStyle=hc;ctx.lineWidth=2.5;ctx.lineCap='round';
    ctx.beginPath();ctx.moveTo(27,10);ctx.bezierCurveTo(24,4,20,6,22,10);ctx.stroke();
    ctx.beginPath();ctx.moveTo(33,10);ctx.bezierCurveTo(36,4,40,7,38,11);ctx.stroke();
  }

  // pregnant
  if(isPregnant){
    ctx.beginPath();ctx.ellipse(12,22,6,5,0,0,Math.PI*2);
    ctx.fillStyle='rgba(255,200,200,0.3)';ctx.fill();
    ctx.strokeStyle='rgba(240,150,150,0.6)';ctx.lineWidth=1;ctx.stroke();
  }
}

function getSheepPos(code){
  if(!sheepPos[code]){
    sheepPos[code]={
      cx: 0.2 + Math.random() * 0.6,
      cy: 0.35 + Math.random() * 0.15,
      vx: (Math.random()-0.5)*0.018,
      vy: (Math.random()-0.5)*0.004,
    };
  }
  return sheepPos[code];
}

// ── 心情系统 ──────────────────────────────
const MOOD_ROLL = () => {
  const r = Math.random();
  let cumulative = 0;
  const moods = ['happy','thirsty','hungry','tired'];
  const weights = [0.60, 0.25, 0.10, 0.05];
  for(let i=0; i<moods.length; i++){
    cumulative += weights[i];
    if(r < cumulative) return moods[i];
  }
  return 'happy';
};

function isNearWaterTrough(cx, cy){
  if(!WATER_TROUGHS.length) return false;
  for(const wt of WATER_TROUGHS){
    const dx = (cx - wt.pos_x) * wt.effRW * 2;
    const dy = (cy - wt.pos_y) * wt.effRH * 2;
    const dist = Math.sqrt(dx*dx + dy*dy);
    if(dist < 120) return true; // 120px 半径
  }
  return false;
}

function updateSheepMoods(){
  if(!G.sheep || !G.sheep.length) return;
  const effRW = RW > 0 ? RW : (Math.min(window.innerWidth*0.9, window.innerHeight*1.3)/2);
  const effRH = effRW * 0.52;
  const toUpdate = {}; // code -> mood

  G.sheep.forEach(s=>{
    const p = sheepPos[s.code];
    if(!p) return;
    let newMood;
    if(isNearWaterTrough(p.cx, p.cy)){
      newMood = 'happy';
    } else {
      newMood = MOOD_ROLL();
    }
    s.mood = newMood;
    toUpdate[s.code] = newMood;

    // 更新 DOM 心情图标
    const el = document.getElementById('sr_'+s.code.replace(/-/g,'_'));
    if(el){
      const icon = el.querySelector('.mood-icon');
      if(icon) icon.textContent = MOOD_ICONS[newMood] || '❤️';
    }
  });

  // 异步持久化到后端
  if(Object.keys(toUpdate).length && G.player){
    api('POST','/mood/update',{player_name:G.player, moods:toUpdate}).catch(()=>{});
  }
}

// 启动心情轮询（每20秒）
let _moodInterval = null;
function startMoodLoop(){
  if(_moodInterval) clearInterval(_moodInterval);
  _moodInterval = setInterval(updateSheepMoods, 20000);
}

function renderSheepOnRanch(){
  document.querySelectorAll('.sheep-on-ranch').forEach(e=>e.remove());
  const top=document.getElementById('cyl-top');
  // 确保尺寸就绪
  const effRW = RW > 0 ? RW : (Math.min(window.innerWidth * 0.9, window.innerHeight * 1.3) / 2);
  const effRH = effRW * 0.52;
  if(effRW <= 0 || !G.sheep || !G.sheep.length) return;

  G.sheep.forEach(s=>{
    const p = getSheepPos(s.code);
    // 用有效尺寸重新计算像素位置，clamp 在草坪内
    const rawX = p.cx * effRW * 2;
    const rawY = p.cy * effRH * 2;
    const px = (isNaN(rawX) || rawX == null) ? effRW : Math.max(effRW * 0.06, Math.min(effRW * 1.94, rawX));
    const py = (isNaN(rawY) || rawY == null) ? effRH * 0.5 : Math.max(effRH * 0.16, Math.min(effRH * 1.84, rawY));

    const el=document.createElement('div');
    el.className='sheep-on-ranch';
    el.id='sr_'+s.code.replace(/-/g,'_');
    el.style.position='absolute';
    el.style.left=px+'px';
    el.style.top=py+'px';
    el.style.transform='translate(-50%,-50%)';
    el.style.transition='none';

    const dot=document.createElement('div');
    dot.className='sheep-grade-dot';
    dot.style.background=GRADE_COLOR[s.grade]||'#888';

    // 强制保证每只羊有有效 sprite_idx
    const rawIdx = s.sprite_idx;
    const spriteIdx = (rawIdx != null && !isNaN(rawIdx))
      ? Math.max(0, Math.min(Number(rawIdx), SPRITE_TOTAL - 1))
      : (s.breed === 'black' ? 6 : 4);
    const spriteDiv = makeSheepSprite(spriteIdx);

    const label=document.createElement('div');
    label.className='sheep-label';
    label.textContent=s.name || '羊';

    // 心情图标
    const moodIcon = document.createElement('div');
    moodIcon.className='mood-icon';
    const mood = s.mood || 'happy';
    moodIcon.textContent = MOOD_ICONS[mood] || '❤️';
    moodIcon.dataset.code = s.code;

    el.appendChild(dot);
    el.appendChild(spriteDiv);
    el.appendChild(moodIcon);
    el.appendChild(label);
    el.addEventListener('click',()=>openSheepInfo(s));
    top.appendChild(el);
  });

  // 渲染饮水槽装饰
  renderDecorations(top, effRW, effRH);
}

function renderDecorations(top, effRW, effRH){
  document.querySelectorAll('.water-trough').forEach(e=>e.remove());
  WATER_TROUGHS.length = 0;
  (G.decorations||[]).filter(d=>d.type==='water_trough').forEach(d=>{
    const el=document.createElement('div');
    el.className='water-trough';
    const px = d.pos_x * effRW * 2;
    const py = d.pos_y * effRH * 2;
    el.style.left=px+'px';
    el.style.top=py+'px';
    el.textContent='🚿';
    top.appendChild(el);
    WATER_TROUGHS.push({el, pos_x:d.pos_x, pos_y:d.pos_y, effRW, effRH});
  });
}

function moveSheep(){
  const effRW = RW > 0 ? RW : (Math.min(window.innerWidth * 0.9, window.innerHeight * 1.3) / 2);
  const effRH = effRW * 0.52;
  if(!effRW || !effRH || effRW <= 0) return;
  G.sheep.forEach((s)=>{
    if(s.is_pregnant) return;
    const p=sheepPos[s.code];
    if(!p) return;
    p.cx+=p.vx; p.cy+=p.vy;
    // 矩形边界：羊不能跑出草坪
    const nx = p.cx - 0.5;
    const ny = p.cy - 0.35;
    const marginX = 0.44;
    const marginY = 0.17;
    if(Math.abs(nx) > marginX || Math.abs(ny) > marginY){
      p.vx *= -1; p.vy *= -1;
      p.cx = Math.max(0.06, Math.min(0.94, p.cx));
      p.cy = Math.max(0.18, Math.min(0.52, p.cy));
    }
    if(Math.random()<0.007){p.vx=(Math.random()-0.5)*0.018;p.vy=(Math.random()-0.5)*0.004;}
    const el=document.getElementById('sr_'+s.code.replace(/-/g,'_'));
    if(el){
      const rawX = p.cx * effRW * 2;
      const rawY = p.cy * effRH * 2;
      const px = (isNaN(rawX) || rawX == null) ? effRW : Math.max(effRW * 0.06, Math.min(effRW * 1.94, rawX));
      const py = (isNaN(rawY) || rawY == null) ? effRH * 0.5 : Math.max(effRH * 0.16, Math.min(effRH * 1.84, rawY));
      el.style.left=px+'px';
      el.style.top=py+'px';
      el.style.transform='translate(-50%,-50%)';
    }
  });
}

// ── SHOP ──────────────────────────────────
function refreshShopStock(){
  const grades=['A1','A2','B1','B2','C1'],weights=[0.05,0.10,0.25,0.40,0.20];
  function rg(){let r=Math.random(),c=0;for(let i=0;i<grades.length;i++){c+=weights[i];if(r<c)return grades[i];}return 'B2';}
  const pool=[{breed:'white',gender:'male'},{breed:'white',gender:'female'},{breed:'white',gender:'female'},{breed:'black',gender:'male'},{breed:'black',gender:'female'}];
  G.shopStock=Array.from({length:4},()=>{
    const c=pool[Math.floor(Math.random()*pool.length)];
    const grade=rg();
    return{...c,grade,price:Math.round(BREEDS[c.breed].basePrice*GRADE_MULT[grade])};
  });
}

function openShop(){
  closeMenu();
  const body=document.getElementById('shop-body');
  let html=`<div class="dimtext">每次进入随机刷新羊只供应</div>`;
  if(!G.shopStock.length){html+=`<div class="empty">今日售罄<br>关闭重新打开可刷新</div>`;}
  else{
    G.shopStock.forEach((item,i)=>{
      const b=BREEDS[item.breed];
      const can=G.coins>=item.price&&G.sheep.length<MAX_SHEEP;
      html+=`<div class="card" style="${!can?'opacity:0.45':''}" onclick="buyItem(${i})">
        <div class="card-icon">${b.icon}</div>
        <div class="card-info">
          <div class="card-name">${b.name} ${item.gender==='male'?'♂ 公':'♀ 母'}</div>
          <div class="card-desc">遗传等级 <span style="color:${GRADE_COLOR[item.grade]}">${item.grade}</span></div>
        </div>
        <div class="card-right"><div class="card-price">🪙 ${item.price}</div></div>
      </div>`;
    });
  }
  // 装饰分隔线
  html+=`<div style="margin:14px 0 8px;border-top:1px solid rgba(255,255,255,0.07)"></div>`;
  html+=`<div class="dimtext">🏠 牧场设施</div>`;
  const wtPrice=DECOR_PRICES.water_trough;
  const canWt=G.coins>=wtPrice;
  html+=`<div class="card" style="${!canWt?'opacity:0.45':''}" onclick="buyWaterTrough()">
    <div class="card-icon">🚿</div>
    <div class="card-info">
      <div class="card-name">饮水槽</div>
      <div class="card-desc">150px 范围内羊心情更好</div>
    </div>
    <div class="card-right"><div class="card-price">🪙 ${wtPrice}</div></div>
  </div>`;
  body.innerHTML=html;openPanel('p-shop');
}

async function buyItem(i){
  const item=G.shopStock[i]; if(!item) return;
  if(G.coins<item.price){toast('金币不足！');return;}
  if(G.sheep.length>=MAX_SHEEP){toast('牧场已满！');return;}
  try{
    const res=await api('POST','/buy',{player_name:G.player,breed:item.breed,gender:item.gender});
    G.shopStock.splice(i,1);await syncData();openShop();
    toast('🐑 '+res.message);confetti();
  }catch(e){toast('购买失败：'+e.message);}
}

async function buyWaterTrough(){
  const price=DECOR_PRICES.water_trough;
  if(G.coins<price){toast('金币不足！');return;}
  // 随机放置位置（牧场范围内）
  const posX=0.15+Math.random()*0.7;
  const posY=0.2+Math.random()*0.5;
  try{
    const res=await api('POST','/decorations/buy',{player_name:G.player,decor_type:'water_trough',pos_x:posX,pos_y:posY});
    G.coins=res.coins_left;
    await loadDecorations();
    updateHUD();
    const top=document.getElementById('cyl-top');
    const effRW=RW>0?RW:(Math.min(window.innerWidth*0.9,window.innerHeight*1.3)/2);
    const effRH=effRW*0.52;
    renderDecorations(top,effRW,effRH);
    openShop();
    toast('🚿 饮水槽放置成功！');confetti();
  }catch(e){toast('购买失败：'+e.message);}
}

// ── BREED ─────────────────────────────────
function openBreed(){
  closeMenu();renderBreedPanel();openPanel('p-breed');
}

function renderBreedPanel(){
  const body=document.getElementById('breed-body');
  const ms=G.breedSlot.male,fs=G.breedSlot.female;
  let html=`<div class="dimtext">放入公羊和母羊，等待 ${BREED_DEMO_SECS} 秒后领取小羊</div><div class="breed-grid">`;

  html+=ms?`<div class="breed-slot filled">
    <div style="font-size:2rem">${BREEDS[ms.breed]?.icon||'🐑'}</div>
    <div style="font-size:12px;color:#88aaff">♂ ${ms.name}</div>
    <div style="font-size:11px;color:${GRADE_COLOR[ms.grade]}">${ms.grade}</div>
    <button class="btn btn-red" style="padding:3px 10px;font-size:10px;margin-top:6px" onclick="clearSlot('male')">移出</button>
  </div>`
  :`<div class="breed-slot" onclick="pickForBreed('male')">
    <div style="font-size:2rem;opacity:0.25">♂</div>
    <div style="font-size:11px;color:var(--text-dim)">点击放入公羊</div>
  </div>`;

  html+=fs?`<div class="breed-slot filled">
    <div style="font-size:2rem">${BREEDS[fs.breed]?.icon||'🐑'}</div>
    <div style="font-size:12px;color:#e090b0">${fs.is_pregnant?'🤰 孕中':'♀ '+fs.name}</div>
    <div style="font-size:11px;color:${GRADE_COLOR[fs.grade]}">${fs.grade}</div>
    ${!fs.is_pregnant?`<button class="btn btn-red" style="padding:3px 10px;font-size:10px;margin-top:6px" onclick="clearSlot('female')">移出</button>`:''}
  </div>`
  :`<div class="breed-slot" onclick="pickForBreed('female')">
    <div style="font-size:2rem;opacity:0.25">♀</div>
    <div style="font-size:11px;color:var(--text-dim)">点击放入母羊</div>
  </div>`;

  html+='</div>';

  if(G.breedFinishAt){
    const now=Date.now(),finish=new Date(G.breedFinishAt).getTime();
    const total=BREED_DEMO_SECS*1000;
    const pct=Math.min(100,((now-(finish-total))/total)*100);
    const rem=Math.max(0,Math.ceil((finish-now)/1000));
    html+=`<div style="font-size:12px;color:var(--text-dim);margin-bottom:4px">🤰 孕期进度（剩余 ${rem}s）</div>
    <div class="prog-wrap"><div class="prog-fill" style="width:${pct}%"></div></div>`;
    if(pct>=100){
      html+=`<button class="btn btn-gold btn-full" style="margin-top:10px" onclick="collectLamb()">🐑 领取小羔羊！</button>`;
      document.getElementById('breed-dot').classList.add('show');
    }
  }else if(ms&&fs&&!fs.is_pregnant){
    html+=`<button class="btn btn-gold btn-full" style="margin-top:8px" onclick="doBreed()">💕 开始繁殖</button>`;
  }

  const lambs=G.sheep.filter(s=>s.age==='lamb');
  if(lambs.length){
    html+=`<div style="margin-top:14px;border-top:1px solid rgba(255,255,255,0.07);padding-top:12px"><div style="font-size:12px;color:var(--gold-light);margin-bottom:8px">🌱 羔羊成长中</div>`;
    lambs.forEach(l=>{html+=`<div style="font-size:11px;color:var(--text-dim)">${l.name}</div><div class="prog-wrap" style="height:6px"><div class="prog-fill" style="width:55%;background:linear-gradient(90deg,#60a020,#a0d030)"></div></div>`;});
    html+='</div>';
  }
  body.innerHTML=html;

  if(G.breedFinishAt&&!G._breedCountdown){
    G._breedCountdown=setInterval(()=>{
      if(document.getElementById('p-breed').classList.contains('open')) renderBreedPanel();
      else{clearInterval(G._breedCountdown);G._breedCountdown=null;}
    },1000);
  }
}

function pickForBreed(gender){
  const avail=G.sheep.filter(s=>s.gender===gender&&s.age==='adult'&&!s.is_pregnant);
  if(!avail.length){toast(`没有可用的${gender==='male'?'公':'母'}羊！`);return;}
  document.getElementById('sel-title').textContent=`选择${gender==='male'?'公':'母'}羊`;
  let html='';
  avail.forEach(s=>{
    const b=BREEDS[s.breed]||BREEDS.white;
    html+=`<div class="sel-item" onclick="setSlot('${gender}','${s.code}')">
      <span style="font-size:22px">${b.icon}</span>
      <div>
        <div>${s.name} · <span style="color:${GRADE_COLOR[s.grade]}">${s.grade}</span></div>
        <div style="font-size:9px;font-family:monospace;color:#7aba50">${s.code}</div>
      </div>
    </div>`;
  });
  document.getElementById('sel-body').innerHTML=html;
  openPanel('p-sel');
}

function setSlot(gender,code){
  G.breedSlot[gender]=G.sheep.find(s=>s.code===code);
  closePanel('p-sel');renderBreedPanel();
}
function clearSlot(gender){
  if(G.breedFinishAt){toast('繁殖进行中！');return;}
  G.breedSlot[gender]=null;renderBreedPanel();
}

async function doBreed(){
  const m=G.breedSlot.male,f=G.breedSlot.female;
  if(!m||!f){toast('需要一公一母！');return;}
  try{
    const res=await api('POST','/breed',{player_name:G.player,father_code:m.code,mother_code:f.code});
    G.breedFinishAt=res.finish_at;await syncData();
    renderBreedPanel();renderSheepOnRanch();
    toast('繁殖开始！'+BREED_DEMO_SECS+' 秒后可领取 🐑');
  }catch(e){toast('繁殖失败：'+e.message);}
}

async function collectLamb(){
  try{
    const res=await api('POST',`/breed/collect/${G.player}`);
    if(res.ok){
      G.breedFinishAt=null;G.breedSlot={male:null,female:null};
      document.getElementById('breed-dot').classList.remove('show');
      clearInterval(G._breedCountdown);G._breedCountdown=null;
      // 给新羊存精灵编号到本地
const idx = randomSpriteIdx();
G.sheep.forEach(s => {
  if (s.code === res.lamb_code) s.sprite_idx = idx;
});
// 下次同步后用sheepPos存起来
if (!G.spriteMap) G.spriteMap = {};
G.spriteMap[res.lamb_code] = idx;
      await syncData();renderBreedPanel();
      toast('🐑 '+res.message);confetti();
    }else{toast(res.message);}
  }catch(e){toast('领取失败：'+e.message);}
}

function checkBreedDone(){
  if(!G.breedFinishAt) return;
  if(Date.now()>=new Date(G.breedFinishAt).getTime())
    document.getElementById('breed-dot').classList.add('show');
}

// ── MARKET ───────────────────────────────
function openMarket(){
  closeMenu();
  const body=document.getElementById('market-body');
  const sellable=G.sheep.filter(s=>s.age==='adult'&&!s.is_pregnant);
  let html=`<div class="dimtext">出售成年羊，价格由品种与遗传等级决定</div>`;
  if(!sellable.length){html+=`<div class="empty">没有可出售的羊<br>羔羊待长大 · 孕期母羊不可售</div>`;}
  else{
    sellable.forEach(s=>{
      const b=BREEDS[s.breed]||BREEDS.white;
      const price=estPrice(s);
      html+=`<div class="card">
        <div class="card-icon">${b.icon}</div>
        <div class="card-info">
          <div class="card-name">${s.name}</div>
          <div class="card-code">${s.code}</div>
          <div class="card-desc">等级 <span style="color:${GRADE_COLOR[s.grade]}">${s.grade}</span> · ${s.gender==='male'?'公':'母'}</div>
        </div>
        <div class="card-right">
          <div class="card-price">~🪙 ${price}</div>
          <button class="btn btn-gold" style="padding:5px 14px;font-size:11px;margin-top:5px;display:block" onclick="doSell('${s.code}')">出售</button>
        </div>
      </div>`;
    });
  }
  body.innerHTML=html;openPanel('p-market');
}

function estPrice(s){return Math.round((BREEDS[s.breed]||BREEDS.white).sellBase*(GRADE_MULT[s.grade]||1));}

async function doSell(code){
  try{
    const res=await api('POST','/sell',{player_name:G.player,sheep_code:code});
    delete sheepPos[code];await syncData();openMarket();
    toast('💰 '+res.message);confetti();
  }catch(e){toast('出售失败：'+e.message);}
}

// ── RANCH ────────────────────────────────
function openRanch(){
  closeMenu();
  const body=document.getElementById('ranch-body');
  const pct=(G.sheep.length/MAX_SHEEP)*100;
  let html=`
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:16px">
    <div style="background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.08);padding:14px;text-align:center">
      <div style="font-size:1.6rem">🐑</div>
      <div style="font-size:1.5rem;font-family:'Noto Serif SC',serif;color:var(--gold-light)">${G.sheep.length}</div>
      <div style="font-size:10px;color:var(--text-dim)">羊只 / ${MAX_SHEEP}</div>
    </div>
    <div style="background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.08);padding:14px;text-align:center">
      <div style="font-size:1.6rem">🪙</div>
      <div style="font-size:1.5rem;font-family:'Noto Serif SC',serif;color:var(--gold-light)">${G.coins}</div>
      <div style="font-size:10px;color:var(--text-dim)">金币</div>
    </div>
  </div>
  <div style="font-size:11px;color:var(--text-dim);margin-bottom:4px">牧场容量</div>
  <div class="prog-wrap"><div class="prog-fill" style="width:${pct}%"></div></div>`;

  if(!G.sheep.length){html+=`<div class="empty">牧场空空如也<br>去商店购买第一只羊！</div>`;}
  else{
    html+='<div style="margin-top:14px">';
    G.sheep.forEach(s=>{
      const b=BREEDS[s.breed]||BREEDS.white;
      const sc=s.is_pregnant?'#f0a0a0':(s.age==='lamb'?'#90c040':'#70a850');
      const st=s.is_pregnant?'🤰孕中':(s.age==='lamb'?'🌱羔羊':'✅成年');
      html+=`<div class="irow" style="cursor:pointer" onclick="closeAllPanels();setTimeout(()=>openSheepInfo(G.sheep.find(x=>x.code==='${s.code}')),80)">
        <div style="display:flex;align-items:center;gap:10px">
          <span style="font-size:1.2rem">${b.icon}</span>
          <div><div style="font-size:13px">${s.name}</div><div style="font-size:9px;font-family:monospace;color:#7aba50">${s.code}</div></div>
        </div>
        <div style="text-align:right">
          <div style="font-size:12px;color:${GRADE_COLOR[s.grade]}">${s.grade}</div>
          <div style="font-size:10px;color:${sc}">${st}</div>
        </div>
      </div>`;
    });
    html+='</div>';
  }
  body.innerHTML=html;openPanel('p-ranch');
}

// ── SHEEP INFO ───────────────────────────
function openSheepInfo(s){
  if(!s) return;
  const b=BREEDS[s.breed]||BREEDS.white;
  document.getElementById('sheep-panel-title').textContent=b.icon+' '+s.name;
  const status=s.is_pregnant?'🤰 孕中':(s.age==='lamb'?'🌱 羔羊（成长中）':'✅ 成年');
  const rows=[
    ['羊码',`<span style="font-family:monospace;font-size:10px;color:#7aba50">${s.code}</span>`],
    ['品种',b.name],['性别',s.gender==='male'?'♂ 公羊':'♀ 母羊'],
    ['遗传等级',`<span style="color:${GRADE_COLOR[s.grade]};font-size:15px">${s.grade}</span>`],
    ['状态',status],
  ];
  if(s.father_code) rows.push(['父亲',`<span style="font-family:monospace;font-size:9px">${s.father_code}</span>`]);
  if(s.mother_code) rows.push(['母亲',`<span style="font-family:monospace;font-size:9px">${s.mother_code}</span>`]);

  let html=rows.map(([l,v])=>`<div class="irow"><span class="irow-label">${l}</span><span>${v}</span></div>`).join('');
  if(s.age==='adult'&&!s.is_pregnant){
    html+=`<div style="margin-top:16px"><button class="btn btn-gold btn-full" onclick="closeAllPanels();setTimeout(()=>doSell('${s.code}'),80)">🏪 出售（约 🪙${estPrice(s)}）</button></div>`;
  }
  document.getElementById('sheep-body').innerHTML=html;
  openPanel('p-sheep');
}

// ── PANELS ───────────────────────────────
function openPanel(id){closeAllPanels();document.getElementById(id).classList.add('open');document.getElementById('overlay').classList.add('show');}
function closePanel(id){document.getElementById(id).classList.remove('open');if(!document.querySelector('.panel.open'))document.getElementById('overlay').classList.remove('show');}
function closeAllPanels(){document.querySelectorAll('.panel.open').forEach(p=>p.classList.remove('open'));document.getElementById('overlay').classList.remove('show');}

// ── TOAST & CONFETTI ─────────────────────
let _tt;
function toast(msg){const el=document.getElementById('toast');el.textContent=msg;el.classList.add('show');clearTimeout(_tt);_tt=setTimeout(()=>el.classList.remove('show'),3200);}
function confetti(){
  const colors=['#f5c842','#5DBB63','#f0a0b0','#80d0ff','#fff','#ffa040','#c8f060'];
  for(let i=0;i<24;i++){
    const p=document.createElement('div');p.className='cfp';
    p.style.cssText=`left:${25+Math.random()*50}%;top:${10+Math.random()*40}%;background:${colors[Math.floor(Math.random()*colors.length)]};animation-delay:${Math.random()*0.4}s;border-radius:${Math.random()>0.5?'50%':'2px'};`;
    document.body.appendChild(p);setTimeout(()=>p.remove(),2200);
  }
}
