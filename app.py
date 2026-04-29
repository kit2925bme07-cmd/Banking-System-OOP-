from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import json
import os
import hashlib
import uuid
from datetime import datetime

app = Flask(__name__, static_folder='static')
CORS(app)

DATA_FILE = 'bank_data.json'

# ─────────────────────────────────────────────
#  OOP: Core Classes
# ─────────────────────────────────────────────

class Transaction:
    def __init__(self, txn_type, amount, balance_after, description=""):
        self.id = str(uuid.uuid4())[:8].upper()
        self.type = txn_type          # 'credit' | 'debit' | 'transfer_in' | 'transfer_out'
        self.amount = amount
        self.balance_after = balance_after
        self.description = description
        self.timestamp = datetime.now().isoformat()

    def to_dict(self):
        return {
            "id": self.id,
            "type": self.type,
            "amount": self.amount,
            "balance_after": self.balance_after,
            "description": self.description,
            "timestamp": self.timestamp
        }


class BankAccount:
    def __init__(self, account_number, owner_name, account_type="savings", balance=0.0):
        self.account_number = account_number
        self.owner_name = owner_name
        self.account_type = account_type   # 'savings' | 'current'
        self.balance = balance
        self.transactions = []
        self.created_at = datetime.now().isoformat()

    def deposit(self, amount, description="Deposit"):
        if amount <= 0:
            raise ValueError("Deposit amount must be positive.")
        self.balance += amount
        txn = Transaction("credit", amount, self.balance, description)
        self.transactions.append(txn.to_dict())
        return txn

    def withdraw(self, amount, description="Withdrawal"):
        if amount <= 0:
            raise ValueError("Withdrawal amount must be positive.")
        if amount > self.balance:
            raise ValueError("Insufficient funds.")
        self.balance -= amount
        txn = Transaction("debit", amount, self.balance, description)
        self.transactions.append(txn.to_dict())
        return txn

    def get_statement(self):
        return self.transactions[-10:]  # last 10

    def to_dict(self):
        return {
            "account_number": self.account_number,
            "owner_name": self.owner_name,
            "account_type": self.account_type,
            "balance": self.balance,
            "transactions": self.transactions,
            "created_at": self.created_at
        }

    @classmethod
    def from_dict(cls, data):
        acc = cls(data["account_number"], data["owner_name"],
                  data["account_type"], data["balance"])
        acc.transactions = data.get("transactions", [])
        acc.created_at = data.get("created_at", datetime.now().isoformat())
        return acc


class Customer:
    def __init__(self, customer_id, name, email, password_hash, phone=""):
        self.customer_id = customer_id
        self.name = name
        self.email = email
        self.password_hash = password_hash
        self.phone = phone
        self.accounts = []   # list of account_number strings
        self.created_at = datetime.now().isoformat()

    def to_dict(self):
        return {
            "customer_id": self.customer_id,
            "name": self.name,
            "email": self.email,
            "password_hash": self.password_hash,
            "phone": self.phone,
            "accounts": self.accounts,
            "created_at": self.created_at
        }

    @classmethod
    def from_dict(cls, data):
        c = cls(data["customer_id"], data["name"], data["email"],
                data["password_hash"], data.get("phone", ""))
        c.accounts = data.get("accounts", [])
        c.created_at = data.get("created_at", datetime.now().isoformat())
        return c


class Bank:
    def __init__(self):
        self.customers = {}   # email -> Customer
        self.accounts = {}    # account_number -> BankAccount
        self._load()

    # ── Persistence ──────────────────────────
    def _load(self):
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, 'r') as f:
                data = json.load(f)
            for email, cdata in data.get("customers", {}).items():
                self.customers[email] = Customer.from_dict(cdata)
            for acc_no, adata in data.get("accounts", {}).items():
                self.accounts[acc_no] = BankAccount.from_dict(adata)

    def _save(self):
        data = {
            "customers": {e: c.to_dict() for e, c in self.customers.items()},
            "accounts": {a: acc.to_dict() for a, acc in self.accounts.items()}
        }
        with open(DATA_FILE, 'w') as f:
            json.dump(data, f, indent=2)

    # ── Auth ──────────────────────────────────
    @staticmethod
    def _hash(password):
        return hashlib.sha256(password.encode()).hexdigest()

    def register(self, name, email, password, phone=""):
        if email in self.customers:
            raise ValueError("Email already registered.")
        cid = "CUST" + str(uuid.uuid4())[:6].upper()
        customer = Customer(cid, name, email, self._hash(password), phone)
        # Auto-create a savings account
        acc = self._create_account(customer, "savings")
        self.customers[email] = customer
        self._save()
        return customer, acc

    def login(self, email, password):
        c = self.customers.get(email)
        if not c or c.password_hash != self._hash(password):
            raise ValueError("Invalid email or password.")
        return c

    # ── Account Management ───────────────────
    def _generate_acc_number(self):
        return "ACC" + str(uuid.uuid4())[:8].upper()

    def _create_account(self, customer, account_type):
        acc_no = self._generate_acc_number()
        account = BankAccount(acc_no, customer.name, account_type)
        self.accounts[acc_no] = account
        customer.accounts.append(acc_no)
        return account

    def add_account(self, email, account_type):
        c = self.customers.get(email)
        if not c:
            raise ValueError("Customer not found.")
        if len(c.accounts) >= 3:
            raise ValueError("Maximum 3 accounts per customer.")
        acc = self._create_account(c, account_type)
        self._save()
        return acc

    def get_accounts(self, email):
        c = self.customers.get(email)
        if not c:
            raise ValueError("Customer not found.")
        return [self.accounts[a].to_dict() for a in c.accounts if a in self.accounts]

    # ── Transactions ─────────────────────────
    def deposit(self, acc_no, amount, desc="Deposit"):
        acc = self.accounts.get(acc_no)
        if not acc:
            raise ValueError("Account not found.")
        txn = acc.deposit(amount, desc)
        self._save()
        return txn, acc.balance

    def withdraw(self, acc_no, amount, desc="Withdrawal"):
        acc = self.accounts.get(acc_no)
        if not acc:
            raise ValueError("Account not found.")
        txn = acc.withdraw(amount, desc)
        self._save()
        return txn, acc.balance

    def transfer(self, from_acc, to_acc_no, amount):
        src = self.accounts.get(from_acc)
        dst = self.accounts.get(to_acc_no)
        if not src:
            raise ValueError("Source account not found.")
        if not dst:
            raise ValueError("Destination account not found.")
        if from_acc == to_acc_no:
            raise ValueError("Cannot transfer to the same account.")
        src.withdraw(amount, f"Transfer to {to_acc_no}")
        dst.deposit(amount, f"Transfer from {from_acc}")
        self._save()
        return src.balance

    def get_transactions(self, acc_no):
        acc = self.accounts.get(acc_no)
        if not acc:
            raise ValueError("Account not found.")
        return acc.transactions[::-1]  # newest first


# Singleton bank instance
bank = Bank()


# ─────────────────────────────────────────────
#  Routes
# ─────────────────────────────────────────────

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/api/register', methods=['POST'])
def register():
    d = request.json
    try:
        customer, acc = bank.register(d['name'], d['email'], d['password'], d.get('phone', ''))
        return jsonify({"success": True, "customer": customer.to_dict(), "account": acc.to_dict()})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/login', methods=['POST'])
def login():
    d = request.json
    try:
        customer = bank.login(d['email'], d['password'])
        accounts = bank.get_accounts(d['email'])
        return jsonify({"success": True, "customer": customer.to_dict(), "accounts": accounts})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 401

@app.route('/api/accounts', methods=['GET'])
def get_accounts():
    email = request.args.get('email')
    try:
        accounts = bank.get_accounts(email)
        return jsonify({"success": True, "accounts": accounts})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/accounts/add', methods=['POST'])
def add_account():
    d = request.json
    try:
        acc = bank.add_account(d['email'], d['account_type'])
        return jsonify({"success": True, "account": acc.to_dict()})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/deposit', methods=['POST'])
def deposit():
    d = request.json
    try:
        txn, balance = bank.deposit(d['account_number'], float(d['amount']), d.get('description', 'Deposit'))
        return jsonify({"success": True, "transaction": txn.to_dict(), "balance": balance})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/withdraw', methods=['POST'])
def withdraw():
    d = request.json
    try:
        txn, balance = bank.withdraw(d['account_number'], float(d['amount']), d.get('description', 'Withdrawal'))
        return jsonify({"success": True, "transaction": txn.to_dict(), "balance": balance})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/transfer', methods=['POST'])
def transfer():
    d = request.json
    try:
        balance = bank.transfer(d['from_account'], d['to_account'], float(d['amount']))
        return jsonify({"success": True, "balance": balance})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/transactions', methods=['GET'])
def transactions():
    acc_no = request.args.get('account_number')
    try:
        txns = bank.get_transactions(acc_no)
        return jsonify({"success": True, "transactions": txns})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

if __name__ == '__main__':
    os.makedirs('static', exist_ok=True)
    app.run(debug=True, port=5000)
