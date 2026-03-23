# Banking Django App (MySQL)

## What you get
- Register / Login / Logout
- Create bank account
- Deposit / Withdraw
- Transfer between accounts
- View transaction history per account

## Prerequisites
- Python 3.10+ (this project uses your venv)
- MySQL Server 8+
- MySQL credentials configured in `banking_system/settings.py`:
  - host: `127.0.0.1`
  - database: `bankingdb`
  - user: `root`
  - password: `root`

## Run it
From the project folder `e:\Python Project\banking_project`:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt

# (Optional if already done) ensure schema exists
.venv\Scripts\python.exe manage.py makemigrations banking
.venv\Scripts\python.exe manage.py migrate

.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Then open: `http://127.0.0.1:8000`

## Seed demo data (roles + users + sample accounts)
```powershell
.venv\Scripts\python.exe manage.py seed_demo
```

Demo logins:
- `customer1` / `cust12345`
- `teller1` / `teller12345`
- `admin1` / `admin12345`

## Try flows
1. Go to `Register`
2. Create your first account on the `Dashboard`
3. Use `Deposit`, `Withdraw`, and `Transfer`
4. View history per account using `Transactions -> View`

