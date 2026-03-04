from datetime import date
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .models import Customer, Loan
from .serializers import (
    RegisterRequestSerializer,
    CheckEligibilityRequestSerializer,
    CreateLoanRequestSerializer,
)
from .utils import (
    calculate_emi,
    calculate_credit_score,
    get_corrected_interest_rate,
    check_emi_affordability,
    round_to_nearest_lakh,
)


def get_next_customer_id():
    last = Customer.objects.order_by('-customer_id').first()
    return (last.customer_id + 1) if last else 1


def get_next_loan_id():
    last = Loan.objects.order_by('-loan_id').first()
    return (last.loan_id + 1) if last else 1


class RegisterView(APIView):
    """POST /register - Add a new customer"""

    def post(self, request):
        serializer = RegisterRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        approved_limit = round_to_nearest_lakh(36 * data['monthly_income'])

        customer = Customer.objects.create(
            customer_id=get_next_customer_id(),
            first_name=data['first_name'],
            last_name=data['last_name'],
            age=data['age'],
            phone_number=data['phone_number'],
            monthly_salary=data['monthly_income'],
            approved_limit=approved_limit,
            current_debt=0,
        )

        return Response({
            'customer_id': customer.customer_id,
            'name': f"{customer.first_name} {customer.last_name}",
            'age': customer.age,
            'monthly_income': int(customer.monthly_salary),
            'approved_limit': int(customer.approved_limit),
            'phone_number': customer.phone_number,
        }, status=status.HTTP_201_CREATED)


class CheckEligibilityView(APIView):
    """POST /check-eligibility - Check loan eligibility"""

    def post(self, request):
        serializer = CheckEligibilityRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data

        try:
            customer = Customer.objects.get(customer_id=data['customer_id'])
        except Customer.DoesNotExist:
            return Response({'error': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)

        loan_amount = data['loan_amount']
        interest_rate = data['interest_rate']
        tenure = data['tenure']

        credit_score = calculate_credit_score(customer)
        approved, corrected_rate = get_corrected_interest_rate(credit_score, interest_rate)

        # Check EMI affordability with corrected rate
        monthly_installment = calculate_emi(loan_amount, corrected_rate, tenure)

        if approved and not check_emi_affordability(customer, monthly_installment):
            approved = False

        return Response({
            'customer_id': customer.customer_id,
            'approval': approved,
            'loan_amount': loan_amount,
            'interest_rate': interest_rate,
            'corrected_interest_rate': corrected_rate,
            'tenure': tenure,
            'monthly_installment': monthly_installment,
        }, status=status.HTTP_200_OK)


class CreateLoanView(APIView):
    """POST /create-loan - Process a new loan"""

    def post(self, request):
        serializer = CreateLoanRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data

        try:
            customer = Customer.objects.get(customer_id=data['customer_id'])
        except Customer.DoesNotExist:
            return Response({'error': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)

        loan_amount = data['loan_amount']
        interest_rate = data['interest_rate']
        tenure = data['tenure']

        credit_score = calculate_credit_score(customer)
        approved, corrected_rate = get_corrected_interest_rate(credit_score, interest_rate)
        monthly_installment = calculate_emi(loan_amount, corrected_rate, tenure)

        if not approved:
            return Response({
                'loan_id': None,
                'customer_id': customer.customer_id,
                'loan_approved': False,
                'message': 'Loan not approved due to low credit score.',
                'monthly_installment': monthly_installment,
            }, status=status.HTTP_200_OK)

        if not check_emi_affordability(customer, monthly_installment):
            return Response({
                'loan_id': None,
                'customer_id': customer.customer_id,
                'loan_approved': False,
                'message': 'Loan not approved: total EMIs exceed 50% of monthly salary.',
                'monthly_installment': monthly_installment,
            }, status=status.HTTP_200_OK)

        today = date.today()
        from dateutil.relativedelta import relativedelta
        end_date = today + relativedelta(months=tenure)

        loan = Loan.objects.create(
            loan_id=get_next_loan_id(),
            customer=customer,
            loan_amount=loan_amount,
            tenure=tenure,
            interest_rate=corrected_rate,
            monthly_repayment=monthly_installment,
            emis_paid_on_time=0,
            start_date=today,
            end_date=end_date,
        )

        return Response({
            'loan_id': loan.loan_id,
            'customer_id': customer.customer_id,
            'loan_approved': True,
            'message': 'Loan approved successfully.',
            'monthly_installment': monthly_installment,
        }, status=status.HTTP_201_CREATED)


class ViewLoanView(APIView):
    """GET /view-loan/<loan_id> - View loan and customer details"""

    def get(self, request, loan_id):
        try:
            loan = Loan.objects.select_related('customer').get(loan_id=loan_id)
        except Loan.DoesNotExist:
            return Response({'error': 'Loan not found'}, status=status.HTTP_404_NOT_FOUND)

        customer = loan.customer
        return Response({
            'loan_id': loan.loan_id,
            'customer': {
                'id': customer.customer_id,
                'first_name': customer.first_name,
                'last_name': customer.last_name,
                'phone_number': customer.phone_number,
                'age': customer.age,
            },
            'loan_amount': float(loan.loan_amount),
            'interest_rate': float(loan.interest_rate),
            'monthly_installment': float(loan.monthly_repayment),
            'tenure': loan.tenure,
        }, status=status.HTTP_200_OK)


class ViewLoansView(APIView):
    """GET /view-loans/<customer_id> - View all loans by customer"""

    def get(self, request, customer_id):
        try:
            customer = Customer.objects.get(customer_id=customer_id)
        except Customer.DoesNotExist:
            return Response({'error': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)

        today = date.today()
        loans = customer.loans.filter(end_date__gte=today)

        result = []
        for loan in loans:
            # Calculate EMIs paid and repayments left
            if loan.start_date:
                from dateutil.relativedelta import relativedelta
                months_passed = (today.year - loan.start_date.year) * 12 + (today.month - loan.start_date.month)
                emis_paid = min(months_passed, loan.tenure)
            else:
                emis_paid = loan.emis_paid_on_time
            repayments_left = max(0, loan.tenure - emis_paid)

            result.append({
                'loan_id': loan.loan_id,
                'loan_amount': float(loan.loan_amount),
                'interest_rate': float(loan.interest_rate),
                'monthly_installment': float(loan.monthly_repayment),
                'repayments_left': repayments_left,
            })

        return Response(result, status=status.HTTP_200_OK)
