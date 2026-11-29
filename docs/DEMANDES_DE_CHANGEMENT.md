# Demandes de changement du socle (`amen-voix-locale`)

Conformément à la partie B d'`ENVOI_VOIX_LOCALE.md`, aucune de ces modifications n'a été appliquée au socle sans l'accord de Sifu.

---

## 1. Lexique tunisien et mots-clés du domaine pour la transcription vocale (section C1.6)

**Fichiers concernés :**
- `rag/lexique_tunisien.yaml` (`termes` et `marqueurs_tunisiens`)
- `agents/orchestrator/chat.py` (`_DOMAINE`, `_TN_AR`, `_NATURES`)

**Pourquoi :**
Le modèle vocal `oddadmix/Whisperv3-tunisian-codeswitch` transcrit les emprunts français courants en écriture arabe phonétique ou mixte (par exemple « مارشي », « بروسيدور », « ديكونت »). Or, actuellement, `out_of_scope()` dans `agents/orchestrator/chat.py` vérifie `_DOMAINE` avant tout appel LLM : une question vocale contenant « مارشي » sans « صفقة » ni « أشغال » risque d'être rejetée à tort comme hors périmètre.

**Ajouts proposés (~20 termes métier) :**

| Terme transcrit (tunisien / arabe phonétique) | Équivalent français | Équivalent arabe standard | Où l'ajouter |
|---|---|---|---|
| `مارشي` / `المرشي` | marché | الصفقة | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `بروسيدور` / `سمبليفي` / `سامبليفي` | procédure simplifiée | الإجراءات المبسطة | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `دوسي` / `الدوسي` | dossier | الملف | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `كايي دي شارج` / `كاييه دي شارج` | cahier des charges | كراس الشروط | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `ديكونت` / `الديكونت` | décompte | كشف الحساب | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `أوفور` / `أوفر` / `ليزوفر` | offres | العروض | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `تراڤو` / `طرافو` | travaux | الأشغال | `rag/lexique_tunisien.yaml`, `_DOMAINE`, `_NATURES` |
| `فورنيتور` | fournitures | التزود | `rag/lexique_tunisien.yaml`, `_DOMAINE`, `_NATURES` |
| `سيرفيس` | services | الخدمات | `rag/lexique_tunisien.yaml`, `_DOMAINE`, `_NATURES` |
| `إيتود` / `اتود` | études | الدراسات | `rag/lexique_tunisien.yaml`, `_DOMAINE`, `_NATURES` |
| `كوميسيون` | commission | اللجنة | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `كونفوكاسيون` / `كوفوكاسيون` | convocation | استدعاء | `rag/lexique_tunisien.yaml` |
| `بيناليتي` | pénalités de retard | خطايا التأخير | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `أفنان` | avenant | ملحق | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `أبيل دوفر` / `أوبل دوفور` | appel d'offres | طلب عروض | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `أوردر دو سيرفيس` | ordre de service | إذن بالمصلحة | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `ريسيبسيون` | réception | القبول | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `ريغلومون ديفينيتيف` | règlement définitif | الختم النهائي | `rag/lexique_tunisien.yaml` |
| `كوسيون` | caution / garantie | ضمان | `rag/lexique_tunisien.yaml`, `_DOMAINE` |
| `أتريبوسيون` / `أتربيسيون` | attribution | إسناد | `rag/lexique_tunisien.yaml`, `_DOMAINE` |

*(En complément dans `_TN_AR` / `marqueurs_tunisiens` : `بقداش`, `شنيه`, `موش`, `توة` déjà présents en partie.)*

---

## 2. Plafond de taille de requête (512 Ko) pour `POST /api/transcribe` dans `apps/api/main.py`

**Fichier concerné :** `apps/api/main.py`, ligne 60 (`en_tetes_securite`).

**Pourquoi :**
Le middleware limite actuellement le corps des requêtes à `512 * 1024` octets (`512 Ko`), sauf si `request.url.path.startswith("/api/upload")`. Or, un enregistrement WAV 16 kHz mono 16 bits de `30 s` (`STT_MAX_SECONDES=30`) pèse `960 044` octets (`~938 Ko > 512 Ko`), ce qui déclenche une erreur HTTP `413` avant d'atteindre `POST /api/transcribe`.

**Options :**
1. **Sans toucher au socle (appliqué provisoirement sur la branche) :** `apps/api/routes_voix.py` expose à la fois `POST /api/transcribe` (pour les appels courts ≤ 16 s / ≤ 512 Ko et les tests) et `POST /api/upload/voix` (suivant la même convention que `apps/api/fichiers.py` avec `/api/upload/discussion`), utilisé par le navigateur pour les enregistrements jusqu'à `30 s`.
2. **Modification d'une ligne du socle (proposée à Sifu) :** étendre la ligne 60 de `apps/api/main.py` pour autoriser jusqu'à `2 Mo` sur `/api/transcribe` :
   ```python
   elif request.url.path == "/api/transcribe":
       maxi = 2 * 1024 * 1024
   ```
   Si cette ligne est acceptée, l'interface pourra appeler directement `POST /api/transcribe` jusqu'à `30 s`.

---

## 3. Coordination interface web (`apps/api/static/`)

Conformément aux sections C1.4 et C3 d'`ENVOI_VOIX_LOCALE.md`, des ajouts minimes sont préparés dans `apps/api/static/` (`dir="auto"` sur `#saisie`, remplacement conditionnel de `#voixlang` par les 3 boutons `Auto / FR-EN / عربي-تونسي` et capture WAV 16 kHz mono uniquement quand `STT_PROVIDER=local` ; le comportement `navigateur` par défaut et les boutons `FR / ع` restent inchangés). À coordonner avec la personne qui porte le jalon 3 lors de la revue de PR.
