const comparison = document.querySelector('#comparison');
const plots = document.querySelectorAll('.plot');

function logScale(values) {
  const low = Math.floor(Math.log10(Math.min(...values)));
  const high = Math.max(low + 1, Math.ceil(Math.log10(Math.max(...values))));
  return {low, high, position: value => (Math.log10(value) - low) / (high - low) * 100};
}

// Смена объёма или состояния индексов не должна сдвигать деления оси.
const samples = Array.from(document.querySelectorAll('.matrix [data-run]'), cell => {
  const before = Number(cell.dataset.before);
  const after = Number(cell.dataset.after);
  return {cell, size: cell.closest('.matrix').dataset.size, before, after, speed: before / after};
});
const timeScale = logScale(samples.flatMap(s => [s.before, s.after]));
const speedScale = logScale([1, ...samples.map(s => s.speed)]);

function draw() {
  const size = document.querySelector('#events [aria-pressed=true]').value;
  const mode = document.querySelector('#mode [aria-pressed=true]').value;
  const speed = mode === 'speed';
  const digits = speed ? 2 : 3;
  const format = new Intl.NumberFormat('ru', {minimumFractionDigits:digits, maximumFractionDigits:digits});
  const label = value => format.format(value) + (speed ? '×' : '');
  document.querySelector('#metric').textContent = speed ? 'Время до / время после · 1× без индексов' : 'Время запроса, мс';
  if (comparison) comparison.textContent = speed ? 'Влияние индексов, раз' : 'Сравнение, мс';

  const series = Array.from(plots, () => []);
  for (const table of document.querySelectorAll('.matrix')) {
    table.hidden = !comparison || table.dataset.size !== size;
  }
  for (const sample of samples) {
    if (sample.size !== size) continue;
    const {cell} = sample;
    const value = sample[mode];
    cell.textContent = label(value);
    cell.className = speed ? (value >= 1 ? 'gain' : 'loss') : '';
    series[cell.dataset.run].push(value);
  }

  const {low, high, position} = speed ? speedScale : timeScale;
  const origin = speed ? position(1) : 0;
  document.documentElement.style.setProperty('--steps', high - low);
  document.documentElement.style.setProperty('--origin', origin + '%');
  plots.forEach((plot, index) => {
    const ticks = plot.querySelector('.ticks');
    ticks.replaceChildren();
    for (let i = low; i <= high; i++) {
      const tick = document.createElement('span');
      tick.textContent = (10 ** i).toLocaleString('ru', {maximumFractionDigits:6}) + (speed ? '×' : '');
      if (speed && i === 0) tick.className = 'baseline';
      ticks.append(tick);
    }
    plot.querySelectorAll('.sample').forEach((row, i) => {
      row.hash = 'series-' + row.dataset.query + '-' + size;
      row.querySelectorAll('i').forEach((bar, j) => {
        const value = series[index][i * 2 + j];
        const end = position(value);
        bar.style.marginLeft = Math.min(origin, end) + '%';
        bar.style.width = Math.abs(end - origin) + '%';
        bar.classList.toggle('reverse', end < origin);
        row.querySelectorAll('strong')[j].textContent = label(value);
      });
    });
  });
}

for (const group of document.querySelectorAll('.switch')) {
  group.onclick = event => {
    const selected = event.target.closest('button');
    if (!selected) return;
    for (const button of group.querySelectorAll('button')) {
      button.setAttribute('aria-pressed', button === selected);
    }
    draw();
  };
}
draw();
