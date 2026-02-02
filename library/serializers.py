from django.conf import settings
from django.utils import timezone
from rest_framework import serializers
from django.db import transaction as db_transaction

from .models import Member, Book, BorrowTransaction, FinePayment


class MemberSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="full_name", required=True, allow_blank=False)
    is_active = serializers.BooleanField(required=False, write_only=False)

    class Meta:
        model = Member
        fields = [
            "id", "member_code", "full_name", "name",
            "phone", "email", "address", "status", "is_active",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "member_code", "created_at", "updated_at"]
        extra_kwargs = {
            "full_name": {"required": False},
        }

    def validate(self, attrs):
        if not attrs.get("full_name"):
            name = self.initial_data.get("name")
            if name:
                attrs["full_name"] = name
        if not attrs.get("full_name"):
            raise serializers.ValidationError({"name": "This field is required."})

        if "is_active" in attrs:
            active = attrs.pop("is_active")
        elif "is_active" in self.initial_data:
            active = self.initial_data.get("is_active")
        else:
            active = None

        if active is not None:
            active_bool = active.lower() in {"1","true","yes","on","active"} if isinstance(active, str) else bool(active)
            attrs["status"] = Member.Status.ACTIVE if active_bool else Member.Status.SUSPENDED
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["is_active"] = instance.status == Member.Status.ACTIVE
        return data


class BookSerializer(serializers.ModelSerializer):
    class Meta:
        model = Book
        fields = [
            "id",
            "isbn",
            "title",
            "author",
            "category",
            "total_copies",
            "available_copies",
            "shelf_location",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
        extra_kwargs = {
            "available_copies": {"required": False},
        }

    def validate(self, attrs):
        total = attrs.get("total_copies", getattr(self.instance, "total_copies", 0))
        # If creating and available_copies not provided, default it to total_copies
        if self.instance is None and "available_copies" not in attrs:
            attrs["available_copies"] = total

        available = attrs.get("available_copies", getattr(self.instance, "available_copies", 0))
        if available > total:
            raise serializers.ValidationError("available_copies cannot exceed total_copies")
        return attrs


class BorrowTransactionSerializer(serializers.ModelSerializer):
    member_name = serializers.CharField(source="member.full_name", read_only=True)
    book_title = serializers.CharField(source="book.title", read_only=True)
    issued_by_username = serializers.CharField(source="issued_by.username", read_only=True)
    outstanding_fine = serializers.SerializerMethodField()

    class Meta:
        model = BorrowTransaction
        fields = [
            "id",
            "member",
            "member_name",
            "book",
            "book_title",
            "issued_by",
            "issued_by_username",
            "issue_date",
            "due_date",
            "return_date",
            "fine_amount",
            "fine_status",
            "outstanding_fine",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "issue_date",
            "due_date",
            "return_date",
            "fine_amount",
            "fine_status",
            "outstanding_fine",
            "created_at",
            "updated_at",
            "issued_by",
        ]

    def get_outstanding_fine(self, obj):
        return obj.outstanding_fine


class IssueTransactionSerializer(serializers.Serializer):
    member_id = serializers.PrimaryKeyRelatedField(queryset=Member.objects.all(), source="member")
    book_id = serializers.PrimaryKeyRelatedField(queryset=Book.objects.all(), source="book")
    due_days = serializers.IntegerField(required=False, min_value=1)
    notes = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    def validate(self, attrs):
        member: Member = attrs["member"]
        book: Book = attrs["book"]
        user = self.context["request"].user

        if member.status != Member.Status.ACTIVE:
            raise serializers.ValidationError("Member is not active.")
        active_loans = BorrowTransaction.objects.filter(member=member, return_date__isnull=True).count()
        limit = settings.BORROW_LIMIT
        if active_loans >= limit:
            raise serializers.ValidationError(f"Member already has {active_loans} active loans (limit {limit}).")
        if book.available_copies <= 0:
            raise serializers.ValidationError("Book is not available.")
        return attrs

    def create(self, validated_data):
        member = validated_data["member"]
        book = validated_data["book"]
        due_days = validated_data.get("due_days", settings.DEFAULT_BORROW_DAYS)
        notes = validated_data.get("notes")
        user = self.context["request"].user
        with db_transaction.atomic():
            book.refresh_from_db()
            if book.available_copies <= 0:
                raise serializers.ValidationError("Book is not available.")
            book.available_copies -= 1
            book.save(update_fields=["available_copies", "updated_at"])
            due_date = timezone.now() + timezone.timedelta(days=due_days)
            txn = BorrowTransaction.objects.create(
                member=member,
                book=book,
                issued_by=user,
                due_date=due_date,
                notes=notes,
            )
        return txn


class ReturnTransactionSerializer(serializers.Serializer):
    def validate(self, attrs):
        txn: BorrowTransaction = self.context["transaction"]
        if txn.return_date:
            raise serializers.ValidationError("Transaction already returned.")
        return attrs

    def save(self, **kwargs):
        txn: BorrowTransaction = self.context["transaction"]
        now = timezone.now()
        with db_transaction.atomic():
            txn.mark_returned(now)
            book = txn.book
            book.refresh_from_db()
            book.available_copies = min(book.total_copies, book.available_copies + 1)
            book.save(update_fields=["available_copies", "updated_at"])
        return txn


class FinePaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinePayment
        fields = ["id", "transaction", "amount_paid", "paid_at", "received_by"]
        read_only_fields = ["id", "paid_at", "received_by", "transaction"]

    def validate_amount_paid(self, value):
        if value <= 0:
            raise serializers.ValidationError("Payment must be positive.")
        return value

    def create(self, validated_data):
        transaction_obj: BorrowTransaction = self.context["transaction"]
        user = self.context["request"].user
        return FinePayment.objects.create(
            transaction=transaction_obj,
            amount_paid=validated_data["amount_paid"],
            received_by=user,
        )
