// Shows one device section at a time on the benchmark pages.
// Links to an element inside a hidden section (e.g. #sm8475-e2b) open that section first.
(function () {
  const list = document.querySelector('.device-tabs');
  if (!list) return;
  const tabs = [...list.querySelectorAll('a')];
  const panels = [...document.querySelectorAll('.device-panel')];

  function select(index) {
    tabs.forEach((tab, i) => {
      tab.setAttribute('aria-selected', i === index);
      tab.tabIndex = i === index ? 0 : -1;
      panels[i].hidden = i !== index;
    });
  }

  function find(hash) {
    let target = null;
    try { target = document.getElementById(decodeURIComponent(hash.slice(1))); } catch (e) { /* malformed hash */ }
    const index = target ? panels.findIndex(panel => panel.contains(target)) : -1;
    return { target, index };
  }

  function open(hash) {
    const { target, index } = find(hash);
    if (index < 0) return;
    select(index);
    target.scrollIntoView();
  }

  list.setAttribute('role', 'tablist');
  tabs.forEach((tab, i) => {
    const heading = panels[i].querySelector('h3');
    tab.id = 'tab-' + heading.id;
    tab.setAttribute('role', 'tab');
    panels[i].id = 'panel-' + heading.id;
    tab.setAttribute('aria-controls', panels[i].id);
    panels[i].setAttribute('role', 'tabpanel');
    panels[i].setAttribute('aria-labelledby', tab.id);
    tab.addEventListener('click', event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      select(i);
      history.replaceState(null, '', tab.getAttribute('href'));
    });
  });
  list.addEventListener('keydown', event => {
    const current = tabs.indexOf(document.activeElement);
    const next = { ArrowLeft: current - 1, ArrowRight: current + 1, Home: 0, End: tabs.length - 1 }[event.key];
    if (current < 0 || next === undefined) return;
    event.preventDefault();
    const tab = tabs[(next + tabs.length) % tabs.length];
    tab.focus();
    tab.click();
  });

  // Used in device-tabs.css to keep the tabs in view for links to a device.
  const setHeight = () => document.documentElement.style.setProperty('--device-tabs-height', list.offsetHeight + 'px');
  setHeight();
  window.addEventListener('resize', setHeight);

  select(0);
  // Open the section before the browser scrolls to the link target.
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]');
    if (!link || list.contains(link)) return;
    const { index } = find(link.getAttribute('href'));
    if (index >= 0) select(index);
  });
  window.addEventListener('hashchange', () => open(location.hash));
  if (location.hash) open(location.hash);
})();
