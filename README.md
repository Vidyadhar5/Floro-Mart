# Flower Market – Online Flower Buying and Selling Platform

A full-stack direct farmer-to-customer flower marketplace built with **Python Flask, MongoDB, Scikit-Learn, HTML5, CSS3, and JavaScript**, featuring **28 color-matched flower listings** and **real-world flower photographs** matched to every flower's exact name and color.

## Key Features
- **3 User Roles**: Buyer/Customer, Farmer/Seller, and Admin with secure password hashing (`Werkzeug`), profile management, and forgot-password reset flow.
- **10 Flower Categories & 28 Color-Matched Listings**:
  - **Rose**: Red Dutch Rose, Pink Paneer Rose, Yellow Button Rose, White Bridal Rose
  - **Jasmine (Mallige)**: White Mysore Mallige, White Devanahalli Mallige
  - **Marigold (Chendu Hoovu)**: Orange Marigold, Yellow Marigold
  - **Chrysanthemum (Chamanthi)**: White Chamanthi, Yellow Chamanthi, Purple Daisy Chamanthi
  - **Lotus**: Sacred Pink Lotus, Sacred White Lotus
  - **Lily**: Pink Oriental Lily, White Asiatic Lily, Orange Tiger Lily
  - **Sunflower**: Golden Yellow Sunflower
  - **Kanakambara**: Coral Orange Kanakambara
  - **Gerbera**: Pastel Pink Gerbera, Crimson Red Gerbera, Sunny Yellow Gerbera
  - **Crossandra**: Apricot Orange Crossandra, Yellow Crossandra
- **Farmer / Seller Dashboard**: Upload custom flower images (or let the platform auto-match the real flower photo by name & color), set price per `kg`, `bundle`, `piece`, or `dozen`, manage stock, freshness grade, harvest date, bulk discounts, accept/reject & progress orders, and track earnings.
- **Buyer Experience**: Search & filter by category, **color**, price, nearby city, and bulk eligibility; side-by-side **Price Comparison** across farms; persistent cart with automatic bulk discounts; **Razorpay (Test Mode)** & **Cash on Delivery (COD)** checkout; 6-step order tracking; ratings & reviews.
- **Admin Dashboard**: Verify/revoke farmer accounts, suspend/activate users, manage flower categories, monitor orders & payments, update daily mandi rates, and resolve support complaints.
- **Smart Features**: Daily Live Mandi Market Rates (`/market-prices`), AI Flower Demand Prediction (`/demand-prediction` using Scikit-Learn `RandomForestRegressor`), Harvest Freshness Indicator, Nearby Farm Distance Estimator, and In-App Notifications.

## Setup & Execution Instructions
1. Open a terminal inside `flower-market`:
   ```bash
   cd C:\Users\venka\.gemini\antigravity\scratch\flower-market
   ```
2. Install dependencies (if not already installed):
   ```bash
   pip install -r requirements.txt
   ```
3. Start the Flask server (MongoDB `flower_market` seeds automatically on startup):
   ```bash
   python app.py
   ```
4. Open `http://127.0.0.1:5000` in your browser.

## Demo Accounts
| Role | Email | Password |
|---|---|---|
| Buyer / Customer | `priya@buyer.in` | `buyer123` |
| Bulk Event Buyer | `events@kalyanimandapa.in` | `buyer123` |
| Farmer / Seller (Verified) | `ramesh@greenvalleyfarm.in` | `seller123` |
| Farmer / Seller (Pending Verification) | `kavitha@petalharvest.in` | `seller123` |
| Admin | `admin@flowermarket.in` | `admin123` |
