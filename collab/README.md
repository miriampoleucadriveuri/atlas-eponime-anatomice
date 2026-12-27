# Atlasul eponimelor · versiune colaborativă

Aplicație Flask + SQLite, cu 249 fișe inițiale (9 verificate, 240 extrase automat și încă de verificat). Nu este încă un inventar complet al celor trei cărți. Volumul scanat necesită OCR și revizie.

## Ce face
- Vizitatorii citesc fără cont.
- Colegii creează profil introducând **doar numele**. Primesc avatar cu inițiala și sunt inițial **cititori**.
- Administratorul Miriam își setează nume + parolă la prima pornire, cu un **cod de instalare** secret, configurat pe server.
- Doar administratorul acordă/retrage drepturi de editor. Editorii pot crea și modifica fișe și încărca imagini. Doar administratorul șterge fișe.
- Istoric cu autorul și schimbările textuale, listă de utilizatori și export JSON.

## Publicare pe un server cu Docker
1. Creează un serviciu web Docker pe o platformă care acceptă **stocare persistentă** (de exemplu un VPS cu Docker sau Render cu persistent disk). **Netlify static nu este suficient** pentru această versiune.
2. Configurează variabilele de mediu:
   - `SECRET_KEY`: șir lung aleatoriu (minimum 32 caractere), stabil între reporniri.
   - `ADMIN_SETUP_TOKEN`: cod secret lung, folosit o singură dată la crearea contului Miriam.
   - `DB_PATH=/data/atlas.db`
   - `UPLOAD_DIR=/data/uploads`
   - `HTTPS=1` când site-ul este accesat prin HTTPS.
3. Montează un volum persistent în `/data` (pentru SQLite și imaginile colegilor).
4. Construiește și pornește containerul, de exemplu:

   `docker build -t atlas-eponime .`

   `docker run -p 8000:8000 -v atlas_data:/data -e DB_PATH=/data/atlas.db -e UPLOAD_DIR=/data/uploads -e SECRET_KEY=SCHIMBA_CU_UN_SECRET_LUNG -e ADMIN_SETUP_TOKEN=SCHIMBA_CU_ALT_SECRET_LUNG atlas-eponime`

5. Deschide adresa site-ului. Apasă **Administrator** → introdu numele Miriam Poleuca, o parolă proprie de cel puțin 10 caractere și codul de instalare.
6. Distribuie colegilor URL-ul public. Ei aleg „Creează profil”, scriu numele și așteaptă aprobarea.

## Limitări importante
- Fără parolă pentru colegi, profilurile sunt legate de sesiunea browserului. Dacă pierd cookie-urile, trebuie să creeze alt profil. Numele nu dovedește identitatea.
- Pe un server fără volum persistent, datele pot dispărea la redeploy. Efectuează backup al volumului, inclusiv `/data/uploads`, nu doar export JSON.
- Versiune pentru un grup mic de încredere. Înainte de expunere publică largă sunt recomandate protecție CSRF, rate limiting pentru login și verificări suplimentare de securitate.
- Nu include fișierele PDF integrale, ci doar fragmente și referințe la surse.
