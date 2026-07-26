# News Application

A comprehensive Django-based news application that allows readers to view articles from publishers and independent journalists, with role-based access control and a RESTful API.

## Features

### User Roles
- **Reader**: View articles and newsletters, subscribe to publishers/journalists
- **Editor**: View, update, delete articles/newsletters, approve articles
- **Journalist**: Create, view, update, delete articles and newsletters

### Core Functionality
- Article management with approval workflow
- Newsletter creation and curation
- Publisher management
- Email notifications for approved articles
- RESTful API with token authentication
- Role-based access control
- Subscription system for readers

## Recent Updates

This project was reviewed and extended. Key fixes and additions:

**Critical bug fixes**
- `CustomUser.save()` touched many-to-many managers (`subscribed_publishers`) *before* calling `super().save()`. On a brand-new journalist account this raised `ValueError` immediately — meaning journalist creation, including in the test suite's own `setUp()`, would crash. Fixed by saving first.
- The article-approval signal compared `Article.objects.get(pk=...)` to `instance` *inside* `post_save` — but by then the row is already committed, so it always looked "already approved" and silently never sent notifications. Now tracked correctly via a `pre_save` receiver.
- `ArticleCreateView`, `ArticleUpdateView`, `ArticleDeleteView` defined `test_func()` but never mixed in `UserPassesTestMixin`, so the role checks were dead code — any logged-in user could create/edit/delete articles through the web UI. Fixed.
- `UserViewSet` filtered readers' visible users by `role__in=['journalist', 'publisher']` — `'publisher'` isn't a valid role (Publisher is a separate model), so this always silently returned only journalists via a broken filter. Cleaned up.
- `ArticleApprovalSerializer` referenced `serializers.current_timezone`, which doesn't exist, and would raise `AttributeError` the moment it was used. Fixed to use `django.utils.timezone`.
- `rest_framework.authtoken` was missing from `INSTALLED_APPS`, so the `Token` model's table was never migrated even though views/tests depend on it.
- Role-rejection errors used DRF's `ValidationError` (HTTP 400) where the tests (correctly) expected `403 Forbidden`. Switched to `PermissionDenied` / real permission classes.
- `base.html` linked to `{% url 'api_logout' %}`, which didn't exist anywhere in `urls.py`, and to `{% url 'api_login' %}`, a POST-only DRF endpoint with no template — the nav bar's login/logout links were broken.
- `setup_database.py` never assigned **any** permissions to the Reader group, and gave the Editor group `add_*` (create) permissions the spec explicitly withholds from editors. Now Reader = view-only, Editor = view/change/delete (no create), Journalist = full CRUD, matching the spec exactly.
- The admin's bulk "Approve selected articles" action used `queryset.update(approved=True)`, which bypasses `save()` entirely — `approved_by`/`approved_at` were never set and the approval signal (email + webhook) never fired for bulk approvals. Now goes through `Article.approve()` per article.

**New functionality**
- Working session-based **register / login / logout** flow for the web UI (`/register/`, `/login/`, `/logout/`), with a public sign-up form that can only create Reader accounts (Editor/Journalist accounts are provisioned via the Django admin).
- `permissions.py` with explicit `IsJournalist`, `IsEditor`, `IsEditorOrJournalist`, and object-level `IsOwnerJournalistOrEditor` DRF permission classes, replacing permission methods that always returned the same thing regardless of action.
- The `/api/approved/` internal webhook now requires an `X-Internal-Secret` header (see `INTERNAL_API_SECRET` in `.env`) instead of being open to anyone on the internet.
- `settings.py` now reads secrets/config from environment variables via `python-decouple` (matching the `.env.example` and `requirements.txt` that were already in the project but unused) instead of hardcoding the secret key and DB credentials.
- Added tests covering the new auth views and the signal/model bug fixes.



- **Backend**: Django 6.0.6
- **API**: Django REST Framework 3.17.1
- **Database**: MariaDB/MySQL
- **Authentication**: Token-based authentication
- **Frontend**: Bootstrap 5.3.0

## Installation

### Table of Contents
- [Prerequisites](#prerequisites)
- [Manual Setup (Virtual Environment)](#manual-setup-virtual-environment)
- [Docker Setup](#docker-setup)
- [Environment Configuration](#environment-configuration)

### Prerequisites
- Python 3.8+
- Docker (for containerized setup)

### Manual Setup (Virtual Environment)

This is the recommended approach for local development.

#### Step 1: Clone the Repository
```bash
git clone <repository-url>
cd news-application
```

#### Step 2: Create Virtual Environment
```bash
# On Windows
python -m venv venv
venv\Scripts\activate

# On macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

#### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

#### Step 4: Configure Environment Variables
```bash
# Copy the example environment file
cp .env.example .env

# Edit .env with your settings
# Default settings work for local development with SQLite
```

#### Step 5: Run Migrations
```bash
python manage.py migrate
```

#### Step 6: Create Superuser (Optional)
```bash
python manage.py createsuperuser
```

#### Step 7: Run Development Server
```bash
python manage.py runserver
```

Visit `http://localhost:8000` in your browser.

---

### Docker Setup

Docker allows you to run the application in an isolated container environment without installing Python or dependencies on your system.

#### Prerequisites
- Docker (https://www.docker.com/products/docker-desktop)
- Docker Compose

#### Step 1: Clone the Repository
```bash
git clone <repository-url>
cd news-application
```

#### Step 2: Configure Environment Variables for Docker
```bash
# Copy the example environment file
cp .env.example .env

# **IMPORTANT**: Update .env for Docker
# Change DATABASE HOST from "localhost" to "host.docker.internal"
# This allows the container to reach your local database
```

#### Step 3: Build and Run with Docker Compose
```bash
# Build the Docker image
docker-compose build

# Run the application
docker-compose up

# Run in background (optional)
docker-compose up -d
```

#### Step 4: Run Migrations (if using Docker)
```bash
docker-compose run web python manage.py migrate
```

#### Step 5: Access the Application
Visit `http://localhost:8000` in your browser.

**Note:** The `docker-compose.yml` includes PostgreSQL by default. If you prefer to use SQLite:
1. Comment out the `db` service in `docker-compose.yml`
2. Remove `depends_on: - db` from the `web` service
3. Change `DB_ENGINE` to `django.db.backends.sqlite3` in `.env`

To stop Docker services:
```bash
docker-compose down
```

---

### Environment Configuration

Create a `.env` file in the root directory with the following variables:

**For Manual Setup (SQLite - Default)**
```
DEBUG=True
SECRET_KEY=your-secret-key-here
DB_ENGINE=django.db.backends.sqlite3
DB_NAME=db.sqlite3
DB_HOST=localhost
DB_PORT=5432
ALLOWED_HOSTS=localhost,127.0.0.1
```

**For Docker Setup with PostgreSQL**
```
DEBUG=True
SECRET_KEY=your-secret-key-here
DB_ENGINE=django.db.backends.postgresql
DB_NAME=news_db
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=host.docker.internal    # Key change for Docker
DB_PORT=5432
ALLOWED_HOSTS=localhost,127.0.0.1
```

For MariaDB/MySQL, update accordingly:
```
DB_ENGINE=django.db.backends.mysql
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=news_db
```

## API Endpoints

### Authentication
- `POST /api/token/` - Obtain authentication token
- `POST /api/login/` - Alternative login endpoint

### Articles
- `GET /api/articles/` - List all articles (filtered by role)
- `GET /api/articles/{id}/` - Retrieve specific article
- `POST /api/articles/` - Create article (journalists only)
- `PUT /api/articles/{id}/` - Update article (editors/journalists)
- `DELETE /api/articles/{id}/` - Delete article (editors only)
- `GET /api/articles/subscribed/` - Get subscribed articles (readers only)
- `POST /api/articles/{id}/approve/` - Approve article (editors only)

### Newsletters
- `GET /api/newsletters/` - List all newsletters
- `GET /api/newsletters/{id}/` - Retrieve specific newsletter
- `POST /api/newsletters/` - Create newsletter (journalists only)
- `PUT /api/newsletters/{id}/` - Update newsletter
- `DELETE /api/newsletters/{id}/` - Delete newsletter

### Publishers
- `GET /api/publishers/` - List all publishers
- `GET /api/publishers/{id}/` - Retrieve specific publisher

### Users
- `GET /api/users/` - List users (filtered by role)

### Webhooks
- `POST /api/approved/` - Webhook for approved articles (internal)

## Running Tests

```bash
python manage.py test
```

For verbose output:
```bash
python manage.py test -v 2
```

## Project Structure

```
news-application/
├── README.md                 # This file - comprehensive setup guide
├── manage.py                 # Django management script
├── requirements.txt          # Python dependencies
├── .env.example              # Environment variables template
├── .gitignore                # Git ignore rules
├── Dockerfile                # Docker configuration
├── docker-compose.yml        # Docker Compose setup
│
├── news_app/                 # Main application code
│   ├── models.py            # Database models
│   ├── views.py             # View logic
│   ├── serializers.py       # DRF serializers
│   ├── urls.py              # URL routing
│   ├── signals.py           # Signal handlers
│   ├── tests.py             # Unit tests
│   └── admin.py             # Admin configuration
│
├── news_project/             # Project configuration
│   ├── settings.py          # Django settings (reads from .env)
│   ├── urls.py              # Main URL configuration
│   ├── asgi.py              # ASGI configuration
│   └── wsgi.py              # WSGI configuration
│
├── templates/                # HTML templates
│   ├── base.html
│   ├── news_app/
│   │   ├── home.html
│   │   ├── article_list.html
│   │   ├── article_detail.html
│   │   ├── article_form.html
│   │   ├── article_confirm_delete.html
│   │   ├── newsletter_list.html
│   │   └── newsletter_detail.html
│   └── emails/
│       └── article_approved.html
│
└── docs/                     # Generated documentation (Sphinx)
```

## Database Schema

### CustomUser
- Extends Django's AbstractUser
- Fields: username, email, first_name, last_name, role
- Role-specific fields for readers (subscriptions) and journalists (articles/newsletters)

### Publisher
- name, description
- Many-to-many relationships with editors and journalists
- Related articles

### Article
- title, content
- author (ForeignKey to CustomUser - journalist)
- publisher (ForeignKey to Publisher, optional)
- approved (Boolean)
- approved_by, approved_at
- created_at, updated_at

### Newsletter
- title, description
- author (ForeignKey to CustomUser - journalist)
- articles (ManyToMany to Article)
- created_at, updated_at

## Usage Examples

### Creating an Article via API

```bash
# Get authentication token
curl -X POST http://localhost:8000/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "journalist1", "password": "testpass123"}'

# Create article (use token from previous response)
curl -X POST http://localhost:8000/api/articles/ \
  -H "Authorization: Token YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "My Article",
    "content": "Article content here...",
    "publisher": 1
  }'
```

### Approving an Article

```bash
curl -X POST http://localhost:8000/api/articles/1/approve/ \
  -H "Authorization: Token EDITER_TOKEN"
```

## Email Configuration

The application uses Django's email framework for notifications. By default, it uses the console email backend for development. To configure real email sending, update the following settings in `settings.py`:

```python
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'your-email@gmail.com'
EMAIL_HOST_PASSWORD = 'your-app-password'
DEFAULT_FROM_EMAIL = 'News App <noreply@newsapp.com>'
```

## Signal Handlers

The application uses Django signals to automate workflows:

- **Article Approval Signal**: When an article is approved:
  - Sends email notifications to subscribers
  - Makes a POST request to the internal API endpoint (/api/approved/)

## Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Author

Created as a capstone project demonstrating Django best practices, REST API development, and role-based access control.