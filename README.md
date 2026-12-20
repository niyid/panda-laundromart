# Panda Laundromart (Odoo 20 + Android)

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
`POST auth/register`, `POST auth/login`, `GET services`, `GET|POST profile`, `GET orders`, `POST orders/create`, `GET orders/<id>`, `POST orders/<id>/cancel`.

## 2. Android
Open `android/` in Android Studio (Koala+), let it sync (it creates the Gradle wrapper), run. Debug builds talk to `http://10.0.2.2:8069/panda/api/` (emulator → your PC). Set the production URL in `app/build.gradle.kts` (`release` block).

## Not yet included (natural next steps)
Online card payment gateway, Firebase push (device token is already stored on the partner), live map/rider tracking, multi-branch support.
Note: I wrote this against Odoo 20's documented changes but could not run it against a live Odoo 20 instance here, so do a first install on a test database.
