# DigiDocs Auto Apply 🤖

Customer folder (photo + documents) pedithe, browser open chesi application form ni
**automatic ga fill** chestundi. Meeru screen chustu untaru. OTP / CAPTCHA / payment
daggara script aagi, meeru chesaka continue avutundi. Success ayyaka application number
tho result ni **DigiDocs website** ki pampistundi.

## 1. Install (PC lo okkasari)
1. Python 3.10+ install cheyyandi (install time lo "Add Python to PATH" tick cheyyandi).
2. Ee `auto_apply` folder ni PC ki copy cheyyandi.
3. `install_windows.bat` double-click.

## 2. Daily use (సులభమైన పద్ధతి)
`start_shop.bat` double-click → రెండు పనులు మొదలవుతాయి:
- **ఎంట్రీ ఫారం** (http://localhost:8800, షాప్ Wi-Fi లో ఫోన్ నుంచి కూడా): సర్వీస్ ఎంచుకుని,
  వివరాలు నింపి, ఫోన్ కెమెరాతో డాక్యుమెంట్ ఫోటోలు అప్‌లోడ్ చేసి **Save**.
- **ఆటో-అప్లై**: Save అయిన వెంటనే Chrome లో ఫారం నింపడం మొదలు.

ఫోల్డర్లు: `customers/inbox/<service>/<NAME_MOBILE>/` (pan, voter_id, dl, passport, jobs,
meeseva_caste, meeseva_income, notary, other). ఏ సర్వీస్‌కి రెసిపీ ఇంకా లేకపోతే ఆ కస్టమర్ inbox లో wait చేస్తాడు.
ప్రతి సర్వీస్‌కి ఏ వివరాలు అడగాలో `services.yaml` లో మార్చుకోవచ్చు.

## 2a. ఆధార్ ఫోటోలు మాత్రమే (టైపింగ్ లేకుండా) – ఓటర్ / పాన్
1. `customers/inbox/voter_new/` (కొత్త) లేదా `voter_correction/` (కరెక్షన్) లో ఫోల్డర్ పెట్టండి – పేరు `పేరు_మొబైల్`
   (ఉదా: `akhila_9876543210`). మొబైల్ నంబర్ లాగిన్ పేజీ, కాంటాక్ట్ సెక్షన్ లో బాట్ టైప్ చేస్తుంది.
2. అందులో ఆధార్ ఫోటోలు వేయండి – పూర్తి A4, సగం, PVC కార్డ్ ముందు + వెనక, ఏదైనా సరే.
   QR ఉన్న వైపు స్పష్టంగా ఉండాలి. కస్టమర్ ఫోటో ఉంటే దాని పేరు `photo` తో మొదలవ్వాలి (`photo.jpg`).
3. బాట్ ఆధార్ QR నుంచి పేరు, పుట్టిన తేదీ, లింగం, తండ్రి/భర్త పేరు, పూర్తి అడ్రస్ చదువుతుంది
   (`customer.json` తయారవుతుంది). ముందు + వెనక కలిపి 2MB లోపు `aadhaar.jpg` అప్‌లోడ్ కోసం తయారవుతుంది.
4. పోర్టల్ ఓపెన్ అవుతుంది → మీరు మొబైల్ నంబర్ + CAPTCHA + OTP తో లాగిన్ → లాగిన్ అవ్వగానే బాట్ ఫారం నింపుతుంది.
5. **ఆటో-crop:** టేబుల్ మీద ఫోన్‌తో తీసిన కార్డ్ → అంచుల వరకు కట్, వంకర/తలకిందులు సరి. కస్టమర్ ఫోటో →
   ముఖం మధ్యలో పాస్‌పోర్ట్ సైజ్ (పోర్టల్ pixels, KB లోపు). `sign*.jpg` → సంతకం చుట్టూ కట్. వేరే ఫోటో లేకపోతే
   ఆధార్ కార్డ్ మీద ఫోటో నుంచి కట్ (క్వాలిటీ తక్కువ - వార్నింగ్ వస్తుంది). సైజ్‌లు `config.yaml` → `image_specs`.
   ఒక్క ఫోటో టెస్ట్: `python image_tools.py face in.jpg out.jpg`
6. QR చదవలేకపోతే ఆ ఫోల్డర్ లో `READ_ERROR.txt` వస్తుంది – మంచి ఫోటో వేస్తే మళ్ళీ ఆటోమేటిక్‌గా ప్రయత్నిస్తుంది.

టెస్ట్: `python aadhaar_reader.py customers\inbox\voter_new\RAMU` → చదివిన వివరాలు చూపిస్తుంది.

**రెసిపీ selectors (PC లో ఒక్కసారి):** `recipes/voter_new.yaml` లో `draft: true` ఉంది – క్లౌడ్ నుంచి ECI పోర్టల్
ఓపెన్ కాలేదు, అందుకే `TODO_...` selectors మీ PC లో నింపాలి:
`python -m playwright codegen --channel chrome https://voters.eci.gov.in` (మీ క్లిక్‌లు రికార్డ్ చేసి selectors చూపిస్తుంది).
పూర్తయ్యాక `draft: false`. draft ఉన్నంతవరకు నిజమైన కస్టమర్ మీద రన్ అవ్వదు.

## 2b. Manual పద్ధతి
1. `start_watch.bat` double-click → Chrome open avutundi, `customers/inbox` folder ni chustu untundi.
2. Prati customer ki `customers/inbox/` lo oka folder create cheyyandi (e.g. `RAMU_9876543210`):
   ```
   customers/inbox/RAMU_9876543210/
       customer.json     <- details (sample_customer_DEMO_001 chudandi)
       photo.jpg         <- customer photo
       aadhaar.jpg       <- document photos (peru recipe lo unnattu)
       signature.jpg
   ```
3. Script automatic ga start chestundi. Beep vachi **"MEERU CHEYYANDI"** ani chupiste
   browser lo OTP/CAPTCHA enter cheyyandi.
4. Result:
   - ✅ `customers/done/<folder>/` – `result.json` (application no) + `result.png` screenshot
   - ❌ `customers/failed/<folder>/` – `error.png` + kaaranam `result.json` lo

Test cheyyadaniki: `sample_customer_DEMO_001` ni `customers/inbox/` lo copy chesi run cheyyandi
(demo form open avutundi, OTP = 1234).

## 3. Kotta website / service add cheyyadam (recipe)
`recipes/<service>.yaml` – `customer.json` lo `"service": "<service>"` ichhina recipe vadutundi.

| step | example |
|---|---|
| `goto` | `- goto: https://portal.example.gov.in/apply` |
| `fill` / `type` | `- fill: {selector: "#name", value: "{name}"}` |
| `select` | `- select: {selector: "#state", label: "{state}"}` |
| `radio` / `check` | `- check: "#agree"` |
| `upload` | `- upload: {selector: "input[type=file]#photo", file: photo}` |
| `click` | `- click: "text=Submit"` |
| `human` | `- human: {message: "CAPTCHA type cheyyandi", until_filled: "#captcha"}` |
| `wait_for` / `wait` | `- wait_for: "#success"` |
| `capture` | `- capture: {selector: ".ack", as: application_no, regex: "(\\d{10,})"}` |
| `if_visible` | popup unte close: `- if_visible: {selector: ".modal .close", then: [{click: ".modal .close"}]}` |

`human` step lo `until: "<selector>"` ichhite aa element kanipinchagane continue;
emi ivvakapothe terminal lo Enter press cheyyali.

## 4. Website connection
`config.yaml` lo:
```yaml
website:
  enabled: true
  webhook_url: https://digidocs.com/api/applications
```
API key ni Windows environment variable `DIGIDOCS_API_KEY` lo pettandi (file lo kaadu).
Prati success ki ee JSON POST avutundi:
```json
{"customer_id": "RAMU_9876543210", "service": "demo", "status": "success",
 "captured": {"application_no": "APP21164115"},
 "data": {...customer.json...}, "started_at": "...", "finished_at": "..."}
```
Internet lekapothe `customers/pending_sync.jsonl` lo save ayyi, next run lo malli pampistundi
(`python auto_apply.py --sync` tho manual ga kuda).

## Gamanika
- CAPTCHA / OTP ni script bypass cheyyadu – avi meere enter cheyyali (portal rules & customer consent).
- `customers/` folder lo customer Aadhaar/photos untayi – adi `.gitignore` lo undi, GitHub ki vellavu.

## v10 – ఓటర్ ఫారం 6 మార్పులు
- **ఆధార్ నంబర్** కార్డ్ ఫోటో నుంచి చదువుతుంది (OCR, `rapidocr`). QR లోని చివరి 4 అంకెలు, Verhoeff చెక్‌సమ్ రెండూ సరిపోతేనే వాడుతుంది. లేకపోతే మీరు టైప్ చేయండి. అప్లికేషన్ అయ్యాక పూర్తి నంబర్ `customer.json` నుంచి తీసేస్తుంది.
- **Next బాట్ నొక్కుతుంది**: సెక్షన్‌లో తప్పనిసరి బాక్సులన్నీ నిండాక మాత్రమే. Preview / Submit ఎప్పుడూ మీరే.
- D లో Self టిక్ + మొబైల్, E లో ఆధార్ టిక్ + నంబర్, G/H లో "Document for Proof" + Aadhaar Card + అప్‌లోడ్.
- పుట్టిన తేదీ బాక్స్ (తేదీ రకం), "since" mm-yyyy పికర్ = పుట్టిన నెల-సంవత్సరం.
- ఊరి పేర్లలో చుక్కలు తీసేస్తుంది (K.V.B.Puram -> KVBPuram). పోస్ట్ ఆఫీస్ / మండలం ఆధార్ లో లేకపోతే ఊరి పేరు.
- ఏదైనా బాక్స్ నిండకపోతే: కస్టమర్ ఫోల్డర్ లో `_fields_debug.txt` పంపండి (పేజీలో బాక్సుల లేబుల్స్ మాత్రమే, విలువలు ఉండవు).
- అప్‌డేట్ తర్వాత ఒకసారి `install_windows.bat` మళ్ళీ రన్ చేయండి (OCR ఇన్‌స్టాల్ కోసం).

## v11 – ఆటో స్టార్ట్, వేగం
- `install_windows.bat` (లేదా `install_autostart.bat`) ఒకసారి రన్ చేస్తే PC ఆన్ చేయగానే బాట్ తనే స్టార్ట్ అవుతుంది. ఆపాలంటే `remove_autostart.bat`.
- ఫోల్డర్ పెట్టిన 2-4 సెకన్లలో Chrome లో పోర్టల్ ట్యాబ్ ముందుకు వస్తుంది (ఆధార్ చదవడం వెనకాల జరుగుతుంది).
- బాట్ ఒక్కటే నడుస్తుంది: మళ్ళీ start_watch.bat నొక్కినా రెండోది రాదు.

## v12 – నేర్చుకునే మోడ్ (learn.bat)
- `learn.bat` డబుల్-క్లిక్ చేస్తే Chrome లో ఓటర్ పోర్టల్ ఓపెన్ అవుతుంది. మీరు మామూలుగా చేత్తో అప్లికేషన్ నింపండి.
- బాట్ ప్రతి బాక్స్ (సెక్షన్, లేబుల్, రకం, లిస్ట్ లో ఏది ఎంచుకున్నారు) + ప్రతి Next దగ్గర స్క్రీన్‌షాట్ `customers\learn\` లో సేవ్ చేస్తుంది.
- టెక్స్ట్ బాక్సుల్లో విలువలు సేవ్ చేయదు (ఉదా "10 అంకెలు" అని మాత్రమే). స్క్రీన్‌షాట్లలో మాత్రం వివరాలు కనిపిస్తాయి.
- అయ్యాక Chrome మూసేయండి. ఓపెన్ అయిన ఫోల్డర్ zip చేసి పంపండి.
- వేరే సర్వీస్: `learn.bat pan` లాగా (రెసిపీ ఉండాలి).
