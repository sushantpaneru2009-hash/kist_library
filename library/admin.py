from django.contrib import admin
from .models import Member, Book, BorrowTransaction, FinePayment


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ("member_code", "full_name", "phone", "status", "created_at")
    search_fields = ("member_code", "full_name", "phone", "email")
    list_filter = ("status",)


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "isbn", "category", "available_copies", "total_copies")
    search_fields = ("title", "author", "isbn", "category")
    list_filter = ("category",)


@admin.register(BorrowTransaction)
class BorrowTransactionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "member",
        "book",
        "issued_by",
        "issue_date",
        "due_date",
        "return_date",
        "fine_amount",
        "fine_status",
    )
    list_filter = ("fine_status", "issue_date", "due_date")
    search_fields = ("member__member_code", "book__title", "issued_by__username")


@admin.register(FinePayment)
class FinePaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "transaction", "amount_paid", "paid_at", "received_by")
    search_fields = ("transaction__member__member_code",)
