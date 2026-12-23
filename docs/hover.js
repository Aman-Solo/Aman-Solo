/* Puts the graphs inside the page as real drawings, so every block, flower and star can be hovered.
   The details are the <title> texts that .github/profile.py writes into each drawing. */
const Hover = (() => {
  const texts = new WeakMap(), cache = new Map();
  const near = [[0, 0], ...[6, 13].flatMap(r => [...Array(8)].map((_, i) => [r * Math.cos(i * Math.PI / 4), r * Math.sin(i * Math.PI / 4)]))];
  const css = `<style>:host{display:inline-block;line-height:0;vertical-align:top;-webkit-tap-highlight-color:transparent}
    svg{width:100%;height:auto;display:block;touch-action:manipulation}
    [data-on]{filter:brightness(var(--lift,1.25)) drop-shadow(0 0 2.5px var(--glow,#fff))}
    [data-on][fill=transparent]{stroke:var(--glow,#fff);stroke-width:1.6;filter:none}
    :host([data-hold]) *,:host([data-away]) *{animation-play-state:paused!important}</style>`;
  const card = document.createElement('div');
  card.id = 'hover-card';
  card.setAttribute('role', 'tooltip');
  card.hidden = true;
  let host = null, on = null;
  const seen = new IntersectionObserver(list => { // drawings off the screen rest, so the page stays light
    for (const { target, isIntersecting } of list) {
      const svg = target.shadowRoot.querySelector('svg');
      target.toggleAttribute('data-away', !isIntersecting);
      if (isIntersecting) svg?.unpauseAnimations?.(); else svg?.pauseAnimations?.();
    }
  }, { rootMargin: '200px' });

  function hold(yes) { // moving things wait while you look at them
    const svg = host?.shadowRoot.querySelector('svg');
    host?.toggleAttribute('data-hold', yes);
    if (yes) svg?.pauseAnimations?.(); else svg?.unpauseAnimations?.();
  }
  function hide() {
    if (!on) return;
    on.removeAttribute('data-on');
    hold(false);
    on = host = null;
    card.hidden = true;
  }
  function find(root, x, y) { // the thing under the pointer, or the closest one
    for (const [dx, dy] of near) {
      let el = root.elementFromPoint(x + dx, y + dy);
      while (el && el !== root && !texts.has(el)) el = el.parentNode;
      if (el && texts.has(el)) return el;
    }
  }
  function show(target, e) {
    const el = find(target.shadowRoot, e.clientX, e.clientY);
    if (!el) return hide();
    if (el !== on) {
      hide();
      host = target;
      on = el;
      el.setAttribute('data-on', '');
      hold(true);
      card.replaceChildren(...texts.get(el).split('\n').map((line, i) => {
        const row = document.createElement(i ? 'span' : 'b');
        row.textContent = line;
        return row;
      }));
      card.hidden = false;
    }
    const w = card.offsetWidth, h = card.offsetHeight, gap = e.pointerType === 'touch' ? 30 : 18;
    const top = e.clientY - h - gap;
    card.style.left = Math.max(8, Math.min(innerWidth - w - 12, e.clientX - w / 2)) + 'px';
    card.style.top = (top > 8 ? top : e.clientY + gap + 6) + 'px';
  }
  const read = url => {
    if (!cache.has(url)) cache.set(url, fetch(url).then(r => r.ok ? r.text() : Promise.reject(new Error(r.status))).catch(e => { cache.delete(url); throw e; }));
    return cache.get(url);
  };
  addEventListener('scroll', hide, { passive: true });
  addEventListener('pointerdown', e => { if (!e.target.shadowRoot) hide(); });

  return {
    read,
    forget: () => cache.clear(),
    async draw(el, url) { // el becomes the drawing at url
      if (!card.isConnected) document.body.append(card);
      if (el.dataset.url === url) return;
      el.dataset.url = url;
      const text = await read(url);
      if (el.dataset.url !== url) return; // something newer was picked meanwhile
      if (host === el) hide();
      if (!el.shadowRoot) {
        el.attachShadow({ mode: 'open' });
        el.addEventListener('pointermove', e => { if (e.pointerType !== 'touch') show(el, e); });
        el.addEventListener('pointerleave', e => { if (e.pointerType !== 'touch') hide(); });
        el.addEventListener('click', e => { if (!el.closest('button')) show(el, e); });
      }
      el.shadowRoot.innerHTML = css + text;
      for (const t of el.shadowRoot.querySelectorAll('svg title')) {
        texts.set(t.parentNode, t.textContent);
        t.remove();
      }
      seen.unobserve(el);
      seen.observe(el);
    }
  };
})();
