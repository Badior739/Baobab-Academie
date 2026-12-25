#!/usr/bin/env python3
"""Patch chirurgical ImgBB : upload d'images de couverture en arrière-plan via le serveur.
La clé IMGBB_API_KEY reste 100% côté serveur (variable d'environnement Vercel).
Idempotent. Usage : python3 apply_imgbb_upload.py [--dry-run] [--root .]
"""
import argparse
import pathlib


SERVER_MARKER = "# === IMGBB COVER UPLOAD ==="
SERVER_ROUTE = """
# === IMGBB COVER UPLOAD ===
@route("POST", "/api/upload/imgbb", ("formateur", "admin"))
def api_upload_imgbb(ctx):
    import base64
    key = os.environ.get("IMGBB_API_KEY", "").strip()
    if not key:
        bad("IMGBB_API_KEY non configurée sur le serveur.", 400)
    raw_b64 = (ctx.body.get("image") or "").strip()
    if raw_b64.startswith("data:") and "," in raw_b64:
        raw_b64 = raw_b64.split(",", 1)[1].strip()
    if not raw_b64:
        bad("Aucune image reçue.")
    try:
        decoded = base64.b64decode(raw_b64, validate=True)
    except Exception:
        bad("Format d'image base64 invalide.")
    if len(decoded) <= 0 or len(decoded) > 1_450_000:
        bad("Image trop lourde (max 1,4 Mo). Compressez-la en WebP ou JPG.", 413)
    name = re.sub(r"[^a-zA-Z0-9_-]", "_", (ctx.s("name", "cover", 60).rsplit(".", 1)[0] or "cover"))[:40]
    payload = urllib.parse.urlencode({"key": key, "image": raw_b64, "name": name}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.imgbb.com/1/upload",
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError:
        bad("ImgBB a refusé l'envoi de l'image. Vérifiez IMGBB_API_KEY ou le format.", 502)
    except Exception:
        bad("Impossible de joindre ImgBB pour le moment. Réessayez.", 502)
    info = data.get("data") or {}
    url = info.get("url") or info.get("display_url") or ""
    if not data.get("success") or not url:
        bad("ImgBB n'a pas retourné d'URL d'image valide.", 502)
    return {"url": url, "thumb": (info.get("thumb") or {}).get("url", ""), "name": name}
"""


def replace_once_or_note(content, old, new, label, already_marker=None):
    if already_marker and already_marker in content:
        print(f"  [SKIP] {label} (déjà appliqué)")
        return content, False
    if old in content:
        print(f"  [OK]   {label}")
        return content.replace(old, new, 1), True
    print(f"  [WARN] {label} (motif introuvable — vérifie manuellement)")
    return content, False


def patch_server_py(root, dry_run):
    p = root / "server.py"
    src = p.read_text(encoding="utf-8")
    changed = False

    if SERVER_MARKER in src:
        print("  [SKIP] server.py: route /api/upload/imgbb déjà présente")
    else:
        anchor = "# ---------------------------------------------------------------- API : administration"
        if anchor in src:
            src = src.replace(anchor, SERVER_ROUTE + "\n\n" + anchor, 1)
            print("  [OK]   server.py: ajout POST /api/upload/imgbb (clé serveur uniquement)")
            changed = True
        else:
            print("  [WARN] server.py: ancre 'API : administration' introuvable")

    # S'assurer aussi que /api/upload ne renvoie plus HTTP 500 sur Vercel si appelé par erreur
    old_up = (
        '    if ctx.query.get("size"):\n'
        '        return {"directUpload": False}\n'
        '    length = int(ctx.h.headers.get("Content-Length") or 0)'
    )
    new_up = (
        '    if os.environ.get("VERCEL") == "1":\n'
        '        bad("Téléversement direct désactivé sur cet hébergement. Choisissez une couleur ou collez un lien d\'image (https://… ou /covers/…).", 400)\n'
        '    if ctx.query.get("size"):\n'
        '        return {"directUpload": False}\n'
        '    os.makedirs(UPLOADS, exist_ok=True)\n'
        '    length = int(ctx.h.headers.get("Content-Length") or 0)'
    )
    src, c = replace_once_or_note(
        src,
        old_up,
        new_up,
        "server.py: garde-fou HTTP 400 sur /api/upload (Vercel)",
        "Téléversement direct désactivé sur cet hébergement",
    )
    changed = changed or c

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


def patch_dash_js(root, dry_run):
    p = root / "public" / "dash.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    old_onchange = "  $('#img').onchange = async e => { const file = e.target.files[0]; if (!file) return; try { const r = await uploadFile(file, 'image'); f.cover_url.value = r.url; preview(); } catch (x) { toast(x.message, 'err'); } };"
    new_onchange = """  $('#img').onchange = async e => {
    const file = e.target.files[0]; if (!file) return;
    if (!file.type || !file.type.startsWith('image/')) { toast('Choisissez un fichier image (JPG, PNG ou WebP).', 'err'); e.target.value = ''; return; }
    if (file.size > 1_400_000) { toast('Image trop lourde (max 1,4 Mo). Compressez-la en WebP ou JPG.', 'err'); e.target.value = ''; return; }
    toast('Envoi de l\\'image en cours…');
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
  };"""
    src, c = replace_once_or_note(
        src,
        old_onchange,
        new_onchange,
        "dash.js: bouton Téléverser une image branché sur /api/upload/imgbb",
        "/upload/imgbb",
    )
    changed = changed or c

    # Rendre cover_url visible si pas encore fait par le hotfix précédent
    old_input = """    <div class="row"><div id="cv" style="width:200px">${coverHTML(c)}</div><div><label class="btn ghost sm" style="margin:0">Téléverser une image<input type="file" id="img" accept="image/*" style="display:none"></label><div class="hint">Ou choisissez une couleur :</div><div class="swatches" id="sw">${COLORS()}</div></div></div>
    <input type="hidden" name="cover_color" value="${c.cover_color}"><input type="hidden" name="cover_url" value="${esc(c.cover_url)}">"""
    new_input = """    <div class="row"><div id="cv" style="width:200px">${coverHTML(c)}</div><div style="flex:1;min-width:220px"><label style="margin-top:0" class="small muted">Lien d'image (rempli automatiquement après téléversement)</label><input type="text" name="cover_url" value="${esc(c.cover_url)}" placeholder="https://… ou /covers/ma-formation.webp"><div class="row mt" style="gap:8px;flex-wrap:wrap"><label class="btn ghost sm" style="margin:0">Téléverser une image (max 1,4 Mo)<input type="file" id="img" accept="image/*" style="display:none"></label><span class="hint">Ou choisissez une couleur :</span></div><div class="swatches" id="sw">${COLORS()}</div></div></div>
    <input type="hidden" name="cover_color" value="${c.cover_color}">"""
    src, c = replace_once_or_note(
        src,
        old_input,
        new_input,
        "dash.js: champ visible cover_url",
        'name="cover_url" value="${esc(c.cover_url)}" placeholder=',
    )
    changed = changed or c

    old_ev = "  f.category_id.onchange = preview; preview();"
    new_ev = "  f.category_id.onchange = preview; f.cover_url.oninput = preview; preview();"
    src, c = replace_once_or_note(
        src,
        old_ev,
        new_ev,
        "dash.js: aperçu en direct cover_url",
        "f.cover_url.oninput = preview;",
    )
    changed = changed or c

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = pathlib.Path(args.root).resolve()

    print(f"Application ImgBB upload sur {root} (dry_run={args.dry_run})")
    results = [
        patch_server_py(root, args.dry_run),
        patch_dash_js(root, args.dry_run),
    ]
    print(f"Terminé — {sum(results)} fichier(s) modifié(s).")


if __name__ == "__main__":
    main()
