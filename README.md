# Export Buyer Discovery Dashboard

A beginner-friendly Flask project for maintaining export buyer leads, checking email formats, classifying buyers, importing and exporting CSV files, and managing email outreach history.

## Requirements

- Python 3.10 or newer
- VS Code or another code editor
- Internet connection for installing packages and sending configured emails

## Run on Windows

1. Extract the ZIP file.
2. Open the extracted `export_buyer_dashboard` folder in VS Code.
3. Open the terminal in that folder.
4. Run `run.bat`.
5. Open `http://127.0.0.1:5000` in your browser.

## Run manually

```bash
python -m venv venv
```

Windows:
```bash
venv\Scripts\activate
```

macOS or Linux:
```bash
source venv/bin/activate
```

Install and start:
```bash
pip install -r requirements.txt
copy .env.example .env
python app.py
```

On macOS or Linux, use `cp .env.example .env` instead of `copy`.

## Email setup

Email sending is optional. To enable Gmail sending:

1. Turn on 2-Step Verification for the Gmail account.
2. Create a Google App Password.
3. Open `.env` and enter the Gmail address and App Password in `SMTP_USER` and `SMTP_PASSWORD`.
4. Restart the Flask application.
5. Open Email Campaigns, select valid leads, enter the subject and message, and optionally attach a product PDF.

Do not use your normal Gmail password. Keep `.env` private and do not share it.

## Main features

- Dashboard statistics and charts
- Add, edit, delete, search, and filter buyer leads
- Buyer discovery within the saved lead database
- Email format validation
- Basic buyer category classification
- Duplicate prevention
- CSV import and export
- Email campaign form with optional attachment
- Email sending through Gmail SMTP when configured
- Email history and reports
- SQLite database created automatically

## CSV import format

The importer accepts these column names:

`contact_name, company, email, phone, website, country, city, category, notes`

Contact name and company are required. The importer also accepts title-case versions such as `Contact Name` and `Company`.

## Important project limitations

- The discovery page searches the buyer records already stored in this application. It does not scrape Google, LinkedIn, or business directories.
- Email validation checks email address syntax only. It does not confirm that a mailbox exists or can receive messages.
- Email status `Sent` means the SMTP server accepted the message. It does not confirm inbox delivery or that the recipient opened it.
- Sample buyer records use reserved `.example` email domains and are demonstration data, not real prospects.
- Use the dashboard for relevant business outreach, follow applicable email marketing laws, and honor unsubscribe requests.

## Database

The SQLite database is created automatically at `instance/export_dashboard.db` the first time the application starts.
