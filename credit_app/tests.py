from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from decimal import Decimal
from datetime import date, timedelta

from .models import Customer, Loan
from .utils import calculate_emi, calculate_credit_score, round_to_nearest_lakh, check_emi_affordability


class UtilsTestCase(TestCase):
    def test_calculate_emi(self):
        # Standard EMI calculation
        emi = calculate_emi(100000, 12, 12)
        self.assertAlmostEqual(emi, 8884.88, places=1)

    def test_calculate_emi_zero_rate(self):
        emi = calculate_emi(120000, 0, 12)
        self.assertEqual(emi, 10000.0)

    def test_round_to_nearest_lakh(self):
        self.assertEqual(round_to_nearest_lakh(150000), 200000)
        self.assertEqual(round_to_nearest_lakh(50000), 100000)
        self.assertEqual(round_to_nearest_lakh(250000), 300000)

    def test_credit_score_no_loans(self):
        customer = Customer(
            customer_id=9999,
            first_name='Test',
            last_name='User',
            phone_number=9999999999,
            monthly_salary=50000,
            approved_limit=1800000,
        )
        customer.save()
        score = calculate_credit_score(customer)
        self.assertEqual(score, 50)

    def test_credit_score_exceeds_limit(self):
        customer = Customer.objects.create(
            customer_id=9998,
            first_name='Over',
            last_name='Limit',
            monthly_salary=50000,
            approved_limit=100000,
            phone_number=9999999999,
        )
        Loan.objects.create(
            loan_id=99901,
            customer=customer,
            loan_amount=200000,  # exceeds approved_limit
            tenure=12,
            interest_rate=10,
            monthly_repayment=17584,
            emis_paid_on_time=6,
            start_date=date.today() - timedelta(days=180),
            end_date=date.today() + timedelta(days=180),
        )
        score = calculate_credit_score(customer)
        self.assertEqual(score, 0)


class RegisterAPITestCase(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_register_customer(self):
        payload = {
            'first_name': 'John',
            'last_name': 'Doe',
            'age': 30,
            'monthly_income': 50000,
            'phone_number': 9876543210,
        }
        response = self.client.post('/register', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()
        self.assertEqual(data['name'], 'John Doe')
        self.assertEqual(data['approved_limit'], 1800000)  # 36 * 50000 = 1800000

    def test_register_missing_fields(self):
        response = self.client.post('/register', {'first_name': 'Incomplete'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class CheckEligibilityAPITestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = Customer.objects.create(
            customer_id=1001,
            first_name='Jane',
            last_name='Doe',
            age=28,
            phone_number=9000000001,
            monthly_salary=80000,
            approved_limit=2880000,
        )

    def test_check_eligibility_no_history(self):
        payload = {
            'customer_id': 1001,
            'loan_amount': 100000,
            'interest_rate': 10,
            'tenure': 12,
        }
        response = self.client.post('/check-eligibility', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIn('approval', data)
        self.assertIn('monthly_installment', data)

    def test_check_eligibility_customer_not_found(self):
        payload = {
            'customer_id': 9999999,
            'loan_amount': 100000,
            'interest_rate': 10,
            'tenure': 12,
        }
        response = self.client.post('/check-eligibility', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class CreateLoanAPITestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = Customer.objects.create(
            customer_id=2001,
            first_name='Bob',
            last_name='Smith',
            age=35,
            phone_number=9000000002,
            monthly_salary=100000,
            approved_limit=3600000,
        )

    def test_create_loan_approved(self):
        payload = {
            'customer_id': 2001,
            'loan_amount': 200000,
            'interest_rate': 10,
            'tenure': 24,
        }
        response = self.client.post('/create-loan', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()
        self.assertTrue(data['loan_approved'])
        self.assertIsNotNone(data['loan_id'])

    def test_create_loan_customer_not_found(self):
        payload = {
            'customer_id': 9999999,
            'loan_amount': 200000,
            'interest_rate': 10,
            'tenure': 24,
        }
        response = self.client.post('/create-loan', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class ViewLoanAPITestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = Customer.objects.create(
            customer_id=3001,
            first_name='Alice',
            last_name='Wonder',
            age=26,
            phone_number=9000000003,
            monthly_salary=60000,
            approved_limit=2160000,
        )
        self.loan = Loan.objects.create(
            loan_id=5001,
            customer=self.customer,
            loan_amount=500000,
            tenure=36,
            interest_rate=11,
            monthly_repayment=16367,
            emis_paid_on_time=10,
            start_date=date.today() - timedelta(days=300),
            end_date=date.today() + timedelta(days=800),
        )

    def test_view_loan(self):
        response = self.client.get('/view-loan/5001')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['loan_id'], 5001)
        self.assertIn('customer', data)

    def test_view_loan_not_found(self):
        response = self.client.get('/view-loan/999999')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_view_loans_by_customer(self):
        response = self.client.get('/view-loans/3001')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 1)
