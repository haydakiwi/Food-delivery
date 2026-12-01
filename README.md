# Food Delivery API

Team: **Food Delivery**

The project uses the required **Route -> Service -> Repository -> JSON**
architecture. Milestone 1 provides restaurant discovery and menu browsing.
Milestone 2 adds customer accounts, authentication, and authorization while
preserving the same layered design.

## Requirements

- Python 3.11 or newer
- `pip`

## Setup

```bash
git clone https://github.com/haydakiwi/Food-delivery.git
cd Food-delivery
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On macOS/Linux, use `python3 -m venv .venv` and
`source .venv/bin/activate`.

## Run the application

From the repository root:

```bash
python -m uvicorn app.main:app --reload
```

Open the frontend at:

```text
http://127.0.0.1:8000/frontend/
```

FastAPI's generated API documentation is available at:

```text
http://127.0.0.1:8000/docs
```

## Customer API

| Method | Path                                                | Purpose                                 |
| ------ | --------------------------------------------------- | --------------------------------------- |
| GET    | `/health`                                           | Confirm that the application is running |
| GET    | `/restaurants`                                      | List restaurants                        |
| GET    | `/restaurants/{restaurant_id}`                      | Get restaurant details                  |
| GET    | `/restaurants/{restaurant_id}/menu`                 | Get a restaurant menu                   |
| GET    | `/restaurants/{restaurant_id}/menu/items/{item_id}` | Get one menu item                       |
| GET    | `/docs`                                             | Generated Swagger/OpenAPI documentation |

## Customer accounts and authentication

| Method | Path                       | Purpose                                  |
| ------ | -------------------------- | ---------------------------------------- |
| POST   | `/customers/register`      | Register a customer                      |
| POST   | `/auth/login`              | Sign in and receive a bearer token       |
| GET    | `/customers/me`            | Get the signed-in customer's profile     |
| PATCH  | `/customers/me`            | Update profile and delivery addresses    |
| POST   | `/customers/me/deactivate` | Deactivate the signed-in account         |
| GET    | `/customers/{customer_id}` | Get a customer (administrator role only) |

Passwords are salted and hashed with PBKDF2-SHA256 before crossing the
repository boundary. API responses use the public customer schema and never
return a password hash. Protected operations require
`Authorization: Bearer <access_token>`; invalid or missing authentication
returns HTTP 401, while inactive accounts and insufficient roles return HTTP 403.

The seed customers use the password `Password123!`. `cust_003` is intentionally
inactive for demonstrating the deactivated-account rule.

## Cart, checkout, and orders

All cart, checkout, and order endpoints require an authenticated customer
bearer token using `Authorization: Bearer <access_token>`.

| Method | Path                          | Purpose                                         |
| ------ | ----------------------------- | ----------------------------------------------- |
| GET    | `/carts`                      | Retrieve the signed-in customer's active cart   |
| POST   | `/carts`                      | Create an empty active cart                     |
| POST   | `/carts/items`                | Add a menu item to the active cart              |
| PATCH  | `/carts/items/{menu_item_id}` | Update the quantity of a cart item              |
| DELETE | `/carts/items/{menu_item_id}` | Remove an item from the cart                    |
| DELETE | `/carts/items`                | Clear the active cart                           |
| POST   | `/checkout`                   | Create an order from the active cart            |
| GET    | `/orders`                     | Retrieve the signed-in customer's order history |

Cart operations enforce business rules, including allowing items from only
one restaurant per cart, checking menu-item availability, and limiting item
quantities to 50.

Checkout validates the cart and calculates item prices and delivery fees using
current server-side data. A delivery address may optionally be supplied in the
checkout request.

Orders are associated with the customer who placed them. Customers can only
retrieve their own order history, which is returned newest first.

In M2, newly created orders have the status `placed`. The full order-status
lifecycle is deferred to M3.

The restaurant list supports:

- `search` — case-insensitive restaurant-name search
- `cuisine` — case-insensitive cuisine filter
- `is_open` — filter by open/closed status

## Frontend

The frontend is intentionally simple because M1 prioritizes functionality over
visual design. It provides:

- restaurant listing from the real API;
- search and cuisine/open-status filtering;
- restaurant details;
- restaurant menu and menu-item display;
- a create/update restaurant form that calls the management API.

Restaurant data is never hard-coded into the frontend. The browser calls the
FastAPI application with `fetch()` and displays the returned API data.

## Management API

The management form is designed to use the team's restaurant-management
endpoints:

```text
POST /restaurants
PATCH  /restaurants/{restaurant_id}
```

The request body contains the restaurant fields:

```json
{
  "name": "Example Restaurant",
  "cuisine": "Japanese",
  "rating": 4.5,
  "delivery_time_minutes": 30,
  "delivery_fee": 2.99,
  "is_open": true,
  "address": "123 Main St"
}
```

The management endpoints are implemented in the team's management feature.

## Data and configuration

Committed data lives in:

- `data/restaurants.json`
- `data/menu_items.json`
- `data/customers.json`
- `data/carts.json`
- `data/orders.json`

The application paths can be overridden with:

- `DATA_PATH`
- `MENU_ITEMS_PATH`
- `CUSTOMERS_PATH`
- `CARTS_PATH`
- `ORDERS_PATH`
- `AUTH_SECRET` — set this to a private random value outside local development
- `AUTH_TOKEN_TTL_SECONDS` — bearer-token lifetime (default: 3600 seconds)
- `PASSWORD_HASH_ITERATIONS` — PBKDF2 work factor (default: 100000)

Tests use temporary files and do not modify committed application data.

## Run the tests

```bash
python -m pytest -v
```

## Continuous Integration

GitHub Actions is configured in `.github/workflows/ci.yml`.

The workflow runs automatically on:

- pushes to `main`;
- pull requests targeting `main`; and
- manual workflow dispatch.

It installs the dependencies and executes the complete pytest suite on Python
3.11 and 3.12.

## Repository structure

```text
Food-delivery/
|-- .github/workflows/ci.yml
|-- app/
|   |-- api/routes/                 # HTTP route handlers
|   |-- core/config.py              # Application configuration
|   |-- repositories/               # JSON data access
|   |-- schemas/                    # Pydantic models
|   |-- services/                   # Business logic
|   `-- main.py                     # FastAPI application entry point
|-- data/                           # Persistent JSON data
|-- frontend/
|   |-- index.html                  # Browser UI
|   |-- app.js                      # API integration
|   `-- styles.css                  # Basic presentation
|-- docs/                           # M1 documentation
|-- scrum/                          # Scrum meeting notes
|-- tests/                          # Automated tests
|-- requirements.txt
`-- README.md
```

## Request flow

A customer request follows:

```text
Frontend
   -> FastAPI Route
   -> Service
   -> Repository
   -> JSON data
```

For example, selecting a restaurant in the frontend calls
`GET /restaurants/{restaurant_id}` and
`GET /restaurants/{restaurant_id}/menu`.

The route handles HTTP concerns, the service contains business logic, the
repository reads/writes persistent data, and Pydantic models define the API
contract.

## M1 submission checklist

Before creating the immutable `m1-vertical-slice` tag:

1. Run `python -m pytest -v`.
2. Start the application and test `/health`, `/restaurants`, `/docs`, and the
   frontend.
3. Verify the frontend can retrieve restaurants and menus from the API.
4. Verify the management form against the team's management endpoints.
5. Ensure every implementation feature is linked to a GitHub issue.
6. Ensure merged code was reviewed through a pull request.
7. Update `PROVENANCE.md` and the Decision Receipt.
8. Update all scrum notes.
9. Create the `m1-vertical-slice` tag only after the final submission commit.
10. Record the full commit SHA in the Canvas PDF.

Do not commit secrets, credentials, environment files, or access tokens.

## Docker Deployment (Milestone 3)

### Build Backend Image

```bash
docker build --platform linux/amd64 -t food-delivery .
```

### Run Backend Container

```bash
docker run -p 8000:8000 food-delivery
```

### Run With Docker Compose

```bash
docker compose up --build
```

### Application URLs

Frontend:

```text
http://localhost:8000/frontend/
```

Backend API:

```text
http://localhost:8000/docs
```

Health Check:

```text
http://localhost:8000/health
```

### Notes

- Docker images should be built using `--platform linux/amd64` to ensure compatibility with Intel-based evaluation machines.
- JSON data files are located in the `data/` directory.
- The application requires no additional dependency installation when run through Docker.

### Build Backend Image

```bash
docker build --platform linux/amd64 -t food-delivery .
```
