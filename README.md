# Credit Approval System

A **Django REST Framework** backend that evaluates loan eligibility using a credit scoring engine, built for the internship backend assignment.

> 📦 Entire application (Django + PostgreSQL) is fully Dockerized and boots with a single command.

## Tech Stack
- **Backend**: Python 3.11, Django 4.2, Django REST Framework
- **Database**: PostgreSQL 15
- **Containerization**: Docker + Docker Compose

## Requirements

- [Docker](https://www.docker.com/) & Docker Compose

## Quick Start

```bash
# Clone the repository
git clone <your-repo-url>
cd credit_system

# Start everything with one command
docker compose up --build
```

The API will be available at **`http://localhost:8000`**.

On startup, the system automatically:
1. Waits for PostgreSQL to be healthy
2. Runs database migrations
3. Ingests **300 customers** and **782 loans** from Excel files via background workers
4. Starts the Gunicorn server (3 workers)

---

## API Endpoints

### `POST /register`
Register a new customer. Approved limit = 36 × monthly_salary (rounded to nearest lakh).

**Request:**
```json
{
  "first_name": "John",
  "last_name": "Doe",
  "age": 30,
  "monthly_income": 50000,
  "phone_number": 9876543210
}
```

**Response (201):**
```json
{
  "customer_id": 305,
  "name": "John Doe",
  "age": 30,
  "monthly_income": 50000,
  "approved_limit": 1800000,
  "phone_number": 9876543210
}
```

---

### `POST /check-eligibility`
Check loan eligibility based on credit score (compound interest used for EMI calculation).

**Request:**
```json
{
  "customer_id": 1,
  "loan_amount": 100000,
  "interest_rate": 10.0,
  "tenure": 12
}
```

**Response (200):**
```json
{
  "customer_id": 1,
  "approval": true,
  "loan_amount": 100000.0,
  "interest_rate": 10.0,
  "corrected_interest_rate": 12.0,
  "tenure": 12,
  "monthly_installment": 8884.88
}
```

> ℹ️ `corrected_interest_rate` is set to the minimum allowed rate for the customer's credit score slab if the requested rate is too low.

---

### `POST /create-loan`
Process a new loan if eligible.

**Request:**
```json
{
  "customer_id": 1,
  "loan_amount": 100000,
  "interest_rate": 10.0,
  "tenure": 12
}
```

**Response (201 if approved, 200 if rejected):**
```json
{
  "loan_id": 800,
  "customer_id": 1,
  "loan_approved": true,
  "message": "Loan approved successfully.",
  "monthly_installment": 8791.59
}
```

---

### `GET /view-loan/<loan_id>`
View loan and associated customer details.

**Response (200):**
```json
{
  "loan_id": 5930,
  "customer": {
    "id": 14,
    "first_name": "Jane",
    "last_name": "Doe",
    "phone_number": 9876543210,
    "age": 35
  },
  "loan_amount": 900000.0,
  "interest_rate": 8.2,
  "monthly_installment": 15344.0,
  "tenure": 129
}
```

---

### `GET /view-loans/<customer_id>`
View all active (current) loans for a customer.

**Response (200):**
```json
[
  {
    "loan_id": 5930,
    "loan_amount": 900000.0,
    "interest_rate": 8.2,
    "monthly_installment": 15344.0,
    "repayments_left": 20
  }
]
```

---

## Credit Scoring Logic

Credit score (0–100) is computed from four components:

| Component | Weight |
|-----------|--------|
| Past loans paid on time | 35 pts |
| Number of loans taken | 20 pts |
| Loan activity in current year | 20 pts |
| Loan approved volume vs limit | 25 pts |

**Special rule:** If sum of current loans > approved limit → credit score = 0

**Loan approval rules:**
- Score > 50 → Approve at any rate
- 30 < Score ≤ 50 → Approve if interest rate ≥ 12%
- 10 < Score ≤ 30 → Approve if interest rate ≥ 16%
- Score ≤ 10 → Reject
- Total EMIs > 50% of monthly salary → Reject

---

## Running Tests

```bash
# Run all 14 unit tests inside the running container:
docker compose exec web python manage.py test credit_app
```

Expected output: `Ran 14 tests in X.XXXs — OK`

---

## Project Structure

```
credit_system/
├── credit_app/
│   ├── management/
│   │   └── commands/
│   │       └── ingest_data.py   # Background data ingestion
│   ├── models.py                # Customer & Loan models
│   ├── views.py                 # API views
│   ├── serializers.py           # Request/response serializers
│   ├── utils.py                 # Credit scoring, EMI calculation
│   ├── urls.py                  # App URL routing
│   └── tests.py                 # Unit tests
├── credit_system/
│   ├── settings.py
│   └── urls.py
├── data/
│   ├── customer_data.xlsx
│   └── loan_data.xlsx
├── Dockerfile
├── docker-compose.yml
├── entrypoint.sh
├── manage.py
└── requirements.txt
```
