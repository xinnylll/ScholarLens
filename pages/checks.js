// Scoped inside the trusted frame. Never evaluate text from the table.
function inspectFrame() {
  const elements = [...chart.querySelectorAll('[data-mark]')];
  const registered = new Map(grammar.marks.map(m => [m.table, new Set()]));
  for (const el of elements) {
    const [key, i] = rows.get(el) || [];
    if (!registered.has(key) || !source[key]?.[i] || el.getAttribute('data-mark') !== key + ':' + i ||
        el.tabIndex !== 0 || !el.getAttribute('aria-label')) throw Error('Unbound mark');
    registered.get(key).add(i);
  }
  const bindings = Array.from(registered, ([table, indices]) => ({
    table, covered: indices.size, total: source[table].length, coverage: indices.size / source[table].length
  }));
  const first = elements.find(el => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden';
  });
  if (!first) throw Error('No measurable mark');
  const [key, index] = rows.get(first);
  const selected = () => chosen[key]?.includes(index) && first.classList.contains('sl-selected');
  first.dispatchEvent(new Event('pointerenter'));
  const tooltip = !tip.hidden && tip.textContent.length > 0;
  first.dispatchEvent(new Event('pointerleave'));
  first.dispatchEvent(new MouseEvent('click', {bubbles: true}));
  const select = !!selected();
  first.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true}));
  const keyboard_select = select && !selected() && !first.classList.contains('sl-selected');
  return {width: innerWidth, height: innerHeight, marks: elements.length, bindings, tooltip, select, keyboard_select};
}
