"""Month-style calendar with drag and drop, as a small Streamlit component.

Text from the plan is always inserted with textContent, never as HTML.
"""
from __future__ import annotations

import streamlit as st

CSS = """
.cal { --line: var(--c-axis); font-family: system-ui, -apple-system, "Segoe UI", sans-serif; color: var(--c-ink); overflow-x: auto; }
.inner { min-width: 720px; }
.row { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 4px; }
.names div { font-size: 12px; color: var(--c-ink2); padding: 0 6px 4px; }
.week { display: flex; justify-content: space-between; gap: 12px; font-size: 13px; margin: 14px 2px 4px; }
.week .counts { color: var(--c-ink2); }
.week .over { color: var(--c-ink); font-weight: 600; }
.day { min-height: 96px; border: 1px solid var(--c-grid); border-radius: 8px; padding: 5px; box-sizing: border-box; background: var(--c-surface); }
.day.off { background: var(--c-soft); }
.day.past { opacity: .6; }
.day.today { border: 2px solid var(--c-s1); padding: 4px; }
.day.over { outline: 2px dashed var(--c-s1); outline-offset: -3px; }
.num { font-size: 12px; color: var(--c-ink2); margin-bottom: 4px; display: flex; justify-content: space-between; }
.today .num { color: var(--c-ink); font-weight: 700; }
.card { border: 1px solid var(--line); border-left-width: 4px; border-radius: 6px; padding: 5px 6px; margin-bottom: 4px; background: var(--c-surface); font-size: 12px; line-height: 1.3; overflow-wrap: anywhere; }
.card.climbing { border-left-color: var(--c-s1); } .card.strength { border-left-color: var(--c-s2); } .card.recovery { border-left-color: var(--c-s3); }
.card[draggable=true] { cursor: grab; } .card[draggable=true]:hover { border-color: var(--c-ink2); }
.card.climbing[draggable=true]:hover { border-left-color: var(--c-s1); } .card.strength[draggable=true]:hover { border-left-color: var(--c-s2); } .card.recovery[draggable=true]:hover { border-left-color: var(--c-s3); }
.card[role=button]:hover .title { text-decoration: underline; } .card:focus-visible { outline: 2px solid var(--c-s1); outline-offset: 1px; }
.card[role=button]:not([draggable=true]) { cursor: pointer; }
.card.dragging { opacity: .35; }
.title { font-weight: 600; } .meta { color: var(--c-ink2); } .state { font-weight: 600; }
"""

JS = """
export default function(component) {
  const { data, parentElement, setTriggerValue } = component;
  let root = parentElement.querySelector('.cal');
  if (!root) { root = document.createElement('div'); root.className = 'cal'; parentElement.appendChild(root); }
  for (const [k, v] of Object.entries(data.colours)) root.style.setProperty('--c-' + k, v);
  const el = (tag, cls, text) => { const e = document.createElement(tag); e.className = cls || ''; if (text) e.textContent = text; return e; };
  const inner = el('div', 'inner');
  const names = el('div', 'row names');
  data.days.forEach(d => names.appendChild(el('div', '', d)));
  inner.appendChild(names);
  let dragged = null;
  for (const w of data.weeks) {
    const head = el('div', 'week');
    head.appendChild(el('strong', '', w.label));
    head.appendChild(el('span', w.over ? 'over' : 'counts', w.counts));
    inner.appendChild(head);
    const row = el('div', 'row');
    for (const d of w.days) {
      const day = el('div', 'day' + (d.today ? ' today' : '') + (d.past ? ' past' : '') + (d.off ? ' off' : ''));
      day.dataset.date = d.date;
      day.setAttribute('aria-label', d.name);
      const num = el('div', 'num');
      num.appendChild(el('span', '', d.num));
      if (d.today) num.appendChild(el('span', '', 'Today')); else if (d.off) num.appendChild(el('span', '', 'not free'));
      day.appendChild(num);
      for (const c of d.cards) {
        const card = el('div', 'card ' + c.group);
        card.appendChild(el('div', 'title', c.title));
        card.appendChild(el('div', 'meta', c.meta));
        if (c.extra) card.appendChild(el('div', 'meta', c.extra));
        if (c.state) card.appendChild(el('div', 'state', c.state));
        if (c.open) {
          card.tabIndex = 0;
          card.setAttribute('role', 'button');
          card.setAttribute('aria-haspopup', 'dialog');
          card.title = 'Click for details';
          const open = () => setTriggerValue('opened', c.open);
          card.onclick = e => { if (e.detail < 2) open(); };  // the second click of a double-click does nothing extra
          card.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } };
        }
        if (c.movable) {
          card.draggable = true;
          card.title = 'Click for details, drag to another day';
          card.ondragstart = e => { dragged = { id: c.id, from: d.date }; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', c.title); setTimeout(() => card.classList.add('dragging')); };
          card.ondragend = () => { dragged = null; card.classList.remove('dragging'); inner.querySelectorAll('.day.over').forEach(x => x.classList.remove('over')); };
        }
        day.appendChild(card);
      }
      if (!d.past) {
        day.ondragover = e => { if (dragged) { e.preventDefault(); e.dataTransfer.dropEffect = 'move'; day.classList.add('over'); } };
        day.ondragleave = e => { if (!day.contains(e.relatedTarget)) day.classList.remove('over'); };
        day.ondrop = e => { e.preventDefault(); day.classList.remove('over'); if (dragged && dragged.from !== d.date) setTriggerValue('dropped', { id: dragged.id, to: d.date }); };
      }
      row.appendChild(day);
    }
    inner.appendChild(row);
  }
  root.replaceChildren(inner);
}
"""

_component = st.components.v2.component("training_calendar", css=CSS, js=JS)


def show(weeks: list, colours: dict, key: str):
    """Draws the calendar. The result has `dropped` ({'id': ..., 'to': 'YYYY-MM-DD'}) right after a drop,
    and `opened` (the card's `open` value) right after a click. Otherwise they are None."""
    data = dict(weeks=weeks, colours=colours, days=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
    return _component(data=data, key=key, on_dropped_change=lambda: None, on_opened_change=lambda: None)
