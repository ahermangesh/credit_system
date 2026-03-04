from django.db import models


class Customer(models.Model):
    customer_id = models.IntegerField(unique=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    age = models.IntegerField(null=True, blank=True)
    phone_number = models.BigIntegerField()
    monthly_salary = models.DecimalField(max_digits=15, decimal_places=2)
    approved_limit = models.DecimalField(max_digits=15, decimal_places=2)
    current_debt = models.DecimalField(max_digits=15, decimal_places=2, default=0)

    class Meta:
        db_table = 'customers'

    def __str__(self):
        return f"{self.first_name} {self.last_name} (ID: {self.customer_id})"


class Loan(models.Model):
    loan_id = models.IntegerField(unique=True)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE,
                                  related_name='loans', to_field='customer_id')
    loan_amount = models.DecimalField(max_digits=15, decimal_places=2)
    tenure = models.IntegerField(help_text='Tenure in months')
    interest_rate = models.DecimalField(max_digits=6, decimal_places=2)
    monthly_repayment = models.DecimalField(max_digits=15, decimal_places=2)
    emis_paid_on_time = models.IntegerField(default=0)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)

    class Meta:
        db_table = 'loans'

    def __str__(self):
        return f"Loan {self.loan_id} - Customer {self.customer_id}"
