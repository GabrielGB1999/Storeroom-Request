# Brag plan: Storeroom Request Manager

**What it is:** A self-hosted web app that replaces paper tickets and shouting in a workshop storeroom with a real-time digital queue.
**For:** Workshop workers who need tools, and the storekeeper who hands them out.
**Sets it apart:** No account and no app install. Workers ask from their phone browser, the storekeeper taps "Call Worker", and the worker's screen says "YOUR ORDER IS READY". Pranksters get blocked. It runs as one Docker container.
**Funniest real claim:** "replaces paper tickets and shouting" (README). Plus the anti-prank lockout: "Your request was marked as a prank."
**Visual hook:** Shouted speech bubbles ("WRENCH!!", "WHO HAS THE M8 TAP?") piling up, then cut to calm.
**Real UI shown:** The app's own stylesheet (`backend/static/styles.css`) and markup copied from `index.html` / `script.js`: navbar, the New Request card, the Request Sent overlay, the `.req-box` dashboard cards, the blocked overlay.
**Tone:** `default`, playful and clean, with the joke coming from shouting vs. calm.
**Format:** landscape 1920×1080, 30fps, 22s.
**Share caption:** "Our storeroom ran on shouting. Now it runs on a queue."

**Placeholder data:** All names, departments, tools, the MAC and the IP are made up. No real records are shown.

## Music
120 BPM (one beat = 0.5s, one bar = 2s), A minor, light four-on-the-floor groove. Every cut lands on a bar line.

## Storyboard (sums to 22s)

| # | Time | Beat | On screen | Sound |
|---|---|---|---|---|
| 1 | 0–2.5s | Hook | Purple field. Bubbles pop in on beats: "HEY!", "WRENCH!!", "WHO HAS THE M8 TAP?", "ANYONE??". Title slams in: "Still shouting for tools?" | Drums only, a pitched pop per bubble |
| 2 | 2.5–5s | Reveal | Bubbles cut away. The real navbar slides in, then "Storeroom Request Manager" and "From ~~shouting~~ to a real-time queue." | Full groove enters, soft rise |
| 3 | 5–10s | Highlight 1 | Phone frame with the real New Request card. Fields type in, "Torque wrench" and "M8 tap set" are added, the cursor taps SEND REQUEST and the "Request Sent" overlay appears with the spinner. Caption: "Workers ask from their phone." | Soft key ticks under the music, a click on Send |
| 4 | 10–14s | Highlight 2 | Storekeeper dashboard ("Active Request"). Three `.req-box` cards drop in, the cursor taps "Call Worker" on Alex's card, and it turns teal and shows "CALLED". Caption: "The storekeeper calls them up." | Drops per card, click |
| 5 | 14–16.5s | Highlight 3 | Back on the phone: "YOUR ORDER IS READY" in teal, with a small burst. Caption: "Their phone tells them. No shouting." | Bright chime in A |
| 6 | 16.5–19s | Highlight 4 / joke | The real blocked overlay: "You are blocked. Your request was marked as a prank." Caption: "Fake request? Blocked." | Low thud, the music ducks |
| 7 | 19–22s | Outro | Purple. "Storeroom Request Manager", "One container · docker compose up", "Free & open source (GPL-3.0)". | Groove resolves on A, short tail |
