// Without JavaScript, each tab is a normal link to a section on this page.
(function () {
  const list = document.querySelector('.models');
  const tabs = [...list.querySelectorAll('a')];
  const panels = tabs.map(tab => document.getElementById(tab.hash.slice(1)));
  const language = document.querySelector('.nav-lang');

  function select(index) {
    tabs.forEach((tab, i) => {
      tab.setAttribute('aria-selected', i === index);
      tab.tabIndex = i === index ? 0 : -1;
      panels[i].hidden = i !== index;
    });
    language.hash = tabs[index].hash;
  }

  function followHash() {
    const target = document.getElementById(location.hash.slice(1));
    const index = panels.findIndex(panel => panel.contains(target));
    select(Math.max(0, index));
    // Existing links to version headings inside the summary still target those headings.
    if (target && target !== panels[index]) {
      language.hash = location.hash;
      const details = target.closest('details');
      if (details) details.open = true;
      target.scrollIntoView();
    }
  }

  list.setAttribute('role', 'tablist');
  tabs.forEach((tab, i) => {
    tab.id = 'tab-' + panels[i].id;
    tab.setAttribute('role', 'tab');
    tab.setAttribute('aria-controls', panels[i].id);
    panels[i].setAttribute('role', 'tabpanel');
    panels[i].setAttribute('aria-labelledby', tab.id);
  });

  function activate(index) {
    select(index);
    if (location.hash !== tabs[index].hash) history.pushState(null, '', tabs[index].hash);
  }

  list.addEventListener('keydown', event => {
    const i = tabs.indexOf(event.target);
    const next = { ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: tabs.length - 1, ' ': i }[event.key];
    if (i < 0 || next === undefined) return;
    event.preventDefault();
    const index = (next + tabs.length) % tabs.length;
    tabs[index].focus();
    activate(index);
  });
  list.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const index = tabs.findIndex(tab => tab.hash === link.hash);
    if (index < 0) return;
    event.preventDefault();
    activate(index);
  });
  window.addEventListener('hashchange', followHash);
  followHash();
})();
