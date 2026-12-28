(() => {
  const links = [...document.querySelectorAll('#switch a')];
  function showTab() {
    const current = links.find(a => a.hash === location.hash) || links[0];
    for (const link of links) {
      document.querySelector(link.hash).hidden = link !== current;
      link.setAttribute('aria-current', link === current ? 'page' : 'false');
    }
  }
  links.forEach(link => link.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    history.replaceState(null, '', link.hash);
    showTab();
  }));
  window.addEventListener('hashchange', showTab);
  showTab();

  const data = JSON.parse(document.querySelector('#series').textContent);
  const svg = document.querySelector('#trend');
  const slider = document.querySelector('#pick');
  const output = document.querySelector('#readout');
  const values = [0, ...data.map(row => row[3])];
  const top = Math.max(1, ...values);
  const bottom = Math.min(-1, ...values);
  const left = 62;
  let width, dot;
  const x = i => left + (width - left - 14) * i / data.length;
  const y = v => 20 + 158 * (top - v) / (top - bottom);
  function add(tag, attrs) {
    const el = document.createElementNS(svg.namespaceURI, tag);
    for (const [key, val] of Object.entries(attrs)) el.setAttribute(key, val);
    svg.append(el);
    return el;
  }
  const signed = n => (n > 0 ? '+' : '') + n.toFixed(1);
  function select(i) {
    const [date, rank, points, sum] = data[i - 1];
    slider.value = i;
    dot.setAttribute('cx', x(i));
    dot.setAttribute('cy', y(sum));
    output.textContent = i + '戦目 · ' + date + ' · ' + rank + '着 · ' +
      signed(points) + ' pt ／ 累計 ' + signed(sum) + ' pt';
  }
  function draw() {
    width = svg.clientWidth;
    svg.replaceChildren();
    for (const v of [top, 0, bottom]) {
      add('line', {x1:left, x2:x(data.length), y1:y(v), y2:y(v), stroke:v ? '#ffffff22' : '#91c5b6'});
      if (!v || Math.abs(y(v)-y(0)) > 15)
        add('text', {x:left-7, y:y(v)+4, 'text-anchor':'end'}).textContent = v;
    }
    for (const i of [0, data.length])
      add('text', {x:x(i), y:201, 'text-anchor':i ? 'end' : 'start'}).textContent = i + '戦';
    add('polyline', {points:values.map((v,i) => x(i)+','+y(v)).join(' '),
      fill:'none', stroke:'#ffd591', 'stroke-width':2.5, pathLength:1});
    dot = add('circle', {r:5, fill:'white', stroke:'#d79234', 'stroke-width':2});
    select(Number(slider.value));
  }
  function inspect(event) {
    const pos = event.clientX - svg.getBoundingClientRect().left;
    select(Math.max(1, Math.min(data.length, Math.round((pos-left)/(x(1)-left)))));
  }
  svg.addEventListener('pointermove', inspect);
  svg.addEventListener('pointerdown', inspect);
  slider.addEventListener('input', () => select(Number(slider.value)));
  window.addEventListener('resize', draw);
  draw();
})();
