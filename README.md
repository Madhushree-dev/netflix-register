# Netflix-style Login Backend (Flask + PostgreSQL)

This is a simple Python Flask backend that connects to a PostgreSQL database and provides:

- User **registration** (with bcrypt-hashed passwords)
- User **login**
- Redirect to a Netflix-style landing page after successful login (`https://netflix-clone-lac-iota-44.vercel.app/`)

## Requirements

- Python 3.9+ installed
- Internet access to reach the hosted PostgreSQL instance

Python packages (also in `requirements.txt`):

- `Flask`
- `psycopg2-binary`
- `bcrypt`

## Database

The app connects to the provided PostgreSQL instance and will **automatically create** a `users` table if it does not exist:

- `user_id` (`VARCHAR(255)`, primary key)
- `user_name` (`VARCHAR(255)`, unique, required)
- `password` (`VARCHAR(255)`, bcrypt hash)
- `email` (`VARCHAR(255)`)
- `phone` (`VARCHAR(50)`)

Connection is configured in `app.py` using SSL mode `require`.

## Setup & Run (Windows / PowerShell)

1. **Clone / open** this project folder (`netflix-login`).

2. **Create and activate a virtual environment** (recommended):

   ```powershell
   cd c:\Users\d\Desktop\netflix-login
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. **Install dependencies**:

   ```powershell
   pip install -r requirements.txt
   ```

4. **Run the Flask app**:

   ```powershell
   $env:FLASK_APP = "app.py"
   $env:FLASK_ENV = "development"
   python app.py
   ```

   The server will start on `http://localhost:5000`.

5. **Use the app**:

   - Go to `http://localhost:5000/register` to create a new account.
   - On successful registration, you will be redirected to `/login`.
   - Log in at `http://localhost:5000/login` with your username and password.
   - On successful login, you will be redirected to the Netflix landing page.

## Notes

- Passwords are **never stored in plain text**; they are hashed with `bcrypt`.
- Flash messages show registration/login errors (e.g., missing fields, duplicate usernames, invalid credentials).

