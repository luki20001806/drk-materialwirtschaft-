/* ================= Aufgeräumte Ansicht
   Nebenaktionen in Kopfzeilen wandern in ein „Mehr“-Menü (⋯). Am Handy ab 2, am PC ab 4 Nebenaktionen.
   Die Knöpfe werden nur verschoben (nicht kopiert), dadurch bleiben alle Klick-Funktionen und Rechte erhalten. */
const TIDY_KEEP = /^(Mangel melden|Fahrzeugbericht)$/;
function tidyRow(row, keepFn) {
  if (row.dataset.tidy) return;
  row.dataset.tidy = '1';
  const btns = [...row.children].filter(b => b.tagName === 'BUTTON' || (b.tagName === 'LABEL' && b.classList.contains('btn')));
  const sec = btns.filter(b => !keepFn(b) && !/^[⋯…]$/.test(b.textContent.trim()));
  const lim = matchMedia('(max-width:700px)').matches ? 2 : 4;
  if (sec.length < lim || sec.length === btns.length && btns.length < 3) return;
  const d = document.createElement('details'); d.className = 'tmore';
  d.innerHTML = '<summary aria-label="Weitere Aktionen" title="Weitere Aktionen"><span aria-hidden="true">•••</span><span class="tml">Mehr</span></summary><div class="tmenu" role="menu"></div>';
  const m = d.lastChild; sec.forEach(b => { b.classList.remove('p'); b.setAttribute('role', 'menuitem'); m.appendChild(b); });
  row.appendChild(d);
}
function tidyPass() {
  const main = document.getElementById('main'); if (!main) return;
  main.querySelectorAll(':scope > .head, .vhead > .row').forEach(r => tidyRow(r, r.parentElement.classList.contains('vhead') ? b => TIDY_KEEP.test(b.textContent.trim()) : b => b.classList.contains('p')));
  // Nicht angelegte Standorte aus Kisten: eingeklappt statt einer langen Knopfwolke
  main.querySelectorAll('.card.pad > .hint').forEach(h => {
    if (h.dataset.tidy || !/noch nicht angelegt/.test(h.textContent)) return; h.dataset.tidy = '1';
    const c = h.parentElement, n = c.querySelectorAll('[data-vnew]').length;
    const d = document.createElement('details'); d.className = 'tfold';
    d.innerHTML = `<summary>${n} Standort${n === 1 ? '' : 'e'} aus Kisten noch nicht angelegt</summary><div class="tfb"></div>`;
    const b = d.lastChild; [...c.childNodes].forEach(x => { if (x !== h) b.appendChild(x); }); h.remove(); c.appendChild(d);
  });
  main.querySelectorAll('.tmore').forEach(d => { d.hidden = !d.querySelector('.tmenu > :not(:disabled)'); });
}
{
  let q = false; const main = document.getElementById('main');
  new MutationObserver(() => { if (q) return; q = true; setTimeout(() => { q = false; tidyPass(); }, 0); }).observe(main, { childList: true, subtree: true, attributes: true, attributeFilter: ['disabled'] });
  document.addEventListener('click', e => {
    document.querySelectorAll('details.tmore[open]').forEach(d => { if (!d.contains(e.target) || e.target.closest('.tmenu')) setTimeout(() => { d.open = false; }); });
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') document.querySelectorAll('details.tmore[open]').forEach(d => { d.open = false; d.querySelector('summary').focus(); }); });
}
