(() => {
  const d = JSON.parse(document.getElementById('data').textContent);
  const year = d.start.slice(0, 4);
  const ink = '#201f1b', paper = '#f7f3e8', muted = '#615d52', rule = '#d8d0be', signal = '#a4c94b';

  // An illustration of a summit, separate from the measured ranking plot.
  // Draw once at 2x resolution for both the inline report and the PNG.
  function summit(canvas) {
    const ctx = canvas.getContext('2d', {willReadFrequently: true});
    ctx.scale(2, 2);
    ctx.fillStyle = ink;
    let state = 743;
    const random = () => (state = (Math.imul(state, 1664525) + 1013904223) >>> 0) / 4294967296;
    const jitter = () => random() + random() + random() - 1.5;
    const dot = (x,y,s) => {
      ctx.beginPath();
      ctx.arc(x, y, s / 2, 0, Math.PI * 2);
      ctx.fill();
    };
    const pixel = (x,y,s) => ctx.fillRect(Math.round(x),Math.round(y),s,s);
    const ridge = [[6,278],[59,249],[84,221],[111,227],[139,202],[157,200],[188,163],
      [207,167],[225,139],[244,135],[269,108],[275,95],[295,88],[307,72],[327,70],
      [335,83],[350,91],[374,135],[393,147],[403,168],[420,171],[458,208],[485,200],[555,246]];
    function height(x) {
      const k = ridge.findIndex(p => p[0] > x);
      const [a,b] = ridge[k-1], [c,e] = ridge[k];
      return b + (e-b)*(x-a)/(c-a) + 2*Math.sin(x*.59) + 1.7*Math.sin(x*.22);
    }
    // Fold a family of interrupted strokes down the two faces of the ridge.
    for (let x = 7; x < 554; x += .68) {
      const top = height(x);
      const shadow = x > 321;
      const slope = shadow ? -.28 + (x-321)*.004 : -.98 + .24*Math.cos(x*.065);
      const depth = 338-top;
      const density = .5 + .29*Math.sin(x*.21) + .2*Math.cos(x*.52);
      for (let y = top; y < 338; y += .88) {
        const z = y-top;
        const u = x+slope*z+z*.09*Math.sin(x*.09)+3*Math.sin(.15*y+x*.16)+jitter()*1.6;
        const fade = Math.min(1,(339-y)/84,(u-10)/124,(555-u)/121);
        const rib = Math.sin(u*.13+y*.09+Math.sin(.125*y)+.4*Math.sin(x*.49));
        const cut = Math.sin(u*.045+y*.059+1.9*Math.sin(y*.034));
        const value = shadow ? .48+.31*density+.24*rib+.31*cut : .02+.24*density+.15*rib+.14*cut;
        const chance = z<2 ? .88 : value + .15*Math.sin(.8*y) - .16*z/depth;
        if (random() < chance*fade) {
          const s = .65 + random() * (shadow ? 2.35 : 1.72);
          if ((y>262 || u>436) && random()<.31) pixel(u,y,s*1.35);
          else dot(u,y,s);
        }
      }
    }
    // Rock strata break into loose ink and increasingly coarse square fragments.
    for (let j=0;j<34;j++) {
      const h = 10*j + jitter()*6;
      for(let i=0;i<264;i+=.9) {
        const x=309-i*1.18 + h*.09;
        const y=74+h*.62+i*.81+8*Math.sin(.068*i+.029*h)+2*Math.sin(i*.37);
        if (x<8 || y>327 || y<height(x) || random()>.64*(330-y)/185) continue;
        dot(x+jitter(),y+jitter(),.6+random()*1.4);
      }
    }
    for (const [cx,cy,w,h,n] of [[90,274,83,51,550],[382,210,88,86,1050],
      [457,157,76,63,265],[494,100,45,44,55],[297,312,167,29,515]]) {
      for(let i=0;i<n;i++) {
        const a=jitter(),b=jitter(),x=cx+a*w,y=cy+b*h-a*w*.38;
        if (x<8 || x>550 || y<10 || y>350) continue;
        const size=.75+random()**4*4.3;
        if(random() < (cx > 355 ? .49 : .11)) pixel(x,y,Math.round(size));
        else dot(x,y,size*.75);
      }
    }
    for(const [x,y,s] of [[410,97,9],[456,80,5],[431,111,4],[479,130,11],[511,67,7],
      [485,43,4],[445,156,7],[534,106,3],[499,156,7],[457,137,13],[401,122,6],[424,68,5],[519,188,7],[163,134,5],[119,187,3],[76,237,7]]) pixel(x,y,s);
    // A solitary climber gives the peak its scale.
    const climber = [
      '   ###   ','  ####   ','   ###   ','    #    ',' #####   ','######  #',
      '###### # ',' ##### # ',' ######  ',' ####  # ','  ###  # ','  ###  # ',
      '  # #  # ',' ## ## # ',' ## ## # ',' ##  # # ','##   ### '
    ];
    climber.forEach((line,y)=>[...line].forEach((v,x)=>{
      if (v==='#') pixel(308+x*2,38+y*2,2);
    }));
  }
  const mountain = document.getElementById('summit');
  summit(mountain);

  function drawCredit(g) {
    const credit = document.getElementById('creator');
    const handle = credit.querySelector('span').textContent;
    g.save();
    g.fillStyle = muted;
    g.font = '24px Arial, sans-serif';
    g.textAlign = 'right';
    g.fillText(handle, 1020, 1325);
    g.translate(1020 - g.measureText(handle).width - 32, 1305);
    g.fill(new Path2D(credit.querySelector('path').getAttribute('d')), 'evenodd');
    g.restore();
  }

  // Two ridgelines meet across a valley. The drawing is illustrative.
  function valley(g,box){
    let seed=8077;
    const rand=()=> (seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296;
    const j=()=>rand()+rand()+rand()-1.5;
    const {sin,cos,min,round}=Math;
    function dot(x,y,s,sq=false){
      if(sq)g.fillRect(round(x),round(y),Math.ceil(s),Math.ceil(s));
      else{g.beginPath();g.arc(x,y,s*.5,0,Math.PI*2);g.fill()}
    }
    g.save();
    g.fillStyle=ink;
    g.beginPath();g.rect(0,368,1080,415);g.clip();
    function ridge(points,peak,dir,shade,base,far=false){
      for(let i=1;i<points.length;i++){
        const [x0,y0]=points[i-1],[x1,y1]=points[i];
        for(let x=x0;x<x1;x+=.78){
          const y=y0+(y1-y0)*(x-x0)/(x1-x0)+sin(x*.55)*1.8+1.6*cos(.27*x)+sin(x*.118)*1.5;
          let side=x>peak, dark=dir>0?side:!side;
          const slope=dir*(dark?.12:-.79)+.18*sin(.059*x)+.10*cos(.117*x);
          for(let z=0;z+y<base;z+=.91){
            const yy=y+z,xx=x+z*slope+sin(z/22)*8+3*sin(.042*x+z*.10)+1.4*cos(.45*z-.06*x)+j()*2;
            const seam=sin(.125*xx+.055*yy+2*sin(.087*yy+xx*.035)+.9*cos(x*.3));
            const slab=cos(.046*xx+.036*yy+sin(.044*yy)*2);
            const edge=min(1,(base-yy)/80,(xx-points[0][0])/58,(points.at(-1)[0]-xx)/62);
            const mass=dark?.49:.10;
            const prob=shade*edge*(z<2?.92:mass+.19*seam+.22*slab+.19*sin(x*.36)+.1*cos(x*.63)-.16*z/(base-y));
            if(rand()<prob)dot(xx,yy,.65+rand()*(far?1.35:dark?2.45:2),!far&&z>75&&rand()<.11)
          }
        }
      }
    }
    ridge([[108,683],[283,641],[351,658],[399,632],[413,633],[464,592],[482,603],[505,580],[562,625],[584,617],[632,655],[667,646],[724,661],[822,634],[960,752]],505,1,.20,763,true);
    ridge([[289,754],[463,691],[502,694],[588,645],[621,660],[667,619],[682,623],[720,595],[761,658],[832,708],[872,754]],667,-1,.28,780,true);
    ridge([[-70,696],[20,628],[65,611],[82,616],[122,579],[154,587],[199,557],[211,556],[253,514],[276,509],[284,492],[310,489],[330,503],[342,532],[367,580],[381,581],[404,624],[433,651],[442,685],[492,730],[563,780]],306,1,1.22,775);
    ridge([[538,768],[640,705],[676,679],[705,636],[716,631],[736,599],[756,594],[771,553],[787,538],[815,539],[831,559],[856,567],[881,586],[901,611],[953,627],[1002,680],[1020,678],[1143,741]],792,-1,1.04,775);
    function hiker(x,y,dir,step,pose){
      let sprite=['    ###    ','   ######  ','    ###    ','    ##     ',' ## ###    ','#######   #','########  #','#### ######','#### ###  #',' #####    #','  ####    #','  ####    #','  ## ##   #','  ##  #   #','  #   ##  #',' ##   ##  #',' ##   ##  #',' ###  ### #'];
      if(pose)sprite.splice(4,6,'   ####    ','  ######   ',' #######  #',' #### ### #',' ####  ####','  ####    #');
      sprite.forEach((s,r)=>[...s].forEach((v,k)=>{if(v==='#')box(x+dir*(k-5)*step,y-(sprite.length-r)*step,step,step)}));
    }
    hiker(298,491,1,4,false);
    hiker(801,539,-1,4,true);
    // Thin, broken trails narrow to the single point of contact.
    for(let i=0;i<14;i++){
      const a=18+j()*20,b=rand()*6.28,off=j()*60;
      for(let x=336;x<766;x+=1.25){
        let t=(x-336)/430;
        let y=458+40*t+off*sin(t*Math.PI*2)+a*sin(4*Math.PI*t+b)*sin(Math.PI*t*2);
        if(rand()<.24&&Math.abs(x-551)>22)dot(x+j(),y+j(),.8+rand()*1.8)
      }
    }
    for(const [x,y,w,h,n] of [[382,553,51,60,388],[702,587,64,65,344],[458,486,65,43,86],[636,440,47,37,66],[255,698,197,54,211],[814,698,170,54,191]]){
      for(let i=0;i<n;i++){
        const dx=j()*w,u=x+dx,v=y+j()*h-dx*.29;
        if(v<385||v>763||Math.abs(u-551)<24)continue;
        dot(u,v,.6+rand()**5*6,rand()<.52);
      }
    }
    for(const [x,y,s] of [[357,505,9],[389,526,6],[438,435,10],[487,509,6],[463,470,5],[502,451,4],[579,481,4],[611,524,8],[658,434,6],[706,556,10],[654,544,5],[760,577,7]])box(x,y,s,s);
    box(537,464,28,28);box(540,467,22,22,signal);
    g.restore();
  }

  function twinCard(g, box, text, t, ru, mono) {
    const m = d.twin, h = m.highlight;
    function fit(value, size, width) {
      g.font = size+'px Arial, sans-serif';
      if (g.measureText(value).width<=width) return value;
      while(value.length && g.measureText(value+'…').width>width) value=value.slice(0,-1);
      return value+'…';
    }
    text(t('Твой цифровой двойник','Your Digital Twin'),60,236,78,948,'italic',ink,'left','Georgia, serif');
    g.letterSpacing='-4px';
    text('@'+m.username,55,350,118,960,'bold');
    g.letterSpacing='0px';
    const details = twinDetails(m,ru).slice(0,2);
    details.forEach((line,i)=>text(fit(line,32,954),61,404+i*44,32,954,'normal',i?muted:ink));
    g.save();
    const scale=1-details.length*.105;
    g.translate(0,780*(1-scale));
    g.scale(1,scale);
    valley(g,box);
    g.restore();
    box(60,795,960,2);
    const x = m.shared>=100 ? 296 : 233;
    text(m.shared,54,915,130,x-70,'bold');
    text(t('Общие соревнования','Competitions in common'),x,880,53,1020-x,'bold');
    const medal = {GOLD:'золото',SILVER:'серебро',BRONZE:'бронзу'}[h.medal];
    const note = medal ? t('Оба взяли '+medal+' · ','Both won '+h.medal.toLowerCase()+' · ')
                       : t('Общий старт · ','Both competed in ');
    const contest = h.title.split(/ [–—-] /)[0] || h.title;
    text(fit(note+contest,33,1016-x),x+2,929,33,1016-x,'normal',muted);
    box(60,966,960,2,rule);
    const cols=[656,1019];
    text(year,60,1020,31,264,'normal',muted,'left',mono);
    [t('Ты','You'),'@'+m.username].forEach((name,i)=>text(name,cols[i],1020,36,330,'bold',ink,'right'));
    const rows=[
      [t('Мировой рейтинг','Global rank'),m.ranks.map(x=>x?'#'+x:'—')],
      [t('Финиши с местом','Ranked finishes'),m.finishes],
      [t('Золото / Серебро / Бронза','Gold / Silver / Bronze'),m.medals.map(x=>[x.GOLD,x.SILVER,x.BRONZE].join(' / '))],
      [t('Место в этом турнире','Finish in that competition'),h.ranks.map(x=>'#'+x)]
    ];
    if (m.ahead) rows.push([t('Финиши выше соперника','Finished ahead'),m.ahead]);
    rows.forEach(([key,values],i)=>{
      const y=m.ahead?1070+i*44:1080+i*55;
      g.font='bold 37px Arial, sans-serif';
      const room = cols[0]-90-g.measureText(values[0]).width;
      text(key,60,y,34,Math.min(445,room),'normal',muted);
      values.forEach((value,k)=>text(value,cols[k],y,37,270,'bold',ink,'right'));
    });
    box(60,1276,960,2);
    const when=new Date(d.end).toLocaleDateString(ru?'ru-RU':'en-GB',{timeZone:'UTC',day:'numeric', month:'short',year:'numeric'});
    const scope=t('Кандидатов '+m.candidates+'  ·  Лидербордов ',m.candidates+' compared  ·  Leaderboards ');
    text(scope+m.boards+'/'+m.available+'  ·  '+when,60,1325,25,715,'normal',muted);
  }

  function card(twin=false) {
    const ru = document.documentElement.lang === 'ru';
    const t = (rus, eng) => ru ? rus : eng;
    const own = d.mode === 'account', partial = d.submissions_limited;
    const count = (n, limited = false) => n == null ? '—' : (limited ? '≥ ' : '') + n;
    const date = iso => new Date(iso).toLocaleDateString(ru ? 'ru-RU' : 'en-GB',
      {timeZone:'UTC', day:'numeric', month:'short'});
    const range = (a,b) => a===b ? date(a) : date(a)+' – '+date(b);
    const c = document.createElement('canvas');
    c.width = 1080;
    c.height = 1350;
    const g = c.getContext('2d', {willReadFrequently: true});
    const sans = 'Arial, sans-serif', mono = 'Menlo, Consolas, monospace';
    function box(x,y,w,h,color=ink) {
      g.fillStyle = color;
      g.fillRect(x,y,w,h);
    }
    function text(value,x,y,size,width,weight='normal',color=ink,align='left',font=sans) {
      g.fillStyle = color;
      g.font = weight+' '+size+'px '+font;
      g.textAlign = align;
      g.fillText(value,x,y,width);
    }
    function label(value,x,y,w) {
      text(value.toUpperCase(),x,y,27,w,'normal',muted,'left',mono);
    }
    box(0,0,1080,1350,paper);
    text('Kaggle',57,101,61,197,'bold');
    text('Wrapped',268,101,62,241,'italic',ink,'left','Georgia, serif');
    text(year,527,100,42,121,'normal',ink,'left',mono);
    const community = document.querySelector('#community a').textContent;
    text(community,1020,62,26,252,'bold',ink,'right');
    const linkWidth = Math.min(252, g.measureText(community).width);
    text(document.getElementById('community-label').textContent+' ·',1012-linkWidth,62,22,360-linkWidth,'normal',muted,'right');
    text('@'+d.username,1020,108,32,350,'bold',ink,'right');
    box(60,139,960,2);
    if (twin) {
      twinCard(g, box, text, t, ru, mono);
      drawCredit(g);
      return c;
    }
    const {peak,first,last,series} = d.ranking;
    if (d.ranking.top_percent) text(profileRank(ru),62,191,28,432,'bold');
    label(t('Пик мирового рейтинга','Peak global rank'),62,245,430);
    const number = peak ? '#'+peak.rank : '—';
    const size = Math.min(180, Math.round(779/number.length));
    g.letterSpacing = '-3px';
    text(number,54,411-(180-size)*.32,size,442,'bold');
    g.letterSpacing = '0px';
    text(peak ? date(peak.day)+'  ·  Competitions' : t('Нет данных','Unavailable'),62,473,32,437);
    g.drawImage(mountain,494,158,560,360);

    const start = Date.parse(d.start), day = 86400000;
    const end = Date.parse(d.end), span = Math.max(1,end-start);
    text(range(d.start,d.end)+'  ·  UTC',1020,566,27,347,'normal',muted,'right');
    if(first && last) {
      const single = first.day === last.day;
      text('#'+first.rank+(single?'':' → #'+last.rank),59,568,47,deadlines.size ? 400 : 550,'bold');
      if (first.day !== d.start || last.day !== d.end)
        text(range(first.day,last.day),60,600,22,490,'normal',muted);
      const hi = Math.max(...series.map(p=>p.rank)), lo = peak.rank;
      const x = p=>158+850*(Date.parse(p.day)-start)/span;
      const y = p=>hi===lo?660:618+85*(p.rank-lo)/(hi-lo);
      for(const rank of new Set([lo,hi])) {
        const yy = y({rank});
        text(rank,139,yy+8,23,81,'normal',muted,'right',mono);
        box(154,yy,863,2,rule);
      }
      g.beginPath();
      if (deadlines.size) {
        const color = '#8a7d65';
        for(const day of deadlines.keys()) box(x({day})-1,608,2,105,color);
        box(484,543,3,26,color);
        text(t('Дедлайны','Deadlines'),497,565,25,158,'normal',muted);
      }
      series.forEach((p,i)=>{
        if(i && Date.parse(p.day)-Date.parse(series[i-1].day)===day) g.lineTo(x(p),y(p));
        else g.moveTo(x(p),y(p));
        box(x(p)-2,y(p)-2,4,4);
      });
      g.lineJoin='round';
      g.strokeStyle=ink;
      g.lineWidth=4;
      g.stroke();
      for (const p of [first,last]) box(x(p)-5,y(p)-5,10,10);
      box(x(peak)-12,y(peak)-12,24,24);
      box(x(peak)-9,y(peak)-9,18,18,signal);
    } else {
      text(t('Рейтинг недоступен','Rank unavailable'),60,567,34,500,'bold');
    }

    const visits = d.visit_days != null;
    const stats = [
      [visits ? count(d.visit_days) : count(d.active_days,d.activity_limited),
        visits ? t('Дней с визитами','Visit days') : t('Дней активности','Active days')],
      [own ? count(d.entered_with_submissions,partial) : count(d.finished?.length),
        own ? t('Соревнований','Contests entered') : t('Финишей с местом','Ranked finishes')],
      [count(d.total,partial),t('Сабмитов','Submissions')],
      [count(d.streak?.days,partial),t('Дней подряд','Best streak (days)')]
    ];
    box(60,740,960,2);
    stats.forEach(([value,name],i)=>{
      const x=60+246*i;
      text(value,x-2,828,77,217,'bold');
      text(name,x,873,29,221,'normal',muted);
    });
    box(60,903,960,2,rule);
    text(own ? t('Личные сабмиты','My submissions') : t('Публичный календарь','Public submissions'),60,960,34,462,'bold');
    const note = d.total==null ? t('Нет данных','Unavailable') : partial ?
      t('Неполные данные','Partial data') : d.streak?.days ?
      t('Серия  ·  ','Streak  ·  ')+range(d.streak.start,d.streak.end) : '';
    text(note,1020,960,28,473,'normal',muted,'right');
    const offset=(new Date(start).getUTCDay()+6)%7;
    const step=960/Math.ceil(((Date.UTC(+year+1,0,1)-start)/day+offset)/7);
    for(let i=0;start+i*day<=end;i++) {
      const dt = new Date(start+i*day);
      const key = dt.toISOString().slice(0,10);
      const x=60+Math.floor((i+offset)/7)*step;
      if(dt.getUTCDate()===1) {
        const month=dt.toLocaleDateString(ru?'ru-RU':'en-GB',{month:'short',timeZone:'UTC'});
        text(month,x,1006,21,59,'normal',muted);
      }
      const n=d.submissions[key] || 0;
      if ((partial && !n) || d.total==null) continue;
      const side=[5,10,12,14,15,16][Math.min(5,n)];
      const y=1021+(i+offset)%7*17;
      box(Math.round(x+(16-side)/2),y+Math.round((16-side)/2),side,side,
        n===0?'#beb8a8':n===1?'#888374':n===2?'#555248':ink);
    }

    box(60,1158,960,2);
    const best=d.best_finish;
    const team=own && best && d.contests?.some(p=>p.slug===best.slug && !p.count && p.teammates);
    label(team?t('Лучший финиш команды','Best team finish'):t('Лучший финиш','Best finish'),60,1199,494);
    if (best) {
      const pct = ru ? best.percent_label.replace('.',',') : best.percent_label;
      text(t('Топ ','Top ')+pct,58,1252,46,254,'bold');
      text('#'+best.rank+' / '+best.teams,329,1251,32,239,'normal',muted);
      let title=best.title;
      g.font='26px '+sans;
      while(g.measureText(title+'…').width>510) title=title.slice(0,-1);
      text(title+(title===best.title?'':'…'),60,1289,26,510);
    } else text('—',57,1264,55,480,'bold');
    const medals=[['GOLD',t('Золото','Gold')],['SILVER',t('Серебро','Silver')],['BRONZE',t('Бронза','Bronze')]];
    medals.forEach(([key,name],i)=>{
      const x=655+149*i;
      text(count(d.medal_counts?.[key]),x,1239,58,125,'bold',ink,'center');
      text(name,x,1281,26,120,'normal',muted,'center');
    });
    drawCredit(g);
    return c;
  }

  const matched = d.twin?.status === 'matched';
  if (location.hash === '#export-png' || (matched && location.hash === '#export-twin')) {
    document.body.textContent = card(location.hash === '#export-twin').toDataURL('image/png');
    return;
  }
  function download(canvas, prefix) {
    canvas.toBlob(blob => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = prefix + d.username + '-' + year + '.png';
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    }, 'image/png');
  }
  document.getElementById('download-png').onclick = () => download(card(), 'kaggle-wrapped-');
  if (matched) {
    const preview = document.getElementById('twin-preview');
    const refresh = () => preview.replaceChildren(card(true));
    document.getElementById('download-twin').onclick = () => download(preview.firstChild, 'digital-twin-');
    document.getElementById('language').addEventListener('click', refresh);
    refresh();
  }
})();
