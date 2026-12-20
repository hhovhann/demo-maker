// Put into each recorded page: a cursor, a click ripple, and the judgement whether a viewer can read a text.
(() => {
  if (window.__touch || window.top !== window) return;
  const COLOUR = '#4f46e5';
  let cursor = null;
  function mount() {
    if (cursor && cursor.isConnected) return cursor;
    const style = document.createElement('style');
    style.textContent = '@keyframes demo-maker-ripple{to{transform:scale(4.5);opacity:0}}';
    cursor = document.createElement('div');
    cursor.setAttribute('aria-hidden', 'true');
    cursor.style.cssText = `position:fixed;z-index:2147483605;width:26px;height:30px;left:-60px;top:-60px;pointer-events:none;
      filter:drop-shadow(0 2px 4px rgba(0,0,0,.45));transition:left .45s cubic-bezier(.3,.7,.2,1),top .45s cubic-bezier(.3,.7,.2,1)`;
    const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg'), arrow = document.createElementNS(ns, 'path');
    svg.setAttribute('viewBox', '0 0 26 30');
    arrow.setAttribute('d', 'M1 1v22l5.6-5 3.8 8.8 4.2-1.8-3.8-8.6H18.5z');
    for (const [name, value] of [['fill', '#111827'], ['stroke', '#fff'], ['stroke-width', '1.6'], ['stroke-linejoin', 'round']]) arrow.setAttribute(name, value);
    svg.append(arrow);
    cursor.append(svg);
    document.documentElement.append(style, cursor);
    return cursor;
  }

  // The text nodes of the page, without the code in it: a word in a script is not on the page.
  const CODE = /^(SCRIPT|STYLE|TEMPLATE|NOSCRIPT)$/;
  const texts = () => document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT,
    n => n.parentElement && CODE.test(n.parentElement.tagName) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT);
  function there(text) {
    let all = '';
    if (document.body) for (let w = texts(), n = w.nextNode(); n; n = w.nextNode()) all += n.data;
    return all.includes(text);
  }

  // Each place where the text stands, as [rectangles, element]. A text that runs across elements is judged by the smallest one that holds it.
  function* places(text) {
    const walker = texts();
    let found = false;
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      for (let i = n.data.indexOf(text); i >= 0; i = n.data.indexOf(text, i + 1)) {
        const range = document.createRange();
        range.setStart(n, i);
        range.setEnd(n, i + text.length);
        const rects = [...range.getClientRects()].filter(r => r.width > 0);
        if (rects.length) { found = true; yield [rects, n.parentElement]; }
      }
    }
    if (found || !there(text)) return;
    let e = document.body;
    for (let c = e; c; c = [...e.children].find(k => !CODE.test(k.tagName) && k.textContent.includes(text))) e = c;
    if (e !== document.body) yield [[e.getBoundingClientRect()], e];
  }

  // Why a text at this place cannot be read; '' when it can.
  function hidden(r, from) {
    if (r.width < 1 || r.height < 1) return 'has no size';
    if (r.top < -1 || r.bottom > innerHeight + 1 || r.left < -1 || r.right > innerWidth + 1) return 'is outside of the window';
    let opacity = 1;
    for (let a = from; a; a = a.parentElement) {
      const st = getComputedStyle(a);
      if (st.display === 'none' || st.visibility === 'hidden') return 'is hidden';
      opacity *= parseFloat(st.opacity);
      if (a === document.documentElement || a === document.body || (st.overflowX === 'visible' && st.overflowY === 'visible')) continue;
      const b = a.getBoundingClientRect();
      if (r.top < b.top - 1 || r.bottom > b.bottom + 1 || r.left < b.left - 1 || r.right > b.right + 1) return 'is scrolled or cut out of its box';
    }
    return opacity < 0.5 ? 'is faded' : '';
  }

  window.__touch = {
    there,
    cursor(x, y) { const c = mount(); c.style.left = x + 'px'; c.style.top = y + 'px'; },
    ripple() {
      const c = mount(), r = document.createElement('div');
      r.style.cssText = `position:fixed;z-index:2147483604;width:18px;height:18px;margin:-9px 0 0 -9px;border-radius:50%;box-sizing:border-box;
        pointer-events:none;border:3px solid ${COLOUR};left:${c.style.left};top:${c.style.top};animation:demo-maker-ripple .75s ease-out forwards`;
      document.documentElement.appendChild(r);
      setTimeout(() => r.remove(), 900);
    },
    visible(text) {
      let why = 'is not on the page, or has no size';
      for (const [rects, from] of places(text)) {
        why = rects.map(r => hidden(r, from)).find(x => x) || '';
        if (!why) return '';
      }
      return why;
    },
    bring(text) {
      for (const [, from] of places(text)) {
        from.scrollIntoView({behavior: 'smooth', block: 'center', inline: 'nearest'});
        return true;
      }
      return false;
    },
    settled() {
      return new Promise(done => {
        const where = () => [...document.querySelectorAll('*')].slice(0, 2000).reduce((sum, e) => sum + e.scrollTop, scrollY);
        let last = where(), still = 0;
        const look = () => { const y = where(); still = y === last ? still + 1 : 0; last = y; if (still > 6) done(); else requestAnimationFrame(look); };
        requestAnimationFrame(look);
      });
    },
  };
})();
