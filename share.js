(() => {
  const d = JSON.parse(document.getElementById('data').textContent);
  const year = d.start.slice(0, 4);
  function card() {
    const ru = document.documentElement.lang === 'ru';
    const t = (rus, eng) => ru ? rus : eng;
    const own = d.mode === 'account';
    const partial = d.submissions_limited;
    const count = (n, limited = false) => n == null ? '—' : (limited ? '≥ ' : '') + n;
    const date = iso => new Date(iso).toLocaleDateString(ru ? 'ru-RU' : 'en-GB',
      {timeZone: 'UTC', day: 'numeric', month: 'short'});
    const range = (a, b) => a === b ? date(a) : date(a) + ' – ' + date(b);
    const c = document.createElement('canvas');
    c.width = 1080;
    c.height = 1350;
    const g = c.getContext('2d');
    const ink = '#10131b', panel = '#1a1f2b', muted = '#b0b8c8', white = '#f6f7f5';
    const lime = '#c3fa69', blue = '#64ceff', line = '#343c4b';
    function box(x, y, width, height, color = panel, radius = 30) {
      g.fillStyle = color;
      g.beginPath();
      g.roundRect(x, y, width, height, radius);
      g.fill();
    }
    function text(value, x, y, size, color = white, width = 960, weight = 700, align = 'left') {
      g.fillStyle = color;
      g.textAlign = align;
      g.font = weight + ' ' + size + 'px system-ui, sans-serif';
      g.fillText(value, x, y, width);
    }
    box(0, 0, c.width, c.height, ink, 0);
    text('Kaggle', 56, 94, 58, blue, 196, 850);
    text('Wrapped', 265, 94, 58, white, 350, 850);
    text(year, 1024, 94, 58, lime, 200, 850, 'right');
    text('@' + d.username, 58, 150, 34, white, 520);
    text(range(d.start, d.end) + '  ·  UTC', 1022, 150, 28, muted, 423, 500, 'right');

    const {peak, first, last, series} = d.ranking;
    box(56, 194, 385, 329, lime);
    text(t('Пик рейтинга', 'Peak rank'), 88, 256, 33, ink, 320);
    text(peak ? '#' + peak.rank : '—', 82, 397, 127, ink, 328, 900);
    text(peak ? 'Competitions  ·  ' + date(peak.day) : 'Competitions', 88, 476, 25, ink, 321, 600);
    box(461, 194, 563, 329);
    text(t('Рейтинг Competitions', 'Competitions rank'), 494, 249, 27, muted);
    if (first && last) {
      const single = first.day === last.day;
      text('#' + first.rank + (single ? '' : ' → #' + last.rank), 491, 321, 55, white, 498);
      text(range(first.day, last.day), 494, 362, 25, muted, 490, 500);
      const hi = Math.max(...series.map(p => p.rank)), lo = peak.rank;
      const from = Date.parse(first.day), span = Date.parse(last.day) - from;
      const x = p => single ? 742 : 500 + 484 * (Date.parse(p.day) - from) / span;
      const y = p => hi === lo ? 439 : 396 + 85 * (p.rank - lo) / (hi - lo);
      for (const yy of [396, 439, 481]) box(500, yy, 484, 2, line, 1);
      g.beginPath();
      series.forEach(p => g.lineTo(x(p), y(p)));
      g.lineWidth = 5;
      g.lineJoin = 'round';
      g.strokeStyle = blue;
      g.stroke();
      box(x(peak) - 9, y(peak) - 9, 18, 18, lime, 9);
    } else text(t('Нет данных', 'Unavailable'), 494, 391, 43);

    box(56, 543, 968, 192);
    const visits = d.visit_days != null;
    const stats = [
      [visits ? count(d.visit_days) : count(d.active_days, d.activity_limited),
        visits ? t('Дней с визитами', 'Visit days') : t('Дней активности', 'Active days')],
      [own ? count(d.entered_with_submissions, partial) : count(d.finished?.length),
        own ? t('Соревнований', 'Contests entered') : t('Финишей с местом', 'Ranked finishes')],
      [count(d.total, partial), t('Сабмитов', 'Submissions')],
      [count(d.streak?.days, partial), t('Дней подряд', 'Best streak (days)')]
    ];
    stats.forEach(([value, label], i) => {
      const x = 177 + 242 * i;
      if (i) box(x - 121, 580, 2, 118, line, 1);
      text(value, x, 640, 65, i === 3 ? lime : white, 206, 800, 'center');
      text(label, x, 689, 24, muted, 214, 600, 'center');
    });

    box(56, 755, 968, 268);
    text(own ? t('Личные сабмиты', 'My submissions') : t('Публичный календарь', 'Public submissions'),
      88, 815, 34, white, 493);
    const note = d.total == null ? t('Нет данных', 'Unavailable') : partial ?
      t('Неполные данные', 'Partial data') : d.streak?.days ?
      t('Серия  ·  ', 'Streak  ·  ') + range(d.streak.start, d.streak.end) : '';
    text(note, 992, 814, 24, muted, 398, 550, 'right');
    const start = Date.parse(d.start), day = 86400000;
    const offset = (new Date(start).getUTCDay() + 6) % 7;
    const step = 904 / Math.ceil(((Date.UTC(+year + 1, 0, 1) - start) / day + offset) / 7);
    const colors = [line, '#2a6388', '#358fbd', blue, '#a6e6ff', lime];
    for (let i = 0; start + i * day < Date.UTC(+year + 1, 0, 1); i++) {
      const dt = new Date(start + i * day);
      const key = dt.toISOString().slice(0, 10);
      const x = 88 + Math.floor((i + offset) / 7) * step;
      if (dt.getUTCDate() === 1) {
        const month = dt.toLocaleDateString(ru ? 'ru-RU' : 'en-GB', {month: 'short', timeZone: 'UTC'});
        text(month, x, 863, 19, muted, 61, 500);
      }
      const n = d.submissions[key] || 0;
      const unknown = key > d.end || (partial && !n) || d.total == null;
      box(x, 879 + (i + offset) % 7 * 17, step - 3, 14, unknown ? ink : colors[Math.min(5, n)], 3);
    }

    box(56, 1043, 543, 251);
    const best = d.best_finish;
    const team = own && best && d.contests?.some(p => p.slug === best.slug && !p.count && p.teammates);
    text(team ? t('Лучший финиш команды', 'Best team finish') : t('Лучший финиш', 'Best finish'),
      88, 1101, 31, muted, 476);
    text(best ? '#' + best.rank + (best.teams ? ' / ' + best.teams : '') : '—', 86, 1190, 71, blue, 478, 800);
    if (best) {
      g.font = '600 27px system-ui, sans-serif';
      let title = best.title;
      while (g.measureText(title + '…').width > 474) title = title.slice(0, -1);
      text(title + (title === best.title ? '' : '…'), 88, 1249, 27, white, 477, 600);
    }
    box(619, 1043, 405, 251);
    text(t('Медали', 'Medals'), 651, 1101, 31, muted);
    const medals = [
      ['GOLD', t('Золото', 'Gold'), '#f6d777'], ['SILVER', t('Серебро', 'Silver'), '#d7e3f5'],
      ['BRONZE', t('Бронза', 'Bronze'), '#e69e71']
    ];
    medals.forEach(([key, label, color], i) => {
      const x = 710 + 112 * i;
      text(count(d.medal_counts?.[key]), x, 1190, 65, color, 99, 800, 'center');
      text(label, x, 1249, 22, color, 104, 600, 'center');
    });
    return c;
  }

  if (location.hash === '#export-png') {
    document.body.textContent = card().toDataURL('image/png');
    return;
  }
  document.getElementById('download-png').addEventListener('click', () => {
    card().toBlob(blob => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'kaggle-wrapped-' + d.username + '-' + year + '.png';
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    }, 'image/png');
  });
})();
