# DigiDocs Auto Apply 🤖

Customer folder (photo + documents) pedithe, browser open chesi application form ni
**automatic ga fill** chestundi. Meeru screen chustu untaru. OTP / CAPTCHA / payment
daggara script aagi, meeru chesaka continue avutundi. Success ayyaka application number
tho result ni **DigiDocs website** ki pampistundi.

## 1. Install (PC lo okkasari)
1. Python 3.10+ install cheyyandi (install time lo "Add Python to PATH" tick cheyyandi).
2. Ee `auto_apply` folder ni PC ki copy cheyyandi.
3. `install_windows.bat` double-click.

## 2. Daily use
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
