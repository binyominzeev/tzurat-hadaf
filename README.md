# Cúrat HáDáf – automatikus daf-elrendezésű PDF héber forrásszövegekből

Héber szövegből (pl. szidur) és a hozzá tartozó kommentárokból **curát hádáf** (Vilna-daf jellegű) elrendezésű, többoldalas PDF-et generál: középen a főszöveg, körülötte a kommentárok.

A jelenlegi **pilot**: *Siddur Ashkenaz – Birkot Kriát Smá, első brácha (Yotzer Or)* főszöveggel, három kommentárral:

| Hely az oldalon | Mű | Horgonyzás |
|---|---|---|
| Jobb oszlop | Abudraham | szó/kifejezés szintű (dibur hámatchil-szerű) |
| Bal oszlop | Siddur Rashi | egység szintű, a főszöveg haladásával arányosan folyik |
| Alsó sáv | Máchzor Vitri | szó szintű nusach-variánsok (diff) |

> **Állapot:** a pipeline végig működik a mintaszövegeken (`samples/`). Az **éles Sefaria-letöltés** (`config.live.yaml`) még nem lett kipróbálva. Az első éles futásnál az API-válasz szerkezetén lehet, hogy igazítani kell (lásd: *Hibaelhárítás*).

---

## Gyors kezdés

```bash
pip install -r requirements.txt              # Python 3.10+
# Typst >= 0.12 CLI: https://github.com/typst/typst  (vagy: pip install typst – ez a fallback)

./build.sh config.yaml        # mintaadatokból (samples/), hálózat nélkül
./build.sh                    # éles: Sefaria API (config.live.yaml)
python app.py                 # webes kezelőfelület: http://127.0.0.1:8080
```

Kimenet: `out/page.pdf`, valamint `out/matches.csv` (az illesztések ellenőrző listája).

### PM2 szerver kezelése

Éles telepítéshez vagy hosszú ideig futó szesszióhoz a PM2 process manager ajánlott.

**PM2 indítása:**

```bash
# PM2 globális telepítése (ha még nincs)
npm install -g pm2

# Az alkalmazás indítása PM2-vel
pm2 start app.py --name tzurat-hadaf --interpreter python

# PM2 indítása rendszerinduláskor (opcionális)
pm2 startup
pm2 save
```

**PM2 szerver mentése:**

```bash
# Az aktuális PM2 folyamatok mentése
pm2 save

# A mentett konfigurációk helyreállítása (például rendszerindulás után)
pm2 resurrect

# A mentett konfigurációk listázása
pm2 list
```

**PM2 szerver leállítása és törlése:**

```bash
# Az alkalmazás leállítása
pm2 stop tzurat-hadaf

# Az alkalmazás eltávolítása PM2-ből
pm2 delete tzurat-hadaf

# Az összes folyamat leállítása és törlése
pm2 kill
```

**PM2 naplók és monitoring:**

```bash
# Az alkalmazás naplóinak megjelenítése
pm2 logs tzurat-hadaf

# Valós idejű monitoring
pm2 monit

# Naplók törlése
pm2 flush
```

### Webes kezelőfelület

A NiceGUI felület a főszöveg és a kommentárok Sefaria URL-jének felvételét,
módosítását és törlését, az álló/fekvő tájolás váltását, a lapméret és hasábok,
margók, betűméretek, térközök, alsó hasábok, valamint az illesztési küszöb
beállítását támogatja. A tájolásváltó felcseréli az oldal szélességét és magasságát.
A „Helyi mintaszövegek használata” kapcsolóval a `samples/` tartalma használható
az alapértelmezett forrásokhoz API-hozzáférés nélkül; a kapcsoló kikapcsolásával
a Sefaria URL-ek lépnek érvénybe. A kiválasztás a PDF-generálásra is vonatkozik.
A Sefaria hivatkozás mentésekor a felület lekéri a szöveget. A tördelést
befolyásoló változtatások azonnal láthatók a „HTML · Preview” fülön; ez az
elrendezés közelítése, nem a PDF pontos mása. Az oldalhatárokat a felület
automatikusan újraszámolja, a HTML-oldalak között az „Előző oldal” és
„Következő oldal” gombokkal lehet lapozni. A hosszabb szövegek tördelése időigényes.
Betűméret-változtatáskor a legutóbbi tördelés mérései alapján azonnal becsült
oldalszám jelenik meg; ezt az új tördelés tényleges oldalszáma váltja fel.
A becslés nem garantált pontosságú. Első tördelés előtt, illetve más forrás,
betűtípus vagy oldalgeometria választásakor az új mérésig nem áll rendelkezésre.
A szaggatott keretű helyek között a kommentár címét egérrel át lehet húzni;
foglalt cél esetén a két kommentár helyet cserél. A hasábbeállítások is
frissülnek. A főszöveg vagy egy kommentár fölé mutatva megjelenő +/− gombokkal
a főszöveg, illetve az összes kommentár betűmérete állítható, a beállításokkal
összhangban. A webes tablet-előbeállítás fekvő oldalt és nagy betűket használ,
de továbbra is egymás mellett jeleníti meg a hasábokat. A korábbi, külön
kommentároldalakat használó `tablet_mode` csak a parancssori konfigurációban
marad elérhető; a webes felület a régi beállítást is hasábos módra váltja.
Az előnézetnél a „Teljes ablak” gomb nagyítja ki a nézetet, a
„Visszaállítás” gomb pedig visszavisz a szerkesztőhöz. Széles képernyőn az
előnézet görgetéskor látható marad; ha nem fér ki, a panelen belül görgethető.
A beállítások automatikusan mentődnek. Bejelentkezve a fiókhoz, vendégként
az adott böngészőhöz tartoznak; a „Konfiguráció mentése” külön is használható.
A „Mentés és PDF készítése” ezt a konfigurációt
használja, és az elkészült PDF letölthető a felületről. A „PDF · Rendered”
fül a legutóbb renderelt PDF-et mutatja, amely a beállítások változtatása után
elavulhat; a HTML újratördelése nem írja felül.

### Pocket ID és eszközök közötti szinkronizálás

Belépés nélkül is használható az alkalmazás. Pocket ID-vel belépve a források,
forráskészletek, beállítások, előnézeti nézet és legutóbbi PDF a szerveren,
a fiókhoz mentődnek, és másik eszközön ugyanazzal a fiókkal bejelentkezve
visszatöltődnek. Az egyidejű módosításoknál az utolsó mentés érvényes;
másik eszköz módosításai oldalfrissítéskor töltődnek be. Sem a korábbi
`config.ui.yaml`, sem a vendégadatok nem kerülnek automatikusan a fiókba.

A beállításokhoz másold le az `.env.example` fájlt `.env` néven, majd add meg
a szerver portját és a Pocket ID adatait. A Pocket ID adminfelületén hozz létre
egy OIDC klienst, a visszatérési URL-t pedig pontosan az alkalmazás
kezdőoldalára állítsd (a záró `/` is szükséges):

```bash
cp .env.example .env
chmod 600 .env
# Szerkeszd a .env fájlban a PORT és OIDC_* értékeket.
python app.py
```

Helyi teszteléshez a regisztrált visszatérési URL lehet
`http://127.0.0.1:8080/`; ha más a `PORT`, ezt az URL-ben is módosítani kell.
Az alkalmazás a projektkönyvtárban lévő `.env` fájlt olvassa be; a már
beállított környezeti változók elsőbbséget élveznek. Az alapértelmezett port
`8080`. A `.env` fájlt ne tedd verziókezelésbe.
Hiányzó kliensbeállításoknál a vendégmód működik, de a belépés nem érhető el.
A NiceGUI szerveroldali OIDC Authorization Code + PKCE folyamatot használ,
és ellenőrzi az aláírt ID-token kibocsátóját, célközönségét és nonce-át.
Az OIDC-tokenek nem kerülnek a böngészőbe; a bejelentkezési munkamenet
legfeljebb 30 napos, utána újra be kell lépni.

A szerver a `.data/` könyvtárban tárolja a fiókadatokat, a munkameneteket és
az aláíró kulcsot. A könyvtár legyen tartós és kizárólag a szerver felhasználója
számára hozzáférhető. A munkamenetek helye `NICEGUI_STORAGE_PATH` változóval
felülírható; ilyenkor az ottani adatok védelméről is gondoskodni kell.
Opcionálisan az `.env` fájlban a `STORAGE_SECRET` értékével is megadható egy legalább
32 karakteres, tartós aláíró kulcs. Éles használathoz HTTPS-es reverse proxy
szükséges, amely a WebSocket-kapcsolatokat is továbbítja a `127.0.0.1:PORT`
címre. A frontend és a backend azonos originen fut, külön CORS-beállítás nem kell.

Tanach-főszöveg és versenként szervezett kommentárok esetén a főszöveg és a
kommentárok az eredeti versszámokat mutatják. A kommentárokban a Sefaria által
félkövérrel jelölt kezdőszavak maradnak félkövérek, a kommentárok pedig
bekezdésenkénti sortörés nélkül folynak. A főszövegtartományon kívüli
kommentárversek kimaradnak, erről a generálás figyelmeztet.
Figyelmeztetést ad akkor is, ha a forrás egy kommentárban nem jelöl
félkövér kezdőszót; ilyen esetben azt nem találgatja.

Az új kommentár automatikusan szabad hasábba vagy az alsó sávba kerül, ha van
szabad hely. Az elhelyezetlen forrás nem szerepel a PDF-ben; ezt a felület jelzi,
és szabad hely esetén az „Elhelyezés szabad helyre” gombbal helyezhető el.
A hely az oldalbeállításoknál bármikor módosítható.
A jobb, bal és alsó sáv külön kapcsolható; a kikapcsolás megőrzi a
forrásválasztást, de az adott sávot nem jeleníti meg. A kikapcsolt oldalsó
sáv helyét a megmaradó hasábok foglalják el. Az alsó sáv kikapcsolásakor a
további alsó kommentárok sem jelennek meg, az oldalsó kommentár folytatása
pedig az oldalsó sávban, szükség esetén új oldalon marad. Például a két
oldalsó sáv kikapcsolásával és Rási alsó sávba rendelésével egyszerű Tóra–Rási
elrendezés készíthető. A sávkapcsolók állapota a forráskészlettel együtt mentődik.
A három eredeti szerep mellett az „Új szöveg” ablakban további kommentárok is
felvehetők a „További kommentár · alsó sáv” szereppel. Ezek az alsó sávban,
külön folyamként jelennek meg, és szükség esetén következő oldalon folytatódnak.
Versenként szervezett Tanach-forrásoknál a megfelelő vershez igazodnak; más
főszövegeknél a szövegük a főszöveg haladásával arányosan oszlik el.

A forrásszerkesztőben a mű kiválasztása után a Sefaria szakaszszerkezete alapján
csempéken választható ki a kezdő és a záró fejezet és vers, külön a főszöveghez
és minden kommentárhoz. Összetett mű esetén előbb a műrész vagy könyv is
kiválasztandó a Sefaria indexe alapján (például Chizkuni → Genesis).
Üres szakasz esetén a teljes kiválasztott műrész kerül lekérésre.
Ha a szerkezet nem érhető el vagy nem támogatott, kézi szakaszmegadás használható;
ha az index sem tölthető be, a műválasztást törölve közvetlen Sefaria URL is megadható.

A „Közös tórai szakasz” gombbal a főszöveg és az aktuális készlet összes
kommentárja egyszerre állítható ugyanarra a kezdő és záró versre. A választó
a már kiválasztott tórai könyvön belül működik: kézzel vagy az egyes
hetiszakaszok listájából választható tartomány. Az 54 önálló hetiszakasz
határai a Sefaria tórai indexei alapján helyben szerepelnek; összevont
hetiszakaszhoz a kezdő és záró pont kézzel állítható. Alkalmazás előtt ellenőrzi és
lekéri az összes forrást; hiba esetén egyiket sem módosítja. Ha valamelyik
kommentárhoz nincs szöveg a kiválasztott versekben, ezt külön jelzi.

Az „Oldal és tipográfia” részben egyéni fejlécszöveg és automatikus
fejezetszámozás állítható be, arab számokkal vagy héber betűkkel. Az egyes
oldalak a rajtuk szereplő főszöveg és versenkénti kommentárok fejezeteit
mutatják; a csak kommentárt tartalmazó folytatások is az eredeti vershez
kapcsolódnak. Nem versenként strukturált főszövegnél csak az egyéni szöveg
jelenik meg. A fejléc számára a program külön helyet hagy a felső margó alatt.
A konfigurációban ezek a `layout.header_text` és `layout.header_chapters`
mezők (`none`, `arabic`, `hebrew`).

Betűtípusok: a főszöveghez külön választható a Taamey Ashkenaz, Taamey Frank
CLM, Frank Ruehl CLM vagy SBL Hebrew. A választás nem változtatja meg a
kommentárok betűtípusát. Az egyes források saját dobozában is választható
betűtípus a meglévő listából, a főszöveghez és bármely kommentárhoz külön.
Ez felülírja a közös választást, és a forrással együtt mozog a hasábok között;
törölve a főszöveg saját közös beállítása, illetve a kommentárok közös
betűcsaládlistája érvényes. A konfigurációban ez a forrás `font` mezője.
A kiválasztott fontnak telepítve kell lennie, vagy a projekt `fonts/`
mappájába kell kerülnie. A repó tartalmazza a Taamey Frank CLM, Frank Ruehl CLM,
SBL Hebrew, Frank Ruhl Libre, David Libre, Noto Serif Hebrew és Noto Sans Hebrew
fontokat, így a szerveren a `git pull` után külön telepítés nélkül használhatók.
A Taamey Ashkenaz nem része a repónak, azt szükség esetén külön kell telepíteni.
Az SBL Hebrew licence ingyenes használatot nem kereskedelmi célra enged;
kereskedelmi használathoz külön licenc szükséges. A licencek és szerzői jogi
információk a `fonts/` almappáiban, illetve a fontfájlokban találhatók.
A HTML-előnézet ezzel szemben a böngésző eszközén elérhető fontokat használja.
A Typst CLI ellenőrzi az elérhetőségét; a csak Python
Typst-csomagot használó futtatásnál ez nem ellenőrizhető, ezért figyelmeztetés
jelenik meg a naplóban. **A mérés és a renderelés ugyanazt a betűkészletet látja,
ezért az oldalbeosztás betűfüggő.**

A főszöveg megőrzi a forrásszövegben található táámimot. A tényleges jelek a
kiválasztott Sefaria-verziótól függenek; nem minden szöveg vagy verzió tartalmazza
őket. Megjelenítésükhöz megfelelő font is szükséges.

---

## Architektúra

```
Sefaria API / samples/*.txt
        │
        ▼
  pilot.py          letöltés, tisztítás, normalizálás, illesztés
        │           ├─ out/page.json      (főszöveg + illesztett kommentárok)
        │           └─ out/matches.csv    (Abudraham-illesztések, kézi javításhoz)
        ▼
  layout.py         page.json → out/layout.json (kommentár-atomok, geometria)
        │
        ├─► measure.typ   1. Typst-menet: oldalbeosztás kiszámítása
        │                 (measure + bisection) → <pages> metaadat
        │                 → out/pages.json
        ▼
  render.typ        2. Typst-menet: a pages.json kirajzolása → out/page.pdf
```

`lib.typ` a mérő és a renderelő **közös** kódja (méretek, stílusok, renderelő függvények). Minden, ami befolyásolja a szöveg magasságát, kizárólag itt lehet.

### Fájltérkép

| Fájl | Szerep |
|---|---|
| `build.sh` | egy parancs: `pilot.py` → `layout.py` |
| `config.yaml` | minta-konfig (a `file:` mezők miatt a `samples/` mappából dolgozik) |
| `config.live.yaml` | éles konfig (ugyanaz `file:` nélkül → Sefaria API) |
| `config.test.yaml`, `config.test2.yaml` | stressz-tesztek (hosszú Rási, nagyobb betű, kisebb oldal → több oldal) |
| `pilot.py` | letöltés, tisztítás, illesztés |
| `layout.py` | layout.json építése, Typst-menetek futtatása |
| `lib.typ`, `measure.typ`, `render.typ` | tördelőmotor és renderelő |
| `samples/` | kézzel bemásolt Sefaria-szövegek a hálózat nélküli teszthez |
| `out/`, `cache/` | generált (a `cache/` a nyers API-válaszokat őrzi; forrásváltáskor töröld) |

---

## Adatfolyam és sémák

### 1. `pilot.py` – forrás → `out/page.json`

Tisztítás (`clean`): HTML-címkék és lábjegyzetek törlése, a kommentárokban a ta'amim és a hozzájuk tartozó extra jelek (U+0591–U+05AF) eltávolítása; a főszövegben ezek és a nikud megmaradnak, a `|` jel törlődik. A Rashi-szövegnél a szerkesztői `(eredeti) [javított]` párokból a **javított** alak marad, a zárójeles hivatkozások (`(דברים ו' ז')`) érintetlenek. A nikudos Tetragrammaton cserélhető (`options.divine_name`).

Versenként strukturált Tanach-főszövegnél a program megőrzi a Sefaria
fejezet- és vershatárait, illetve a kommentárok `<b>`/`<strong>` jelöléseit.
Ilyenkor mindhárom kommentárhely ugyanígy működik: a szövegek a megfelelő
versekhez horgonyzódnak, nem az alábbi szidur-specifikus algoritmusokhoz.
Más könyvhöz tartozó vagy nem versenként strukturált kommentár esetén a
generálás hibát jelez.

Normalizálás (`key`): nikud le, írásjelek ki, szó végi betűk egységesítése, `י"י`/`ה'`/`יהוה` → `ה`, `אלק…` → `אלה…`, és a **váz-kulcs** (yod/vav nélkül), hogy a teljes/hiányos írásmód ne zavarjon.

**Abudraham-illesztés** (`align_abudraham`): a szöveg mondatokra (`.`/`:`) esik szét. Minden mondat *lemmája* az első szavak az első `על שם` / `עם שם` / `פסוק` / `כלומר` / `ר"ל` / `שנאמר` jelzésig (max. `lemma_max_words`). A lemmát a főszövegben **sorrendtartóan** keressük (az előző találattól előre, `lookahead` szóig), `rapidfuzz.fuzz.ratio` alapján. Küszöb (`threshold`, alap 75) alatt a mondat az előző jegyzethez fűződik („örökölt”). A `matches.csv` minden szegmensről ír: `ok` / `inherited`, pontszám, horgony.

Kézi javítás: `config.yaml` → `overrides: {abudraham: {<szegmens_index>: <főszöveg_szó_index>}}`, majd újrafuttatás.

**Máchzor Vitri** (`vitry_variants`): nem kommentár, hanem a mű saját imaszövege eltérő nusachsal. A főszöveggel `difflib.SequenceMatcher` készít szó szintű diffet (váz-kulcson). A rövidítések (`מ"ה`, `בא"י`) feloldódnak. A főszöveg végén túllógó rész a `vitry_tail`-be kerül. A `cut_before` az egységnél vág (alap: `"אהבת עולם"`).

`page.json` szerkezete:

```jsonc
{
  "unit": "yotzer_or",
  "main": [{"text": "בָּרוּךְ", "norm": "ברך", "glue": false}],   // glue: maqaf után nincs szóköz
  "notes": [{"src": "abudraham", "anchor_w": [0, 5], "lemma": "…", "text": "…", "quality": 0.97}],
  "unit_notes": [{"src": "siddur_rashi", "anchor_w": 0, "text": "…"}],
  "variants": [{"src": "machzor_vitry", "op": "replace|insert|delete",
                "anchor_w": 52, "main": ["…"], "vitry": ["…"]}],
  "vitry_tail": ["…"],
  "labels": {"abudraham": "אבודרהם", "rashi": "רש\"י", "vitry": "מחזור ויטרי"}
}
```

### 2. `layout.py` – `out/layout.json`

A kommentárok **atomokra** (szavakra) bontva folyamokba (stream) rendeződnek:
`R` (jobb oszlop), `L` (bal oszlop), `B` (alsó sáv), a további alsó
kommentárok pedig `B1`, `B2`, … jelű külön folyamokba.

```jsonc
{
  "geometry": {"page_w": 21, "page_h": 29.7, "margin_x": 1.4, "...": "..."},   // cm / pt
  "fonts": ["Frank Ruhl Libre", "..."],
  "labels": {"abudraham": "…"},
  "main":   [{"t": "szó", "glue": false, "k": "3,4"}],      // k: jegyzetszám-jelek a szónál
  "streams": {"R": {"label": "…", "atoms": [ATOM, "..."]}, "L": {...}, "B": {...}}
}
// ATOM: {"t": szó, "a": horgony (főszöveg-szóindex), "f": bekezdés első szava?,
//        "m": jegyzetszám (csak a bekezdés elején), "b": félkövér (lemma)?, "s": forrás-azonosító}
```

Az atomok horgony (`a`) szerint rendezettek. Az egységszintű Rashi-szöveg horgonyait `layout.py` **egyenletesen szétteríti** a főszöveg szavai közé, különben az egész az 1. oldalra kényszerülne.

### 3. `measure.typ` – `out/pages.json`

Oldalanként egy elem:

```jsonc
{ "a": 0, "b": 48,                 // a főszöveg [a, b) szavai kerülnek az oldalra
  "mode": "3|flow|none|tail",
  "T": 215.0,                      // a felső zóna magassága (pt)
  "main_h": 210.0, "side_h": 215.0, // mért tartalmi magasságok az oldalszámbecsléshez (pt)
  "extra": 1.8,                    // pluszsortávolság a főszövegben (pt), hogy T-t kitöltse
  "top": [{"k":"R","f":0,"t":58}, {"k":"L","f":0,"t":33}],   // oldalsó hasábok: atomtartományok
  "rs":  [{"k":"R","f":58,"t":97}],  // alsó sáv: atomtartományok (összefűzve)
  "ns":  [40, 38, 39],             // az alsó sáv hasábonkénti atomszáma
  "hb":  111.0, "slack": 0.2,      // alsó sáv magassága, maradék rés (pt)
  "cur": {"R": 97, "L": 33, "B": 1} }   // a folyamok kurzorai az oldal után
```

---

## A tördelőalgoritmus (oldalanként)

**Módok:** `3` = jobb oszlop | főszöveg | bal oszlop. `flow` = az egyik oldalsó folyam elfogyott, a másik folytatódik mindkét bekapcsolt oldalsó hasábon (jobb → bal). `single` = csak az egyik oldalsó hasáb aktív. `none` = nincs oldalsó kommentár. `tail` = a főszöveg elfogyott, a maradék kommentár az alsó hasábokban folytatódik; kikapcsolt alsó sávnál `side-tail-*` módban az oldalsó hasábban folytatódik.

1. **Legtöbb főszöveg-szó**: bisection a `b` végindexen. Adott `b`-re: `M` = a főszöveg-részlet mért magassága. Az oldalsó hasábok `M` magasságig töltődnek szó szintű bisectionnel (`fill-col`, a hasábcímke magassága beleszámít). Az alsó sávba kerül, ami a `b`-ig horgonyzott, de még el nem helyezett kommentár. Ezt `bottom-split` osztja el kiegyensúlyozottan `bottom_cols` hasábra. Megfelel, ha `M + gap + hb ≤ Hplan`.
2. **Kitöltés**: a felső zóna magassága `T ∈ [M, M·(1+max_stretch)]` közt nő, amíg az oldal tele nem lesz (bisection).
3. **Főszöveg-sortávolság**: bisection `extra`-ra, hogy a főszöveg magassága `T` legyen.
4. **Túlcsordulás** (ha `b = a+1` sem fér el): az alsó sávba csak annyi kerül, amennyi elfér, a többi a következő oldalra csúszik.
5. A felső blokk ténylegesen mért magasságát használjuk, így a kihasználatlan nyújtási keret nem hoz létre hézagot az alsó sáv előtt. Az utolsó oldalon, illetve rövidebb kommentár mellett természetes üres hely maradhat; a sortávolságot a `max_stretch` korlátozza.

### Fontos tervezési döntések és buktatók

- **A Typst `columns` nem balanszíroz** (auto magasságú blokkban a teljes régiót kitölti), ezért a hasábokat a motor kézzel tölti és osztja szét.
- A Typst blokkok között alapból 1,2 em távolság van. Ezt `set block(spacing: 0pt)` nullázza (`lib.typ` stílusfüggvényei és `render.typ`), különben a mérés és a renderelés eltér, és az alsó sáv kicsúszik.
- `Hplan = Hbody − 3pt` biztonsági tartalék a kerekítési eltérések ellen.
- A bisectionök felső korlátja 400 atom (hasábonként). Hosszabb oszlopoknál emelni kell.
- A megszakadó szöveg utolsó sora `linebreak(justify: true)`-val sorkizárt; a folytatás nem kap külön jelölést a hasábban.
- A mérés hosszabb szövegnél lassú (oldalszámmal és szöveghosszal nő): 3 oldal ≈ 1–3 mp, több tucat oldalnál percek lehetnek.

---

## Konfiguráció

`config.yaml` (részletek a fájlban kommentezve):

```yaml
unit: yotzer_or
options:   {threshold: 75, lookahead: 60, lemma_max_words: 6, divine_name: null}
main:      {url: <Sefaria-link>, version: hebrew, file: samples/main.txt}   # a `file` elsőbbséget élvez
abudraham: {url: …, label: 'אבודרהם', file: …}
rashi:     {url: …, label: 'רש"י', corrections: true, file: …}
vitry:     {url: …, label: 'מחזור ויטרי', cut_before: "אהבת עולם", file: …}
overrides: {abudraham: {}}
layout:                                    # minden mező elhagyható
  slots: {right: abudraham, left: rashi, bottom: vitry}
  enabled: {right: true, left: true, bottom: true} # a hiányzó kapcsolók alapból be vannak kapcsolva
  page: {width_cm: 21.0, height_cm: 29.7, margin_x_cm: 1.4, margin_top_cm: 1.4, margin_bottom_cm: 1.7}
  ratio: [1.0, 1.5, 1.0]
  main_size_pt: 13
  side_size_pt: 8
  bottom_cols: 3
  max_stretch: 0.30
  # fonts: ["Frank Ruhl Libre", …]
  # main_font: "Taamey Frank CLM"  # csak a főszöveghez; elhagyva a fonts lista érvényes
```

A `url` mezőből a script a Sefaria-hivatkozást nyeri ki (URL-dekódolt útvonal), és a `https://www.sefaria.org/api/v3/texts/<ref>?version=<version>` végpontot hívja. A válaszok a `cache/` mappába kerülnek.

---

## Ellenőrzés (regressziós teszt)

```bash
python pilot.py config.yaml    # elvárt: main: 99 szó | abudraham: 33 szegmens, 7 örökölt | variáns: 2 | vitry-farok: 12 szó
python layout.py config.yaml   # elvárt: 1 oldal (az illesztési számok betűfüggetlenek)

python pilot.py config.test2.yaml && python layout.py config.test2.yaml
# elvárt: 3 oldal; az 1–2. oldal tele (maradék rés < 1 pt), a 3. a dokumentum vége
```

Az illesztési számok determinisztikusak. **Az oldalhatárok betűfüggők**: tartalék betűvel a hosszú teszt a főszöveget 0–48, 48–91, 91–99 szavakra osztotta, más betűvel ettől eltérhet.

## Hibaelhárítás

- **Üres vagy hibás letöltés**: a `cache/` mappában megvan a nyers API-válasz. A `fetch()` a `versions[0].text` mezőt használja (a Sefaria v3 szerkezete); ha a válasz más, ott kell igazítani. A `version` mező értéke lehet `hebrew` vagy `hebrew|<verziócím>`.
- **Sok „örökölt” Abudraham-szegmens**: nézd a `out/matches.csv`-t, szükség esetén `threshold` csökkentése vagy `overrides`.
- **A Typst `unknown font family` figyelmeztetése**: csak a betű hiányát jelzi, lásd *Gyors kezdés*.
- **Üres oldalak vagy az alsó sáv kicsúszik**: a mérés és a renderelés eltér. Ellenőrizd, hogy minden stílus a `lib.typ`-ben van-e, és hogy nincs-e kiegészítő blokk-távolság.

---

## Ismert korlátok és ötletek a folytatáshoz

- Az éles Sefaria-letöltés kipróbálatlan (lásd fent).
- Egyetlen **egységet** (egy imát) tördel. Több egység (az egész szidur vagy egy Mikráot Gedolot) láncolása, fejezetcímek, oldalfejlécek még hiányoznak.
- A jegyzetszámok a főszöveg szavain csak az Abudraham-pontokat jelölik. A Rási és a Vitri nem kap horgony-jelet a főszövegben.
- A Vitri-variánsok ritkák, ezért csak az alsó sávba illenek. Ha több dús kommentár lesz, a `slots` átrendezhető.
- A `none` mód (a főszöveg középre kerül) nincs tesztelve.
- A lemma-félkövérítés csak a megtalált ד"ה-szavakra vonatkozik.
- Nincs nikud-/ta'amim-kapcsoló: a nikud marad, a ta'amim ki.
- **Nem megoldott:** Báruch Seámár (nincs a Sefarián, OCR kellene), automatikus OCR-javítás, felhasználói felület a kézi korrekciókhoz.
- Teljesítmény: a bisectionök cache-elése, a mért magasságok memoizálása.

## Licenc és forrásjelzés

A Sefaria-szövegek licence **szövegenként eltér** (CC0, CC-BY, CC-BY-SA, vagy csak megjelenítésre). PDF-ben való közlés előtt a használt művek licencét tételesen ellenőrizd, és a forrást tüntesd fel. A kód licence még nincs megválasztva (javaslat: MIT).

## Megjegyzések gépi (AI-ügynök) használathoz

- A szent szöveg **tartalmát soha nem módosítjuk**, az automatikus lépések csak szűrnek, normalizálnak és illesztenek. Szövegjavítás csak emberi ellenőrzéssel.
- A magasságot befolyásoló kód kizárólag a `lib.typ`-ben lehet (lásd a buktatókat). A `measure.typ` és a `render.typ` ezt importálja.
- A mérő menet kimenete a `<pages>` című metaadat. A Python a `typst query measure.typ "<pages>" --field value --one` parancsot (vagy a `typst` Python-csomag `query` függvényét) használja.
- A `pilot.py` és a `layout.py` is a munkakönyvtárból dolgozik (`out/`, `cache/`, `fonts/`), ezért a repó gyökeréből kell őket futtatni.
