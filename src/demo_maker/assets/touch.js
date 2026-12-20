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

  // ---- the text of the page as a viewer sees it: frames, web components and form fields belong to it, code does not
  const CODE = /^(script|style|template|noscript)$/, FIELD = /^(input|textarea|select)$/;
  const WORDLESS = /^(password|hidden|checkbox|radio|file|image|range|color)$/;  // a password shows only dots
  const GAP = {};  // between two blocks, two cells or two fields
  const styleOf = e => e.ownerDocument.defaultView.getComputedStyle(e);
  const above = e => e.assignedSlot || e.parentElement || e.getRootNode().host || null;

  function inField(field) {
    if (field.localName === 'select') return [...field.selectedOptions].map(o => o.text).join(' ');
    return WORDLESS.test(field.type) ? '' : field.value || field.placeholder;
  }
  function children(e) {
    if (e.localName === 'iframe') {
      let inner = null;
      try { inner = e.contentDocument; } catch { /* a page of somebody else: nobody can look into it */ }
      return inner && inner.body ? [inner.body] : [];
    }
    const given = e.localName === 'slot' ? e.assignedNodes() : [];
    return given.length ? given : (e.shadowRoot || e).childNodes;
  }
  function collect(node, out) {
    if (node.nodeType === Node.TEXT_NODE) { out.push({text: node.data, node, from: node.parentElement || node.getRootNode().host}); return; }
    if (node.nodeType !== Node.ELEMENT_NODE || CODE.test(node.localName) || node.hasAttribute('data-no-proof')) return;
    if (node.localName === 'br') { out.push(GAP); return; }
    if (FIELD.test(node.localName)) { out.push(GAP, {text: inField(node), from: node}, GAP); return; }
    const display = styleOf(node).display, apart = !/^(inline|contents)/.test(display);
    if (display === 'none') return;
    if (apart) out.push(GAP);
    for (const child of children(node)) collect(child, out);
    if (apart) out.push(GAP);
  }

  // Everything in one line with single spaces, as the browser shows it. who and where lead each letter back to its place.
  function read() {
    const out = [], letters = [], who = [], where = [];
    const add = (c, piece, i) => { letters.push(c); who.push(piece); where.push(i); };
    const space = (piece, i) => { if (letters.length && letters[letters.length - 1] !== ' ') add(' ', piece, i); };
    if (document.body) collect(document.body, out);
    for (const piece of out) {
      if (piece === GAP) { space(null, 0); continue; }
      for (let i = 0; i < piece.text.length; i++) {
        const c = piece.text[i];
        if (/[\u200b\u00ad]/.test(c)) continue;  // these have no width
        if (/\s/.test(c)) space(piece, i); else add(c, piece, i);
      }
    }
    return {all: letters.join(''), who, where};
  }

  // "0 failed" is not what "10 failed" says. Scripts that write without spaces have no such border.
  const LETTER = /[\p{L}\p{N}]/u;
  const NO_SPACES = /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}\p{Script=Thai}\p{Script=Lao}\p{Script=Khmer}\p{Script=Myanmar}]/u;
  const letter = c => LETTER.test(c) && !NO_SPACES.test(c), digit = c => /\d/.test(c);
  function cutsWord({all, who}, first, last) {
    const before = first > 0 && who[first - 1] === who[first], after = last + 1 < all.length && who[last + 1] === who[last];
    return (before && letter(all[first]) && (letter(all[first - 1]) || (digit(all[first]) && /^\d[.,]$/.test(all.slice(Math.max(0, first - 2), first)))))
      || (after && letter(all[last]) && (letter(all[last + 1]) || (digit(all[last]) && /^[.,]\d$/.test(all.slice(last + 1, last + 3)))));
  }

  // Each place of the text: a list of spots, because it can run across elements.
  function find(text) {
    const wanted = text.replace(/[\u200b\u00ad]/g, '').replace(/\s+/g, ' ').trim(), page = read(), places = [];
    let part = false;
    for (let i = wanted ? page.all.indexOf(wanted) : -1; i >= 0; i = page.all.indexOf(wanted, i + 1)) {
      if (cutsWord(page, i, i + wanted.length - 1)) { part = true; continue; }
      const spots = [];
      for (let k = i; k < i + wanted.length; k++) {
        const piece = page.who[k], last = spots[spots.length - 1];
        if (!piece || page.all[k] === ' ') continue;
        if (last && last.piece === piece) last.end = page.where[k] + 1; else spots.push({piece, start: page.where[k], end: page.where[k] + 1});
      }
      places.push(spots);
    }
    return {places, part};
  }

  // ---- can it be read there? '' when it can, or else why not
  function judge({piece, start, end}) {
    if (!piece.node) {
      return piece.from.scrollWidth > piece.from.clientWidth + 1 && piece.from.localName === 'input' ? 'does not fit into its field'
        : hidden(piece.from.getBoundingClientRect(), piece.from);
    }
    const range = piece.node.ownerDocument.createRange();
    range.setStart(piece.node, start);
    range.setEnd(piece.node, end);
    const rects = [...range.getClientRects()].filter(r => r.width > 0);
    return rects.length ? rects.map(r => hidden(r, piece.from)).find(x => x) || '' : 'has no size';
  }
  function hidden(r, from) {
    const view = from.ownerDocument.defaultView;
    if (r.right - r.left < 1 || r.bottom - r.top < 1) return 'has no size';
    if (r.top < -1 || r.bottom > view.innerHeight + 1 || r.left < -1 || r.right > view.innerWidth + 1) return 'is outside of the window';
    if (styleOf(from).visibility !== 'visible') return 'is hidden';
    if (opacity(from) < 0.5) return 'is faded';
    if (cutOut(r, from)) return 'is scrolled or cut out of its box';
    if (covered(r, from)) return 'is covered by something else';
    const frame = view.frameElement;
    if (!frame) return '';
    const b = frame.getBoundingClientRect(), x = b.left + frame.clientLeft, y = b.top + frame.clientTop;
    return hidden({left: r.left + x, right: r.right + x, top: r.top + y, bottom: r.bottom + y}, frame);
  }
  function opacity(e) {
    let all = 1;
    for (let a = e; a; a = above(a)) all *= parseFloat(styleOf(a).opacity);
    return all;
  }
  // A box cuts what it holds. A fixed or absolute element is held by an ancestor further up, and the boxes between do not cut it.
  function cutOut(r, from) {
    let position = '';
    for (let a = from; a; a = above(a)) {
      const st = styleOf(a), holdsAll = [st.transform, st.filter, st.perspective, st.backdropFilter, st.translate, st.rotate, st.scale].some(v => v && v !== 'none')
        || /paint|layout|strict|content/.test(st.contain);
      if (!holdsAll && (position === 'fixed' || (position === 'absolute' && st.position === 'static'))) continue;
      position = st.position;
      if (a === a.ownerDocument.documentElement || a === a.ownerDocument.body || (st.overflowX === 'visible' && st.overflowY === 'visible')) continue;
      const b = a.getBoundingClientRect();
      if (r.top < b.top - 1 || r.bottom > b.bottom + 1 || r.left < b.left - 1 || r.right > b.right + 1) return true;
    }
    return false;
  }
  // Looks at three points of the text. Each layer above it lets a part of it through, and half is the least.
  function covered(r, from) {
    const root = from.getRootNode(), y = (r.top + r.bottom) / 2;
    const under = [0.1, 0.5, 0.9].some(part => {
      const layers = root.elementsFromPoint(r.left + (r.right - r.left) * part, y);
      return layers.slice(0, Math.max(0, layers.indexOf(from))).reduce((through, e) => through * (1 - cover(e)), 1) < 0.5;
    });
    return under || Boolean(root.host && covered(r, root.host));
  }
  function cover(e) {
    const st = styleOf(e), colour = st.backgroundColor, alpha = colour.match(/(?:\/\s*|rgba\(.*,\s*)([\d.]+)(%?)\s*\)$/);
    const solid = /^(img|video|canvas|iframe)$/.test(e.localName) || st.backgroundImage.includes('url(');
    return opacity(e) * (solid ? 1 : alpha ? alpha[1] / (alpha[2] ? 100 : 1) : 1);
  }

  window.__touch = {
    there: text => find(text).places.length > 0,
    cursor(x, y) { const c = mount(); c.style.left = x + 'px'; c.style.top = y + 'px'; },
    ripple() {
      const c = mount(), r = document.createElement('div');
      r.style.cssText = `position:fixed;z-index:2147483604;width:18px;height:18px;margin:-9px 0 0 -9px;border-radius:50%;box-sizing:border-box;
        pointer-events:none;border:3px solid ${COLOUR};left:${c.style.left};top:${c.style.top};animation:demo-maker-ripple .75s ease-out forwards`;
      document.documentElement.appendChild(r);
      setTimeout(() => r.remove(), 900);
    },
    visible(text) {
      const {places, part} = find(text);
      let why = part ? 'is only a part of a longer word or number' : 'is not on the page';
      for (const spots of places) {
        why = spots.map(judge).find(x => x) || '';
        if (!why) return '';
      }
      return why;
    },
    bring(text) {
      const {places} = find(text);
      if (places.length) places[0][0].piece.from.scrollIntoView({behavior: 'smooth', block: 'center', inline: 'nearest'});
    },
    // The end of a smooth scroll. A page that moves all the time has no end, so there is a limit.
    settled(limit) {
      return new Promise(done => {
        const where = () => [...document.querySelectorAll('*')].slice(0, 2000).reduce((sum, e) => sum + e.scrollTop, scrollY), begin = performance.now();
        let last = where(), still = 0;
        const look = () => {
          const y = where();
          still = y === last ? still + 1 : 0;
          last = y;
          if (still > 6 || performance.now() - begin > limit) done(); else requestAnimationFrame(look);
        };
        requestAnimationFrame(look);
      });
    },
  };
})();
