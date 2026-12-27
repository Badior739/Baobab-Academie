'use strict';
/* Espace apprenant : mes formations, lecteur de cours, quiz, certificat, profil */

function uploadFile(file, kind, onProgress) {
  const query = `kind=${kind}&name=${encodeURIComponent(file.name)}`;
  const send = (url, method, body, headers, progress, json = true) => new Promise((resolve, reject) => {
    const x = new XMLHttpRequest();
    x.open(method, url);
    Object.entries(headers || {}).forEach(([name, value]) => x.setRequestHeader(name, value));
    x.upload.onprogress = e => { if (e.lengthComputable && progress) progress(Math.round(100 * e.loaded / e.total)); };
    x.onload = () => {
      let data = {};
      if (json) { try { data = JSON.parse(x.responseText); } catch (e) { /* */ } }
      x.status >= 200 && x.status < 300 ? resolve(data) : reject(new Error(data.error || 'Échec du téléversement'));
    };
    x.onerror = () => reject(new Error('Connexion perdue pendant l\'envoi'));
    x.send(body);
  });
  return send(`/api/upload?${query}&size=${file.size}`, 'POST', null, { 'X-Requested-With': 'baobab' })
    .then(async init => {
      if (!init.directUpload) {
        return send(`/api/upload?${query}`, 'POST', file, { 'X-Requested-With': 'baobab' }, onProgress);
      }
      await send(init.uploadUrl, 'PUT', file, { 'Content-Type': file.type || 'application/octet-stream' }, onProgress, false);
      return send(`/api/upload?${query}&complete=${encodeURIComponent(init.filename)}`, 'POST', null,
        { 'X-Requested-With': 'baobab' });
    });
}

/* ---------- mes formations ---------- */
on(/^\/mes-formations$/, async () => {
  if (!need()) return;
  const { courses } = await api('/my/enrollments');
  const ok = courses.filter(c => c.enrollment_status === 'valide');
  const other = courses.filter(c => c.enrollment_status !== 'valide');
  const card = (c, i) => `<div class="cc" data-r data-rd="${Math.min(i, 5) * 70}"><a href="#/apprendre/${c.id}" style="display:block;text-decoration:none">${coverHTML(c, { level: false })}</a>
    <div class="cc-body"><span class="cc-cat">${esc(shortCat(c.category_name))}</span><span class="cc-title">${esc(c.title)}</span><span class="cc-meta"><span>${ico('user', 14)}${esc(c.instructor_name)}</span></span>
      <div class="prog mt"><i style="width:${c.progress}%"></i></div><span class="cc-meta"><span>${c.progress} % terminé</span>${c.cert ? `<span style="color:var(--green);font-weight:700">${ico('award', 14)}Certifié</span>` : ''}</span>
      <div class="row mt"><a class="btn sm grow" href="#/apprendre/${c.id}">${c.progress ? 'Continuer' : 'Commencer'}</a>${c.cert ? `<a class="btn sm ghost" href="#/certificat/${c.cert.code}">Certificat</a>` : ''}</div></div></div>`;
  view(`<section class="banner" style="padding-bottom:40px"><div class="wrap"><style>.banner::before{${patBG('stripes', 0, 64)}}</style>
      <h1>Mes formations</h1><p>${ok.length ? `Bonjour ${esc(S.user.name.split(' ')[0])}, reprenez là où vous vous êtes arrêté.` : 'Votre parcours d\'apprentissage commence ici.'}</p></div></section>
    <div class="wrap sec tight" style="min-height:50vh">
    ${ok.length ? `<div class="courses">${ok.map(card).join('')}</div>` : `<div class="card">${emptyBox('book', 'Aucune formation pour le moment', 'Choisissez un métier à apprendre dans le catalogue.', '<a class="btn mt" href="#/catalogue">Voir les formations</a>')}</div>`}
    ${other.length ? `<h2 class="mt2" style="font-size:1.4rem">Paiements en cours</h2><div class="card tablewrap"><table><tr><th>Formation</th><th>Montant</th><th>Moyen</th><th>Statut</th></tr>
      ${other.map(c => `<tr><td><a href="#/cours/${c.id}"><b>${esc(c.title)}</b></a></td><td>${fcfa(c.paid)}</td><td>${esc(METHODS[c.method] || c.method)}</td><td>${c.enrollment_status === 'en_attente' ? '<span class="badge gold">En attente de validation</span>' : '<span class="badge red">Refusé</span>'}</td></tr>`).join('')}</table></div>` : ''}
  </div>`, { dark: true });
});

/* ---------- lecteur de cours ---------- */
on(/^\/apprendre\/(\d+)(?:\/(\w+))?$/, async ([id, which]) => {
  if (!need()) return;
  const c = await api('/learn/' + id);
  c._lessons = c.sections.flatMap(s => s.lessons);
  drawPlayer(c, which);
});

const lessonIco = t => t === 'video' ? 'video' : t === 'document' ? 'file' : 'book';
function drawPlayer(c, which) {
  const done = new Set(c.progress.done), all = c._lessons;
  let cur = null;
  if (which && /^\d+$/.test(which)) cur = all.find(l => l.id === +which);
  if (!cur && !which) cur = all.find(l => !done.has(l.id)) || all[0];
  const mode = which === 'quiz' ? 'quiz' : which === 'fin' ? 'fin' : which === 'discussions' ? 'discussions' : 'lesson';
  const pct = c.progress.total ? Math.round(100 * done.size / c.progress.total) : 0;
  const hr = l => `#/apprendre/${c.id}/${l.id}`;
  const ck = ok => `<span class="ck">${ok ? ico('check', 12) : ''}</span>`;
  const side = `<aside class="p-side"><h4>Contenu de la formation</h4>
    ${c.sections.map(s => `<div class="p-sec">${esc(s.title)}</div>${s.lessons.map(l => `<a class="pl ${done.has(l.id) ? 'done' : ''} ${mode === 'lesson' && cur && cur.id === l.id ? 'cur' : ''}" href="${hr(l)}">${ck(done.has(l.id))}<span style="flex:1">${esc(l.title)}<span class="sm">${ico(lessonIco(l.type))}${l.type === 'video' ? 'Vidéo' : l.type === 'document' ? 'Document' : 'Lecture'}${l.duration ? ', ' + dur(l.duration) : ''}</span></span></a>`).join('')}`).join('')}
    <div style="height:10px"></div>
    ${c.has_quiz ? `<a class="pl ${mode === 'quiz' ? 'cur' : ''}" href="#/apprendre/${c.id}/quiz">${ck(c.cert.quiz_ok)}<span>Quiz final</span></a>` : ''}
    <a class="pl ${mode === 'fin' ? 'cur' : ''}" href="#/apprendre/${c.id}/fin">${ck(c.cert.certificate)}<span>Certificat et avis</span></a>
    <a class="pl ${mode === 'discussions' ? 'cur' : ''}" href="#/apprendre/${c.id}/discussions">${ico('chat', 16)}<span>Discussions / Q&amp;R</span></a></aside>`;
  const head = `<div class="row spread mb" style="gap:12px;flex-wrap:wrap"><div><a class="small tlink" href="#/mes-formations" style="font-weight:600">${ico('left', 14)}Mes formations</a><h2 style="margin:6px 0 0;font-size:1.5rem">${esc(c.title)}</h2></div>
    <div class="row" style="gap:12px;align-items:center;flex-wrap:wrap"><a class="btn sm ${mode === 'discussions' ? 'dark' : 'ghost'}" href="#/apprendre/${c.id}/discussions">${ico('chat', 16)}Discussions / Q&amp;R</a><div style="min-width:180px"><div class="small muted" style="margin-bottom:6px"><b style="color:var(--forest)">${pct} %</b> terminé</div><div class="prog"><i style="width:${pct}%"></i></div></div></div></div>`;
  let main = '';
  if (mode === 'lesson') {
    if (!cur) main = head + emptyBox('book', 'Aucune leçon pour le moment', 'Le formateur n\'a pas encore ajouté de contenu.');
    else {
      const idx = all.indexOf(cur), prev = all[idx - 1], next = all[idx + 1];
      const body = cur.type === 'video' ? videoEmbed(cur.content)
        : cur.type === 'document' ? `<div class="card pad center"><div class="empty" style="padding:20px"><div class="ill">${ico('file', 36)}</div><p>Document à consulter</p>${safeUrl(cur.content) ? `<a class="btn" target="_blank" rel="noopener noreferrer" href="${esc(safeUrl(cur.content))}">Ouvrir le document ${ico('arrow-ur', 16)}</a>` : '<p class="muted">Aucun fichier valide.</p>'}</div></div>`
          : `<div class="lesson-text">${md(cur.content || 'Contenu à venir.')}</div>`;
      main = `${head}<h3 style="font-size:1.35rem">${esc(cur.title)}</h3>${body}
      <div class="row spread mt2">
        <div>${prev ? `<a class="btn ghost" href="${hr(prev)}">${ico('left', 16)}Précédent</a>` : ''}</div>
        <div class="row"><button class="btn ${done.has(cur.id) ? 'ghost' : 'dark'}" id="done">${done.has(cur.id) ? ico('check', 16) + 'Terminé' : 'Marquer comme terminé'}</button>
        <button class="btn gold" id="next">${next ? 'Leçon suivante' : (c.has_quiz ? 'Passer au quiz' : 'Terminer')}${ico('arrow', 16)}</button></div></div>`;
    }
  } else if (mode === 'quiz') main = head + '<div id="quizbox"><div class="loading"><span class="spin"></span></div></div>';
  else if (mode === 'discussions') main = head + '<div id="discbox"><div class="loading"><span class="spin"></span></div></div>';
  else {
    const ce = c.cert, li = (ok, t) => `<li style="display:flex;gap:10px;align-items:center;margin:8px 0"><span style="color:${ok ? 'var(--green)' : '#b9c3bc'}">${ico(ok ? 'check' : 'clock', 20)}</span>${t}</li>`;
    main = head + `<div class="card pad mb"><h3 style="display:flex;gap:10px;align-items:center">${ico('award', 24)}Votre certificat</h3>
      ${ce.certificate ? `<p>Félicitations, votre certificat est prêt.</p><a class="btn gold" href="#/certificat/${ce.certificate.code}">Voir et imprimer mon certificat</a>`
        : ce.eligible ? '<p>Bravo, vous avez terminé la formation.</p><button class="btn gold" id="mkcert">Obtenir mon certificat</button>'
          : `<p class="muted">Pour obtenir votre certificat :</p><ul style="list-style:none;padding:0;margin:0">${li(ce.complete, `Terminer toutes les leçons (${done.size} sur ${c.progress.total})`)}${c.has_quiz ? li(ce.quiz_ok, `Réussir le quiz final (${ce.quiz_pass} % minimum${ce.quiz_best != null ? ', meilleur score : ' + ce.quiz_best + ' %' : ''})`) : ''}</ul>`}</div>
      ${c.instructor_id === S.user.id ? '' : `<div class="card pad"><h3>Donnez votre avis</h3><form id="rv"><div class="row" id="starpick" style="gap:2px;cursor:pointer">${[1, 2, 3, 4, 5].map(n => `<span data-n="${n}" class="stars" style="padding:2px">${ico('star', 30, (c.my_review?.rating || 0) >= n ? '' : 'off')}</span>`).join('')}</div>
        <input type="hidden" name="rating" value="${c.my_review?.rating || 0}"><label>Votre commentaire</label><textarea name="comment" maxlength="1000" placeholder="Qu'avez-vous pensé de cette formation ?">${esc(c.my_review?.comment || '')}</textarea><div id="e"></div><button class="btn dark mt">Publier mon avis</button></form></div>`}`;
  }
  view(`<div class="player"><div class="p-main">${main}</div>${side}</div>`, { page: 'player' });
  document.body.dataset.hero = '';

  if (mode === 'lesson' && cur) {
    const idx = all.indexOf(cur), next = all[idx + 1];
    const setDone = async v => { const r = await api(`/lessons/${cur.id}/complete`, { method: 'POST', body: { done: v } }); c.progress = r.progress; c.cert = r.cert; };
    $('#done').onclick = e => busy(e.currentTarget, async () => { await setDone(!done.has(cur.id)); drawPlayer(c, String(cur.id)); });
    $('#next').onclick = e => busy(e.currentTarget, async () => { if (!done.has(cur.id)) await setDone(true); if (next) go(hr(next)); else go(`#/apprendre/${c.id}/${c.has_quiz ? 'quiz' : 'fin'}`); });
  }
  if (mode === 'quiz') loadQuiz(c);
  if (mode === 'discussions') loadDiscussions(c);
  if (mode === 'fin') {
    const mk = $('#mkcert');
    if (mk) mk.onclick = e => busy(e.currentTarget, async () => { try { const r = await api(`/courses/${c.id}/certificate`, { method: 'POST', body: {} }); go('#/certificat/' + r.cert.code); } catch (x) { toast(x.message, 'err'); } });
    const rv = $('#rv');
    if (rv) {
      const paint = n => $$('#starpick .i').forEach((s, i) => s.classList.toggle('off', i >= n));
      $$('#starpick span').forEach(s => s.onclick = () => { rv.rating.value = s.dataset.n; paint(+s.dataset.n); });
      rv.onsubmit = e => { e.preventDefault(); if (!+rv.rating.value) return err($('#e'), 'Choisissez une note de 1 à 5 étoiles'); busy($('button', rv), async () => { try { await api(`/courses/${c.id}/reviews`, { method: 'POST', body: Object.fromEntries(new FormData(rv)) }); toast('Merci pour votre avis', 'ok'); err($('#e'), ''); } catch (x) { err($('#e'), x.message); } }); };
    }
  }
}

async function loadQuiz(c) {
  const box = $('#quizbox');
  try {
    const qz = await api(`/courses/${c.id}/quiz`);
    const render = res => {
      box.innerHTML = `<div class="card pad mb"><h3 style="display:flex;gap:10px;align-items:center">${ico('quiz', 24)}Quiz final</h3><p class="muted" style="margin:0">Score minimum pour valider : <b>${qz.pass_score} %</b>${qz.best != null ? `. Votre meilleur score : <b>${Math.max(qz.best, res ? res.score : 0)} %</b>` : ''}</p>
      ${res ? `<div class="${res.passed ? 'ok' : 'err'}">${ico(res.passed ? 'check' : 'info', 20)}<span><b>${res.passed ? 'Réussi.' : 'Pas encore.'}</b> Vous avez obtenu ${res.score} %.${res.passed ? '' : ' Relisez les leçons et réessayez.'}</span></div>` : ''}</div>
      <form id="qf">${qz.questions.map((q, i) => `<div class="quiz-q"><b>${i + 1}. ${esc(q.q)}</b>
        ${q.options.map((o, j) => { const r = res && res.results[i]; const cls = r ? (j === r.answer ? 'good' : (j === +(res.chosen?.[i]) ? 'wrong' : '')) : ''; return `<label class="opt ${cls}"><input type="radio" name="q${i}" value="${j}" ${res && res.chosen && res.chosen[i] === j ? 'checked' : ''} ${res ? 'disabled' : ''}><span>${esc(o)}</span></label>`; }).join('')}
        ${res && res.results[i].explanation ? `<div class="hint mt" style="display:flex;gap:8px">${ico('bulb', 16)}<span>${esc(res.results[i].explanation)}</span></div>` : ''}</div>`).join('')}
        <div id="e"></div>
        ${res ? `<div class="row"><button type="button" class="btn dark" id="retry">Réessayer</button><a class="btn gold" href="#/apprendre/${c.id}/fin">Certificat et avis${ico('arrow', 16)}</a></div>` : '<button class="btn gold lg">Valider mes réponses</button>'}</form>`;
      if (res) { $('#retry').onclick = () => render(null); return; }
      $('#qf').onsubmit = e => {
        e.preventDefault();
        const answers = qz.questions.map((_, i) => { const v = e.target['q' + i]; return v && v.value !== '' && v.value != null ? +v.value : null; });
        if (answers.some(a => a === null)) return err($('#e'), 'Répondez à toutes les questions');
        busy($('button', e.target), async () => {
          try { const r = await api(`/courses/${c.id}/quiz`, { method: 'POST', body: { answers } }); r.chosen = answers; qz.best = Math.max(qz.best ?? 0, r.score); c.cert = r.cert; render(r); scrollTop0(); }
          catch (x) { err($('#e'), x.message); }
        });
      };
    };
    render(null);
  } catch (e) { box.innerHTML = `<div class="err">${esc(e.message)}</div>`; }
}

/* ---------- certificat ---------- */
on(/^\/certificat\/([\w-]+)$/, async ([code]) => {
  const c = await api('/certificates/' + encodeURIComponent(code));
  const isAtt = c.doc_type === 'attestation';
  const docTitle = isAtt ? 'Attestation de suivi' : 'Certificat de réussite';
  const docLead = isAtt ? 'Cette attestation est délivrée à' : 'Ce certificat est décerné à';
  const url = location.origin + '/#/verifier/' + c.code;
  const qrUrl = 'https://api.qrserver.com/v1/create-qr-code/?size=140x140&margin=6&color=0A2A20&data=' + encodeURIComponent(url);
  view(`<div class="cert-wrap"><div class="row spread noprint mb"><a class="tlink" href="#/mes-formations">${ico('left', 16)}Retour</a><button class="btn dark" onclick="window.print()">${ico('print', 18)}Imprimer / Enregistrer en PDF (A4)</button></div>
  <div class="cert cert-pro">
    <div class="cert-frame">
      <div class="cert-top">
        <div class="cert-logo">${LOGO}</div>
        <div class="cert-brand">${esc(S.cfg.settings.platform_name)}</div>
        <div class="cert-sub">${isAtt ? 'Document officiel de suivi' : 'Document officiel de réussite'}</div>
      </div>
      <h1 class="cert-h1">${docTitle}</h1>
      <p class="cert-lead">${docLead}</p>
      <div class="cert-nm">${esc(c.learner)}</div>
      <p class="cert-for">pour avoir suivi avec succès la formation</p>
      <h2 class="cert-course">${esc(c.title)}</h2>
      <p class="cert-meta">Durée : <b>${dur(c.duration)}</b> · Niveau : <b>${LEVELS[c.level] || 'Tous niveaux'}</b> · Délivré le <b>${fdate(c.created_at)}</b></p>
      <div class="cert-bottom">
        <div class="cert-sig"><div><b>${esc(c.instructor)}</b><span>Formateur</span></div><div><b>${esc(S.cfg.settings.platform_name)}</b><span>Direction pédagogique</span></div></div>
        <div class="cert-qr"><img src="${qrUrl}" alt="QR Code de vérification" width="92" height="92"><div><b>${esc(c.code)}</b><span>Scanner pour vérifier</span></div></div>
      </div>
    </div>
  </div></div>`, { page: 'cert' });
  document.body.dataset.hero = '';
});

/* ---------- profil ---------- */
on(/^\/profil$/, async () => {
  if (!need()) return;
  const u = S.user;
  view(`<div class="wrap sec tight narrow"><h1 style="font-size:2rem">Mon profil</h1>
    <form class="card pad" id="f"><div class="row mb"><span class="avatar" id="av" style="width:72px;height:72px;font-size:1.5rem">${u.avatar ? `<img src="${esc(u.avatar)}" alt="">` : esc(u.name[0])}</span>
      ${u.role !== 'apprenant' ? `<div><label style="margin:0" class="btn ghost sm">${ico('upload', 16)}Changer ma photo<input type="file" id="photo" accept="image/*" style="display:none"></label><div class="hint">JPG, PNG, GIF ou WebP, 1,4 Mo maximum</div></div>` : ''}</div>
      <input type="hidden" name="avatar" value="${esc(u.avatar)}">
      <div class="grid2"><div><label>Nom complet</label><input name="name" required value="${esc(u.name)}"></div><div><label>Téléphone</label><input name="phone" value="${esc(u.phone)}"></div></div>
      <label>Adresse e-mail</label><input value="${esc(u.email)}" disabled>
      ${u.role !== 'apprenant' ? `<label>Présentation (affichée sur vos formations)</label><textarea name="bio" maxlength="1500">${esc(u.bio)}</textarea>` : `<input type="hidden" name="bio" value="${esc(u.bio)}">`}
      <h3 class="mt2" style="font-size:1.15rem">Changer de mot de passe</h3><div class="grid2"><div><label>Ancien mot de passe</label><input type="password" name="old_password" autocomplete="current-password"></div><div><label>Nouveau mot de passe</label><input type="password" name="new_password" minlength="6" autocomplete="new-password"></div></div>
      <div id="e"></div><div class="row spread mt" style="gap:10px;flex-wrap:wrap"><button class="btn dark">Enregistrer</button><button type="button" class="btn ghost sm" id="logout-others">Déconnecter mes autres appareils</button></div><p class="small muted mt" style="margin-bottom:0">Session expirant automatiquement après ${u.role === 'admin' ? '45 minutes' : '60 minutes'} d'inactivité.</p></form></div>`);
  const lo = $('#logout-others');
  if (lo) lo.onclick = async () => {
    if (!confirm('Déconnecter tous vos autres appareils et navigateurs ?')) return;
    try { await api('/auth/logout-others', { method: 'POST', body: {} }); toast('Autres appareils déconnectés.', 'ok'); }
    catch (x) { toast(x.message, 'err'); }
  };
  const ph = $('#photo');
  if (ph) ph.onchange = async e => {
    const file = e.target.files[0]; if (!file) return;
    if (file.size > 1.4 * 1024 * 1024) { toast('Image trop lourde (1,4 Mo maximum).', 'err'); return; }
    toast('Envoi de la photo en cours…');
    try {
      const dataUrl = await new Promise((res, rej) => { const fr = new FileReader(); fr.onload = () => res(fr.result); fr.onerror = () => rej(new Error('Lecture du fichier impossible')); fr.readAsDataURL(file); });
      const b64 = String(dataUrl).split(',')[1] || '';
      const r = await api('/upload/imgbb', { method: 'POST', body: { image: b64, name: file.name } });
      $('#f').avatar.value = r.url;
      $('#av').innerHTML = `<img src="${esc(r.url)}" alt="">`;
      toast('Photo téléversée — pensez à cliquer sur Enregistrer.', 'ok');
    } catch (x) { toast(x.message, 'err'); }
  };
  $('#f').onsubmit = e => {
    e.preventDefault();
    busy($('button.btn.dark', e.target), async () => {
      try { const r = await api('/me', { method: 'PUT', body: Object.fromEntries(new FormData(e.target)) }); S.user = r.user; renderNav(); toast('Profil mis à jour', 'ok'); err($('#e'), ''); }
      catch (x) { err($('#e'), x.message); }
    });
  };
});

/* === BATCH 9 DISCUSSIONS UI === */
async function loadDiscussions(c) {
  const box = $('#discbox');
  if (!box) return;
  let dData;
  try { dData = await api(`/courses/${c.id}/discussions`); }
  catch (x) { box.innerHTML = `<div class="card empty">${esc(x.message)}</div>`; return; }
  const badgeRole = m => m.is_instructor ? '<span class="badge gold">Formateur</span>' : (m.author_role === 'admin' ? '<span class="badge green">Équipe</span>' : '');
  const msgHTML = (m, isReply = false) => `<div class="${isReply ? 'mt' : 'card pad mb'}" style="${isReply ? 'margin-left:20px;padding:12px 14px;background:var(--mist);border-radius:12px;border:1px solid var(--line)' : ''}">
    <div class="row spread" style="gap:8px;flex-wrap:wrap"><div class="row" style="gap:8px;flex-wrap:wrap"><b>${esc(m.author_name)}</b>${badgeRole(m)}<span class="muted small">${fdate(m.created_at)}</span></div>${m.can_delete ? `<button class="btn sm ghost" data-ddel="${m.id}">Supprimer</button>` : ''}</div>
    <p style="margin:8px 0 0;white-space:pre-wrap">${esc(m.body)}</p>
    ${!isReply ? `<div class="mt">${(m.replies || []).map(r => msgHTML(r, true)).join('')}</div>
      <form class="row mt" data-rform="${m.id}" style="gap:8px;flex-wrap:wrap"><input name="body" required maxlength="2000" placeholder="Répondre à cette question…" style="flex:1;min-width:200px"><button class="btn sm ghost">Répondre</button></form>` : ''}
  </div>`;
  box.innerHTML = `<div class="card pad mb"><h3>Poser une question</h3>
    <form id="dform"><textarea name="body" required minlength="2" maxlength="2000" placeholder="Posez une question au formateur ou partagez un conseil avec les autres apprenants…"></textarea><div class="mt"><button class="btn dark">Publier la question</button></div></form></div>
    <h3>Fils de discussion (${dData.discussions.length})</h3>
    ${dData.discussions.length ? dData.discussions.map(m => msgHTML(m, false)).join('') : '<div class="card empty">Aucune question pour le moment. Lancez la discussion !</div>'}`;
  $('#dform').onsubmit = e => {
    e.preventDefault();
    const body = e.target.body.value.trim();
    busy($('button', e.target), async () => {
      try { await api(`/courses/${c.id}/discussions`, { method: 'POST', body: { body } }); toast('Question publiée', 'ok'); loadDiscussions(c); }
      catch (x) { toast(x.message, 'err'); }
    });
  };
  $$('[data-rform]', box).forEach(f => f.onsubmit = e => {
    e.preventDefault();
    const body = f.body.value.trim();
    busy($('button', f), async () => {
      try { await api(`/courses/${c.id}/discussions`, { method: 'POST', body: { parent_id: +f.dataset.rform, body } }); toast('Réponse publiée', 'ok'); loadDiscussions(c); }
      catch (x) { toast(x.message, 'err'); }
    });
  });
  $$('[data-ddel]', box).forEach(b => b.onclick = async () => {
    if (!confirm('Supprimer ce message ?')) return;
    try { await api('/discussions/' + b.dataset.ddel, { method: 'DELETE' }); toast('Message supprimé', 'ok'); loadDiscussions(c); }
    catch (x) { toast(x.message, 'err'); }
  });
}
