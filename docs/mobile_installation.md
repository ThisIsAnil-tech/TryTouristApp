# Mobile installation and test guide (5 phones)

What to do after installing Edge Guard on your 5 Android phones:

- set up the backend and accounts,
- provision each phone,
- check every feature once, and
- run the paper experiments.

The detailed experiment protocols are in [human_intervention.md](human_intervention.md); this guide tells you which phone does what and in which order.

---

## 1. Install the app and point it at your backend

**APK:** `dist/EdgeGuard-release.apk`. One file works on all 5 phones.

**Install** (USB debugging on: Settings → About → tap Build number 7 times → Developer options → USB debugging):

```powershell
adb devices                                            # lists all connected phones
adb -s <serial> install -r dist\EdgeGuard-release.apk
```

You can also copy the APK to the phone and open it ("Install unknown apps" must be allowed for the file manager).

**Set the server on each phone:** on the login screen tap **Server: …** → enter the backend address → **Test** (must say "Connected") → **Save**. The app remembers it; change it the same way whenever the address changes. There is no need to rebuild.

Which address to use:

- **Same Wi-Fi as the PC** (quick checks): the PC's Wi-Fi IPv4 from `ipconfig` plus the port, e.g. `192.168.1.23:8000`. Ignore `192.168.56.x` (VirtualBox) and `172.22.x` (WSL). Allow port 8000 through Windows Firewall (Private network) when asked.
- **Public HTTPS URL** (needed for 4G, the SMS webhook and every outdoor test):
  ```powershell
  winget install Cloudflare.cloudflared
  cloudflared tunnel --url http://localhost:8000      # prints https://<random>.trycloudflare.com
  ```
  Enter `https://<random>.trycloudflare.com`; the app adds `/api/v1` itself. A quick tunnel gets a new URL each time it restarts: update the Server field on each phone. For multi-day field work, use a named Cloudflare tunnel (free account) or deploy the backend so the URL stays fixed.

To bake a default address into a new build instead:

```powershell
cd mobile
flutter build apk --release --dart-define=API_BASE_URL=https://<url>/api/v1
```

---

## 2. Backend and accounts (once, on the PC)

1. Start the stack: `docker compose up -d`. The admin dashboard is at http://localhost:5173.
2. `.env` settings to check:
   - `ADMIN_EMAILS=<your email>` gives you the admin dashboard.
   - `SMS_GATEWAY_NUMBER=+91XXXXXXXXXX`: the SIM number of the phone you make the **SMS gateway** (step 3). Every phone receives this number when it registers, and texts its SOS there when it has no internet.
   - `TWILIO_*`: optional, and not needed for the SMS tier any more (a Twilio trial can't receive the webhook, and has no Indian numbers).
   - `ALERT_WEBHOOK_URL`: optional (where the internet tier notifies).
   - `SOS_LEDGER_MODE=inline`: switch to `deferred` only for the Exp 5/12 latency re-run.
   - Restart after changes: `docker compose up -d backend`.
3. **SMS gateway phone** (SMS tier, free, replaces Twilio):
   1. Pick one phone with a SIM **and** internet, e.g. P3, or a 6th spare phone that stays online.
   2. Put its number in `.env` as `SMS_GATEWAY_NUMBER`, then run `docker compose up -d backend`.
   3. On that phone: Field tools → **SMS gateway** → switch **This phone is the SMS gateway** on, and allow SMS. Keep monitoring running on it (or the app open) so it can forward.
   4. On every tourist phone: start monitoring once while online, so it learns the new number.

   The gateway phone can't also be the phone that sends the SMS in a test: use another phone as the sender.
4. **Create 5 tourist accounts.** The app has no sign-up screen, and sign-up is limited to 3 per minute, so wait a minute after every third account:
   ```powershell
   $u = "https://<public-url>/api/v1"     # or http://localhost:8000/api/v1
   1..5 | % { curl.exe -s -X POST "$u/auth/signup" -H "Content-Type: application/json" `
              -d "{`"name`":`"Tester $_`",`"email`":`"tester$_@yourlab.in`",`"password`":`"Phone$_-Test2026`"}"; Start-Sleep 25 }
   ```
   Use one account **per phone**. Each phone is a different tourist, which the mesh, burst and duplicate tests rely on.
5. **Admin account:** sign up with the address in `ADMIN_EMAILS`, then log in on the dashboard.
6. **Optional responder** (identity-access feature): sign up a 6th account, then on the dashboard → Tourists & Devices click **Verify as responder**. It can then log in to the dashboard's Responder Console.

---

## 3. First run on each phone (≈ 10 min per phone)

Do these in order on every phone, **one phone at a time**. Login is limited to 5 per minute per network address, so five phones logging in together on one Wi-Fi get "Too many requests".

1. **Log in** with that phone's account.
2. **Permissions** when asked, all **Allow**:
   - Microphone, Location (choose *Precise*, and *Allow all the time* if offered), Notifications;
   - Nearby devices / Bluetooth; SMS (only asked on the SIM phone during SMS tests).
3. **Battery:** Settings → Apps → Edge Guard → Battery → **Unrestricted**. Without this, Android stops monitoring and the battery logger when the screen is off. On Xiaomi, Oppo, Vivo and Realme also enable **Autostart** and lock the app in Recents.
4. **Emergency profile** (badge icon, top right):
   - Fill in name, blood group and allergies.
   - Add **one contact**: your own second number or a team member. **Never a real family member during testing**: automatic SOS messages them.
   - Field-tools test SOS messages do *not* go to contacts.
5. **Start monitoring once while online.** This registers the device and downloads its **mesh key** and the **SMS gateway number**; the phone can't send offline SMS or mesh packets until this has happened.
   - Check: the home screen shows "Model loaded / Listening", a location, and the zone risk.
   - Check the dashboard: Tourists → the device appears.
6. **Clock:** Settings → System → Date & time → *Set automatically* on. Open https://time.is and note the offset (for end-to-end timing).
7. Write down in your lab sheet: phone label (P1–P5), model, Android version, RAM, SIM carrier, account email.

---

## 4. Suggested roles for the 5 phones

| Label | Ideal phone | Main jobs |
|---|---|---|
| **P1** | mid-range (6–8 GB RAM) | A1 edge benchmark, A2 battery, A3 audio recording, mesh relay |
| **P2** | budget (3–4 GB RAM) | A1 edge benchmark, A2 battery, mesh relay |
| **P3** | any, **with an active SIM** | A8 SMS tests, A9 tier fallback, A10 end-to-end, A2 battery, mesh **gateway** |
| **P4** | any | mesh **origin**, A6 GPS walks (with P1) |
| **P5** | any | mesh relay / dead-end branch, A6 GPS walks |

You need 3 phones for A2 (P1, P2, P3), 4–6 for A7 (all 5), and 2–3 carried together for A6.

---

## 5. Feature check: prove each feature works once (≈ 1 h, one or two phones)

Tick these off before the experiments. Cancel every emergency you create: on the phone, or on the dashboard → SOS Events → resolve.

| # | Feature (patent claim area) | How to test | Pass when |
|---|---|---|---|
| 1 | Manual SOS | Home → SOS | Dashboard shows a new event within a few seconds |
| 2 | Audio distress detection + 15 s cancel | Monitoring on; play a scream clip from `dataset/screaming/` on a laptop speaker 1 m away, 5 s long | Countdown appears; tap cancel → no event |
| 3 | Automatic dispatch | Same as 2, but don't cancel | Event appears after 15 s, marked audio, with a confidence value |
| 4 | Cooldown | Trigger again within 10 min | No second automatic alert |
| 5 | Adaptive threshold | Home shows zone risk + threshold; compare a quiet city with a high-news one | Threshold = 0.75 − 0.40 × risk/100 |
| 6 | GPS abnormal stoppage | Walk ≥ 150 m, then stand still (8–20 min depending on risk) | "GPS anomaly" in the log + countdown |
| 7 | Internet tier | Field tools → A9/A10 → tier *internet* → Send test SOS | Result "Sent over internet (SOS-…)" |
| 8 | SMS tier (P3) | Mobile data **off**, SIM on → tier *sms* | Result "Sent by SMS (server, …)"; the event appears with delivered_via = sms (forwarded by the gateway phone) |
| 9 | Mesh tier | P4 in airplane mode with Bluetooth on, P3 online nearby, both monitoring → tier *mesh* | P3 logs "Relayed a mesh SOS to the server"; the event shows delivered_via = mesh |
| 10 | Retry store | Airplane mode, no neighbours → Send test SOS (queued) → turn networks back on | Event appears within about 60 s |
| 11 | Identity access for responders | Dashboard: responder requests access to an active event | Access granted only while the emergency is active; revoked on resolve |
| 12 | Audit ledger | Dashboard → Ledger → Verify | "valid" |

If 8 or 9 fail, see Troubleshooting (§8).

---

## 6. Experiment plan

Every tool is on the phone at **Home → Field experiment tools**. Results go into an on-phone **field log**: tap **Upload** when online, or **Copy JSON** and save it to the PC as a backup.

| Day | Experiment | Phones | Human-intervention section |
|---|---|---|---|
| 1 | Feature check (§5) + A1 edge benchmark | P1, P2 | A1 |
| 1–4 (nights) | A2 battery: idle / audio / audio_gps, one mode per night | P1, P2, P3 | A2 |
| 2 | A8 SMS timing + size sweep; A9 tier fallback; A10 end-to-end per tier | P3 (+ laptop) | A8, A9, A10 |
| 3 | A7 mesh: range, 1/2/3 hops, A* vs random vs flood, retry buffer | P1–P5 outdoors | A7 |
| 4–6 | A6 GPS walks (10+) with planned and unplanned stops | P1 + P4 (+ P5) | A6 |
| 4–7 | A3 outdoor audio recording (14–21 h), analysed on the PC | P1 | A3 |
| any | B3 privacy capture with PCAPdroid (30 min) | P1 | B3 |

Short versions of each run (full protocols in `human_intervention.md`):

- **A1 benchmark:**
  1. Push the quantised variants: `adb push ml/.cache/variants/. /sdcard/Android/data/com.example.mobile/files/models/`
  2. Field tools → A1 → choose each model → threads 1 and 4 → **Run 300 windows** × 3. Keep the phone cool, unplugged, in airplane mode.
- **A2 battery:** charge to 100 %, unplug, A2 → choose the mode → **Start**, screen off for 3–6 h → **Stop and save**. A run is marked invalid if the phone was charging at any point.
- **A7 mesh:**
  1. Start mesh on every phone.
  2. Set the same routing mode (astar / random / flood) on **every** phone.
  3. Only the gateway (P3) has data; the other phones are in airplane mode with **Bluetooth + Wi-Fi on but not connected to any network**.
  4. Run **Ping neighbours ×20** on each link, then send 20 test SOS from the origin with tier *mesh*.
- **A8 SMS:** P3 with data and Wi-Fi off → A8 → destination blank (gateway) → Repeats 10 → **Send signed packets**; then **Size sweep**.
- **A9/A10:** tier *auto* in each network scenario (normal, Wi-Fi without internet, throttled, data off, airplane + Bluetooth, nothing), 10 × each; then 20 × each forced tier.

After a test day, on the PC:

```powershell
docker exec trytouristapp-backend-1 python scripts/join_field_log.py --from-db --offset-ms "MODEL_P1=+120" "MODEL_P3=-80"
# -> backend/experiment_results/paper/field_join.json / .csv
```

---

## 7. Daily checklist

- [ ] Backend and tunnel running; `/api/v1/health/live` reachable from a phone
- [ ] Phones charged (or at 100 % for battery nights), battery set to Unrestricted
- [ ] Automatic time on; time.is offset noted
- [ ] Lab sheet: date, place, weather, phone labels, which experiment, start/end times
- [ ] After each session: Field tools → **Upload** (or Copy JSON → save as `field_log_P<n>_<date>.json`)
- [ ] Cancel or resolve every test emergency on the dashboard

---

## 8. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Login fails / network error | Wrong server address: login screen → Server → Test. Also check the PC firewall, and whether the tunnel URL changed |
| "Too many requests" at login | 5 logins per minute per network address: wait 1 minute, log phones in one at a time |
| "Start monitoring once while online to provision this device" | Device not registered yet: go online, start monitoring once |
| SMS tier never used / "server not reached" | `TWILIO_FROM_NUMBER` empty (no gateway number was sent to the phone; set it and restart monitoring online), SMS permission denied, no SIM service, or the international SMS to Twilio blocked (see human_intervention.md A8) |
| SMS arrives but no event | Gateway phone: switch off, app not running, no internet, or "Receive SMS" permission denied (MIUI/ColorOS: also allow SMS in the app's *Other permissions*). Otherwise a segment was dropped (the EG1 packet is 2 SMS segments) |
| Mesh shows 0 peers | Nearby devices / Bluetooth permission missing, location services off, battery saver on, or the phones are too far apart; start mesh on both and wait 30–60 s |
| Mesh packet stays "held" | No neighbour has a route to a gateway: check the gateway really has data and is running monitoring/mesh |
| Monitoring stops when the screen is off | Battery not Unrestricted / Autostart off (manufacturer skins) |
| Benchmark lists no variants | Push to exactly `/sdcard/Android/data/com.example.mobile/files/models/` after the app has run once |
| Battery run shows negative drain | The phone was charging: the run is marked invalid, repeat it unplugged |

---

## 9. When you are done

- Upload or export all field logs and keep the JSON backups with the paper data.
- Resolve all test emergencies; remove test contacts from the emergency profiles.
- Delete raw outdoor audio recordings after analysis (A3 ethics note).
- To remove the app: `adb -s <serial> uninstall com.example.mobile`.
