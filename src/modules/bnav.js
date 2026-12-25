/* ===== Handy: Leiste unten + „Mehr“-Menü ===== */
const BN_ICO = {
  uebersicht: '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
  fahrzeuge: '<path d="M2 16V7a1 1 0 0 1 1-1h11v10M14 9h4l3 4v3h-7"/><circle cx="6.5" cy="17.5" r="2"/><circle cx="17.5" cy="17.5" r="2"/>',
  geraete: '<path d="M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10"/>',
  einsaetze: '<path d="M10 3h4v7h7v4h-7v7h-4v-7H3v-4h7z"/>',
  mehr: '<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>'
};
const BN_MAIN = ['uebersicht', 'fahrzeuge', 'geraete', 'einsaetze'];
function bnav() {
  let n = document.getElementById('bnav');
  if (!n) { n = document.createElement('nav'); n.id = 'bnav'; n.setAttribute('aria-label', 'Hauptmenü'); document.body.appendChild(n);
    const s = document.createElement('div'); s.id = 'bsheet'; s.hidden = true; document.body.appendChild(s);
    s.addEventListener('click', e => { if (e.target === s || e.target.closest('a')) s.hidden = true; }); }
  const links = [...document.querySelectorAll('#nav a')], vis = links.filter(a => !a.hidden), cur = document.querySelector('#nav a.on')?.dataset.v;
  const cnt = a => a.querySelector('.c,.live')?.outerHTML || '';
  const label = { uebersicht: 'Übersicht', fahrzeuge: 'Standorte', geraete: 'Material', einsaetze: 'Einsätze' };
  const more = vis.filter(a => !BN_MAIN.includes(a.dataset.v)), moreOn = more.some(a => a.dataset.v === cur) || view === 'fahrzeug' && false;
  const moreBadge = more.some(a => a.querySelector('.c'));
  n.innerHTML = vis.filter(a => BN_MAIN.includes(a.dataset.v)).sort((a, b) => BN_MAIN.indexOf(a.dataset.v) - BN_MAIN.indexOf(b.dataset.v)).map(a => `<a href="#${a.dataset.v}" class="${a.dataset.v === cur ? 'on' : ''} ${a.dataset.v === 'einsaetze' ? 'ops' : ''}"><svg viewBox="0 0 24 24" aria-hidden="true">${BN_ICO[a.dataset.v]}</svg><span>${label[a.dataset.v]}</span>${cnt(a)}</a>`).join('')
    + `<button type="button" id="bmore" class="${moreOn ? 'on' : ''}"><svg viewBox="0 0 24 24" aria-hidden="true">${BN_ICO.mehr}</svg><span>Mehr</span>${moreBadge ? '<i class="dot"></i>' : ''}</button>`;
  n.hidden = view === 'melden' || view === 'lagebild';
  const s = document.getElementById('bsheet'), ins = document.getElementById('install');
  s.innerHTML = `<div class="bs"><div class="bsh"><b>${esc(document.getElementById('hello')?.textContent || 'Menü')}</b><button type="button" class="s" id="bsX">Schließen</button></div>
    ${more.map(a => `<a href="#${a.dataset.v}" class="${a.dataset.v === cur ? 'on' : ''}"><span>${esc(a.childNodes[0].textContent.trim())}</span>${cnt(a)}<em>›</em></a>`).join('')}
    <div class="bsf">${ins && !ins.hidden ? `<button type="button" id="bsIns">${esc(ins.textContent)}</button>` : ''}<button type="button" id="bsPw">Passwort ändern</button><button type="button" id="bsOut">Abmelden</button></div></div>`;
  document.getElementById('bmore').onclick = () => { s.hidden = false; };
  document.getElementById('bsX').onclick = () => { s.hidden = true; };
  document.getElementById('bsPw').onclick = () => { s.hidden = true; myPw(); };
  document.getElementById('bsOut').onclick = () => document.getElementById('logout').click();
  const bi = document.getElementById('bsIns'); if (bi) bi.onclick = () => { s.hidden = true; ins.click(); };
}
