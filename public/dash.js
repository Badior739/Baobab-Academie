'use strict';
/* Espaces formateur et administrateur */

function dashLayout(kind, active, inner, badges = {}) {
  const items = kind === 'admin'
    ? [['', 'dash', 'Tableau de bord'], ['cours', 'cap', 'Formations', badges.courses], ['paiements', 'card', 'Paiements', badges.payments], ['utilisateurs', 'users', 'Utilisateurs', badges.instructors], ['avis', 'star', 'Avis'], ['certificats', 'award', 'Certificats'], ['candidatures', 'user', 'Candidatures'], ['messages', 'chat', 'Messages'], ['discussions', 'book', 'Discussions'], ['sessions', 'shield', 'Sessions & Audit'], ['categories', 'folder', 'Catégories'], ['reversements', 'cash', 'Reversements'], ['parametres', 'gear', 'Paramètres']]
    : [['', 'dash', 'Tableau de bord'], ['cours/nouveau', 'plus', 'Nouvelle formation'], ['revenus', 'cash', 'Mes revenus'], ['messages', 'chat', 'Messages']];
  const base = kind === 'admin' ? '#/admin' : '#/formateur';
  view(`<div class="wrap"><div class="dash"><nav class="side">${items.map(([p, ic, t, b]) => `<a href="${base}${p ? '/' + p : ''}" class="${active === p ? 'on' : ''}">${ico(ic, 19)}<span>${t}</span>${b ? `<span class="tag">${b}</span>` : ''}</a>`).join('')}</nav><div style="min-width:0">${inner}</div></div></div>`, { page: 'dash' });
}
const KPI_ICO = [[/apprenant|inscrit/i, 'users'], [/formateur/i, 'user'], [/formation/i, 'layers'], [/certificat/i, 'award'], [/inscription/i, 'cap'], [/vente|brut/i, 'chart'], [/commission/i, 'trend'], [/part|revenu|net/i, 'cash'], [/solde/i, 'card'], [/revers/i, 'check']];
const kpi = (v, l, c = '') => `<div class="card kpi ${c}"><span class="ic">${ico((KPI_ICO.find(([re]) => re.test(l)) || [0, 'chart'])[1], 20)}</span><b>${v}</b><span>${l}</span></div>`;
function barChart(days) {
  if (!days.length) return '<p class="muted">Pas encore d\'inscriptions sur cette période.</p>';
  const W = 640, H = 170, max = Math.max(1, ...days.map(d => d.n)), bw = Math.min(34, (W - 20) / days.length - 8);
  return `<svg viewBox="0 0 ${W} ${H + 26}" role="img" aria-label="Inscriptions par jour"><defs><linearGradient id="bg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#F4B22B"/><stop offset="1" stop-color="#D98E2B"/></linearGradient></defs>
    ${[0, .5, 1].map(t => `<line x1="0" x2="${W}" y1="${H - t * H}" y2="${H - t * H}" stroke="#e2e8e3" stroke-dasharray="3 5"/>`).join('')}
    ${days.map((d, i) => { const h = Math.max(6, d.n / max * (H - 14)), x = 10 + i * ((W - 20) / days.length) + ((W - 20) / days.length - bw) / 2; return `<rect x="${x}" y="${H - h}" width="${bw}" height="${h}" rx="7" fill="url(#bg)"><title>${d.n} inscription(s)</title></rect><text x="${x + bw / 2}" y="${H + 18}" text-anchor="middle" font-size="11" fill="#5B6A63">${d.d.slice(8)}/${d.d.slice(5, 7)}</text><text x="${x + bw / 2}" y="${H - h - 6}" text-anchor="middle" font-size="12" font-weight="700" fill="#0A2A20">${d.n}</text>`; }).join('')}</svg>`;
}

/* =============================== FORMATEUR =============================== */
on(/^\/formateur$/, async () => {
  if (!need('formateur', 'admin')) return;
  const s = await api('/instructor/stats');
  const pending = S.user.role === 'formateur' && S.user.status !== 'actif';
  dashLayout('formateur', '', `
    <h1>Espace formateur</h1>
    ${pending ? '<div class="warn"><b>Compte en cours de validation.</b> Vous pouvez déjà préparer vos formations ; vous pourrez les soumettre dès que l\'administration aura validé votre compte.</div>' : ''}
    <div class="kpis">${kpi(num(s.students), 'Apprenants')}${kpi(s.courses.length, 'Formations')}${kpi(fcfa(s.net) === 'Gratuit' ? '0 FCFA' : fcfa(s.net), 'Revenus nets', 'gold')}${kpi(fcfa(s.balance) === 'Gratuit' ? '0 FCFA' : fcfa(s.balance), 'Solde à recevoir')}</div>
    <div class="row spread mb"><h2 style="margin:0">Mes formations</h2><a class="btn dark" href="#/formateur/cours/nouveau">${ico('plus', 17)}Nouvelle formation</a></div>
    ${s.courses.length ? `<div class="card tablewrap"><table><tr><th>Formation</th><th>Statut</th><th>Prix</th><th>Apprenants</th><th>Revenus</th><th></th></tr>
      ${s.courses.map(c => `<tr><td><b>${esc(c.title)}</b></td><td>${badge(c.status)}</td><td>${fcfa(c.price)}</td><td>${c.students}</td><td>${num(c.net)} FCFA</td><td><a class="btn sm ghost" href="#/formateur/cours/${c.id}">Modifier</a></td></tr>`).join('')}</table></div>`
      : `<div class="card">${emptyBox('video', 'Créez votre première formation', 'Ajoutez vos leçons, un quiz, puis soumettez-la à la publication.', '<a class="btn mt" href="#/formateur/cours/nouveau">Commencer</a>')}</div>`}`);
});

on(/^\/formateur\/revenus$/, async () => {
  if (!need('formateur', 'admin')) return;
  const s = await api('/instructor/stats');
  dashLayout('formateur', 'revenus', `<h1>Mes revenus</h1>
    <div class="kpis">${kpi(num(s.gross) + ' FCFA', 'Ventes brutes')}${kpi(num(s.net) + ' FCFA', 'Votre part (après commission)', 'gold')}${kpi(num(s.paid) + ' FCFA', 'Déjà reversé')}${kpi(num(s.balance) + ' FCFA', 'Solde à recevoir')}</div>
    <p class="muted">La plateforme prélève ${S.cfg.settings.commission_pct} % sur chaque vente. Les reversements sont effectués par Mobile Money par l'administration.</p>
    <h2>Historique des reversements</h2>
    ${s.payouts.length ? `<div class="card tablewrap"><table><tr><th>Date</th><th>Montant</th><th>Note</th></tr>${s.payouts.map(p => `<tr><td>${fdate(p.created_at)}</td><td>${num(p.amount)} FCFA</td><td>${esc(p.note)}</td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucun reversement pour le moment.</div>'}`);
});

const COLORS = () => PAL.map((p, i) => `<div class="sw" data-c="${i}" style="${patBG('chevron', i, 32)}"></div>`).join('');

on(/^\/formateur\/cours\/(nouveau|\d+)$/, async ([id], qy) => {
  if (!need('formateur', 'admin')) return;
  const isNew = id === 'nouveau';
  const c = isNew ? { title: '', subtitle: '', description: '', objectives: '', category_id: S.cfg.categories[0]?.id, price: 0, level: 'debutant', language: 'Français', cover_color: 0, cover_url: '', sections: [], quiz: { pass_score: 70, questions: [] }, status: 'brouillon' }
    : await api('/instructor/courses/' + id);
  const tab = qy.tab || (isNew ? 'infos' : 'prog');
  const tabs = isNew ? [['infos', 'Informations']] : [['infos', 'Informations'], ['prog', 'Programme'], ['quiz', 'Quiz'], ['eleves', 'Apprenants']];
  const body = `<div class="row spread mb"><div><a class="small tlink" href="#/formateur" style="font-weight:600">${ico('left', 14)}Mes formations</a><h1 style="margin:2px 0">${isNew ? 'Nouvelle formation' : esc(c.title)}</h1></div>${isNew ? '' : `<div class="row">${badge(c.status)}${c.status === 'publie' ? `<a class="btn sm ghost" href="#/cours/${c.id}">Voir la page</a><button class="btn sm ghost" id="unpub">Dépublier</button>` : `<button class="btn sm gold" id="submit">Soumettre à la publication</button>`}</div>`}</div>
    ${c.status === 'refuse' ? `<div class="err"><b>Formation refusée.</b> ${esc(c.review_note || '')} Corrigez-la puis soumettez-la à nouveau.</div>` : ''}
    ${c.status === 'en_attente' ? `<div class="warn">${ico('hourglass', 20)}<span>Votre formation est en cours de relecture par l'équipe.</span></div>` : ''}
    <div class="tabs">${tabs.map(([k, t]) => `<button data-t="${k}" class="${tab === k ? 'on' : ''}">${t}</button>`).join('')}</div><div id="tab"></div>`;
  dashLayout('formateur', isNew ? 'cours/nouveau' : '', body);
  $$('.tabs button').forEach(b => b.onclick = () => go(`#/formateur/cours/${id}?tab=${b.dataset.t}`));
  const reload = () => route();
  if (!isNew) {
    const sb = $('#submit'); if (sb) sb.onclick = e => busy(e.currentTarget, async () => { try { const r = await api(`/instructor/courses/${c.id}/submit`, { method: 'POST', body: {} }); toast(r.status === 'publie' ? 'Formation publiée' : 'Envoyée pour validation', 'ok'); reload(); } catch (x) { toast(x.message, 'err'); } });
    const ub = $('#unpub'); if (ub) ub.onclick = async () => { if (confirm('Retirer cette formation du catalogue ? Les apprenants inscrits garderont leur accès.')) { await api(`/instructor/courses/${c.id}/unpublish`, { method: 'POST', body: {} }); reload(); } };
  }
  const T = $('#tab');
  if (tab === 'infos') tabInfos(T, c, isNew);
  else if (tab === 'prog') tabProg(T, c, reload);
  else if (tab === 'quiz') tabQuiz(T, c);
  else if (tab === 'eleves') await tabStudents(T, c);
});

function tabInfos(T, c, isNew) {
  const cats = S.cfg.categories;
  T.innerHTML = `<form class="card pad" id="f">
    <label style="margin-top:0">Titre de la formation *</label><input name="title" required minlength="5" maxlength="150" value="${esc(c.title)}" placeholder="Ex : Apprendre la couture : confectionner une robe">
    <label>Sous-titre (une phrase d'accroche)</label><input name="subtitle" maxlength="200" value="${esc(c.subtitle)}">
    <div class="grid2"><div><label>Domaine *</label><select name="category_id">${cats.map(k => `<option value="${k.id}" ${k.id === c.category_id ? 'selected' : ''}>${esc(k.icon + ' ' + k.name)}</option>`).join('')}</select></div>
    <div><label>Niveau</label><select name="level">${['debutant', 'intermediaire', 'avance', 'tous'].map(l => `<option value="${l}" ${c.level === l ? 'selected' : ''}>${LEVELS[l]}</option>`).join('')}</select></div></div>
    <div class="grid2"><div><label>Prix (FCFA) — 0 = gratuit</label><input type="number" name="price" min="0" step="500" value="${c.price}"><div class="hint">Vous touchez ${100 - (+S.cfg.settings.commission_pct)} % de ce prix.</div></div>
    <div><label>Langue</label><input name="language" value="${esc(c.language)}"></div></div>
    <label>Document délivré à la fin de la formation</label><select name="doc_type"><option value="certificat" ${(c.doc_type || 'certificat') === 'certificat' ? 'selected' : ''}>Certificat de réussite</option><option value="attestation" ${c.doc_type === 'attestation' ? 'selected' : ''}>Attestation de suivi</option></select>
    <label>Description *</label><textarea name="description" style="min-height:160px" placeholder="Présentez la formation, à qui elle s'adresse, ce qu'il faut avoir…">${esc(c.description)}</textarea>
    <label>Ce que les apprenants vont apprendre (un point par ligne)</label><textarea name="objectives" placeholder="Choisir le bon tissu&#10;Prendre des mesures&#10;Coudre une robe">${esc(c.objectives)}</textarea>
    <label>Image de couverture</label>
    <div class="row" style="align-items:flex-start;gap:16px">
      <div id="cv" style="width:220px;flex-shrink:0">${coverHTML(c)}</div>
      <div style="flex:1;display:flex;flex-direction:column;gap:12px">
        <div class="row" style="gap:8px;flex-wrap:wrap">
          <label class="btn ghost sm" style="margin:0">Choisir une image<input type="file" id="img" accept="image/*" style="display:none"></label>
          <button type="button" class="btn ghost sm red ${c.cover_url ? '' : 'hide'}" id="rm-img" style="margin:0">Retirer l'image</button>
        </div>
        <div class="small muted">JPG, PNG ou WebP · max 1,4 Mo · aperçu instantané.</div>
        <div>
          <div class="small muted" style="margin-bottom:6px">Ou choisissez un motif / couleur :</div>
          <div class="swatches" id="sw">${COLORS()}</div>
        </div>
      </div>
    </div>
    <input type="hidden" name="cover_url" value="${esc(c.cover_url)}">
    <input type="hidden" name="cover_color" value="${c.cover_color}">
    <div id="e"></div>
    <div class="row mt2">${!isNew && c.status !== 'publie' ? '<button type="button" class="btn red sm" id="del">Supprimer</button>' : ''}<span class="grow"></span><button class="btn lg">${isNew ? 'Créer et ajouter le programme' : 'Enregistrer'}</button></div></form>`;
  const f = $('#f');
  const preview = () => {
    c.cover_color = +f.cover_color.value;
    c.cover_url = f.cover_url.value;
    c.category_icon = (cats.find(k => k.id === +f.category_id.value) || {}).icon;
    $('#cv').innerHTML = coverHTML(c);
    $$('.sw').forEach(s => s.classList.toggle('on', +s.dataset.c === c.cover_color && !c.cover_url));
    const rm = $('#rm-img'); if (rm) rm.classList.toggle('hide', !c.cover_url);
  };
  $$('.sw').forEach(s => s.onclick = () => { f.cover_color.value = s.dataset.c; f.cover_url.value = ''; preview(); });
  f.category_id.onchange = preview;
  const rmBtn = $('#rm-img'); if (rmBtn) rmBtn.onclick = () => { f.cover_url.value = ''; preview(); };
  preview();
  $('#img').onchange = async e => {
    const file = e.target.files[0]; if (!file) return;
    if (!file.type || !file.type.startsWith('image/')) { toast('Choisissez un fichier image (JPG, PNG ou WebP).', 'err'); e.target.value = ''; return; }
    if (file.size > 1_400_000) { toast('Image trop lourde (max 1,4 Mo). Compressez-la en WebP ou JPG.', 'err'); e.target.value = ''; return; }
    toast('Envoi de l\'image en cours…');
    try {
      const dataUrl = await new Promise((res, rej) => { const fr = new FileReader(); fr.onload = () => res(fr.result); fr.onerror = () => rej(new Error('Lecture du fichier impossible')); fr.readAsDataURL(file); });
      const b64 = String(dataUrl).split(',')[1] || '';
      const r = await api('/upload/imgbb', { method: 'POST', body: { image: b64, name: file.name } });
      f.cover_url.value = r.url;
      preview();
      toast('Image téléversée avec succès', 'ok');
    } catch (x) {
      toast(x.message || 'Échec du téléversement', 'err');
    } finally {
      e.target.value = '';
    }
  };
  f.onsubmit = e => {
    e.preventDefault();
    busy($('button.lg', f), async () => {
      try {
        const body = Object.fromEntries(new FormData(f));
        if (isNew) { const r = await api('/instructor/courses', { method: 'POST', body }); toast('Formation créée. Ajoutez maintenant son programme.', 'ok'); go(`#/formateur/cours/${r.id}?tab=prog`); }
        else { await api('/instructor/courses/' + c.id, { method: 'PUT', body }); toast('Modifications enregistrées', 'ok'); err($('#e'), ''); }
      } catch (x) { err($('#e'), x.message); }
    });
  };
  const d = $('#del'); if (d) d.onclick = async () => { if (!confirm('Supprimer définitivement cette formation ?')) return; try { await api('/instructor/courses/' + c.id, { method: 'DELETE' }); toast('Formation supprimée'); go('#/formateur'); } catch (x) { toast(x.message, 'err'); } };
}

function tabProg(T, c, reload) {
  const icon = t => ico(t === 'video' ? 'video' : t === 'document' ? 'file' : 'book', 17);
  T.innerHTML = `<p class="muted">Organisez votre formation en sections, puis ajoutez des leçons (vidéo, texte ou document). Utilisez les flèches pour réordonner.</p>
  ${c.sections.map((s, si) => `<div class="sec-edit"><div class="hd"><span class="grow">${ico('folder', 18)} ${esc(s.title)}</span>
      <button class="ib" data-mv="section:${s.id}:-1" ${si === 0 ? 'disabled' : ''} title="Monter">${ico('up')}</button><button class="ib" data-mv="section:${s.id}:1" ${si === c.sections.length - 1 ? 'disabled' : ''} title="Descendre">${ico('dn')}</button>
      <button class="ib" data-rs="${s.id}" title="Renommer">${ico('edit')}</button><button class="ib" data-ds="${s.id}" title="Supprimer">${ico('trash')}</button></div>
    ${s.lessons.map((l, li) => `<div class="les-edit"><span>${icon(l.type)}</span><span class="grow">${esc(l.title)} ${l.is_preview ? '<span class="badge gold">Aperçu</span>' : ''}<span class="muted small"> ${l.duration ? '· ' + dur(l.duration) : ''}</span></span>
      <button class="ib" data-mv="lesson:${l.id}:-1" ${li === 0 ? 'disabled' : ''}>${ico('up')}</button><button class="ib" data-mv="lesson:${l.id}:1" ${li === s.lessons.length - 1 ? 'disabled' : ''}>${ico('dn')}</button>
      <button class="ib" data-el="${l.id}">${ico('edit')}</button><button class="ib" data-dl="${l.id}">${ico('trash')}</button></div>`).join('')}
    <div class="les-edit"><button class="btn sm ghost" data-al="${s.id}">${ico('plus', 15)}Ajouter une leçon</button></div></div>`).join('')}
  <button class="btn" id="addsec">${ico('plus', 17)}Ajouter une section</button>`;
  const lessons = {}; c.sections.forEach(s => s.lessons.forEach(l => lessons[l.id] = l));
  $$('[data-mv]').forEach(b => b.onclick = async () => { const [kind, id, dir] = b.dataset.mv.split(':'); await api('/instructor/move', { method: 'POST', body: { kind, id: +id, dir: +dir } }); reload(); });
  $('#addsec').onclick = () => { const t = prompt('Titre de la nouvelle section :'); if (t && t.trim()) api(`/instructor/courses/${c.id}/sections`, { method: 'POST', body: { title: t } }).then(reload).catch(x => toast(x.message, 'err')); };
  $$('[data-rs]').forEach(b => b.onclick = () => { const s = c.sections.find(x => x.id === +b.dataset.rs); const t = prompt('Nouveau titre :', s.title); if (t && t.trim()) api('/instructor/sections/' + s.id, { method: 'PUT', body: { title: t } }).then(reload).catch(x => toast(x.message, 'err')); });
  $$('[data-ds]').forEach(b => b.onclick = () => { if (confirm('Supprimer cette section et toutes ses leçons ?')) api('/instructor/sections/' + b.dataset.ds, { method: 'DELETE' }).then(reload).catch(x => toast(x.message, 'err')); });
  $$('[data-dl]').forEach(b => b.onclick = () => { if (confirm('Supprimer cette leçon ?')) api('/instructor/lessons/' + b.dataset.dl, { method: 'DELETE' }).then(reload).catch(x => toast(x.message, 'err')); });
  $$('[data-al]').forEach(b => b.onclick = () => lessonModal(null, +b.dataset.al, reload));
  $$('[data-el]').forEach(b => b.onclick = () => lessonModal(lessons[b.dataset.el], null, reload));
}

function lessonModal(l, sectionId, reload) {
  const L = l || { title: '', type: 'video', content: '', duration: 0, is_preview: 0 };
  const m = modal(`<h3>${l ? 'Modifier la leçon' : 'Nouvelle leçon'}</h3><form id="lf">
    <label style="margin-top:0">Titre *</label><input name="title" required maxlength="150" value="${esc(L.title)}">
    <div class="grid2"><div><label>Type de contenu</label><select name="type"><option value="video">Vidéo</option><option value="texte">Texte / lecture</option><option value="document">Document (PDF…)</option></select></div>
    <div><label>Durée estimée (minutes)</label><input type="number" name="duration" min="0" max="1000" value="${L.duration}"></div></div>
    <div id="cw"></div>
    <label class="row" style="margin-top:14px"><input type="checkbox" name="is_preview" ${L.is_preview ? 'checked' : ''}> Aperçu gratuit (visible avant l'inscription)</label>
    <div id="e"></div><div class="row spread mt"><button type="button" class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn">Enregistrer</button></div></form>`, { sticky: true, wide: true });
  const f = $('#lf'); f.type.value = L.type;
  let content = L.content;
  const drawContent = () => {
    const t = f.type.value, cw = $('#cw');
    if (t === 'texte') {
      cw.innerHTML = `<label>Contenu</label><textarea id="ct" style="min-height:240px" placeholder="Écrivez votre leçon ici.&#10;&#10;## Un titre&#10;Un paragraphe.&#10;- une liste à puces&#10;**texte en gras**">${esc(content)}</textarea><div class="hint">Mise en forme : <code>## Titre</code>, <code>- liste</code>, <code>1. liste numérotée</code>, <code>**gras**</code></div>`;
      $('#ct').oninput = e => content = e.target.value;
    } else {
      const isVid = t === 'video', up = content && content.startsWith('/media/');
      cw.innerHTML = `<label>${isVid ? 'Vidéo (fichier local VPS ou lien YouTube / Vimeo)' : 'Document (fichier local VPS ou lien externe)'}</label>
        <input id="ct" placeholder="${isVid ? 'https://media.mindgraphix.com/... ou https://youtu.be/...' : 'https://media.mindgraphix.com/... ou Google Drive'}" value="${up ? '' : esc(content)}">
        <div class="row mt" style="gap:10px;align-items:center;flex-wrap:wrap">
          <label class="btn ghost sm" style="margin:0">${ico('upload', 16)}${isVid ? 'Téléverser une vidéo (max 300 Mo)' : 'Téléverser un PDF / document (max 30 Mo)'}<input type="file" id="vps-fl" accept="${isVid ? '.mp4,.webm,.mov,.m4v,video/*' : '.pdf,.doc,.docx,.ppt,.pptx,.xls,.xlsx,.zip,.txt'}" style="display:none"></label>
          <span id="vps-fs" class="small muted"></span>
        </div>
        <div class="prog mt hide" id="vps-pg"><i style="width:0"></i></div>
        <div class="hint">${isVid ? 'Les vidéos téléversées sur le VPS s\'affichent sans aucun logo ni lien YouTube. Vous pouvez aussi coller un lien YouTube non répertorié ou Vimeo.' : 'PDF, Word, PowerPoint, Excel, ZIP ou TXT stockés directement sur votre VPS.'}</div>`;
      $('#ct').oninput = e => content = e.target.value.trim();
      $('#vps-fl').onchange = async e => {
        const file = e.target.files[0]; if (!file) return;
        const maxBytes = (isVid ? 300 : 30) * 1024 * 1024;
        if (file.size > maxBytes) { err($('#e'), `Fichier trop lourd (max ${isVid ? 300 : 30} Mo).`); return; }
        err($('#e'), '');
        $('#vps-pg').classList.remove('hide'); $('#vps-pg i').style.width = '0%';
        $('#vps-fs').textContent = 'Préparation de l\'envoi sécurisé…';
        try {
          const sign = await api('/upload/vps-sign', { method: 'POST', body: { kind: isVid ? 'video' : 'document', name: file.name } });
          const res = await new Promise((resolve, reject) => {
            const x = new XMLHttpRequest();
            x.open('POST', sign.uploadUrl);
            x.upload.onprogress = ev => {
              if (ev.lengthComputable) {
                const pct = Math.round((ev.loaded / ev.total) * 100);
                $('#vps-pg i').style.width = pct + '%';
                $('#vps-fs').textContent = 'Envoi vers le VPS… ' + pct + ' %';
              }
            };
            x.onload = () => {
              let data = {};
              try { data = JSON.parse(x.responseText || '{}'); } catch (_) {}
              if (x.status >= 200 && x.status < 300 && data.url) resolve(data);
              else reject(new Error(data.error || ('Erreur upload HTTP ' + x.status)));
            };
            x.onerror = () => reject(new Error('Impossible de joindre le serveur média VPS.'));
            x.send(file);
          });
          content = res.url;
          $('#ct').value = res.url;
          $('#vps-pg i').style.width = '100%';
          $('#vps-fs').textContent = 'Envoyé : ' + res.name;
          toast('Fichier téléversé sur le VPS !', 'ok');
        } catch (x) {
          $('#vps-fs').textContent = '';
          $('#vps-pg').classList.add('hide');
          err($('#e'), x.message);
        }
      };
    }
  };
  f.type.onchange = () => { content = ''; drawContent(); };
  drawContent();
  f.onsubmit = e => {
    e.preventDefault();
    const body = { title: f.title.value, type: f.type.value, duration: f.duration.value, content, is_preview: f.is_preview.checked };
    busy($('button.btn:not(.ghost)', f), async () => {
      try {
        if (l) await api('/instructor/lessons/' + l.id, { method: 'PUT', body });
        else await api(`/instructor/sections/${sectionId}/lessons`, { method: 'POST', body });
        closeModal(); toast('Leçon enregistrée', 'ok'); reload();
      } catch (x) { err($('#e'), x.message); }
    });
  };
}

function tabQuiz(T, c) {
  const qz = JSON.parse(JSON.stringify(c.quiz));
  const draw = () => {
    T.innerHTML = `<p class="muted">Le quiz final est facultatif. Si vous en créez un, les apprenants devront le réussir pour obtenir leur certificat.</p>
    <div class="card pad mb"><label style="margin-top:0">Score minimum pour réussir (%)</label><input type="number" id="ps" min="1" max="100" value="${qz.pass_score}" style="max-width:140px"></div>
    ${qz.questions.map((q, i) => `<div class="card pad mb"><div class="row spread"><b>Question ${i + 1}</b><button class="ib" data-rq="${i}">${ico('trash')}</button></div>
      <input data-q="${i}" value="${esc(q.q)}" placeholder="Votre question">
      ${q.options.map((o, j) => `<div class="row mt" style="flex-wrap:nowrap"><input type="radio" name="a${i}" data-a="${i}:${j}" ${q.answer === j ? 'checked' : ''} title="Bonne réponse"><input data-o="${i}:${j}" value="${esc(o)}" placeholder="Réponse ${j + 1}"><button class="ib" data-ro="${i}:${j}">${ico('x')}</button></div>`).join('')}
      <button class="btn ghost sm mt" data-ao="${i}">${ico('plus', 15)}Ajouter une réponse</button><div class="hint">Cochez le rond devant la bonne réponse.</div>
      <label>Explication (affichée après la réponse, facultatif)</label><input data-x="${i}" value="${esc(q.explanation || '')}"></div>`).join('')}
    <div class="row"><button class="btn ghost" id="aq">${ico('plus', 16)}Ajouter une question</button><span class="grow"></span><button class="btn" id="sq">Enregistrer le quiz</button></div><div id="e"></div>`;
    $$('[data-q]').forEach(e => e.oninput = () => qz.questions[e.dataset.q].q = e.value);
    $$('[data-x]').forEach(e => e.oninput = () => qz.questions[e.dataset.x].explanation = e.value);
    $$('[data-o]').forEach(e => e.oninput = () => { const [i, j] = e.dataset.o.split(':'); qz.questions[i].options[j] = e.value; });
    $$('[data-a]').forEach(e => e.onchange = () => { const [i, j] = e.dataset.a.split(':'); qz.questions[i].answer = +j; });
    $$('[data-rq]').forEach(e => e.onclick = () => { qz.questions.splice(+e.dataset.rq, 1); draw(); });
    $$('[data-ao]').forEach(e => e.onclick = () => { qz.questions[+e.dataset.ao].options.push(''); draw(); });
    $$('[data-ro]').forEach(e => e.onclick = () => { const [i, j] = e.dataset.ro.split(':').map(Number); const q = qz.questions[i]; if (q.options.length <= 2) return toast('Il faut au moins 2 réponses', 'err'); q.options.splice(j, 1); if (q.answer === j) q.answer = 0; else if (q.answer > j) q.answer--; draw(); });
    $('#aq').onclick = () => { qz.questions.push({ q: '', options: ['', '', ''], answer: 0, explanation: '' }); draw(); };
    $('#sq').onclick = e => busy(e.currentTarget, async () => {
      try { qz.pass_score = +$('#ps').value; const r = await api(`/instructor/courses/${c.id}/quiz`, { method: 'PUT', body: qz }); toast(r.count ? `Quiz enregistré (${r.count} question${r.count > 1 ? 's' : ''})` : 'Quiz supprimé', 'ok'); }
      catch (x) { err($('#e'), x.message); }
    });
  };
  draw();
}

async function tabStudents(T, c) {
  const { students } = await api(`/instructor/courses/${c.id}/students`);
  T.innerHTML = students.length ? `<div class="card tablewrap"><table><tr><th>Apprenant</th><th>Contact</th><th>Inscrit le</th><th>Progression</th></tr>${students.map(s => `<tr><td><b>${esc(s.name)}</b></td><td>${esc(s.phone || s.email)}</td><td>${fdate(s.created_at)}</td><td style="min-width:140px"><div class="prog"><i style="width:${s.progress}%"></i></div><span class="small muted">${s.progress} %</span></td></tr>`).join('')}</table></div>` : `<div class="card">${emptyBox('users', 'Aucun apprenant pour le moment', 'Les inscriptions à cette formation apparaîtront ici.')}</div>`;
}

/* ================================ ADMIN ================================ */
const ICON_CHOICES = [['laptop', 'Ordinateur'], ['square', 'Équerre'], ['scissors', 'Ciseaux'], ['utensils', 'Couverts'], ['sprout', 'Pousse'], ['trend', 'Courbe'], ['wrench', 'Clé'], ['sparkle', 'Étincelle'], ['shoe', 'Chaussure'], ['chat', 'Discussion'], ['megaphone', 'Mégaphone'], ['palette', 'Palette'], ['cap', 'Diplôme'], ['book', 'Livre'], ['cash', 'Argent'], ['globe', 'Globe'], ['heart', 'Cœur'], ['zap', 'Éclair'], ['layers', 'Couches']];
async function adminBadges() {
  try { const s = await api('/admin/stats'); return { s, b: { courses: s.pending_courses, payments: s.pending_payments, instructors: s.pending_instructors }, error: null }; }
  catch (e) { return { s: null, b: {}, error: (e && e.message) ? e.message : 'Erreur lors du chargement des statistiques.' }; }
}

on(/^\/admin$/, async () => {
  if (!need('admin')) return;
  const [{ s, b, error }, an] = await Promise.all([
    adminBadges(),
    api('/admin/analytics').catch(() => ({ today: 0, last7: 0, last30: 0, views30: 0, enrollments30: 0, conversion30: 0, days: [], top_viewed: [] }))
  ]);
  if (!s) {
    dashLayout('admin', '', `<h1>Tableau de bord</h1><div class="err"><b>Impossible de charger l'administration.</b> ${esc(error || 'Erreur serveur.')}</div><button class="btn mt" onclick="route()">Réessayer</button>`, b);
    return;
  }
  const max = Math.max(1, ...s.days.map(d => d.n));
  dashLayout('admin', '', `<h1>Tableau de bord</h1>
    ${s.pending_courses + s.pending_payments + s.pending_instructors ? `<div class="warn"><b>À traiter :</b> ${s.pending_courses} formation(s) à valider · ${s.pending_payments} paiement(s) · ${s.pending_instructors} formateur(s) à approuver</div>` : ''}
    <div class="kpis">${kpi(an.today || 0, 'Visiteurs aujourd\'hui', 'gold')}${kpi(an.last7 || 0, 'Visiteurs (7 j)')}${kpi(an.last30 || 0, 'Visiteurs (30 j)')}${kpi(an.views30 || 0, 'Pages vues (30 j)')}${kpi((an.conversion30 || 0) + ' %', 'Conversion (30 j)')}</div>
    <div class="kpis">${kpi((s.users.apprenant || 0), 'Apprenants')}${kpi((s.users.formateur || 0), 'Formateurs')}${kpi(s.courses.publie || 0, 'Formations publiées')}${kpi(s.enrollments, 'Inscriptions')}${kpi(s.certificates, 'Certificats délivrés')}</div>
    <div class="kpis">${kpi(num(s.gross) + ' FCFA', 'Ventes totales')}${kpi(num(s.platform) + ' FCFA', 'Commission plateforme', 'gold')}${kpi(num(s.instructors_share) + ' FCFA', 'Part des formateurs')}</div>
    <div class="card chartbox mb"><h3>Visiteurs uniques des 14 derniers jours</h3>${barChart(an.days || [])}</div>
    <div class="card chartbox mb"><h3>Inscriptions des 14 derniers jours</h3>${barChart(s.days)}</div>
    <div class="card pad mb"><h3>Formations les plus consultées (30 j)</h3>${(an.top_viewed || []).length ? `<table><tr><th>Formation</th><th>Visiteurs</th><th>Pages vues</th><th>Inscriptions</th></tr>${an.top_viewed.map(c => `<tr><td><a href="#/cours/${c.id}">${esc(c.title)}</a></td><td><b>${c.visitors || 0}</b></td><td>${c.views || 0}</td><td>${c.students || 0}</td></tr>`).join('')}</table>` : '<p class="muted">Aucune visite enregistrée pour le moment.</p>'}</div>
    <div class="card pad"><h3>Formations les plus suivies</h3>${s.top.length ? `<table>${s.top.map(c => `<tr><td><a href="#/cours/${c.id}">${esc(c.title)}</a></td><td>${esc(c.instructor_name)}</td><td>${c.students} apprenant(s)</td></tr>`).join('')}</table>` : '<p class="muted">Aucune formation publiée.</p>'}</div>`, b);
});

on(/^\/admin\/cours$/, async (_, qy) => {
  if (!need('admin')) return;
  const [{ courses }, { b }] = await Promise.all([api('/admin/courses' + (qy.status ? '?status=' + qy.status : '')), adminBadges()]);
  dashLayout('admin', 'cours', `<h1>Formations</h1>
    <div class="row mb">${[['', 'Toutes'], ['en_attente', 'À valider'], ['publie', 'Publiées'], ['brouillon', 'Brouillons'], ['refuse', 'Refusées']].map(([k, t]) => `<a class="btn sm ${(qy.status || '') === k ? '' : 'ghost'}" href="#/admin/cours${k ? '?status=' + k : ''}">${t}</a>`).join('')}</div><p class="small muted mb">Règle de gestion : <b>Dépublier</b> retire la formation des nouvelles ventes sans supprimer l'accès ni les certificats des apprenants déjà inscrits. La <b>suppression définitive</b> est réservée aux formations sans inscrits.</p>
    ${courses.length ? `<div class="card tablewrap"><table><tr><th>Formation</th><th>Formateur</th><th>Prix</th><th>Statut</th><th>Actions</th></tr>${courses.map(c => `<tr><td><a href="#/cours/${c.id}"><b>${esc(c.title)}</b></a><div class="small muted">${esc(c.category_name)} · ${c.lessons_count} leçons</div></td><td>${esc(c.instructor_name)}</td><td>${fcfa(c.price)}</td><td>${badge(c.status)}</td>
      <td><div class="row" style="gap:6px;flex-wrap:wrap"><a class="btn sm ghost" href="#/formateur/cours/${c.id}">Éditer</a>${c.status !== 'publie' ? `<button class="btn sm" data-d="publier:${c.id}">Publier</button>` : `<button class="btn sm ghost" data-d="depublier:${c.id}">Dépublier</button>`}${c.status === 'en_attente' ? `<button class="btn sm red" data-d="refuser:${c.id}">Refuser</button>` : ''}<button class="btn sm red" data-cdel="${c.id}">Supprimer</button></div></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucune formation dans cette catégorie.</div>'}`, b);
  $$('[data-d]').forEach(btn => btn.onclick = async () => {
    const [decision, id] = btn.dataset.d.split(':'); let note = '';
    if (decision === 'refuser') { return modalPrompt('Refuser la formation', 'Motif du refus (visible par le formateur)', '', async n => { try { await api(`/admin/courses/${id}/decision`, { method: 'POST', body: { decision, note: n } }); toast('Formation refusée', 'ok'); route(); } catch (x) { toast(x.message, 'err'); } }, 'Ex. : audio trop faible sur la leçon 2'); }
    try { await api(`/admin/courses/${id}/decision`, { method: 'POST', body: { decision, note } }); toast('Mis à jour', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });
  $$('[data-cdel]').forEach(btn => btn.onclick = async () => {
    const id = btn.dataset.cdel;
    if (!confirm('Supprimer définitivement cette formation et son programme ?')) return;
    try { await api('/admin/courses/' + id, { method: 'DELETE' }); toast('Formation supprimée', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });
});

on(/^\/admin\/paiements$/, async (_, qy) => {
  if (!need('admin')) return;
  const pq = new URLSearchParams(); if (qy.status) pq.set('status', qy.status); if (qy.q) pq.set('q', qy.q);
  const [{ payments }, { b }] = await Promise.all([api('/admin/payments' + (pq.toString() ? '?' + pq : '')), adminBadges()]);
  dashLayout('admin', 'paiements', `<div class="row spread mb"><h1 style="margin:0">Paiements et inscriptions</h1><button class="btn ghost sm" id="csv-pay">Exporter CSV</button></div>
    ${S.cfg.settings.mode_test === '1' ? '<div class="warn">Le <b>mode test</b> est actif : les inscriptions payantes sont validées automatiquement. Désactivez-le dans Paramètres pour contrôler les paiements Mobile Money.</div>' : ''}
    <form class="row mb" id="pf"><input name="q" placeholder="Apprenant, référence SMS ou cours" value="${esc(qy.q || '')}" style="max-width:280px"><button class="btn sm ghost">Rechercher</button>${[['', 'Tous'], ['en_attente', 'À vérifier'], ['valide', 'Validés'], ['refuse', 'Refusés'], ['annule', 'Annulés']].map(([k, t]) => `<a class="btn sm ${(qy.status || '') === k ? '' : 'ghost'}" href="#/admin/paiements${k ? '?status=' + k : ''}">${t}</a>`).join('')}</form>
    ${payments.length ? `<div class="card tablewrap"><table><tr><th>Date</th><th>Apprenant</th><th>Formation</th><th>Montant</th><th>Moyen / réf.</th><th>Statut</th><th></th></tr>${payments.map(p => `<tr><td class="small">${fdate(p.created_at)}</td><td>${esc(p.learner)}<div class="small muted">${esc(p.phone || '')}</div></td><td>${esc(p.title)}</td><td><b>${p.amount ? num(p.amount) + ' FCFA' : 'Gratuit'}</b></td><td>${esc(METHODS[p.method] || p.method)}<div class="small muted">${esc(p.reference)}</div></td><td>${badge(p.status)}</td>
      <td><div class="row" style="gap:6px;flex-wrap:nowrap">${p.status === 'en_attente' ? `<button class="btn sm" data-p="valide:${p.id}">Valider</button><button class="btn sm red" data-p="refuse:${p.id}">Refuser</button>` : ''}${p.status !== 'annule' ? `<button class="btn sm ghost" data-pcan="${p.id}:${p.status}">Annuler</button>` : ''}</div></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucun paiement.</div>'}`, b);
  $('#pf').onsubmit = e => { e.preventDefault(); const pp = new URLSearchParams(); if (qy.status) pp.set('status', qy.status); const qv = e.target.q.value.trim(); if (qv) pp.set('q', qv); go('#/admin/paiements' + (pp.toString() ? '?' + pp : '')); };
  const _cp = $('#csv-pay');
  if (_cp) _cp.onclick = () => downloadCSV('paiements-savoir-faso.csv', ['Date', 'Apprenant', 'Telephone', 'Formation', 'Montant FCFA', 'Methode', 'Reference', 'Statut', 'Motif refus'], payments.map(p => [fdate(p.created_at), p.learner, p.phone || '', p.title, p.amount || 0, METHODS[p.method] || p.method, p.reference || '', p.status, p.reject_reason || '']));
  $$('[data-p]').forEach(btn => btn.onclick = async () => {
    const [decision, id] = btn.dataset.p.split(':');
    if (decision === 'refuse') {
      return modalPrompt('Refuser le paiement', 'Motif du refus (visible pour le suivi)', '', async note => {
        try { await api(`/admin/payments/${id}/decision`, { method: 'POST', body: { decision, note } }); toast('Paiement refusé', 'ok'); route(); }
        catch (x) { toast(x.message, 'err'); }
      }, 'Ex. : référence SMS introuvable ou montant incomplet');
    }
    try { await api(`/admin/payments/${id}/decision`, { method: 'POST', body: { decision } }); toast('Mis à jour', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });
  $$('[data-pcan]').forEach(btn => btn.onclick = () => {
    const [pid, pst] = btn.dataset.pcan.split(':');
    const warn = pst === 'valide' ? 'Motif obligatoire (le formateur sera notifié automatiquement)' : 'Motif d\'annulation obligatoire';
    modalPrompt('Annuler le paiement', warn, '', async note => {
      try { await api(`/admin/payments/${pid}/decision`, { method: 'POST', body: { decision: 'annule', note } }); toast(pst === 'valide' ? 'Paiement annulé et formateur notifié' : 'Paiement annulé', 'ok'); route(); }
      catch (x) { toast(x.message, 'err'); }
    }, 'Ex. : doublon, erreur de référence ou remboursement client');
  });
});

on(/^\/admin\/utilisateurs$/, async (_, qy) => {
  if (!need('admin')) return;
  const p = new URLSearchParams(); ['role', 'status', 'q'].forEach(k => qy[k] && p.set(k, qy[k]));
  const [{ users }, { b }] = await Promise.all([api('/admin/users?' + p), adminBadges()]);
  dashLayout('admin', 'utilisateurs', `<div class="row spread mb"><h1 style="margin:0">Utilisateurs</h1><div class="row" style="gap:8px"><button class="btn ghost sm" id="csv-usr">Exporter CSV</button><button class="btn" id="nu">${ico('plus', 17)}Nouvel utilisateur</button></div></div>
    <form class="row mb" id="uf"><input name="q" placeholder="Nom ou e-mail" value="${esc(qy.q || '')}" style="max-width:240px"><select name="role" style="max-width:170px"><option value="">Tous les rôles</option>${['apprenant', 'formateur', 'admin'].map(r => `<option ${qy.role === r ? 'selected' : ''}>${r}</option>`).join('')}</select><select name="status" style="max-width:170px"><option value="">Tous statuts</option>${['actif', 'en_attente', 'suspendu'].map(r => `<option ${qy.status === r ? 'selected' : ''}>${r}</option>`).join('')}</select><button class="btn ghost">Filtrer</button></form>
    <div class="card tablewrap"><table><tr><th>Nom</th><th>Contact</th><th>Rôle</th><th>Statut</th><th>Inscrit le</th><th>Actions</th></tr>${users.map(u => `<tr><td><b>${esc(u.name)}</b></td><td>${esc(u.email)}<div class="small muted">${esc(u.phone)}</div></td><td>${esc(u.role)}</td><td>${badge(u.status)}</td><td class="small">${fdate(u.created_at)}</td>
      <td><div class="row" style="gap:6px;flex-wrap:wrap"><button class="btn sm ghost" data-ue="${u.id}">Modifier</button><button class="btn sm ghost" data-url="${u.id}">Lien reset</button>${u.status === 'en_attente' ? `<button class="btn sm" data-u="actif:${u.id}:${u.role}">Approuver</button>` : ''}${u.status === 'actif' && u.id !== S.user.id ? `<button class="btn sm red" data-u="suspendu:${u.id}:${u.role}">Suspendre</button>` : ''}${u.status === 'suspendu' ? `<button class="btn sm ghost" data-u="actif:${u.id}:${u.role}">Réactiver</button>` : ''}${u.id !== S.user.id ? `<button class="btn sm red" data-udel="${u.id}">Supprimer</button>` : ''}</div></td></tr>`).join('')}</table></div>`, b);
  const _cu = $('#csv-usr');
  if (_cu) _cu.onclick = () => downloadCSV('utilisateurs-savoir-faso.csv', ['Nom', 'Email', 'Telephone', 'Role', 'Statut', 'Inscription'], users.map(u => [u.name, u.email, u.phone || '', u.role, u.status, fdate(u.created_at)]));
  $('#uf').onsubmit = e => { e.preventDefault(); const pp = new URLSearchParams(); for (const [k, v] of new FormData(e.target)) if (v) pp.set(k, v); go('#/admin/utilisateurs' + (pp.toString() ? '?' + pp : '')); };
  $$('[data-u]').forEach(btn => btn.onclick = async () => { const [status, id, role] = btn.dataset.u.split(':'); try { await api('/admin/users/' + id, { method: 'PUT', body: { status, role } }); toast('Mis à jour', 'ok'); route(); } catch (x) { toast(x.message, 'err'); } });
  $$('[data-url]').forEach(btn => btn.onclick = async () => {
    try {
      const r = await api(`/admin/users/${btn.dataset.url}/reset-link`, { method: 'POST', body: {} });
      modal(`<h3>Lien de réinitialisation</h3><p class="muted">Pour <b>${esc(r.name)}</b> (${esc(r.email)}). Valable 10 minutes, usage unique.</p><input id="rlink" readonly value="${esc(r.link)}" style="width:100%"><div class="row spread mt"><button class="btn ghost" onclick="closeModal()">Fermer</button><button class="btn dark" id="cp-rlink">Copier le lien</button></div>`);
      $('#cp-rlink').onclick = () => { const inp = $('#rlink'); inp.select(); navigator.clipboard?.writeText(r.link).then(() => toast('Lien copié !', 'ok')).catch(() => { document.execCommand('copy'); toast('Lien copié !', 'ok'); }); };
    } catch (x) { toast(x.message, 'err'); }
  });
  $$('[data-ue]').forEach(btn => btn.onclick = () => {
    const u = users.find(x => x.id === +btn.dataset.ue); if (!u) return;
    modal(`<h3>Modifier l'utilisateur</h3><form id="ef"><label style="margin-top:0">Nom complet</label><input name="name" required value="${esc(u.name)}"><label>E-mail</label><input type="email" name="email" required value="${esc(u.email)}"><label>Téléphone</label><input name="phone" value="${esc(u.phone || '')}"><div class="grid2"><div><label>Rôle</label><select name="role">${['apprenant', 'formateur', 'admin'].map(r => `<option ${u.role === r ? 'selected' : ''}>${r}</option>`).join('')}</select></div><div><label>Statut</label><select name="status">${['actif', 'en_attente', 'suspendu'].map(st => `<option ${u.status === st ? 'selected' : ''}>${st}</option>`).join('')}</select></div></div><label>Nouveau mot de passe (laisser vide pour ne pas changer)</label><input name="password" minlength="6" placeholder="Optionnel (6 car. min.)"><div id="e"></div><div class="row spread mt"><button type="button" class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn">Enregistrer</button></div></form>`);
    $('#ef').onsubmit = e => { e.preventDefault(); api('/admin/users/' + u.id, { method: 'PUT', body: Object.fromEntries(new FormData(e.target)) }).then(() => { closeModal(); toast('Utilisateur mis à jour', 'ok'); route(); }).catch(x => err($('#e'), x.message)); };
  });
  $$('[data-udel]').forEach(btn => btn.onclick = async () => {
    if (!confirm('Supprimer définitivement ce compte utilisateur ?')) return;
    try { await api('/admin/users/' + btn.dataset.udel, { method: 'DELETE' }); toast('Utilisateur supprimé', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });
  $('#nu').onclick = () => {
    modal(`<h3>Nouvel utilisateur</h3><form id="nf"><label style="margin-top:0">Nom complet</label><input name="name" required><label>E-mail</label><input type="email" name="email" required><label>Téléphone</label><input name="phone"><label>Mot de passe provisoire</label><input name="password" required minlength="6"><label>Rôle</label><select name="role"><option>apprenant</option><option>formateur</option><option>admin</option></select><div id="e"></div><div class="row spread mt"><button type="button" class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn">Créer</button></div></form>`);
    $('#nf').onsubmit = e => { e.preventDefault(); api('/admin/users', { method: 'POST', body: Object.fromEntries(new FormData(e.target)) }).then(() => { closeModal(); toast('Utilisateur créé', 'ok'); route(); }).catch(x => err($('#e'), x.message)); };
  };
});

on(/^\/admin\/categories$/, async () => {
  if (!need('admin')) return;
  const [cfg, { b }] = await Promise.all([api('/config'), adminBadges()]);
  S.cfg.categories = cfg.categories;
  dashLayout('admin', 'categories', `<h1>Catégories</h1>
    <div class="card pad mb"><form class="row" id="cf"><select name="icon" style="width:170px">${ICON_CHOICES.map(([k, t]) => `<option value="${k}">${t}</option>`).join('')}</select><input name="name" placeholder="Nom de la nouvelle catégorie" required style="flex:1;min-width:200px"><button class="btn">Ajouter</button></form></div>
    <div class="card tablewrap"><table><tr><th></th><th>Nom</th><th>Formations</th><th></th></tr>${cfg.categories.map(c => `<tr><td><span class="ill" style="width:42px;height:42px;border-radius:12px;background:var(--mint);color:var(--green);display:flex;align-items:center;justify-content:center">${ico(catIcon(c), 22)}</span></td><td><b>${esc(c.name)}</b></td><td>${c.courses}</td><td><div class="row" style="gap:6px"><button class="btn sm ghost" data-e="${c.id}">Renommer</button><button class="btn sm red" data-x="${c.id}">Supprimer</button></div></td></tr>`).join('')}</table></div>`, b);
  $('#cf').onsubmit = e => { e.preventDefault(); api('/admin/categories', { method: 'POST', body: Object.fromEntries(new FormData(e.target)) }).then(() => { toast('Catégorie ajoutée', 'ok'); route(); }).catch(x => toast(x.message, 'err')); };
  $$('[data-e]').forEach(btn => btn.onclick = () => {
    const c = cfg.categories.find(k => k.id === +btn.dataset.e); if (!c) return;
    modal(`<h3>Modifier la catégorie</h3><form id="cef"><label style="margin-top:0">Nom</label><input name="name" value="${esc(c.name)}" required><label>Icône</label><select name="icon">${ICON_CHOICES.map(([k, t]) => `<option value="${k}" ${catIcon(c) === k ? 'selected' : ''}>${t}</option>`).join('')}</select><div class="row spread mt"><button type="button" class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn">Enregistrer</button></div></form>`);
    $('#cef').onsubmit = e => { e.preventDefault(); api('/admin/categories/' + c.id, { method: 'PUT', body: Object.fromEntries(new FormData(e.target)) }).then(() => { closeModal(); toast('Catégorie mise à jour', 'ok'); route(); }).catch(x => toast(x.message, 'err')); };
  });
  $$('[data-x]').forEach(btn => btn.onclick = () => { if (confirm('Supprimer cette catégorie ?')) api('/admin/categories/' + btn.dataset.x, { method: 'DELETE' }).then(() => route()).catch(x => toast(x.message, 'err')); });
});

on(/^\/admin\/reversements$/, async () => {
  if (!need('admin')) return;
  const [d, { b }] = await Promise.all([api('/admin/payouts'), adminBadges()]);
  dashLayout('admin', 'reversements', `<div class="row spread mb"><h1 style="margin:0">Reversements aux formateurs</h1><button class="btn ghost sm" id="csv-rev">Exporter CSV</button></div><p class="muted">Payez les formateurs par Mobile Money, puis enregistrez le reversement ici pour mettre à jour leur solde.</p>
    ${d.instructors.length ? `<div class="card tablewrap"><table><tr><th>Formateur</th><th>Contact</th><th>Part gagnée</th><th>Déjà reversé</th><th>Solde dû</th><th></th></tr>${d.instructors.map(i => `<tr><td><b>${esc(i.name)}</b></td><td class="small">${esc(i.phone || i.email)}</td><td>${num(i.net)} FCFA</td><td>${num(i.paid)} FCFA</td><td><b>${num(i.balance)} FCFA</b></td><td>${i.balance > 0 ? `<button class="btn sm" data-r="${i.id}:${i.balance}">Enregistrer un reversement</button>` : ''}</td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucun formateur pour le moment.</div>'}
    <h2 class="mt2">Historique</h2>${d.history.length ? `<div class="card tablewrap"><table><tr><th>Date</th><th>Formateur</th><th>Montant</th><th>Note</th><th></th></tr>${d.history.map(h => `<tr><td>${fdate(h.created_at)}</td><td>${esc(h.name)}</td><td>${num(h.amount)} FCFA</td><td>${esc(h.note)}</td><td>${h.id ? `<button class="btn sm red" data-rdel="${h.id}">Supprimer</button>` : ''}</td></tr>`).join('')}</table></div>` : '<p class="muted">Aucun reversement enregistré.</p>'}`, b);
  $$('[data-rdel]').forEach(btn => btn.onclick = async () => {
    if (!confirm('Supprimer cette ligne de reversement ?')) return;
    try { await api('/admin/payouts/' + btn.dataset.rdel, { method: 'DELETE' }); toast('Reversement supprimé', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });
  const _cr = $('#csv-rev');
  if (_cr) _cr.onclick = () => downloadCSV('reversements-savoir-faso.csv', ['Date', 'Formateur', 'Montant FCFA', 'Note'], (d.history || []).map(h => [fdate(h.created_at), h.name, h.amount || 0, h.note || '']));
  $$('[data-r]').forEach(btn => btn.onclick = () => {
    const [id, bal] = btn.dataset.r.split(':');
    modal(`<h3>Enregistrer un reversement</h3><form id="rf"><label style="margin-top:0">Montant (FCFA)</label><input type="number" name="amount" min="1" max="${bal}" value="${bal}" required><label>Note (référence du transfert)</label><input name="note"><div id="e"></div><div class="row spread mt"><button type="button" class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn">Enregistrer</button></div></form>`);
    $('#rf').onsubmit = e => { e.preventDefault(); api('/admin/payouts', { method: 'POST', body: { ...Object.fromEntries(new FormData(e.target)), instructor_id: +id } }).then(() => { closeModal(); toast('Reversement enregistré', 'ok'); route(); }).catch(x => err($('#e'), x.message)); };
  });
});

on(/^\/admin\/parametres$/, async () => {
  if (!need('admin')) return;
  const [{ settings: s }, { b }] = await Promise.all([api('/admin/settings'), adminBadges()]);
  dashLayout('admin', 'parametres', `<h1>Paramètres</h1><form class="card pad" id="f">
    <h3>Général</h3><div class="grid2"><div><label style="margin-top:0">Nom de la plateforme</label><input name="platform_name" value="${esc(s.platform_name)}"></div><div><label style="margin-top:0">Commission de la plateforme (%)</label><input type="number" name="commission_pct" min="0" max="90" value="${esc(s.commission_pct)}"></div>
    <div><label>E-mail de contact</label><input name="contact_email" value="${esc(s.contact_email)}"></div><div><label>Téléphone de contact</label><input name="contact_phone" value="${esc(s.contact_phone)}"></div></div>
    <h3 class="mt2">Fonctionnement</h3>
    <label class="row"><input type="checkbox" name="mode_test" ${s.mode_test === '1' ? 'checked' : ''}> <span><b>Mode test</b> — valider automatiquement les inscriptions payantes (aucun vrai paiement)</span></label>
    <label class="row"><input type="checkbox" name="moderation" ${s.moderation === '1' ? 'checked' : ''}> <span><b>Modération</b> — vérifier chaque formation avant publication</span></label>
    <label class="row"><input type="checkbox" name="maintenance_mode" ${s.maintenance_mode === '1' ? 'checked' : ''}> <span><b>Mode maintenance</b> — masquer le site aux visiteurs et apprenants (seul l'admin garde l'accès)</span></label>
    <label>Message affiché en maintenance</label><input name="maintenance_message" value="${esc(s.maintenance_message || '')}" placeholder="Ex. : Nous revenons très vite !">
    <label>Durée du badge « Nouveau » sur les formations (jours)</label><input type="number" name="new_badge_days" min="0" max="365" value="${esc(s.new_badge_days || '14')}" style="max-width:160px"><div class="hint">0 pour désactiver le badge Nouveau.</div>
    <label>Taille maximale des vidéos (Mo)</label><input type="number" name="max_video_mb" min="1" max="5000" value="${esc(s.max_video_mb)}" style="max-width:160px">
    <h3 class="mt2">Numéros de réception des paiements</h3><p class="muted small">Affichés aux apprenants quand le mode test est désactivé.</p>
    <div class="grid2"><div><label>Orange Money</label><input name="pay_orange" value="${esc(s.pay_orange)}" placeholder="+226 …"></div><div><label>Moov Money</label><input name="pay_moov" value="${esc(s.pay_moov)}"></div><div><label>Wave</label><input name="pay_wave" value="${esc(s.pay_wave)}" placeholder="+226 …"></div></div>
    <div id="e"></div><button class="btn lg mt">Enregistrer</button></form>`, b);
  $('#f').onsubmit = e => {
    e.preventDefault(); const f = e.target, body = {};
    for (const [k, v] of new FormData(f)) body[k] = v;
    body.mode_test = f.mode_test.checked ? '1' : '0'; body.moderation = f.moderation.checked ? '1' : '0'; body.maintenance_mode = f.maintenance_mode.checked ? '1' : '0';
    busy($('button.lg', f), async () => { try { await api('/admin/settings', { method: 'PUT', body: { settings: body } }); S.cfg = await api('/config'); renderNav(); renderFoot(); toast('Paramètres enregistrés', 'ok'); } catch (x) { err($('#e'), x.message); } });
  };
});

/* === BATCH 8 ADMIN CRUD UI === */
on(/^\/admin\/avis$/, async () => {
  if (!need('admin')) return;
  const [{ reviews }, { b }] = await Promise.all([api('/admin/reviews'), adminBadges()]);
  dashLayout('admin', 'avis', `<h1>Modération des avis</h1>
    <p class="muted">Supprimez les avis de test, doublons ou contenus inappropriés.</p>
    ${reviews.length ? `<div class="card tablewrap"><table><tr><th>Date</th><th>Formation</th><th>Apprenant</th><th>Note</th><th>Commentaire</th><th></th></tr>${reviews.map(r => `<tr><td class="small">${fdate(r.created_at)}</td><td><a href="#/cours/${r.course_id}"><b>${esc(r.course_title)}</b></a></td><td>${esc(r.learner)}</td><td>${r.rating} ★</td><td>${esc(r.comment || '')}</td><td><button class="btn sm red" data-delr="${r.user_id}:${r.course_id}">Supprimer</button></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucun avis publié.</div>'}`, b);
  $$('[data-delr]').forEach(btn => btn.onclick = async () => {
    const [uid, cid] = btn.dataset.delr.split(':');
    if (!confirm('Supprimer définitivement cet avis ?')) return;
    try { await api(`/admin/reviews/${uid}/${cid}`, { method: 'DELETE' }); toast('Avis supprimé', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });
});

on(/^\/admin\/certificats$/, async () => {
  if (!need('admin')) return;
  const [{ certificates }, { b }] = await Promise.all([api('/admin/certificates'), adminBadges()]);
  dashLayout('admin', 'certificats', `<h1>Certificats délivrés</h1>
    <p class="muted">Consultez, vérifiez ou révoquez les certificats émis.</p>
    ${certificates.length ? `<div class="card tablewrap"><table><tr><th>Code</th><th>Apprenant</th><th>Formation</th><th>Date</th><th></th></tr>${certificates.map(c => `<tr><td><a href="#/verifier/${encodeURIComponent(c.code)}"><b>${esc(c.code)}</b></a></td><td>${esc(c.learner)}<div class="small muted">${esc(c.email)}</div></td><td><a href="#/cours/${c.course_id}">${esc(c.course_title)}</a></td><td class="small">${fdate(c.created_at)}</td><td><button class="btn sm red" data-delc="${esc(c.code)}">Révoquer</button></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucun certificat délivré.</div>'}`, b);
  $$('[data-delc]').forEach(btn => btn.onclick = async () => {
    const code = btn.dataset.delc;
    if (!confirm(`Révoquer définitivement le certificat ${code} ?`)) return;
    try { await api('/admin/certificates/' + encodeURIComponent(code), { method: 'DELETE' }); toast('Certificat révoqué', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });
});

/* === BATCH 9 STAFF CHAT UI === */
function renderChatThread(msgs) {
  if (!msgs.length) return '<div class="empty">Aucun message pour le moment. Démarrez la conversation.</div>';
  return `<div style="display:flex;flex-direction:column;gap:10px;max-height:420px;overflow-y:auto;padding:4px 2px">${msgs.map(m => {
    const mine = m.sender_id === S.user.id;
    return `<div style="align-self:${mine ? 'flex-end' : 'flex-start'};max-width:85%;background:${mine ? 'var(--forest)' : 'var(--mist)'};color:${mine ? '#fff' : 'var(--ink)'};padding:10px 14px;border-radius:14px;border:1px solid ${mine ? 'var(--forest)' : 'var(--line)'}">
      <div class="row spread" style="gap:10px;font-size:.78rem;opacity:.82;margin-bottom:4px"><span><b>${esc(m.sender_name)}</b> (${m.sender_role === 'admin' ? 'Admin' : 'Formateur'}) · ${fdate(m.created_at)}</span>${m.can_delete ? `<button type="button" data-mdel="${m.id}" style="background:none;border:0;color:inherit;cursor:pointer;font-size:.75rem;text-decoration:underline;padding:0">Suppr.</button>` : ''}</div>
      <div style="white-space:pre-wrap;line-height:1.45">${esc(m.body)}</div></div>`;
  }).join('')}</div>`;
}

on(/^\/formateur\/messages$/, async () => {
  if (!need('formateur', 'admin')) return;
  const d = await api('/staff/messages');
  dashLayout('formateur', 'messages', `<h1>Messages avec l'administration</h1>
    <p class="muted">Échangez directement avec l'équipe (validation de cours, paiements, reversements).</p>
    <div class="card pad mb">${renderChatThread(d.messages || [])}
      <form id="mform" class="row mt" style="gap:8px;flex-wrap:wrap"><input name="body" required maxlength="2000" placeholder="Écrire un message à l'administration…" style="flex:1;min-width:220px"><button class="btn dark">Envoyer</button></form>
    </div>`);
  $('#mform').onsubmit = e => {
    e.preventDefault();
    const body = e.target.body.value.trim();
    busy($('button', e.target), async () => {
      try { await api('/staff/messages', { method: 'POST', body: { body } }); route(); }
      catch (x) { toast(x.message, 'err'); }
    });
  };
  $$('[data-mdel]').forEach(b => b.onclick = async () => {
    if (!confirm('Supprimer ce message ?')) return;
    try { await api('/staff/messages/' + b.dataset.mdel, { method: 'DELETE' }); route(); }
    catch (x) { toast(x.message, 'err'); }
  });
});

on(/^\/admin\/messages$/, async (_, qy) => {
  if (!need('admin')) return;
  const qs = qy.instructor_id ? '?instructor_id=' + encodeURIComponent(qy.instructor_id) : '';
  const [d, { b }] = await Promise.all([api('/staff/messages' + qs), adminBadges()]);
  const threads = d.threads || [];
  const activeId = d.instructor_id || 0;
  dashLayout('admin', 'messages', `<h1>Messages formateurs</h1>
    <p class="muted">Discussion privée directe entre l'administration et chaque formateur.</p>
    ${threads.length ? `<div class="grid2" style="grid-template-columns:280px minmax(0,1fr);align-items:start;gap:16px">
      <div class="card" style="overflow:hidden;max-height:70vh;overflow-y:auto">${threads.map(t => {
        const unread = t.last_sender_role === 'formateur';
        const av = t.avatar ? `<img src="${esc(safeUrl(t.avatar))}" alt="">` : esc((t.name || '?')[0].toUpperCase());
        return `<a href="#/admin/messages?instructor_id=${t.id}" class="msg-thread ${t.id === activeId ? 'active' : ''}">
          <span class="msg-thread-av">${av}${unread ? '<i class="dot-unread" title="Nouveau message"></i>' : ''}</span>
          <span style="flex:1;min-width:0">
            <span class="row spread" style="gap:6px"><b style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(t.name)}</b>${t.count ? `<span class="badge ${unread ? 'gold' : 'gray'}">${t.count}</span>` : ''}</span>
            <span class="small muted" style="display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${unread ? '<b>Formateur :</b> ' : ''}${esc(t.last_body ? t.last_body.slice(0, 52) : 'Aucun message')}</span>
          </span>
        </a>`;
      }).join('')}</div>
      <div class="card pad">${activeId ? `${renderChatThread(d.messages || [])}
        <form id="amform" class="row mt" style="gap:8px;flex-wrap:wrap"><input name="body" required maxlength="2000" placeholder="Répondre au formateur…" style="flex:1;min-width:220px"><button class="btn dark">Envoyer</button></form>` : '<div class="empty">Choisissez un formateur.</div>'}</div>
    </div>` : '<div class="card empty">Aucun formateur inscrit pour le moment.</div>'}`, b);
  const f = $('#amform');
  if (f) f.onsubmit = e => {
    e.preventDefault();
    const body = f.body.value.trim();
    busy($('button', f), async () => {
      try { await api('/staff/messages', { method: 'POST', body: { instructor_id: activeId, body } }); route(); }
      catch (x) { toast(x.message, 'err'); }
    });
  };
  $$('[data-mdel]').forEach(b => b.onclick = async () => {
    if (!confirm('Supprimer ce message ?')) return;
    try { await api('/staff/messages/' + b.dataset.mdel, { method: 'DELETE' }); route(); }
    catch (x) { toast(x.message, 'err'); }
  });
});

/* === BATCH 11 ADMIN ENHANCEMENTS === */
function downloadCSV(filename, headers, rows) {
  const escCsv = v => '"' + String(v ?? '').replace(/"/g, '""').replace(/\r?\n/g, ' ') + '"';
  const lines = [headers.map(escCsv).join(';'), ...rows.map(r => r.map(escCsv).join(';'))];
  const blob = new Blob(['\uFEFF' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function modalPrompt(title, label, initial, onOk, placeholder = '') {
  modal(`<h3>${esc(title)}</h3><form id="mpf"><label style="margin-top:0">${esc(label)}</label><textarea name="val" placeholder="${esc(placeholder)}" required maxlength="300">${esc(initial || '')}</textarea><div class="row spread mt"><button type="button" class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn">Valider</button></div></form>`);
  $('#mpf').onsubmit = e => {
    e.preventDefault();
    const v = e.target.val.value.trim();
    if (!v) return;
    closeModal();
    onOk(v);
  };
}

on(/^\/admin\/discussions$/, async (_, qy) => {
  if (!need('admin')) return;
  const qs = qy.q ? '?q=' + encodeURIComponent(qy.q) : '';
  const [{ discussions }, { b }] = await Promise.all([api('/admin/discussions' + qs), adminBadges()]);
  dashLayout('admin', 'discussions', `<h1>Discussions Q&amp;R</h1>
    <p class="muted">Vue centralisée des dernières questions et réponses dans toutes les formations.</p>
    <form class="row mb" id="df"><input name="q" placeholder="Rechercher un message, auteur ou cours…" value="${esc(qy.q || '')}" style="max-width:320px"><button class="btn ghost">Filtrer</button></form>
    ${discussions.length ? `<div class="card tablewrap"><table><tr><th>Date</th><th>Formation</th><th>Auteur</th><th>Message</th><th></th></tr>${discussions.map(d => `<tr><td class="small">${fdate(d.created_at)}</td><td><a href="#/apprendre/${d.course_id}/discussions"><b>${esc(d.course_title)}</b></a></td><td>${esc(d.author_name)}<div class="small muted">${esc(d.author_role)}</div></td><td style="max-width:360px;white-space:pre-wrap">${d.parent_id ? '<span class="badge gold" style="margin-right:6px">Réponse</span>' : ''}${esc(d.body)}</td><td><button class="btn sm red" data-adel="${d.id}">Supprimer</button></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucune discussion pour le moment.</div>'}`, b);
  $('#df').onsubmit = e => { e.preventDefault(); const v = e.target.q.value.trim(); go('#/admin/discussions' + (v ? '?q=' + encodeURIComponent(v) : '')); };
  $$('[data-adel]').forEach(btn => btn.onclick = () => {
    modal(`<h3>Supprimer ce message ?</h3><p class="muted">Cette action est définitive (et supprime aussi ses réponses éventuelles).</p><div class="row spread mt"><button class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn red" id="okdel">Supprimer</button></div>`);
    $('#okdel').onclick = async () => {
      closeModal();
      try { await api('/discussions/' + btn.dataset.adel, { method: 'DELETE' }); toast('Message supprimé', 'ok'); route(); }
      catch (x) { toast(x.message, 'err'); }
    };
  });
});

/* === BATCH 12 ADMIN PRO UI === */
function areaChartSVG(series, key, label, color, unit = '') {
  const W = 720, H = 200, PL = 46, PR = 14, PT = 16, PB = 28;
  const cw = W - PL - PR, ch = H - PT - PB;
  const vals = (series || []).map(r => Number(r[key] || 0));
  const max = Math.max(1, ...vals);
  const n = Math.max(1, vals.length - 1);
  const x = i => PL + (vals.length === 1 ? cw / 2 : (i / n) * cw);
  const y = v => PT + ch - (v / max) * ch;
  const pts = vals.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`);
  const line = vals.length ? 'M' + pts.join(' L') : '';
  const area = vals.length ? `${line} L${x(vals.length - 1).toFixed(1)},${(PT + ch).toFixed(1)} L${x(0).toFixed(1)},${(PT + ch).toFixed(1)} Z` : '';
  const gid = 'g_' + key + '_' + vals.length;
  const grid = [0, 0.5, 1].map(f => {
    const gy = PT + ch * (1 - f);
    const gv = Math.round(max * f);
    return `<line x1="${PL}" y1="${gy.toFixed(1)}" x2="${W - PR}" y2="${gy.toFixed(1)}" stroke="rgba(10,42,32,.09)" stroke-dasharray="3 3"/><text x="${PL - 6}" y="${(gy + 4).toFixed(1)}" text-anchor="end" font-size="10" fill="#64748b">${num(gv)}</text>`;
  }).join('');
  const step = Math.max(1, Math.ceil((series || []).length / 7));
  const xlabels = (series || []).map((r, i) => (i % step === 0 || i === series.length - 1) ? `<text x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="10" fill="#64748b">${esc((r.d || '').slice(5))}</text>` : '').join('');
  const dots = (series || []).map((r, i) => `<circle cx="${x(i).toFixed(1)}" cy="${y(vals[i]).toFixed(1)}" r="3.4" fill="${color}" stroke="#fff" stroke-width="1.5"><title>${esc(r.d)} : ${num(vals[i])}${unit ? ' ' + unit : ''}</title></circle>`).join('');
  return `<div style="overflow-x:auto"><svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block;min-width:340px" role="img" aria-label="${esc(label)}">
    <defs><linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${color}" stop-opacity=".28"/><stop offset="100%" stop-color="${color}" stop-opacity=".02"/></linearGradient></defs>
    ${grid}${area ? `<path d="${area}" fill="url(#${gid})"/>` : ''}${line ? `<path d="${line}" fill="none" stroke="${color}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>` : ''}${dots}${xlabels}
  </svg></div>`;
}

async function mountAdminProCharts(range = 14) {
  const host = document.getElementById('admin-pro-charts');
  if (!host) return;
  let data;
  try { data = await api('/admin/insights?range=' + range); }
  catch (_) { return; }
  const f = data.funnel || { visitors: 0, course_views: 0, enrollments: 0 };
  const pct = (a, b) => b ? Math.round((100 * a) / b) : 0;
  const meth = data.methods || [];
  const maxM = Math.max(1, ...meth.map(m => Number(m.total || 0)));
  host.innerHTML = `<div class="row spread mb" style="flex-wrap:wrap;gap:8px"><h2 style="margin:0;font-size:1.25rem">Courbes d'activité &amp; conversion</h2>
      <div class="row" style="gap:6px"><button type="button" class="btn sm ${range === 14 ? 'dark' : 'ghost'}" data-rng="14">14 jours</button><button type="button" class="btn sm ${range === 30 ? 'dark' : 'ghost'}" data-rng="30">30 jours</button></div></div>
    <div class="grid2 mb" style="gap:16px">
      <div class="card pad"><h3 style="margin-top:0">Visiteurs uniques</h3>${areaChartSVG(data.series, 'uv', 'Visiteurs uniques', '#0D5C46', 'visiteurs')}</div>
      <div class="card pad"><h3 style="margin-top:0">Pages vues</h3>${areaChartSVG(data.series, 'pv', 'Pages vues', '#2563EB', 'vues')}</div>
      <div class="card pad"><h3 style="margin-top:0">Inscriptions validées</h3>${areaChartSVG(data.series, 'enr', 'Inscriptions validées', '#D97706', 'inscriptions')}</div>
      <div class="card pad"><h3 style="margin-top:0">Chiffre d'affaires (FCFA)</h3>${areaChartSVG(data.series, 'rev', 'Chiffre d affaires', '#15803D', 'FCFA')}</div>
    </div>
    <div class="grid2 mb" style="gap:16px">
      <div class="card pad"><h3 style="margin-top:0">Entonnoir de conversion (30 j)</h3>
        ${[['Visiteurs uniques', f.visitors, 100, '#0D5C46'], ['Fiches cours consultées', f.course_views, pct(f.course_views, f.visitors), '#D97706'], ['Inscriptions validées', f.enrollments, pct(f.enrollments, f.visitors), '#15803D']].map(([lbl, val, p, col]) =>
          `<div style="margin:10px 0"><div class="row spread small"><span><b>${lbl}</b></span><span>${num(val)} (${p} %)</span></div><div style="height:10px;background:var(--mist);border-radius:999px;overflow:hidden;margin-top:4px"><i style="display:block;height:100%;width:${Math.max(val ? 4 : 0, Math.min(100, p))}%;background:${col};border-radius:999px"></i></div></div>`).join('')}
      </div>
      <div class="card pad"><h3 style="margin-top:0">Répartition par moyen de paiement</h3>
        ${meth.length ? meth.map(m => {
          const p = Math.round((100 * Number(m.total || 0)) / maxM);
          const lbl = METHODS[m.method] || m.method;
          return `<div style="margin:10px 0"><div class="row spread small"><span><b>${esc(lbl)}</b> (${m.n} vente(s))</span><span>${num(m.total || 0)} FCFA</span></div><div style="height:10px;background:var(--mist);border-radius:999px;overflow:hidden;margin-top:4px"><i style="display:block;height:100%;width:${Math.max(4, p)}%;background:#C8472B;border-radius:999px"></i></div></div>`;
        }).join('') : '<p class="muted">Aucune vente validée pour le moment.</p>'}
      </div>
    </div>`;
  host.querySelectorAll('[data-rng]').forEach(btn => btn.onclick = () => mountAdminProCharts(+btn.dataset.rng));
}

/* === BATCH 14 LOGS PRO === */
const fdatetime = s => {
  if (!s) return '—';
  const d = new Date(s.replace(' ', 'T') + (s.endsWith('Z') ? '' : 'Z'));
  if (Number.isNaN(d.getTime())) return esc(s);
  return d.toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric' }) + ' à ' + d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
};

const AUDIT_META = {
  connexion: ['Connexion', 'green'],
  paiement_valide: ['Paiement validé', 'green'],
  mot_de_passe_reinitialise: ['Mot de passe changé', 'green'],
  reset_demande: ['Reset demandé', 'gold'],
  reset_lien_admin: ['Lien reset admin', 'gold'],
  paiement_refuse: ['Paiement refusé', 'gold'],
  paiement_annule: ['Paiement annulé', 'red'],
  suppression_paiement_bloquee: ['Suppression bloquée', 'red'],
  session_revoquee: ['Session révoquée', 'red'],
};

const auditBadge = (action, details = '') => {
  const [label, col] = AUDIT_META[action] || [action || 'Action', 'gold'];
  const isErr = String(details || '').includes('ERREUR');
  const cls = isErr ? 'red' : col;
  return `<span class="badge ${cls}">${esc(label)}</span>`;
};

on(/^\/admin\/sessions$/, async (_, qy) => {
  if (!need('admin')) return;
  const tab = qy.tab === 'audit' ? 'audit' : 'sessions';
  let url = '/admin/sessions';
  if (tab === 'audit') {
    const pq = new URLSearchParams();
    if (qy.action) pq.set('action', qy.action);
    if (qy.q) pq.set('q', qy.q);
    if (qy.days) pq.set('days', qy.days);
    url = '/admin/audit' + (pq.toString() ? '?' + pq : '');
  }
  const [d, { b }] = await Promise.all([api(url), adminBadges()]);
  let body = '';
  if (tab === 'audit') {
    const k = d.kpis || { logins_today: 0, finance_count: 0, alerts_count: 0 };
    const acts = d.actions || [];
    const logs = d.logs || [];
    body = `<div class="kpis mb">${kpi(k.logins_today, "Connexions aujourd'hui")}${kpi(k.finance_count, 'Actions financières', 'gold')}${kpi(k.alerts_count, 'Alertes / erreurs')}</div>
      <form class="row mb" id="af" style="gap:8px;flex-wrap:wrap">
        <input name="q" placeholder="Nom, motif, IP, ID…" value="${esc(qy.q || '')}" style="max-width:230px">
        <select name="action" style="max-width:210px"><option value="">Toutes les actions</option>${acts.map(a => `<option value="${esc(a)}" ${qy.action === a ? 'selected' : ''}>${esc((AUDIT_META[a] && AUDIT_META[a][0]) || a)}</option>`).join('')}</select>
        <select name="days" style="max-width:150px">${[['', 'Tout'], ['1', "Aujourd'hui"], ['7', '7 jours'], ['30', '30 jours']].map(([v, l]) => `<option value="${v}" ${(qy.days || '') === v ? 'selected' : ''}>${l}</option>`).join('')}</select>
        <button class="btn sm">Filtrer</button>
        <button type="button" class="btn sm ghost" id="csv-audit">Exporter CSV</button>
      </form>
      ${logs.length ? `<div class="card tablewrap"><table><tr><th>Date &amp; heure</th><th>Acteur</th><th>Action</th><th>Résumé</th><th>IP / Appareil</th><th></th></tr>${logs.map((l, idx) => `<tr><td class="small" style="white-space:nowrap">${fdatetime(l.created_at)}</td><td><b>${esc(l.actor_name || 'Système')}</b></td><td>${auditBadge(l.action, l.details)}</td><td class="small" style="max-width:340px">${esc(l.details)}${l.target_id ? ` <span class="muted">(#${esc(l.target_id)})</span>` : ''}</td><td class="small muted">${esc(l.ip_mask || '—')}<br>${esc(l.ua_short || '—')}</td><td><button class="btn sm ghost" data-ldet="${idx}">Détails</button></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucune entrée ne correspond à ces filtres.</div>'}`;
  } else {
    const sess = d.sessions || [];
    body = sess.length ? `<div class="card tablewrap"><table><tr><th>Membre</th><th>Rôle</th><th>Appareil / IP</th><th>Connecté le</th><th></th></tr>${sess.map(s => `<tr><td><b>${esc(s.name)}</b><div class="small muted">${esc(s.email)}</div></td><td>${esc(s.role)}</td><td class="small">${esc(s.ua_short)}<div class="muted">${esc(s.ip_mask || '—')}</div></td><td class="small" style="white-space:nowrap">${s.created_at ? fdatetime(s.created_at) : 'Session existante'}</td><td><button class="btn sm red" data-rev="${esc(s.tid)}">Déconnecter</button></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucune session active.</div>';
  }
  dashLayout('admin', 'sessions', `<h1>Sessions &amp; journal d'audit</h1>
    <p class="muted">Surveillez les connexions des membres, forcez la déconnexion d'un compte et explorez l'historique détaillé des actions sensibles.</p>
    <div class="row mb" style="gap:8px"><a class="btn sm ${tab === 'sessions' ? '' : 'ghost'}" href="#/admin/sessions">Sessions actives</a><a class="btn sm ${tab === 'audit' ? '' : 'ghost'}" href="#/admin/sessions?tab=audit">Journal d'audit</a></div>
    ${body}`, b);

  if (tab === 'audit') {
    const logs = d.logs || [];
    const af = $('#af');
    if (af) af.onsubmit = e => {
      e.preventDefault();
      const pp = new URLSearchParams(); pp.set('tab', 'audit');
      for (const [k, v] of new FormData(af)) if (v && String(v).trim()) pp.set(k, String(v).trim());
      go('#/admin/sessions?' + pp.toString());
    };
    const ca = $('#csv-audit');
    if (ca) ca.onclick = () => downloadCSV('journal-audit-savoir-faso.csv', ['Date et heure', 'Acteur', 'Action', 'Cible', 'ID cible', 'Details', 'IP masquee', 'Appareil'], logs.map(l => [fdatetime(l.created_at), l.actor_name || 'Système', (AUDIT_META[l.action] && AUDIT_META[l.action][0]) || l.action, l.target_type || '', l.target_id || '', l.details || '', l.ip_mask || '', l.ua_short || '']));
    $$('[data-ldet]').forEach(btn => btn.onclick = () => {
      const l = logs[+btn.dataset.ldet]; if (!l) return;
      modal(`<h3>Détail de l'événement #${l.id}</h3>
        <div class="small" style="line-height:1.7">
          <p><b>Action :</b> ${auditBadge(l.action, l.details)} <span class="muted">(${esc(l.action)})</span></p>
          <p><b>Date &amp; heure :</b> ${fdatetime(l.created_at)}</p>
          <p><b>Acteur :</b> ${esc(l.actor_name || 'Système')} ${l.actor_id ? `<span class="muted">(ID #${l.actor_id})</span>` : ''}</p>
          <p><b>Cible :</b> ${esc(l.target_type || '—')} ${l.target_id ? `#${esc(l.target_id)}` : ''}</p>
          <p><b>Détails :</b><br>${esc(l.details || '—')}</p>
          <p><b>IP masquée :</b> ${esc(l.ip_mask || '—')} &nbsp;·&nbsp; <b>Appareil :</b> ${esc(l.ua_short || '—')}</p>
        </div>
        <div class="right mt"><button class="btn ghost" onclick="closeModal()">Fermer</button></div>`);
    });
  } else {
    $$('[data-rev]').forEach(btn => btn.onclick = () => {
      modal(`<h3>Déconnecter cette session ?</h3><p class="muted">L'utilisateur devra se reconnecter immédiatement.</p><div class="row spread mt"><button class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn red" id="okrev">Déconnecter</button></div>`);
      $('#okrev').onclick = async () => {
        closeModal();
        try { await api('/admin/sessions/revoke', { method: 'POST', body: { tid: btn.dataset.rev } }); toast('Session déconnectée', 'ok'); route(); }
        catch (x) { toast(x.message, 'err'); }
      };
    });
  }
});

// Hook automatique de montage des courbes SVG sur #/admin après le rendu de route()
(function() {
  const _origHash = () => {
    if (location.hash === '#/admin' || location.hash === '#/admin/') {
      setTimeout(() => {
        const main = document.querySelector('.dash main') || document.querySelector('.dash > div:last-child');
        if (main && !document.getElementById('admin-pro-charts')) {
          const box = document.createElement('section');
          box.id = 'admin-pro-charts';
          box.style.margin = '20px 0';
          const firstChart = main.querySelector('.chartbox');
          if (firstChart) main.insertBefore(box, firstChart);
          else main.appendChild(box);
          mountAdminProCharts(14);
        }
      }, 180);
    }
  };
  window.addEventListener('hashchange', _origHash);
  window.addEventListener('load', () => setTimeout(_origHash, 400));
  const _obs = new MutationObserver(() => {
    if ((location.hash === '#/admin' || location.hash === '#/admin/') && !document.getElementById('admin-pro-charts')) {
      const main = document.querySelector('.dash main') || document.querySelector('.dash > div:last-child');
      if (main && main.querySelector('.kpis')) {
        const box = document.createElement('section');
        box.id = 'admin-pro-charts';
        box.style.margin = '20px 0';
        const firstChart = main.querySelector('.chartbox');
        if (firstChart) main.insertBefore(box, firstChart);
        else main.appendChild(box);
        mountAdminProCharts(14);
      }
    }
  });
  _obs.observe(document.documentElement, { childList: true, subtree: true });
})();

/* === BATCH 18 ADMIN CANDIDATURES FORMATEUR === */
on(/^\/admin\/candidatures$/, async () => {
  if (!need('admin')) return;
  const [d, { b }] = await Promise.all([api('/admin/instructor-applications'), adminBadges()]);
  const list = d.applications || [];
  dashLayout('admin', 'candidatures', `<h1 style="margin:0 0 12px">Candidatures formateur</h1>
    ${list.length ? `<div class="card tablewrap"><table><tr><th>Candidat</th><th>Spécialité & Projet</th><th>Statut</th><th>Date</th><th>Actions</th></tr>
      ${list.map(a => `<tr>
        <td><b>${esc(a.name)}</b><div class="small muted">${esc(a.email)}${a.phone ? ' · ' + esc(a.phone) : ''}</div>${a.portfolio_url ? `<a class="small" target="_blank" rel="noopener noreferrer" href="${esc(safeUrl(a.portfolio_url))}">Voir portfolio</a>` : ''}</td>
        <td><b>${esc(a.specialty)}</b> (${a.experience_years || 0} an(s))<div class="small"><b>Cours :</b> ${esc(a.course_idea)}</div><div class="small muted">${esc(a.motivation)}</div></td>
        <td><span class="badge ${a.status === 'approuve' ? 'green' : a.status === 'refuse' ? 'red' : 'gold'}">${esc(a.status)}</span></td>
        <td class="small muted">${fdate(a.created_at)}</td>
        <td>${a.status === 'en_attente' ? `<div class="row" style="gap:6px"><button class="btn sm" data-ia="approuver:${a.id}">Approuver</button><button class="btn sm red" data-ia="refuser:${a.id}">Refuser</button></div>` : `<span class="small muted">${esc(a.admin_note || 'Traité')}</span>`}</td>
      </tr>`).join('')}</table></div>` : '<div class="card empty">Aucune candidature pour le moment.</div>'}`, b);
  $$('[data-ia]').forEach(btn => btn.onclick = async () => {
    const [action, id] = btn.dataset.ia.split(':');
    const ok = confirm(action === 'approuver' ? 'Approuver cette candidature ? Si le compte existe, il passera automatiquement en rôle formateur.' : 'Refuser cette candidature ?');
    if (!ok) return;
    try {
      const r = await api('/admin/instructor-applications/' + id + '/decide', { method: 'POST', body: { action } });
      toast(r.promoted ? 'Candidature approuvée et compte promu formateur !' : 'Candidature mise à jour.', 'ok');
      route();
    } catch (x) { toast(x.message, 'err'); }
  });
});
