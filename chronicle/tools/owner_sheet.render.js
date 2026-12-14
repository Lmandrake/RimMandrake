/* owner_sheet.render.js: the row body of the owner's blind rating sheet (built into rate_ten.html by owner_sheet.py).
   Left: the record, with runs of actions folded and a "your words only" view. Right: the form's fields in the form's
   own words. Each change is written into the row's decision as {rating: {moods, work_kind, presence}} through the
   template's own queue(), so the sidecar saves it; the row's decision becomes "rated" once the rating is complete. */
(() => {
  const CFG0 = JSON.parse(document.getElementById('CONFIG').textContent);
  const F = CFG0.form;
  const KINDS = F.kinds.map(k => k.key);
  const LABEL = {design_and_inspiration: 'design and inspiration', coding_and_implementation: 'coding and implementation',
    testing_and_debugging: 'testing and debugging', pipeline: 'pipeline', hardware: 'hardware', other: 'other',
    user_at_keyboard: 'at the keyboard', user_by_phone: 'by phone', user_away: 'away'};
  const h = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  /* inline markdown the records use: `code` and **bold**, on already-escaped text */
  const md = s => h(s).replace(/`([^`]+)`|\*\*((?:`[^`]+`|[^*])+)\*\*/g,
    (_, code, bold) => code !== undefined ? `<code>${code}</code>`
      : `<b>${bold.replace(/`([^`]+)`/g, '<code>$1</code>')}</b>`);

  document.head.insertAdjacentHTML('beforeend', `<style id="RM_STYLE">
:root{--bg:#1c140e;--panel:#2a1d14;--panel2:#22170f;--line:#4d3828;--ink:#f1e5d5;--dim:#bba68d;--accent:#e9a352;
  --link:#f4d3a4;--ok:#9cc46a;--warn:#e8b64c;--bad:#d9694f;--info:#d6a066}
kbd{background:#33241a}
#brief{border-top-color:#3b2b1f}
.row:hover{background:#231910}.row.focus{background:#2b1e14}
.gh{background:#24190f !important;color:var(--accent)}
.rm-grid{display:grid;grid-template-columns:minmax(0,1fr) 600px;gap:14px;color:var(--ink);margin-top:6px}
body.perf .row{content-visibility:visible}
.ctrl{width:150px !important}
.rm-moods{display:grid;grid-template-columns:1fr 1fr;gap:2px 12px}
.rm-shares{display:grid;grid-template-columns:1fr 1fr;gap:2px 12px}
.rm-notice{color:#8f7a63}
.rm-len{font-size:12px;color:var(--dim);margin-bottom:5px}
.rm-long{background:#5a3417;color:#ffe0bd;border-radius:4px;padding:1px 7px;font-weight:650;margin-right:6px}
.rm-modes{display:flex;gap:6px;margin-bottom:5px}
.rm-modes button,.rm-form button{background:#33241a;border:1px solid var(--line);border-radius:5px;padding:2px 9px;cursor:pointer}
.rm-modes button.on{background:#6b4423;border-color:#a8743f}
.rm-rec{max-height:72vh;overflow:auto;background:#140e09;border:1px solid var(--line);border-radius:6px;padding:6px 0;
  font:12.5px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace}
.rm-l{display:flex;white-space:pre-wrap;word-break:break-word;padding:0 10px 0 0}
.rm-l i{flex:0 0 46px;text-align:right;padding-right:10px;color:#6f5a45;font-style:normal;user-select:none}
.rm-l.u{background:#2e2013}.rm-l.hu{background:#4a2f17;color:#ffd9a8;font-weight:700}
.rm-l.ha{color:#d6b48a;font-weight:700;border-top:1px solid #3b2b1f}
.rm-l.meta{color:var(--dim)}
.rm-rec details{margin:0}.rm-rec summary{cursor:pointer;color:#8f7a63;padding-left:56px;font-size:11.5px}
.rm-rec details .rm-l{color:#a08b74}
.rm-rec.mine .a,.rm-rec.mine details{display:none}
.rm-gap{color:#6f5a45;padding-left:56px;font-size:11.5px}
.rm-rec:not(.mine) .rm-gap{display:none}
.rm-form{background:var(--panel2);border:1px solid var(--line);border-radius:6px;padding:8px 10px;font-size:12.5px;align-self:start}
.rm-left{position:sticky;top:calc(var(--hh, 90px) + 6px);align-self:start}
.rm-rec{max-height:calc(100vh - var(--hh, 90px) - 70px) !important}
.rm-form h4{margin:8px 0 2px;font-size:13px;color:var(--accent)}
.rm-form h4:first-child{margin-top:0}
.rm-about{color:var(--dim);margin-bottom:3px}
.rm-opt{display:flex;gap:6px;align-items:flex-start;padding:1px 4px;border-radius:4px;cursor:pointer}
.rm-opt:hover{background:#33241a}
.rm-opt input{margin-top:3px}
.rm-opt b{min-width:12px}
.rm-opt.sel{background:#4a2f17}
.rm-share{display:grid;grid-template-columns:1fr 52px 40px;gap:4px;align-items:center;margin:2px 0}
.rm-share input{width:50px;background:#140e09;border:1px solid var(--line);border-radius:4px;padding:1px 4px;text-align:right}
.rm-share span{color:var(--ink)}.rm-share small{display:block;color:var(--dim)}
.rm-sum{font-weight:650;margin-top:3px}.rm-sum.bad{color:var(--warn)}.rm-sum.ok{color:var(--ok)}
.rm-status{margin-top:8px;padding:5px 8px;border-radius:5px;background:#33241a}
.rm-status.done{background:#2c3a1c;color:#d8f0b8}
</style>`);

  const RM = window.RM = {};
  RM.mode = {};

  /* --- the record ------------------------------------------------------------------------------------------- */
  RM.recordHtml = it => {
    const lines = it.text.split('\n');
    let sec = 'meta', out = [], acts = [];
    const line = (n, cls, t) => `<div class="rm-l ${cls}"><i>${n}</i><span>${md(t)}</span></div>`;
    const flushActs = () => {
      if (!acts.length) return;
      out.push(acts.length === 1 ? acts[0].replace('rm-l a', 'rm-l a act')
        : `<details class="a"><summary>${acts.length} actions (lines ${acts.n0} to ${acts.n0 + acts.length - 1})</summary>${acts.join('')}</details>`);
      acts = [];
    };
    let hidden = 0, notice = null;
    const flushNotice = () => {
      if (!notice) return;
      out.push(`<details class="a rm-notice"><summary>a task notification written by the harness (lines ${notice.n0} to ${notice.n0 + notice.rows.length - 1})</summary>${notice.rows.join('')}</details>`);
      notice = null;
    };
    lines.forEach((t, i) => {
      const n = i + 1;
      if (t.startsWith('## ')) {
        flushActs(); flushNotice();
        const next = lines.slice(i + 1).find(x => x.trim() !== '') || '';
        if (t.startsWith('## Lukas') && next.startsWith('<task-notification>')) {
          notice = { n0: n, rows: [line(n, 'a', t)] }; sec = 'n'; hidden++;
          return;
        }
        sec = t.startsWith('## Lukas') ? 'u' : 'a';
        if (sec === 'u' && hidden) { out.push(`<div class="rm-gap">… the agent's replies hidden (${hidden} lines)</div>`); hidden = 0; }
        if (sec === 'a') hidden++;
        out.push(line(n, sec === 'u' ? 'hu' : 'ha a', t));
        return;
      }
      if (sec === 'n') { notice.rows.push(line(n, 'a', t)); hidden++; return; }
      if (sec === 'a' && t.startsWith('- `')) {
        if (!acts.length) acts.n0 = n;
        acts.push(line(n, 'a', t)); hidden++;
        return;
      }
      flushActs();
      if (sec === 'a') hidden++;
      out.push(line(n, sec, t));
    });
    flushActs(); flushNotice();
    if (hidden) out.push(`<div class="rm-gap">… the agent's replies hidden (${hidden} lines)</div>`);
    return out.join('');
  };

  /* --- the form --------------------------------------------------------------------------------------------- */
  const recOf = id => (typeof DEC !== 'undefined' && DEC[id] && DEC[id].rating) || {};
  RM.missing = r => {
    const miss = [];
    F.moods.forEach(m => { if (![0, 1, 2, 3].includes((r.moods || {})[m.key])) miss.push(m.label.toLowerCase()); });
    const wk = r.work_kind || {}, sum = KINDS.reduce((s, k) => s + (+wk[k] || 0), 0);
    if (sum !== 100) miss.push(`work shares (sum ${sum}, need 100)`);
    if (!F.presence.some(p => p.key === r.presence)) miss.push('who was present');
    return miss;
  };
  RM.formHtml = it => {
    const r = recOf(it.id), id = h(it.id);
    let s = '<div class="rm-moods">';
    F.moods.forEach((m, mi) => {
      s += `<div><h4>${h(m.label)}</h4><div class="rm-about">${h(m.about)}</div>`;
      m.levels.forEach((t, lv) => {
        const on = (r.moods || {})[m.key] === lv;
        s += `<label class="rm-opt${on ? ' sel' : ''}"><input type="radio" name="${id}|m|${m.key}" data-rm="mood" data-k="${m.key}" value="${lv}"${on ? ' checked' : ''}><b>${lv}</b><span>${h(t)}</span></label>`;
      });
      s += '</div>';
    });
    s += `</div><h4>The kind of work: shares in whole percent that sum to 100</h4><div class="rm-shares">`;
    const wk = r.work_kind || {};
    F.kinds.forEach(k => {
      const v = wk[k.key];
      s += `<div class="rm-share"><span>${h(LABEL[k.key])}<small>${h(k.about)}</small></span>`
         + `<input type="number" min="0" max="100" step="1" data-rm="share" data-k="${k.key}" value="${v === undefined ? '' : h(v)}" placeholder="0">`
         + `<button data-rm="rest" data-k="${k.key}" title="set this kind to what is left of 100">rest</button></div>`;
    });
    s += `</div><div class="rm-sum" data-rm-sum></div>`;
    s += `<h4>Presence: who was there</h4>`;
    F.presence.forEach(p => {
      const on = r.presence === p.key;
      s += `<label class="rm-opt${on ? ' sel' : ''}"><input type="radio" name="${id}|p" data-rm="pres" value="${p.key}"${on ? ' checked' : ''}><b></b><span><b>${h(LABEL[p.key])}</b>: ${h(p.about)}</span></label>`;
    });
    s += `<div class="rm-status" data-rm-status></div>`;
    return s;
  };
  RM.paint = id => {
    const node = document.querySelector(`.row[data-id="${CSS.escape(id)}"]`); if (!node) return;
    const r = recOf(id), wk = r.work_kind || {};
    const sum = KINDS.reduce((s, k) => s + (+wk[k] || 0), 0);
    const se = node.querySelector('[data-rm-sum]');
    if (se) { se.textContent = sum === 100 ? 'sum 100' : `sum ${sum}: ${sum < 100 ? (100 - sum) + ' left' : (sum - 100) + ' too many'}`;
              se.className = 'rm-sum ' + (sum === 100 ? 'ok' : 'bad'); }
    node.querySelectorAll('.rm-opt').forEach(l => l.classList.toggle('sel', l.querySelector('input').checked));
    const st = node.querySelector('[data-rm-status]'); if (!st) return;
    const d = (typeof DEC !== 'undefined' && DEC[id]) || {};
    const miss = RM.missing(r);
    if (d.decision === 'cant_rate') { st.className = 'rm-status'; st.textContent = "marked can't rate: left out of the comparison (press can't rate again to undo)"; }
    else if (!miss.length) { st.className = 'rm-status done'; st.textContent = '✓ rated'; }
    else { st.className = 'rm-status'; st.textContent = 'still to set: ' + miss.join(', '); }
  };

  /* --- writing: the template's own DEC / queue / patchRow / paintCounts, so the sidecar saves it ------------- */
  RM.set = (id, fn) => {
    if (typeof frozen !== 'undefined' && frozen) { showErr('This sheet is frozen: ratings are read-only.'); return; }
    const rec = DEC[id] || (DEC[id] = { decision: '', note: '', prefill: null });
    rec.rating = rec.rating || { moods: {}, work_kind: {}, presence: '' };
    fn(rec.rating);
    RM.settle(id);
  };
  RM.settle = id => {
    const rec = DEC[id]; if (!rec) return;
    const done = rec.rating && !RM.missing(rec.rating).length;
    if (rec.decision !== 'cant_rate') rec.decision = done ? 'rated' : '';
    rec.decidedAt = new Date().toISOString();
    queue(id); patchRow(id); paintCounts(); RM.paint(id);
  };

  document.addEventListener('change', e => {
    const t = e.target.closest('[data-rm]'); if (!t) return;
    if (t.dataset.rm === 'share') {           /* the box shows what is saved: a whole number, never below 0 */
      const v = DEC[t.closest('.row').dataset.id]?.rating?.work_kind?.[t.dataset.k];
      t.value = v === undefined ? '' : v;
      return;
    }
    const id = t.closest('.row').dataset.id;
    if (t.dataset.rm === 'mood') RM.set(id, r => { r.moods[t.dataset.k] = +t.value; });
    if (t.dataset.rm === 'pres') RM.set(id, r => { r.presence = t.value; });
  });
  document.addEventListener('input', e => {
    const t = e.target.closest('[data-rm="share"]'); if (!t) return;
    const id = t.closest('.row').dataset.id;
    RM.set(id, r => { const v = t.value.trim(); if (v === '') delete r.work_kind[t.dataset.k]; else r.work_kind[t.dataset.k] = Math.max(0, Math.round(+v || 0)); });
  });
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-rm="rest"]');
    if (b) {
      const row = b.closest('.row'), id = row.dataset.id, k = b.dataset.k;
      RM.set(id, r => {
        const others = KINDS.filter(x => x !== k).reduce((s, x) => s + (+r.work_kind[x] || 0), 0);
        r.work_kind[k] = Math.max(0, 100 - others);
      });
      const inp = row.querySelector(`input[data-rm="share"][data-k="${k}"]`);
      if (inp) inp.value = DEC[id].rating.work_kind[k];
      return;
    }
    const mb = e.target.closest('[data-rm-mode]');
    if (mb) {
      const id = mb.closest('.row').dataset.id, mine = mb.dataset.rmMode === 'mine';
      RM.mode[id] = mine;
      const rec = mb.closest('.row').querySelector('.rm-rec');
      rec.classList.toggle('mine', mine);
      mb.parentNode.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === mb));
      return;
    }
    /* the template's own "can't rate" toggle: when it is cleared, a complete rating is "rated" again */
    const set = e.target.closest('[data-set]');
    if (set) { const id = set.closest('.row').dataset.id; setTimeout(() => { if (DEC[id] && DEC[id].decision === '' && DEC[id].rating) RM.settle(id); else RM.paint(id); }, 0); }
  });

  /* The general template's counters speak of kept and stripped rows; this sheet has rated, can't rate and to go. */
  const ownCounts = () => {
    let rated = 0, cant = 0;
    for (const it of ITEMS) { const d = DEC[it.id]; if (d && d.decision === 'rated') rated++; else if (d && d.decision === 'cant_rate') cant++; }
    const left = ITEMS.length - rated - cant;
    document.getElementById('progress').innerHTML = `<b>${rated}</b> rated · <b>${cant}</b> can't rate · <b>${left}</b> to go`;
    document.getElementById('posturePanel').innerHTML = `<b>How this sheet counts:</b> a record is <b>rated</b> once its four moods, `
      + `shares that sum to 100 and who was present are set. <b>Can't rate</b> leaves it out of the comparison. Now: `
      + `<b>${rated}</b> rated · <b>${cant}</b> can't rate · <b>${left}</b> to go.`;
  };
  addEventListener('DOMContentLoaded', () => {
    const base = window.paintCounts;
    window.paintCounts = function () { base(); ownCounts(); };
    const fm = document.getElementById('fmark');
    for (const o of [...fm.options]) if (!['', 'noted'].includes(o.value)) o.remove();
    /* the keys this sheet has; the template's list also names undo, digit picks, contested rows, grid and zoom */
    document.getElementById('keysBody').innerHTML = [['j / ↓', 'next record'], ['k / ↑', 'previous record'],
      ['n', 'jump into the note'], ['Enter', 'leave the note'], ['g', 'next record still to rate'], ['/', 'search'],
      ['?', 'this help']].map(([k, d]) => `<tr><td><kbd>${h(k)}</kbd></td><td>${h(d)}</td></tr>`).join('');
  });
  /* undo (u / U) restores a whole row as it was before a can't-rate click and would silently drop the form's later
     changes; this sheet has no undo, each field is changed in place. c (next contested row) has nothing to find here. */
  addEventListener('keydown', e => {
    if (['u', 'U', 'c'].includes(e.key) && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) {
      e.stopImmediatePropagation(); e.preventDefault();
    }
  }, true);

  /* only "can't rate" is a button: "rated" is set by the form itself, never by a click */
  window.itemOptions = it => CFG0.options.filter(o => o.key === 'cant_rate');

  window.itemBody = it => {
    const mine = !!RM.mode[it.id];
    setTimeout(() => RM.paint(it.id), 0);
    return `<div class="effect">${it.long ? '<span class="rm-long">LONG</span>' : ''}${h(it.effect)}</div>`
      + `<div class="rm-grid"><div class="rm-left"><div class="rm-modes">`
      + `<button data-rm-mode="all" class="${mine ? '' : 'on'}">whole record</button>`
      + `<button data-rm-mode="mine" class="${mine ? 'on' : ''}">## Lukas turns only</button></div>`
      + `<div class="rm-rec${mine ? ' mine' : ''}">${RM.recordHtml(it)}</div></div>`
      + `<div class="rm-form">${RM.formHtml(it)}</div></div>`;
  };
})();
