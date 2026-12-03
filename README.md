# Pharmacy Management System - EECE 430

For our EECE 430 project, we developed a web application to help manage the daily work of a pharmacy, including medication inventory, patient records, sales and customer queues.

## Requirements

- Python (we used Python 3.14)
- Django (installed using requirements.txt)
- A web browser

We used SQLite for the database, so there is no need to install a separate database server.

## How to run the project

1. Extract the ZIP file and open the project folder in VS Code or in a terminal. Make sure you are in the folder containing `manage.py`.

2. Create and activate a virtual environment (Windows PowerShell):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   For Mac/Linux, use `python3 -m venv .venv` and `source .venv/bin/activate` instead.

3. Install the requirements:

   ```bash
   pip install -r requirements.txt
   ```

4. Set up the database and create the manager account:

   ```bash
   python manage.py migrate
   python manage.py createsuperuser --username manager
   ```

   Choose a password when asked.

5. Run the server:

   ```bash
   python manage.py runserver
   ```

6. Open http://127.0.0.1:8000/ in your browser. Select Manager and enter the password you created.

## User accounts

The website has three roles: Manager, Pharmacist and Receptionist.

To create the other two accounts, go to http://127.0.0.1:8000/admin/ and log in using the manager account. Under Users, add two users with the usernames `pharmacist` and `receptionist` and set a password for each. They do not need superuser permissions.

You can then log out and select the role you want to use on the main login page.

## Main features

- Medication management, stock history and expiry reminders.
- Location finder to locate medications on the pharmacy shelves.
- Patient records, allergies and purchase history. Patients must be at least 16 years old.
- Sales with automatic stock updates and printable receipts.
- Customer queue management.
- Different permissions depending on the user's role.

The Manager has access to all features. The Pharmacist mainly handles medications and stock, while the Receptionist handles patients, sales and the queue.

The database starts empty, so add some medications before testing the sales and location finder features. Use shelf locations such as A1 or B2 and a future expiry date.

## Testing

To run the Django tests:

```bash
python manage.py test
```

To stop the server, press Ctrl+C in the terminal.
