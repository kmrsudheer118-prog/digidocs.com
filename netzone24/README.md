# NETZONE (netzone24.com) – web pages copy

Copied from the live Firebase Hosting release of project `netzone-da2c1` on 2026-12-12,
with its hosting config (`firebase.json`), Firestore rules and Storage rules.

**Not included:** Cloud Functions (payments, Razorpay, HQ link, OTP…). Their source is
still only in Google Cloud. Do not run `firebase deploy` without `--only hosting`
(or `--only firestore:rules` / `storage`) from this folder – a full deploy would try to
change functions that are not here.

Deploy pages:

    firebase deploy --only hosting
