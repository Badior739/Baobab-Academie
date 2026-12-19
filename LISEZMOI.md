# 🌳 Baobab Académie — plateforme de formation en ligne burkinabè

Une plateforme « type Udemy » : catalogue de formations, espace **apprenant**, espace **formateur** et espace **administrateur**.
Elle fonctionne avec **Python 3 uniquement** (aucune bibliothèque à installer) et une base **SQLite** (un simple fichier).


## Nouveau design (v2)
- Interface entièrement refaite : motifs inspirés du Faso Dan Fani et des façades de Tiébélé, polices Archivo Black + DM Sans (incluses, fonctionne hors ligne), défilement fluide, animations au scroll, section « comment ça marche » épinglée, compteurs, compteurs animés, cartes de formation à motifs par domaine.
- Aucune étape de compilation : tout est dans `public/` (`fx.js` = animations/icônes/motifs, `app.js`, `learn.js`, `dash.js`, `style.css`). Le serveur reste en Python seul.
- Les domaines utilisent une clé d'icône (laptop, scissors, utensils…) modifiable dans Admin > Catégories.
- Nouvelle route publique `/api/home` (statistiques + avis pour l'accueil).
- Une migration vers React/Next.js reste possible plus tard : l'API est déjà séparée du front.

## 1. Installation et lancement (2 minutes)

```bash
unzip baobab-academie.zip
cd baobab-academie
python3 server.py          # ou : ./lancer.sh
```

Ouvrez ensuite **http://localhost:8000** dans le navigateur.
Pour y accéder depuis un téléphone sur le même réseau : `http://ADRESSE-IP-DE-LA-MACHINE:8000`.

Options (variables d'environnement) : `PORT=8000`, `HOST=0.0.0.0`, `BAOBAB_DATA=/chemin/donnees`,
`BAOBAB_SEED_DEMO=1` (activer les comptes et formations de démonstration, désactivés par défaut), `BAOBAB_HTTPS=1` (derrière HTTPS).

## 2. Données de démonstration

Les comptes et formations de démonstration sont désactivés par défaut. Pour les activer lors d'un essai local, lancez
`BAOBAB_SEED_DEMO=1 python3 server.py` ; les mots de passe aléatoires sont affichés une fois lors de la création de la base.
Ne les activez pas sur un déploiement public. Pour créer un administrateur sans les données de démonstration, suivez le §7.

## 3. Ce que fait la plateforme

**Visiteur** : accueil, catalogue avec recherche et filtres (domaine, niveau, prix, tri), page de formation (programme, aperçus gratuits, avis, formateur), vérification publique des certificats.

**Apprenant** : inscription, achat ou inscription gratuite, lecteur de cours (vidéo, texte, document), suivi de progression, quiz final, avis et notes, **certificat imprimable/PDF** avec code de vérification, historique des paiements.

**Formateur** : création de formations, sections et leçons (vidéo YouTube/Vimeo **ou fichier téléversé**, texte, document PDF…), ordre modifiable, aperçus gratuits, quiz, liste des apprenants et de leur progression, revenus et soldes. Les comptes formateurs sont **validés par l'administrateur**, et chaque formation est relue avant publication.

**Administrateur** : tableau de bord (utilisateurs, ventes, commission), validation des formations, des formateurs et des paiements, gestion des utilisateurs (suspension, création), catégories, **reversements aux formateurs**, paramètres (commission, mode test, modération, numéros de paiement).

## 4. Décisions prises (modifiables)

- **Nom / identité** : *Baobab Académie* — le baobab symbolise le savoir qui s'enracine et grandit. Couleurs du drapeau du Burkina : vert, or (jaune) et rouge.
- **Commission** : 20 % pour la plateforme, 80 % pour le formateur (réglable dans Paramètres).
- **Paiement** : **mode test activé par défaut en local** (inscription payante validée tout de suite, aucun vrai argent) pour que vous puissiez tout essayer. Le schéma Supabase de production le désactive. En mode réel, l'apprenant paie par **Orange Money / Moov Money / Coris Money** vers vos numéros, saisit la référence de la transaction, et l'administrateur **valide** dans « Paiements ». Un paiement automatique (API Orange Money, CinetPay, PayDunya…) pourra être branché ensuite.
- **Domaines** : Informatique, Menuiserie, Couture, Cuisine, Agriculture, Entrepreneuriat, Électricité/Mécanique, Coiffure, Cordonnerie, Langues, Marketing digital, Art & Artisanat (modifiables dans Administration → Catégories).
- **Certificat** : délivré quand toutes les leçons sont terminées et le quiz (s'il existe) réussi.

## 5. Mise en ligne sur un serveur (VPS)

1. Copiez le dossier sur le serveur (ex. `/opt/baobab-academie`).
2. Lancez-le comme service : voir `baobab-academie.service` (systemd).
3. Mettez un HTTPS devant : voir `Caddyfile.exemple` (certificat automatique) et utilisez `BAOBAB_HTTPS=1`.
4. **Stockage** : les vidéos téléversées sont dans `data/uploads/`. Sur un petit VPS, préférez des vidéos **YouTube (non répertoriées)** ou Vimeo, et gardez les téléversements pour les PDF et petites vidéos. La taille maximale est réglable (Paramètres).
5. **Sauvegarde** : copiez régulièrement le dossier `data/` (base `baobab.db` + fichiers).

## 6. Déploiement sur Vercel + Aiven + Supabase Storage

1. Créez un service PostgreSQL sur Aiven et copiez son URI de connexion avec SSL.
2. Connectez-vous à la base Aiven et exécutez, dans l’ordre, `aiven/01-tables.sql`, `aiven/02-tables-and-indexes.sql` puis `aiven/03-default-data.sql`. Chaque fichier contient au plus 10 lignes pour respecter la limite de l’éditeur Aiven. Ensemble, ils créent les tables, les catégories et les paramètres de départ ; ils ne créent pas de stockage de fichiers.
3. Dans Vercel, importez le dépôt GitHub `Badior739/Baobab-Academie`. Vercel détecte l'application FastAPI dans `app.py`.
4. Dans les variables d'environnement Vercel (Production et Preview), remplacez **uniquement `DATABASE_URL`** par l'URI PostgreSQL Aiven. Conservez `SUPABASE_URL` et `SUPABASE_SERVICE_ROLE_KEY` de votre projet Supabase : ils servent toujours aux téléversements et aux URL signées des fichiers. Gardez aussi `SUPABASE_STORAGE_BUCKET=baobab-media`, `BAOBAB_HTTPS=1` et `BAOBAB_SEED_DEMO=0`.
5. Autorisez le domaine Vercel de l'application dans les paramètres CORS/API de Supabase Storage pour les téléversements directs. Les fichiers sont envoyés avec des URL signées ; le serveur Vercel ne reçoit pas leur contenu.
6. Déployez. Inscrivez votre compte, puis promouvez-le administrateur avec la requête SQL du §7, exécutée sur Aiven. Le mode test des paiements est désactivé dans le schéma de production ; configurez vos numéros Mobile Money dans l'administration.

`supabase/schema.sql` est destiné à Supabase et ne doit pas être exécuté sur Aiven : il référence notamment `storage.buckets` et active les politiques RLS propres à Supabase. Utilisez les trois fichiers `aiven/` sur Aiven. La création du schéma ne copie pas les données déjà présentes dans Supabase ; leur transfert doit être effectué séparément si vous souhaitez conserver les comptes, cours et inscriptions.

Le dossier local `data/` (base SQLite et téléversements éventuels) est ignoré par Git et **n'est pas transféré** vers Aiven ou Supabase. Les fichiers continueront à être stockés dans Supabase Storage.

## 7. Créer un administrateur sans les comptes de démonstration

```bash
BAOBAB_SEED_DEMO=0 python3 server.py    # première fois : crée seulement les catégories
```
Inscrivez-vous sur le site, puis promouvez votre compte :
```bash
sqlite3 data/baobab.db "UPDATE users SET role='admin', status='actif' WHERE email='vous@exemple.com';"
```
Sur Aiven, exécutez plutôt ceci dans votre client SQL :
```sql
UPDATE users SET role='admin', status='actif' WHERE email='vous@exemple.com';
```

## 8. Sécurité intégrée

Mots de passe hachés (PBKDF2), sessions par cookie HttpOnly, limitation des tentatives de connexion, protection des contenus (une leçon ou une vidéo n'est lisible que par les inscrits), contrôle strict des rôles sur toutes les routes, en-têtes de sécurité, validation des fichiers téléversés.

## 9. Étapes suivantes possibles

Paiement automatique Mobile Money, notifications SMS/e-mail, application mobile (la plateforme est déjà utilisable sur téléphone), forum de questions par leçon, codes promo, formations en direct, multilingue (mooré, dioula…), mode hors-ligne.

## Structure

```
server.py            serveur local + API
app.py               adaptateur FastAPI pour Vercel
supabase/schema.sql  schéma PostgreSQL et bucket Storage
public/              site web (index.html, app.js, learn.js, dash.js, style.css, logo)
data/                données locales SQLite (ignorées par Git)
```
