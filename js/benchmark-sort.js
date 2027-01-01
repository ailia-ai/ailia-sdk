document.querySelectorAll('.matrix').forEach((matrix, position) => {
  const rows = [...matrix.querySelectorAll('.matrix-row:not(.reference)')];
  const references = [...matrix.querySelectorAll('.matrix-row.reference')];
  const columns = [...matrix.querySelectorAll('.matrix-model')];
  const status = matrix.querySelector('.sort-status');
  const reset = matrix.querySelector('.sort-reset');
  const ja = document.documentElement.lang === 'ja';
  const specs = matrix.classList.contains('spec-matrix');
  const fastest = specs ? (ja ? '大きい順' : 'highest first') : (ja ? '高速順' : 'fastest first');
  const slowest = specs ? (ja ? '小さい順' : 'lowest first') : (ja ? '低速順' : 'slowest first');
  let active = -1;
  let fastFirst = true;

  // On narrow screens each row already labels its values.
  const head = matrix.querySelector('.matrix-head');
  head.id = 'matrix-head-' + position;
  const toggle = document.createElement('button');
  toggle.type = 'button';
  toggle.className = 'sort-toggle';
  toggle.setAttribute('aria-controls', head.id);
  toggle.setAttribute('aria-expanded', 'false');
  toggle.addEventListener('click', () => {
    toggle.setAttribute('aria-expanded', toggle.getAttribute('aria-expanded') !== 'true');
  });
  matrix.prepend(toggle);

  // Keep the static model links usable even when scripts are disabled.
  const buttons = columns.map((column, index) => {
    const link = column.querySelector('a');
    link.setAttribute('aria-label', link.title + ' · ' + link.querySelector('small').textContent);
    const button = document.createElement('button');
    button.type = 'button';
    button.append(link.querySelector('span'));
    column.prepend(button);
    button.addEventListener('click', () => sort(index));
    return button;
  });

  function sort(index) {
    fastFirst = index < 0 || index !== active || !fastFirst;
    active = index;
    const descending = index >= 0 && (columns[index].dataset.fastest === 'desc') === fastFirst;
    let ordered = rows;
    if (index >= 0) {
      const value = row => row.querySelectorAll('.cell')[index].dataset.value;
      // Start from the original order for ties. Missing measurements always go last.
      ordered = rows.slice().sort((a, b) => {
        const x = value(a), y = value(b);
        if (x === undefined || y === undefined) return (x === undefined) - (y === undefined);
        return descending ? y - x : x - y;
      });
      status.textContent = buttons[index].textContent + ' · ' + (fastFirst ? fastest : slowest);
    } else {
      status.textContent = '';
    }
    matrix.append(...ordered, ...references);
    buttons.forEach((button, i) => {
      const selected = i === index;
      button.setAttribute('aria-pressed', selected);
      const next = selected && fastFirst ? slowest : fastest;
      button.title = ja ? next + 'に並べ替え' : 'Sort ' + next;
      button.setAttribute('aria-label', button.textContent + ' · ' + button.title);
    });
    reset.hidden = index < 0;
    toggle.textContent = status.textContent || (ja ? '並べ替え' : 'Sort');
    if (toggle.getAttribute('aria-expanded') === 'true') {
      toggle.setAttribute('aria-expanded', 'false');
      if (toggle.offsetWidth) toggle.focus({ preventScroll: true });
    }
  }

  reset.addEventListener('click', () => {
    const previous = buttons[active];
    sort(-1);
    if (!toggle.offsetWidth) previous.focus({ preventScroll: true });
  });
  sort(-1);
});
