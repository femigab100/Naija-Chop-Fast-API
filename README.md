# NaijaChop Food Ordering API

A simple REST API built with **FastAPI** and **Pydantic** for managing meals and customer orders.
All data is stored in Python lists and dictionaries (in-memory). No database is used, so data resets when the server restarts.

## How to run

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Open http://127.0.0.1:8000/docs to test the API in Swagger UI.

## Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Welcome message |
| GET | `/health` | API status |
| GET | `/meals` | All meals. Filters: `category`, `is_available`, `search` |
| GET | `/meals/{meal_id}` | One meal |
| POST | `/meals` | Add a meal (201) |
| PUT | `/meals/{meal_id}` | Update a meal (send only the fields to change) |
| DELETE | `/meals/{meal_id}` | Delete a meal |
| GET | `/orders` | All orders. Filters: `status`, `customer_email` |
| GET | `/orders/{order_id}` | One order |
| POST | `/orders` | Place an order (201) |
| PUT | `/orders/{order_id}` | Update an order (send only the fields to change) |
| DELETE | `/orders/{order_id}` | Cancel an order (status becomes `cancelled`) |

## Business rules

- Every meal and order gets a unique ID (IDs are never reused).
- An order needs at least one meal. Meals must exist (404 if not) and be available (400 if not).
- `total_amount` is calculated from meal prices and quantities. New orders start as `pending`.
- Cancelling keeps the order but sets its status to `cancelled`. A cancelled order cannot be updated or cancelled again (400).
- Invalid data is rejected with 422 (short names, prices of 0 or less, empty descriptions, invalid emails, quantities of 0 or less, and so on).

The app starts with 5 sample meals. "Meat Pie" (id 5) is unavailable, so you can test the unavailable-meal rule.

## Screenshots

The `screenshots/` folder shows every endpoint tested in Swagger UI, including the error cases (404, 400, 422).
