# SLG Smart Solutions – website + HQ

Firebase project: `slg-hq-272859472-c366e` (Hosting for slgsmartsolutions.in, Firestore asia-south1).

- `public/index.html` etc. – public website (services, prices, policies)
- `public/hq.html` – HQ admin panel at https://slgsmartsolutions.in/hq (owner / auditor Google login)
- `firestore.rules` – owners read/write everything; auditors (HQ → Settings → Auditor access) read only

**This folder is the source of truth.** Deploys are made from here:

    firebase deploy --only hosting,firestore:rules

Do not deploy an older copy from another computer – it would overwrite these files.
