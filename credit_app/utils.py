import math
from datetime import date
from decimal import Decimal
from .models import Customer, Loan


def calculate_emi(principal: float, annual_rate: float, tenure_months: int) -> float:
    """
    Calculate EMI using compound interest (reducing balance method).
    Formula: EMI = P * r * (1+r)^n / ((1+r)^n - 1)
    where r = monthly interest rate, n = tenure in months
    """
    if annual_rate == 0:
        return principal / tenure_months
    r = annual_rate / (12 * 100)
    n = tenure_months
    emi = principal * r * ((1 + r) ** n) / (((1 + r) ** n) - 1)
    return round(emi, 2)


def calculate_credit_score(customer: Customer) -> int:
    """
    Calculate credit score out of 100 based on:
    i.   Past loans paid on time
    ii.  Number of loans taken in past
    iii. Loan activity in current year
    iv.  Loan approved volume
    v.   If sum of current loans > approved limit → score = 0
    """
    loans = list(customer.loans.all())

    # Rule v: if sum of current loans > approved limit, credit score = 0
    current_date = date.today()
    active_loans = [l for l in loans if l.end_date and l.end_date >= current_date]
    current_loan_sum = sum(float(l.loan_amount) for l in active_loans)

    if current_loan_sum > float(customer.approved_limit):
        return 0

    if not loans:
        return 50  # neutral score for new customers with no history

    # Component i: Past loans paid on time (0-35 points)
    total_emis = sum(l.tenure for l in loans)
    paid_on_time = sum(l.emis_paid_on_time for l in loans)
    on_time_ratio = paid_on_time / total_emis if total_emis > 0 else 0
    score_on_time = on_time_ratio * 35

    # Component ii: Number of loans taken in past (0-20 points)
    # fewer loans = slightly better, cap at 20
    num_loans = len(loans)
    if num_loans <= 2:
        score_num_loans = 20
    elif num_loans <= 5:
        score_num_loans = 15
    elif num_loans <= 10:
        score_num_loans = 10
    else:
        score_num_loans = 5

    # Component iii: Loan activity in current year (0-20 points)
    current_year = current_date.year
    loans_this_year = [l for l in loans if l.start_date and l.start_date.year == current_year]
    if len(loans_this_year) == 0:
        score_current_year = 20
    elif len(loans_this_year) <= 2:
        score_current_year = 15
    elif len(loans_this_year) <= 4:
        score_current_year = 8
    else:
        score_current_year = 3

    # Component iv: Loan approved volume relative to approved limit (0-25 points)
    total_approved = sum(float(l.loan_amount) for l in loans)
    volume_ratio = total_approved / float(customer.approved_limit) if float(customer.approved_limit) > 0 else 0
    if volume_ratio <= 0.5:
        score_volume = 25
    elif volume_ratio <= 1.0:
        score_volume = 18
    elif volume_ratio <= 2.0:
        score_volume = 10
    else:
        score_volume = 5

    total_score = int(score_on_time + score_num_loans + score_current_year + score_volume)
    return min(100, max(0, total_score))


def get_corrected_interest_rate(credit_score: int, requested_rate: float) -> tuple[bool, float]:
    """
    Returns (approved, corrected_interest_rate) based on credit score.
    """
    if credit_score > 50:
        return True, requested_rate
    elif credit_score > 30:
        min_rate = 12.0
        if requested_rate >= min_rate:
            return True, requested_rate
        else:
            return True, min_rate
    elif credit_score > 10:
        min_rate = 16.0
        if requested_rate >= min_rate:
            return True, requested_rate
        else:
            return True, min_rate
    else:
        return False, requested_rate


def check_emi_affordability(customer: Customer, new_emi: float) -> bool:
    """
    Returns True if affordable (total EMIs <= 50% of monthly salary).
    """
    current_date = date.today()
    active_loans = customer.loans.filter(end_date__gte=current_date)
    current_emis = sum(float(l.monthly_repayment) for l in active_loans)
    total_emis = current_emis + new_emi
    return total_emis <= float(customer.monthly_salary) * 0.5


def round_to_nearest_lakh(amount: float) -> int:
    """Round amount to nearest lakh (100,000) using round-half-up."""
    lakh = 100000
    return math.floor(amount / lakh + 0.5) * lakh
