# Gbewa — Backend API & Real-Time Engine

> **Status: Archived & Open-Sourced.** Gbewa is no longer under active development. The production GCP VM, Firebase project, Paystack keys, and `amalgbewa.com` services have been deactivated. This repository is published as-is as a technical writeup and honest artifact of a 300+ hour software engineering and startup journey.

**Gbewa** (*"bring it here"* in Yoruba) was a registered on-demand delivery business in Nigeria, built for **Ilorin** under the domain `amalgbewa.com` (because `gbewa.com` was already parked by an inactive delivery app).

### The Gbewa Ecosystem
| Component | Stack | Repository |
| :--- | :--- | :--- |
| **Backend API & Realtime** *(this repo)* | Django, DRF, Channels (Daphne), Redis, PostGIS, Celery / Django Tasks | https://github.com/AMuh2020/deliveryapp_backend |
| **Customer App** | Flutter (`Provider`, `go_router`, Google Maps, WebSockets, FCM) | https://github.com/AMuh2020/delivery_app |
| **Driver App** | Flutter (live GPS streaming, WebSocket dispatch, background service) | https://github.com/AMuh2020/delivery_driver_app |
| **Website & Restaurant Dashboard** | Next.js, React Query, Tailwind CSS, Firebase (hosted on Vercel) | https://github.com/AMuh2020/delivery_app_website |

---

## Story & Context

Gbewa started in **May 2024** as a pure software engineering learning project. Outside of basic REST APIs, almost everything here—GeoDjango/PostGIS spatial queries, real-time WebSockets with Django Channels, background task queues, Paystack split/payout flows, phone OTPs via KudiSMS, Dockerized Alpine builds, and multi-client state orchestration—was completely new.

In **early 2025**, realizing that Ilorin still had no real food delivery platform, I spent **10 hours a day** through summer 2025 (300+ hours total, documented near-daily for ~100 days on [Instagram @amalworks_24](https://www.instagram.com/amalworks_24/), plus a [status walkthrough video](https://youtu.be/ncC6IVU64_w?si=Qakn-0Xl3Q_lhY2o)) turning the prototype into a launchable system—including publishing the customer app to the **Apple App Store** and **Google Play beta**. Ultimately, launching a local marketplace proved to be far more about rider operations and restaurant training than code, and even Chowdeck's late-2025 entry into Ilorin was short-lived ([YouTube video](https://www.youtube.com/watch?v=A7OFNgGTpsY)). As another project took off, Gbewa was wound down and open-sourced.

> **Honest testing note:** I wrote little to no automated tests for this backend. Instead, I manually ran the full end-to-end order loop **400+ times** across multiple driver apps, the customer app, and the restaurant dashboard. It was a blast watching every transition, timeout, and live GPS update click into place—and if I ever built a v2, automated state-machine transition tests would be commit #1.

---

## Production Infrastructure (Running a Full Stack on a GCP `e2-micro`)

One of the fun engineering constraints of Gbewa was running the **entire** backend infrastructure on a single free-tier **GCP `e2-micro` VM** using Docker Compose:

```mermaid
flowchart TB
    subgraph Vercel ["Vercel"]
        WEB["Next.js Website & Restaurant Dashboard"]
    end

    subgraph GCP ["GCP e2-micro VM (Docker Compose)"]
        NGX["Nginx (SSL 80/443 + static/media)"]
        DAPH["Django + Daphne ASGI (:8000)"]
        CEL["Celery / RQ Worker"]
        RED["Redis (Channels + Queue)"]
        PG["PostgreSQL + PostGIS"]
        NGX --> DAPH
        DAPH --> PG
        DAPH --> RED
        CEL --> RED
        CEL --> PG
    end

    MOB["Customer & Driver Flutter Apps"] --> NGX
    WEB --> NGX
```

- **Why the frontend moved to Vercel:** `nextjs-app` originally lived inside the same `docker-compose.yaml`, but compiling and running Next.js alongside PostGIS, Redis, Daphne, and Celery on an `e2-micro` wasn't worth the RAM pressure—so the web app was offloaded to **Vercel**.
- **Alpine + GeoDjango:** `Dockerfile.django` was migrated to `python:3.13.8-alpine3.22` (`560516b`) with `gdal`, `geos`, and `proj` wired up explicitly (`GDAL_LIBRARY_PATH`, `PROJ_LIBRARY_PATH`, `GEOS_LIBRARY_PATH`) to keep container footprints lean.
- **Custom Git deployment pipeline:** Deployments ran via a lightweight shell script (`update_script.sh`) on the VM that pulled `deliveryapp_backend` from GitHub, rebuilt the `django-app` Docker image, and restarted it with `docker compose up -d django-app`.

---

## Technical Writeup: Key Engineering Learnings

### 1. Order State Machine & Concurrency
A delivery order is a distributed **8-state linear state machine** (`ORDER_CREATED` → `PENDING` → `PENDING_PAYMENT` → `PAID` → `PREPARING` → `READY` → `ON_THE_WAY` → `DELIVERED`, plus 4 cancellation states) synchronized across three independent clients and timed transitions:
- **5-minute business acceptance timeout** (`ORDER_BUSINESS_ACCEPT_TIMEOUT = 300`)
- **15-second driver assignment offer timeout** (`ORDER_DRIVER_ASSIGN_TIMEOUT = 15`)
- **5-minute driver search timeout** (`ORDER_LOOKING_FOR_DRIVER_TIMEOUT = 300`)

Early versions stored financial fields as floats before migrating to `Decimal` everywhere (`38d69ab`, July 2024). Later, status transitions were centralized inside `transaction.atomic()` with `Order.objects.select_for_update()` (`orders/services.py`) to prevent concurrent updates from corrupting state.

### 2. Hooks: Why Moving Off Django `pre_save` Signals Mattered
In the 2024–2025 codebase, almost every side effect of an order status change—firing WebSocket broadcasts, sending FCM push notifications, kicking off driver dispatch timers, and triggering Paystack payouts (`pay_business`, `pay_driver`)—lived inside `@receiver(pre_save, sender=Order)` and `@receiver(pre_save, sender=DriverOrderAssignment)`.

**What broke in practice:**
- Calling `.save()` anywhere (including Django Admin, serializers, or background tasks) silently triggered external I/O (Redis, Firebase, Paystack) *before* the DB write even committed.
- Comparing `old_instance = sender.objects.get(pk=instance.pk)` inside `pre_save` caused extra queries and subtle re-entrancy bugs whenever a signal handler mutated and saved the model again.
- **The fix:** Extracting `handle_order_status_change(order_id, new_status)` in `orders/services.py` as the single explicit entry point for transitions (keeping `DriverOrderAssignment` as a visible reminder of the earlier pattern).

### 3. Background Timers: Blocking `time.sleep` in Celery → Scheduled Tasks
In the initial Celery implementation (`560516b`), timeout tasks literally ran `time.sleep(300)` inside a Celery worker (`-c 4` concurrency), tying up worker slots for 5 minutes per pending order! Later iterations replaced this with **Django 6 `django.tasks` + `rq-scheduler`** using `.using(run_after=timezone.now() + timedelta(seconds=...)).enqueue(...)` so timers don't hold worker processes hostage.

### 4. WebSockets (Django Channels + Redis), Dispatch Cascading, & Route Tracking
Push notifications alone couldn't support 15-second driver offer countdowns or live GPS pin updates. The `realtime/` app implements dedicated `AsyncWebsocketConsumer` subclasses (`customer.py`, `driver.py`, `business.py`) backed by Redis Channel Layers with scoped groups:
- `customer_<user_id>` — order status updates & driver acceptance events
- `driver_<user_id>` — dispatch offers (`ORDER_ASSIGNMENT_REQUEST`), pickup alerts, and incoming GPS coordinates
- `business_<business_id>` — `NEW_ORDER_ALERT` and live order state changes
- `order_<order_id>` — order-scoped live tracking broadcasts (also recording coordinates so completed trips could be **mapped and visualized post-journey**)

FCM (`orders/messages.py`) remains wired as a background fallback when a mobile client is suspended or disconnected.

**Multi-driver cascading & industry dispatch comparison:** One of the biggest highlights of building Gbewa was running multiple driver apps simultaneously and watching an order automatically cascade to the next rider when one rejected it or their 15-second offer timer expired. I dove into how **Uber** ranks and selects couriers, with plans to evolve Gbewa's sequential dispatch into a scored heuristic (proximity/distance, completed-order count, fairness). In large-scale industry platforms (Uber Eats, DoorDash), this goes even further—replacing single-order sequential offers with batched global matching (min-cost max-flow / Hungarian algorithms over **H3** spatial grids), ML ETA prediction, durable workflow engines (Temporal/Cadence) for timeouts, and Kafka-backed telemetry pipelines instead of a single GCP `e2-micro` VM.

### 5. Domain Evolution (Restaurant-Only → Multi-Vertical Experiment)
Through late 2025, the backend was strictly restaurant-focused (`restaurants` app, menu categories, options/choices, `own_riders`, and restaurant staff management). In the final refactor pass, the schema was generalized into `businesses` + `catalog` to support Food, Retail, and Pharmacy verticals. *(Note: `delivery_app_website` still targets the original restaurant endpoints.)*

---

## Project Layout

```text
deliveryapp_backend/
├── delivery_app/    # Settings, ASGI/WSGI, URL routing, Firebase Admin setup
├── users/           # CustomUser (phone/email auth), Customer/Driver/BusinessStaff profiles, OTPs
├── businesses/      # Business profiles (Restaurant & Retail extensions)
├── catalog/         # Products, categories, options/choices, inventory extensions
├── orders/          # Order models, transactional status service, timeout tasks, FCM messages
├── realtime/        # Django Channels WebSocket consumers (customer, driver, business)
├── locations/       # PostGIS Address models & geospatial helpers
├── transactions/    # Paystack initialization, verification, driver & business payouts
├── discounts/       # Promo code validation & order discount application
└── reviews/         # Ratings & reviews
```

---

## Local Setup (Reference Only)

1. Copy `.env.example` to `.env` and fill in your local PostgreSQL/PostGIS, Redis, Paystack, and KudiSMS credentials.
2. Add your Firebase Admin service account JSON under `keys/` and update `delivery_app/firebase_setup.py`.
3. Install dependencies and run migrations:
   ```bash
   pip install -r requirements.txt
   python manage.py migrate
   ```
4. Start the ASGI server (requires Redis running locally):
   ```bash
   daphne -b 0.0.0.0 -p 8000 delivery_app.asgi:application
   ```

---

## License

Released under the [MIT License](LICENSE).
