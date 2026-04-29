# NovaBanks — OOP Banking System

## Project Structure
```
banking_system/
├── app.py              ← Python Flask backend (OOP)
├── requirements.txt    ← Dependencies
├── bank_data.json      ← Auto-created data store
└── static/
    └── index.html      ← Frontend (HTML/CSS/JS)
```

## OOP Classes
- **Transaction** — Represents a single bank transaction
- **BankAccount** — Handles deposit, withdraw, statement (supports savings/current)
- **Customer** — Stores user data and owned account numbers
- **Bank** — Orchestrates all operations + JSON persistence

## Setup & Run

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the server
python app.py

# 3. Open in browser
http://127.0.0.1:5000
```

## Features
- Register / Login with hashed passwords
- Auto-create savings account on registration
- Open up to 3 accounts (savings or current)
- Deposit, Withdraw, Transfer funds
- Full transaction history per account
- All data persisted to bank_data.json
