import os
import threading
from datetime import datetime
import openpyxl
from django.conf import settings
from django.core.management.base import BaseCommand
from credit_app.models import Customer, Loan


def ingest_customers():
    filepath = os.path.join(settings.DATA_DIR, 'customer_data.xlsx')
    if not os.path.exists(filepath):
        print(f"Customer data file not found: {filepath}")
        return

    wb = openpyxl.load_workbook(filepath)
    ws = wb.active
    headers = [cell.value for cell in ws[1]]
    print(f"Ingesting customers from {filepath}...")

    count = 0
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        data = dict(zip(headers, row))
        Customer.objects.update_or_create(
            customer_id=int(data['Customer ID']),
            defaults={
                'first_name': str(data.get('First Name', '')),
                'last_name': str(data.get('Last Name', '')),
                'age': int(data['Age']) if data.get('Age') else None,
                'phone_number': int(data.get('Phone Number', 0)),
                'monthly_salary': float(data.get('Monthly Salary', 0)),
                'approved_limit': float(data.get('Approved Limit', 0)),
                'current_debt': 0,
            }
        )
        count += 1

    print(f"✓ Ingested {count} customers.")


def ingest_loans():
    filepath = os.path.join(settings.DATA_DIR, 'loan_data.xlsx')
    if not os.path.exists(filepath):
        print(f"Loan data file not found: {filepath}")
        return

    wb = openpyxl.load_workbook(filepath)
    ws = wb.active
    headers = [cell.value for cell in ws[1]]
    print(f"Ingesting loans from {filepath}...")

    count = 0
    skipped = 0
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        data = dict(zip(headers, row))
        try:
            customer = Customer.objects.get(customer_id=int(data['Customer ID']))
        except Customer.DoesNotExist:
            skipped += 1
            continue

        start_date = data.get('Date of Approval')
        end_date = data.get('End Date')
        if isinstance(start_date, datetime):
            start_date = start_date.date()
        if isinstance(end_date, datetime):
            end_date = end_date.date()

        Loan.objects.update_or_create(
            loan_id=int(data['Loan ID']),
            defaults={
                'customer': customer,
                'loan_amount': float(data.get('Loan Amount', 0)),
                'tenure': int(data.get('Tenure', 0)),
                'interest_rate': float(data.get('Interest Rate', 0)),
                'monthly_repayment': float(data.get('Monthly payment', 0)),
                'emis_paid_on_time': int(data.get('EMIs paid on Time', 0)),
                'start_date': start_date,
                'end_date': end_date,
            }
        )
        count += 1

    print(f"✓ Ingested {count} loans. Skipped {skipped} (customer not found).")


class Command(BaseCommand):
    help = 'Ingest customer and loan data from Excel files using background threads'

    def handle(self, *args, **options):
        self.stdout.write("Starting background data ingestion...")

        t1 = threading.Thread(target=ingest_customers)
        t1.start()
        t1.join()  # loans depend on customers, so wait

        t2 = threading.Thread(target=ingest_loans)
        t2.start()
        t2.join()

        self.stdout.write(self.style.SUCCESS("Data ingestion complete."))
