from decimal import Decimal
from django.conf import settings
from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


def next_member_code():
    last = Member.objects.order_by("-id").first()
    next_id = 1 if not last else last.id + 1
    return f"MEM-{next_id:04d}"


class Member(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"

    member_code = models.CharField(max_length=15, unique=True, editable=False)
    full_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.member_code:
            self.member_code = next_member_code()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.member_code} - {self.full_name}"


class Book(models.Model):
    isbn = models.CharField(max_length=50, unique=True, blank=True, null=True)
    title = models.CharField(max_length=255)
    author = models.CharField(max_length=255)
    category = models.CharField(max_length=100, blank=True, null=True)
    total_copies = models.PositiveIntegerField(default=1)
    available_copies = models.PositiveIntegerField(default=1)
    shelf_location = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        if self.available_copies > self.total_copies:
            from django.core.exceptions import ValidationError

            raise ValidationError("available_copies cannot exceed total_copies")

    def save(self, *args, **kwargs):
        if self.available_copies is None:
            self.available_copies = self.total_copies
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.available_copies}/{self.total_copies})"


class BorrowTransaction(models.Model):
    class FineStatus(models.TextChoices):
        UNPAID = "UNPAID", "Unpaid"
        PARTIAL = "PARTIAL", "Partial"
        PAID = "PAID", "Paid"

    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="transactions")
    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="transactions")
    issued_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="issued_transactions")
    issue_date = models.DateTimeField(auto_now_add=True)
    due_date = models.DateTimeField()
    return_date = models.DateTimeField(blank=True, null=True)
    fine_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    fine_status = models.CharField(
        max_length=10, choices=FineStatus.choices, default=FineStatus.UNPAID
    )
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-issue_date"]

    @property
    def is_returned(self):
        return bool(self.return_date)

    @property
    def outstanding_fine(self):
        paid = self.payments.aggregate(total=models.Sum("amount_paid")).get("total") or Decimal("0.00")
        return max(Decimal("0.00"), self.fine_amount - paid)

    def mark_returned(self, return_date, fine_per_day=None):
        from django.utils import timezone

        if self.return_date:
            raise ValueError("Transaction already returned.")
        fine_per_day = fine_per_day or settings.FINE_PER_DAY
        overdue_days = max(0, (return_date.date() - self.due_date.date()).days)
        self.return_date = return_date
        self.fine_amount = Decimal(overdue_days) * Decimal(fine_per_day)
        self.fine_status = self.FineStatus.UNPAID if self.fine_amount > 0 else self.FineStatus.PAID
        self.save()


class FinePayment(models.Model):
    transaction = models.ForeignKey(
        BorrowTransaction, on_delete=models.CASCADE, related_name="payments"
    )
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    paid_at = models.DateTimeField(auto_now_add=True)
    received_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="fine_payments")

    def clean(self):
        if self.amount_paid <= 0:
            from django.core.exceptions import ValidationError

            raise ValidationError("amount_paid must be positive")
        outstanding = self.transaction.outstanding_fine
        if self.amount_paid > outstanding:
            from django.core.exceptions import ValidationError

            raise ValidationError("Payment exceeds outstanding fine.")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
        # Update fine status
        outstanding = self.transaction.outstanding_fine
        if outstanding == 0:
            self.transaction.fine_status = BorrowTransaction.FineStatus.PAID
        else:
            self.transaction.fine_status = BorrowTransaction.FineStatus.PARTIAL
        self.transaction.save(update_fields=["fine_status", "updated_at"])

    def __str__(self):
        return f"Payment {self.amount_paid} for Txn {self.transaction_id}"
