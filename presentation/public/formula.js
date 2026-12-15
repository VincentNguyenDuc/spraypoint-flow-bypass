// Annotated formulas: inside <div class="formula">, tag a variable in the KaTeX with \htmlClass{v-NAME}{...}
// and add <span class="anno" data-for="v-NAME" data-dx="-150" data-dy="-120">label</span>. The label is
// centered (dx, dy) slide pixels from the variable's center, with an arrow from the label to the variable.
(function () {
  const NS = 'http://www.w3.org/2000/svg';
  const GAP = 6;

  // Lays out every formula on a slide reveal has rendered (it hides distant ones) once KaTeX has drawn
  // it; when one is laid out for the first time, the minimap copies the slides again, as for charts.
  // Returns whether some rendered formula is still waiting for KaTeX.
  function layout() {
    let first = false, waiting = false;
    Reveal.getSlidesElement().querySelectorAll('.formula').forEach(box => {
      const annos = [...box.querySelectorAll('.anno')];
      if (!annos.length || !box.offsetWidth) return;
      if (annos.some(anno => !box.querySelector('.' + anno.dataset.for))) { waiting = true; return; }
      if (!box.dataset.laidOut) first = box.dataset.laidOut = true;
      let svg = box.querySelector('svg.anno-lines');
      if (!svg) {
        svg = document.createElementNS(NS, 'svg');
        svg.classList.add('anno-lines');
        box.appendChild(svg);
      }
      svg.innerHTML = '<defs><marker id="anno-head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" ' +
        'markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="currentColor"/></marker></defs>';
      // Slide pixels per screen pixel, whether reveal scales the slides by transform or by zoom
      const origin = box.getBoundingClientRect();
      const scale = origin.width / box.offsetWidth;
      const local = r => ({
        left: (r.left - origin.left) / scale, top: (r.top - origin.top) / scale,
        width: r.width / scale, height: r.height / scale,
      });
      annos.forEach(anno => {
        const v = box.querySelector('.' + anno.dataset.for);
        const r = local(v.getBoundingClientRect());
        const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
        const dx = +anno.dataset.dx, dy = +anno.dataset.dy;
        anno.style.left = cx + dx + 'px';
        anno.style.top = cy + dy + 'px';
        const a = local(anno.getBoundingClientRect());
        const above = dy < 0;
        const x1 = a.left + a.width / 2, y1 = above ? a.top + a.height + GAP : a.top - GAP;
        const x2 = cx, y2 = above ? r.top - GAP : r.top + r.height + GAP;
        const line = document.createElementNS(NS, 'line');
        Object.entries({ x1, y1, x2, y2, 'marker-end': 'url(#anno-head)' }).forEach(([k, val]) => line.setAttribute(k, val));
        svg.appendChild(line);
      });
    });
    if (first) document.dispatchEvent(new Event('charts-drawn'));
    return waiting;
  }

  // KaTeX loads in the background, so retry until it has drawn (for up to 10 s)
  function retry(tries) {
    if (layout() && tries > 0) setTimeout(() => retry(tries - 1), 100);
  }

  function init() {
    // After the other scripts' ready handlers, so the minimap is listening
    setTimeout(() => retry(100));
    ['slidechanged', 'resize'].forEach(e => Reveal.on(e, layout));
    // Fonts change the formula's width: lay out again, and let the minimap copy the result
    document.fonts.ready.then(() => { layout(); document.dispatchEvent(new Event('charts-drawn')); });
  }

  Reveal.isReady() ? init() : Reveal.on('ready', init);
})();
