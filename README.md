# Indian Restaurant Management Application (POS & Accounts)
*Location: C.T. Road, Puri-2*

A free, offline-capable, responsive Restaurant Management Progressive Web App (PWA) designed for simple daily operation on **Windows laptops** and **Android mobile phones**.

---

## 🌟 Key Features

1. **Fast, 1-Handed Order Entry:**
   - Visual category chips (Veg Curry, Biryani, Roti & Naan, Chicken, South Indian, Dosa, etc.).
   - Instant search and simple `+` and `−` quantity steppers.
   - Live order total, estimated food cost, and estimated gross profit calculations.
   - Quick 1-tap payment method recording: **Cash**, **UPI**, **Credit (Khata)**, **Other**.
2. **100% Free & Local:**
   - Zero cloud subscriptions, zero paid APIs, zero hosting costs.
   - Runs locally on your laptop over your existing Wi-Fi network.
3. **Offline-First PWA (Zero Lost Orders):**
   - Works even if the laptop goes to sleep or Wi-Fi drops.
   - Orders placed on the phone are saved safely in the phone's **IndexedDB** memory.
   - Automatically synchronizes to the main database when connection returns.
   - Built-in deduplication guarantees **no duplicate orders**.
4. **Excel Integration & Preservation:**
   - Seeded from `INDIAN RESTAURANT MENU-2.xlsx`.
   - Safely updates `INDIAN RESTAURANT.xlsx` daily `SALE PRICE`, `COST PRICE`, and `COST %`.
   - **Never overwrites or deletes:** Preserves all existing monthly sheets (October, November, December 2026), staff salary attendance matrices, and expense fields (`GROCERY`, `STAFF ADVANCE`, `GAS`, `ASSET EXP`).
   - Appends a detailed `ORDER_DETAILS` tab listing every order and dish line item.
5. **Data Safety & Backups:**
   - Automatic database backups created on startup and daily in the `backups/` directory.
   - 1-click database backup download (`.db`).
   - 1-click database restore with schema verification.

---

## 📂 Project Structure

```
Restraunt_App/
│
├── app.py                     # Main Flask REST API & Web Server
├── database.py                # SQLite database manager & Menu seeder
├── excel_manager.py           # Excel synchronization & OpenPyXL engine
├── setup_initial_excel.py     # Generates authentic template workbooks
├── requirements.txt           # Python package dependencies
├── start_app.bat              # 1-Click Windows launcher script
├── stop_app.bat               # 1-Click Windows stop script
│
├── test_backend.py            # Unit test suite
├── test_integration.py        # Integration & Excel preservation test suite
│
├── static/                    # Frontend Progressive Web App
│   ├── index.html             # Single-page interface
│   ├── manifest.json          # PWA Web App Manifest
│   ├── sw.js                  # Service Worker for offline caching
│   ├── css/
│   │   └── style.css          # Touch-optimized, responsive CSS styling
│   ├── js/
│   │   ├── db.js              # IndexedDB offline order queue manager
│   │   └── app.js             # POS logic, payments, reports, Excel sync
│   └── icons/                 # PWA app icons (72x72 to 512x512)
│
├── backups/                   # Automatic timestamped database backups (.db)
└── exports/                   # Standalone downloadable Excel sales reports
```

---

## 🚀 How to Run on Windows (Laptop / Main Server)

### Quick 1-Click Launch:
Double-click **`start_app.bat`**.

This script will:
1. Verify Python is installed.
2. Automatically check and install dependencies from `requirements.txt`.
3. Initialize the SQLite database and seed the menu.
4. Open the application in your default web browser at `http://localhost:5000`.

### To Stop the Server:
Close the command window, or double-click **`stop_app.bat`**.

---

## 📱 How to Connect an Android Phone

> **Important Note:** The Windows laptop acts as the main server and holds the primary database. **The laptop must be switched on and connected to the same Wi-Fi router** for other phones to access it or synchronize orders.

1. Connect the Android phone to the **same Wi-Fi network** as the laptop.
2. In the app on the laptop, click the **Settings & Phone** tab:
   - You will see the local Wi-Fi URL (e.g., `http://192.168.1.15:5000`) and a **QR Code**.
3. Open the phone's camera or browser (Chrome) and scan the QR code (or type the address).
4. **To install as a normal Android app:**
   - Tap the 3 dots (**⋮**) in Chrome's top-right corner.
   - Tap **"Add to Home screen"** or **"Install App"**.
   - An icon will appear on the phone's home screen. Your uncle can tap it just like a regular mobile app!

---

## 📶 Offline Mode & Automatic Syncing

* **When Wi-Fi is Connected:**
  The top status badge shows **Online (Connected)** in green. Orders are saved instantly to the laptop's database.
* **When Laptop is Asleep or Wi-Fi Disconnected:**
  The status badge automatically changes to **Offline (Local Safe Mode)**.
  Your uncle can continue taking orders as usual.
  Orders are saved safely on the phone inside **IndexedDB**.
  The top sync button displays **Sync (X)** showing how many orders are waiting.
* **When Connection Returns:**
  The app automatically detects the laptop, sends the queued orders, and notifies: *"Successfully synced X orders!"*.
  Each order has a unique UUID `client_order_id`, so **duplicate orders can never occur**.

---

## 📑 Excel Integration (`INDIAN RESTAURANT.xlsx`)

1. Open the **Excel Sync** tab in the app.
2. Click **"Sync Data to INDIAN RESTAURANT.xlsx"**.
3. What happens automatically:
   - A backup of the workbook is saved in `backups/`.
   - The app matches each order date with the corresponding month sheet (`OCTOBER-2026`, `NOVEMBER-2026`, `DECEMBER-2026`, or creates the next month sheet).
   - Writes the day's total revenue to **SALE PRICE** (Column C).
   - Writes the day's estimated food cost to **COST PRICE** (Column D).
   - Updates **COST %** (Column F) with the formula `=IF(C{r}>0, D{r}/C{r}*100, 0)`.
   - **Preserves existing data:** Manual fields (`GROCERY`, `STAFF ADVANCE`, `ASSET EXP`, `GAS`), staff salary attendance tables, and summary formulas at the bottom remain completely intact.
   - Appends / refreshes the **`ORDER_DETAILS`** sheet with every individual dish sold, prices, costs, gross profit, and payment method.

---

## 💾 Database Safety & Backup / Restore

* **Database location:** `restaurant.db` in the app directory.
* **Automatic backups:** Generated in the `backups/` directory every time the server starts and safely rotated.
* **Manual Backup:** In the **Settings** tab, tap **"Download Database Backup (.db)"** to download a copy anytime.
* **Restore:** Tap **"Restore Database from Backup File"**, select any previous `.db` file. The app validates the file structure, creates a safety backup of current data, and restores it.

---

## 🧪 Running Automated Tests

Run the full automated test suite anytime with:
```powershell
python -m pytest test_backend.py test_integration.py -v
```
All 13 automated tests cover health checks, menu queries, POS order creation, offline sync, deduplication, report calculations, snapshot pricing, and Excel preservation.
