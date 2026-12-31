import csv
import io
import os
import re
import sqlite3
import smtplib
from datetime import datetime
from email.message import EmailMessage
from flask import Flask, flash, redirect, render_template, request, url_for, Response

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "export-dashboard-local-key")
DB_PATH = os.path.join(os.path.dirname(__file__), "instance", "export_dashboard.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

def connect_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection

def init_db():
    with connect_db() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                contact_name TEXT NOT NULL,
                company TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                website TEXT,
                country TEXT,
                city TEXT,
                category TEXT,
                source TEXT,
                email_status TEXT DEFAULT 'Unverified',
                lead_status TEXT DEFAULT 'New',
                notes TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS email_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lead_id INTEGER,
                recipient TEXT NOT NULL,
                subject TEXT NOT NULL,
                status TEXT NOT NULL,
                details TEXT,
                sent_at TEXT NOT NULL,
                FOREIGN KEY (lead_id) REFERENCES leads(id)
            );
        """)
        count = db.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        if count == 0:
            samples = [
                ("Olivia Martin", "Harmony Home & Wellness", "olivia@harmonywellness.example", "+1 713 555 0142", "https://harmonywellness.example", "United States", "Houston", "Wellness Store", "Sample Data", "Valid", "New", "Interested in sound healing products."),
                ("James Wilson", "Global Decor House", "james.wilson@example.com", "+1 214 555 0188", "https://globaldecor.example", "United States", "Dallas", "Retailer", "Sample Data", "Valid", "Contacted", ""),
                ("Sophia Brown", "Zen Living Supplies", "info@zenliving.example", "+1 512 555 0120", "https://zenliving.example", "United States", "Austin", "Wholesaler", "Sample Data", "Valid", "New", ""),
                ("Noah Davis", "Pacific Imports", "noah.davis@", "+1 206 555 0190", "https://pacificimports.example", "United States", "Seattle", "Importer", "Sample Data", "Invalid", "New", "Email format needs checking."),
                ("Ava Taylor", "Calm Space Studio", "hello@calmspace.example", "", "https://calmspace.example", "United States", "New York", "Wellness Store", "Sample Data", "Valid", "New", "")
            ]
            db.executemany("""
                INSERT INTO leads (contact_name, company, email, phone, website, country, city, category, source, email_status, lead_status, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [row + (datetime.now().strftime("%Y-%m-%d %H:%M"),) for row in samples])

def email_format_valid(email):
    return bool(email and re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", email.strip()))

def classify_lead(category, company):
    value = (category or "").lower()
    if any(word in value for word in ["import", "wholesale", "distributor", "retail", "wellness"]):
        return category
    name = (company or "").lower()
    if "import" in name:
        return "Importer"
    if "supply" in name or "supplies" in name:
        return "Wholesaler"
    return "Other Business"

@app.context_processor
def inject_global_values():
    return {"now_date": datetime.now().strftime("%d %b %Y")}

@app.context_processor
def inject_counts():
    with connect_db() as db:
        return {"nav_lead_count": db.execute("SELECT COUNT(*) FROM leads").fetchone()[0]}

@app.route("/")
def dashboard():
    with connect_db() as db:
        total = db.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        valid = db.execute("SELECT COUNT(*) FROM leads WHERE email_status='Valid'").fetchone()[0]
        invalid = db.execute("SELECT COUNT(*) FROM leads WHERE email_status='Invalid'").fetchone()[0]
        sent = db.execute("SELECT COUNT(*) FROM email_history WHERE status='Sent'").fetchone()[0]
        categories = db.execute("SELECT COALESCE(NULLIF(category,''),'Unclassified') AS name, COUNT(*) AS total FROM leads GROUP BY category ORDER BY total DESC").fetchall()
        recent = db.execute("SELECT * FROM leads ORDER BY id DESC LIMIT 6").fetchall()
        history = db.execute("SELECT * FROM email_history ORDER BY id DESC LIMIT 5").fetchall()
    return render_template("dashboard.html", total=total, valid=valid, invalid=invalid, sent=sent, categories=categories, recent=recent, history=history)

@app.route("/leads")
def leads():
    search = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    category = request.args.get("category", "").strip()
    query = "SELECT * FROM leads WHERE 1=1"
    values = []
    if search:
        query += " AND (contact_name LIKE ? OR company LIKE ? OR email LIKE ? OR city LIKE ?)"
        values.extend([f"%{search}%"] * 4)
    if status:
        query += " AND email_status=?"
        values.append(status)
    if category:
        query += " AND category=?"
        values.append(category)
    query += " ORDER BY id DESC"
    with connect_db() as db:
        rows = db.execute(query, values).fetchall()
        categories = db.execute("SELECT DISTINCT category FROM leads WHERE category IS NOT NULL AND category!='' ORDER BY category").fetchall()
    return render_template("leads.html", leads=rows, q=search, status=status, category=category, categories=categories)

@app.route("/leads/add", methods=["GET", "POST"])
def add_lead():
    if request.method == "POST":
        data = {key: request.form.get(key, "").strip() for key in ["contact_name", "company", "email", "phone", "website", "country", "city", "category", "source", "notes"]}
        if not data["contact_name"] or not data["company"]:
            flash("Contact name and company are required.", "danger")
            return render_template("lead_form.html", lead=data, title="Add Buyer")
        email_status = "Valid" if email_format_valid(data["email"]) else ("Invalid" if data["email"] else "Unverified")
        data["category"] = classify_lead(data["category"], data["company"])
        with connect_db() as db:
            duplicate = db.execute("SELECT id FROM leads WHERE lower(company)=lower(?) OR (email!='' AND lower(email)=lower(?))", (data["company"], data["email"])).fetchone()
            if duplicate:
                flash("A buyer with this company or email already exists.", "warning")
                return render_template("lead_form.html", lead=data, title="Add Buyer")
            db.execute("""
                INSERT INTO leads (contact_name, company, email, phone, website, country, city, category, source, email_status, lead_status, notes, created_at)
                VALUES (:contact_name, :company, :email, :phone, :website, :country, :city, :category, :source, :email_status, 'New', :notes, :created_at)
            """, {**data, "email_status": email_status, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M")})
        flash("Buyer added successfully.", "success")
        return redirect(url_for("leads"))
    return render_template("lead_form.html", lead={}, title="Add Buyer")

@app.route("/leads/<int:lead_id>/edit", methods=["GET", "POST"])
def edit_lead(lead_id):
    with connect_db() as db:
        lead = db.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
    if not lead:
        flash("Buyer not found.", "danger")
        return redirect(url_for("leads"))
    if request.method == "POST":
        data = {key: request.form.get(key, "").strip() for key in ["contact_name", "company", "email", "phone", "website", "country", "city", "category", "source", "notes", "lead_status"]}
        email_status = "Valid" if email_format_valid(data["email"]) else ("Invalid" if data["email"] else "Unverified")
        with connect_db() as db:
            db.execute("""
                UPDATE leads SET contact_name=?, company=?, email=?, phone=?, website=?, country=?, city=?, category=?, source=?, notes=?, lead_status=?, email_status=? WHERE id=?
            """, (data["contact_name"], data["company"], data["email"], data["phone"], data["website"], data["country"], data["city"], data["category"], data["source"], data["notes"], data["lead_status"], email_status, lead_id))
        flash("Buyer details updated.", "success")
        return redirect(url_for("leads"))
    return render_template("lead_form.html", lead=lead, title="Edit Buyer")

@app.post("/leads/<int:lead_id>/delete")
def delete_lead(lead_id):
    with connect_db() as db:
        db.execute("DELETE FROM leads WHERE id=?", (lead_id,))
    flash("Buyer deleted.", "success")
    return redirect(url_for("leads"))

@app.route("/discover", methods=["GET", "POST"])
def discover():
    results = []
    term = ""
    country = "United States"
    city = ""
    if request.method == "POST":
        term = request.form.get("product", "").strip().lower()
        country = request.form.get("country", "United States").strip()
        city = request.form.get("city", "").strip()
        with connect_db() as db:
            rows = db.execute("SELECT * FROM leads WHERE (lower(category) LIKE ? OR lower(company) LIKE ? OR lower(notes) LIKE ?) AND country LIKE ? AND city LIKE ?",
                              (f"%{term}%", f"%{term}%", f"%{term}%", f"%{country}%", f"%{city}%")).fetchall()
            results = rows
        if not term:
            flash("Enter a product or buyer keyword to search your saved leads.", "warning")
    return render_template("discover.html", results=results, product=term, country=country, city=city)

@app.route("/validation", methods=["GET", "POST"])
def validation():
    if request.method == "POST":
        with connect_db() as db:
            rows = db.execute("SELECT id, email FROM leads").fetchall()
            for row in rows:
                status = "Valid" if email_format_valid(row["email"]) else ("Invalid" if row["email"] else "Unverified")
                db.execute("UPDATE leads SET email_status=? WHERE id=?", (status, row["id"]))
        flash("Email format check completed. This checks syntax only, not mailbox existence.", "success")
        return redirect(url_for("validation"))
    with connect_db() as db:
        rows = db.execute("SELECT * FROM leads ORDER BY id DESC").fetchall()
    return render_template("validation.html", leads=rows)

@app.route("/campaigns", methods=["GET", "POST"])
def campaigns():
    if request.method == "POST":
        lead_ids = request.form.getlist("lead_ids")
        subject = request.form.get("subject", "").strip()
        body = request.form.get("body", "").strip()
        attachment = request.files.get("attachment")
        if not lead_ids or not subject or not body:
            flash("Select at least one buyer and enter an email subject and message.", "danger")
            return redirect(url_for("campaigns"))
        smtp_host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
        smtp_port = int(os.environ.get("SMTP_PORT", "587"))
        smtp_user = os.environ.get("SMTP_USER", "")
        smtp_password = os.environ.get("SMTP_PASSWORD", "")
        sender_name = os.environ.get("SENDER_NAME", "Export Business")
        attachment_data = attachment.read() if attachment and attachment.filename else None
        attachment_name = attachment.filename if attachment_data else None
        sent_count = 0
        with connect_db() as db:
            for lead_id in lead_ids:
                lead = db.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
                if not lead or not email_format_valid(lead["email"]):
                    if lead:
                        db.execute("INSERT INTO email_history (lead_id, recipient, subject, status, details, sent_at) VALUES (?, ?, ?, 'Skipped', 'Missing or invalid email format', ?)",
                                   (lead["id"], lead["email"] or "", subject, datetime.now().strftime("%Y-%m-%d %H:%M")))
                    continue
                if not smtp_user or not smtp_password:
                    db.execute("INSERT INTO email_history (lead_id, recipient, subject, status, details, sent_at) VALUES (?, ?, ?, 'Not configured', 'Add SMTP credentials in .env to send', ?)",
                               (lead["id"], lead["email"], subject, datetime.now().strftime("%Y-%m-%d %H:%M")))
                    continue
                try:
                    message = EmailMessage()
                    message["From"] = f"{sender_name} <{smtp_user}>"
                    message["To"] = lead["email"]
                    message["Subject"] = subject
                    message.set_content(body.replace("[Contact Name]", lead["contact_name"]).replace("[Company Name]", lead["company"]))
                    if attachment_data:
                        message.add_attachment(attachment_data, maintype="application", subtype="octet-stream", filename=attachment_name)
                    with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
                        server.starttls()
                        server.login(smtp_user, smtp_password)
                        server.send_message(message)
                    status, details = "Sent", "Email accepted by SMTP server"
                    sent_count += 1
                    db.execute("UPDATE leads SET lead_status='Contacted' WHERE id=?", (lead["id"],))
                except Exception as error:
                    status, details = "Failed", str(error)[:250]
                db.execute("INSERT INTO email_history (lead_id, recipient, subject, status, details, sent_at) VALUES (?, ?, ?, ?, ?, ?)",
                           (lead["id"], lead["email"], subject, status, details, datetime.now().strftime("%Y-%m-%d %H:%M")))
        if sent_count:
            flash(f"{sent_count} email(s) sent successfully.", "success")
        elif not smtp_user or not smtp_password:
            flash("SMTP is not configured. Attempts were saved as Not configured in email history.", "warning")
        else:
            flash("No emails were sent. Check email history for details.", "warning")
        return redirect(url_for("history"))
    with connect_db() as db:
        rows = db.execute("SELECT * FROM leads WHERE email_status='Valid' ORDER BY company").fetchall()
    return render_template("campaigns.html", leads=rows)

@app.route("/history")
def history():
    with connect_db() as db:
        rows = db.execute("SELECT email_history.*, leads.company FROM email_history LEFT JOIN leads ON leads.id=email_history.lead_id ORDER BY email_history.id DESC").fetchall()
    return render_template("history.html", history=rows)

@app.route("/reports")
def reports():
    with connect_db() as db:
        categories = db.execute("SELECT COALESCE(NULLIF(category,''),'Other') AS label, COUNT(*) AS total FROM leads GROUP BY category").fetchall()
        statuses = db.execute("SELECT email_status AS label, COUNT(*) AS total FROM leads GROUP BY email_status").fetchall()
        totals = db.execute("SELECT COUNT(*) AS leads, SUM(CASE WHEN email_status='Valid' THEN 1 ELSE 0 END) AS valid FROM leads").fetchone()
    return render_template("reports.html", categories=categories, statuses=statuses, totals=totals)

@app.route("/import", methods=["GET", "POST"])
def import_leads():
    if request.method == "POST":
        upload = request.files.get("file")
        if not upload or not upload.filename.lower().endswith(".csv"):
            flash("Please upload a CSV file.", "danger")
            return redirect(url_for("import_leads"))
        content = upload.stream.read().decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(content))
        added = 0
        skipped = 0
        with connect_db() as db:
            for row in reader:
                company = (row.get("company") or row.get("Company") or "").strip()
                contact = (row.get("contact_name") or row.get("Contact Name") or "").strip()
                email = (row.get("email") or row.get("Email") or "").strip()
                if not company or not contact:
                    skipped += 1
                    continue
                duplicate = db.execute("SELECT id FROM leads WHERE lower(company)=lower(?) OR (email!='' AND lower(email)=lower(?))", (company, email)).fetchone()
                if duplicate:
                    skipped += 1
                    continue
                category = (row.get("category") or row.get("Category") or "Other Business").strip()
                db.execute("""
                    INSERT INTO leads (contact_name, company, email, phone, website, country, city, category, source, email_status, lead_status, notes, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'New', ?, ?)
                """, (contact, company, email, row.get("phone") or row.get("Phone") or "", row.get("website") or row.get("Website") or "", row.get("country") or row.get("Country") or "", row.get("city") or row.get("City") or "", category, "CSV Import", "Valid" if email_format_valid(email) else ("Invalid" if email else "Unverified"), row.get("notes") or row.get("Notes") or "", datetime.now().strftime("%Y-%m-%d %H:%M")))
                added += 1
        flash(f"Imported {added} buyer(s). Skipped {skipped} incomplete or duplicate row(s).", "success")
        return redirect(url_for("leads"))
    return render_template("import.html")

@app.route("/export")
def export_leads():
    with connect_db() as db:
        rows = db.execute("SELECT contact_name, company, email, phone, website, country, city, category, source, email_status, lead_status, notes, created_at FROM leads ORDER BY company").fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["contact_name", "company", "email", "phone", "website", "country", "city", "category", "source", "email_status", "lead_status", "notes", "created_at"])
    writer.writerows([tuple(row) for row in rows])
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=buyer_leads.csv"})

@app.route("/settings")
def settings():
    configured = bool(os.environ.get("SMTP_USER") and os.environ.get("SMTP_PASSWORD"))
    return render_template("settings.html", configured=configured)

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
