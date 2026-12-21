# Panda Laundromart (Odoo 20 + Android)

[![Panda Laundromart tour](docs/media/panda-tour.gif)](https://niyid.github.io/panda-laundromart/)

**Documentation, screenshots and a 100-second video tour: https://niyid.github.io/panda-laundromart/**
(or open `docs/index.html` in any browser straight from a clone). Everything in `docs/` is generated from a real Odoo 20 demo shop by the scripts in `docs/tools/`.

```
odoo/panda_laundry/   Odoo 20 addon: back office + REST API
android/              Android app (Kotlin, Jetpack Compose) using the Panda logo
```

## 1. Backend (Odoo 20)
1. Copy `odoo/panda_laundry` into your Odoo `addons_path`, restart, enable developer mode, *Apps → Update Apps List*, install **Panda Laundromart**.
2. Give your staff the groups **Panda: Staff / Panda: Manager** (Settings → Users).
3. Edit prices in *Panda Laundry → Configuration → Services & Pricing*. Delivery fee: system parameter `panda_laundry.delivery_fee`.
4. Customers who register in the app become Odoo portal users. Staff run orders on the kanban: Confirm → Picked Up → Washing → Ready → Out for Delivery → Complete. Each step messages the customer; completion awards loyalty points; invoices are created with one click.
5. Serve Odoo over HTTPS in production (reverse proxy) and set `dbfilter` / `--db-filter` so the API can resolve the database.

### REST API (`/panda/api`, Bearer token)
Customer: `POST auth/register`, `POST auth/login`, `GET services`, `GET branches`, `GET|POST profile`, `GET orders`, `POST orders/create`, `POST orders/<id>/cancel`, `POST orders/<id>/pay`, `POST orders/<id>/pay/verify`.
Rider: `GET rider/orders`, `POST rider/location`, `POST rider/orders/<id>/advance`.
Webhook: `POST /panda/paystack/webhook`.

### Branches & riders
*Panda Laundry -> Configuration -> Branches* (a "Main Branch" is created for you; customers pick a branch in the app when there is more than one).
*Panda Laundry -> Riders*: create a rider, link a **Login User** (create a portal user for them first). That person signs in to the same Panda app and gets a **Deliveries** tab. Assign the rider on the order; an order can't go "Out for Delivery" without one. Customers see the rider's name, phone and live position while the order is `Confirmed` (pickup) or `Out for Delivery`. Position is shared while the rider keeps the Deliveries screen open.

### Laundry *and* cleaning services
Each service in *Configuration -> Services & Pricing* has a **Fulfilment**:
- **Done at our facility**: laundry, dry cleaning, shoes, curtains, carpets. We collect and return (or the customer drops off). Flow: Confirmed -> Picked Up -> Washing -> Ready -> Out for Delivery -> Completed.
- **Done at the customer's location**: home, deep, office and on-site sofa cleaning. The customer gives the address and a preferred time; we send a cleaner. Flow: Confirmed -> In Progress -> Completed.

Units: kg, piece, pair, room, hour, m2, visit. Add your own services and prices freely. A call-out fee for on-site jobs can be set in `panda_laundry.onsite_fee` (default 0). The app keeps the two kinds in separate orders. Create staff in *Riders* with role **Cleaner / field staff**; they sign in to the app, see their jobs under **My Jobs**, and tap Start job / Job completed (and record cash collected). Customers can see the cleaner on the map while they are on the way.

### Paystack online payments
Set system parameters (Settings -> Technical -> System Parameters):
- `panda_laundry.paystack_secret` = your Paystack **secret** key (`sk_live_...` / `sk_test_...`)
- `panda_laundry.paystack_callback` (optional) = page to return to after paying; defaults to `<web.base.url>/panda/pay/return`

In the Paystack dashboard (Settings -> API Keys & Webhooks) set the webhook URL to `https://YOUR-ODOO-DOMAIN/panda/paystack/webhook`. Orders are marked paid only after the amount and currency match what Paystack reports; the app also verifies on return, so the webhook is a safety net.

### Push notifications (Firebase)
1. Create a Firebase project, add an Android app with package `com.panda.laundromart`, download `google-services.json` into `android/app/` (it is git-ignored).
2. Firebase console -> Project settings -> Service accounts -> *Generate new private key*. Paste the **entire JSON** into system parameter `panda_laundry.fcm_service_account`.
3. Rebuild the app. Customers get a push at every order status change and on payment. Without these steps the app and server work normally, just without pushes.

## 2. Android
Open `android/` in Android Studio (Koala+), let it sync (it creates the Gradle wrapper), run. Debug builds talk to `http://10.0.2.2:8069/panda/api/` (emulator → your PC). Set the production URL in `app/build.gradle.kts` (`release` block).

## Not yet included
Per-branch staff permissions (staff currently see all branches), turn-by-turn rider routing, background location sharing for riders (the app shares only while the Deliveries screen is open).
## Before you go live
- Serve Odoo over HTTPS and set `--db-filter` so the API can find the database.
- Set the company currency to **NGN** and load the Nigerian chart (`l10n_ng`); prices and invoices are in Naira.
- Configure an **outgoing mail server**: each status change emails the customer. Without one, Odoo logs "Email Failure" notices.
- The administrator who installs Panda is added to *Panda: Manager* automatically (on a fresh install; add them yourself when upgrading an older database). Add other staff to *Panda: Staff* or *Manager*.

## Testing
The module ships with 28 automated tests (`odoo/panda_laundry/tests/`): order workflows (laundry and on-site), points, invoicing, rider/cleaner API, Paystack initialise/verify/webhook (HTTP mocked, signature and amount checks), Firebase push (mocked), and form/list/kanban views. Run them with:

```bash
./odoo-bin -d panda_test -i panda_laundry --test-tags /panda_laundry --stop-after-init \
  --addons-path=addons,/path/to/panda-laundromart/odoo
```
The same command runs in GitHub Actions on every push (`.github/workflows/odoo-tests.yml`). The invoice test skips on a database with no accounting chart; install your country's chart (e.g. `l10n_ng`) for it to run.

## Verification status
Backend: installed and tested on Odoo 20.0 (PostgreSQL 16, Python 3.12): clean install, upgrade, and all tests passing.
Android: the Kotlin sources parse cleanly and every API call and JSON field matches the live server, but the app has **not** been compiled with Gradle (needs Android Studio and the Google Maven repository). Do a first Gradle sync and a manual run on a device or emulator before release.
