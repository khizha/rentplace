# RentPlace

REST API for a residential property rental backend platform. The project is developed with Django and Django REST Framework and covers the main workflows involving listings, users, bookings, and reviews.

## About the Project

The goal of RentPlace is to provide a backend for a housing rental service: users can search for suitable listings, landlords can manage their listings, tenants can submit booking requests, and after completing their stay, they can leave reviews.

The project is divided into Django applications by domain:
- `users` - users, registration, authentication, and roles;
- `listings` - property listings, search, filtering, and views;
- `bookings` - bookings and status management;
- `reviews` - reviews and ratings;
- `base` - shared components.

## Features

### Users and Access
- user registration;
- login with email and password;
- JWT authentication with access and refresh tokens;
- retrieving the authenticated user's profile;
- separation of tenant (`Tenant`) and landlord (`Landlord`) capabilities.

### Listings
- creating, viewing, and editing listings;
- soft deletion of a listing and its restoration;
- toggling listing availability (active/inactive);
- displaying listing ratings and view statistics.

### Search, Filtering, and Sorting
The listing endpoint supports:
- text search by title and description;
- filtering by location;
- filtering by minimum and maximum price;
- filtering by room count range;
- filtering by property type;
- sorting by price, creation date, and number of views.

### Bookings
- creating a booking for selected dates;
- viewing bookings available to the current user;
- confirmation or rejection of a request by the landlord;
- cancelling a booking according to the application's rules;
- changing booking status;
- validating dates, listing availability, and overlapping periods;
- preventing users from booking their own listings;
- storing booking terms, including the nightly price at the time of creation and the number of guests.

#### Booking Creation Rules
When creating a booking, the following conditions are checked:
- the check-in date is not in the past;
- the check-out date is later than the check-in date;
- a booking is created no more than 365 days before the check-in date;
- the length of stay does not exceed 30 nights;
- the listing is active;
- the tenant is not the listing owner;
- the number of guests does not exceed the listing's capacity;
- the selected dates do not overlap with another booking for the same listing with the status `PENDING` or `CONFIRMED`.

#### Statuses and Transitions
The following statuses are used: `PENDING`, `CONFIRMED`, `REJECTED`, `CANCELLED`, and `COMPLETED`.
- Only the listing owner can confirm (`CONFIRMED`) or reject (`REJECTED`) a booking with the status `PENDING`.
- A booking can only be confirmed before the check-in date.
- When rejecting a booking, a reason (`rejection_reason`) must be provided; the maximum field length is 500 characters.
- A booking can be cancelled by the tenant or the listing owner if it has the status `PENDING` or `CONFIRMED`.
- The listing owner can only cancel a confirmed booking (`CONFIRMED`).
- Cancellation is allowed no later than two days before the check-in date.
- Only the listing owner can complete a booking (`COMPLETED`), and only if it has the status `CONFIRMED` and the check-out date has been reached.

### Reviews and Ratings
- creating a review for a booking;
- viewing reviews for a listing;
- a rating from 1 to 5 and a text comment;
- a review can be submitted by the tenant associated with the booking after the stay has been completed;
- only one review is allowed per booking.

### Search and View History
- saving search queries made by authenticated users;
- viewing the user's own search history;
- retrieving popular search queries;
- recording listing views;
- viewing the user's own view history;
- counting listing views;
- views by the listing owner are not included in the view statistics for their listing.

## Technologies
| Technology | Purpose |
|---|---|
| Python 3.14 | Application language in the Docker image |
| Django 6.1.3 | Backend framework |
| Django REST Framework 3.18.3 | REST API |
| drf-spectacular 0.30.0 | API OpenAPI schema generation |
| Simple JWT 5.5.1 | JWT authentication |
| MySQL 8.4 | Database in Docker Compose |
| Docker / Docker Compose | Containerization |

## Architecture
The root project configuration is located in `config/`. The API is connected through separate application URL modules:
- `/api/users/`
- `/api/listings/`
- `/api/bookings/`
- `/api/reviews/`

## Main API Endpoints
The root API prefixes are configured in `config/urls.py`.

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/users/register/` | POST | Registration |
| `/api/users/token/` | POST | Obtain JWT tokens |
| `/api/users/token/refresh/` | POST | Refresh token |
| `/api/users/profile/` | GET | User profile |
| `/api/users/logout/` | POST | Revoke refresh token |
| `/api/listings/` | GET | List of listings |
| `/api/listings/` | POST | Create a listing |
| `/api/listings/{id}/` | GET | Listing details |
| `/api/listings/{id}/` | PUT/PATCH | Update a listing |
| `/api/listings/{id}/` | DELETE | Soft deletion |
| `/api/listings/{id}/status/` | PATCH | Change availability |
| `/api/listings/{id}/restore/` | POST | Restore a listing |
| `/api/listings/search-history/` | GET | Search history |
| `/api/listings/popular-searches/` | GET | Popular search queries |
| `/api/listings/view-history/` | GET | View history |
| `/api/bookings/` | GET, POST | View and create bookings |
| `/api/bookings/{id}/` | GET | Booking details |
| `/api/bookings/{id}/status/` | PATCH | Change booking status |
| `/api/reviews/bookings/{booking_id}/` | POST | Create a review for a booking |
| `/api/reviews/listings/{listing_id}/` | GET | Listing reviews |

### Listing Query Parameters
The following parameters are used for `GET /api/listings/`:

| Parameter | Purpose |
|---|---|
| `search` | Search by title and description |
| `location` | Location |
| `min_price` / `max_price` | Price range |
| `min_rooms` / `max_rooms` | Room count range |
| `estate_type` | Property type |
| `ordering=price` / `ordering=-price` | Price in ascending / descending order |
| `ordering=created_at` / `ordering=-created_at` | Creation date |
| `ordering=views` | Number of views |

### Pagination
List APIs use the shared `DefaultPagination` class:
- default page size is 10 records;
- `page` specifies the page number;
- `page_size` specifies the page size;
- maximum page size is 100 records.

## Database
The database is configured through the `DB_ENGINE` environment variable:
- `mysql` - connects to MySQL using the `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` parameters.

## Security Settings
- JWT authentication is used for the API;

## AWS Deployment
The RentPlace application is deployed on AWS. The public application address is not included in this README.

## Project Structure

```text
rentplace/
├── apps/
│   ├── base/
│   ├── users/
│   ├── listings/
│   ├── bookings/
│   └── reviews/
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── manage.py
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```
