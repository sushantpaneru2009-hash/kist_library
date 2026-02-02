from decimal import Decimal
from django.db.models import Sum
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import SAFE_METHODS

from accounts.permissions import IsAdminRole, IsAdminOrLibrarian
from .models import Member, Book, BorrowTransaction, FinePayment
from .serializers import (
    MemberSerializer,
    BookSerializer,
    BorrowTransactionSerializer,
    IssueTransactionSerializer,
    ReturnTransactionSerializer,
    FinePaymentSerializer,
)


class MemberViewSet(viewsets.ModelViewSet):
    queryset = Member.objects.all().order_by("-created_at")
    serializer_class = MemberSerializer
    search_fields = ["member_code", "full_name", "phone", "email"]

    def get_permissions(self):
        if self.action == "destroy":
            permission_classes = [IsAdminRole]
        else:
            permission_classes = [IsAdminOrLibrarian]
        return [permission() for permission in permission_classes]


class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.all().order_by("title")
    serializer_class = BookSerializer
    search_fields = ["title", "author", "isbn"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            permission_classes = [IsAdminOrLibrarian]
        else:
            permission_classes = [IsAdminRole]
        return [permission() for permission in permission_classes]


class BorrowTransactionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = BorrowTransaction.objects.select_related("member", "book", "issued_by").all()
    serializer_class = BorrowTransactionSerializer
    permission_classes = [IsAdminOrLibrarian]
    filterset_fields = ["member", "book", "fine_status"]
    search_fields = ["member__member_code", "book__title"]

    def get_queryset(self):
        qs = super().get_queryset()
        overdue = self.request.query_params.get("overdue")
        status_param = self.request.query_params.get("status")
        if overdue is not None:
            today = timezone.now().date()
            if overdue.lower() in ["1", "true", "yes"]:
                qs = qs.filter(return_date__isnull=True, due_date__date__lt=today)
        # Support status filter: returned / not_returned
        if status_param:
            status_param = status_param.lower()
            if status_param in ["returned", "return", "yes", "true", "1"]:
                qs = qs.filter(return_date__isnull=False)
            elif status_param in ["not_returned", "notreturned", "pending", "open", "no", "false", "0"]:
                qs = qs.filter(return_date__isnull=True)
        return qs

    @action(detail=False, methods=["post"], url_path="issue")
    def issue(self, request, *args, **kwargs):
        serializer = IssueTransactionSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        txn = serializer.save()
        return Response(BorrowTransactionSerializer(txn).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="return")
    def return_book(self, request, pk=None):
        txn = self.get_object()
        serializer = ReturnTransactionSerializer(
            data=request.data, context={"transaction": txn, "request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(BorrowTransactionSerializer(txn).data)

    @action(detail=True, methods=["post"], url_path="pay")
    def pay_fine(self, request, pk=None):
        txn = self.get_object()
        if txn.fine_amount <= 0:
            return Response({"detail": "No fine to pay."}, status=status.HTTP_400_BAD_REQUEST)
        if txn.outstanding_fine <= 0:
            return Response({"detail": "Fine already fully paid."}, status=status.HTTP_400_BAD_REQUEST)
        serializer = FinePaymentSerializer(
            data=request.data, context={"transaction": txn, "request": request}
        )
        serializer.is_valid(raise_exception=True)
        payment = serializer.save()
        return Response(FinePaymentSerializer(payment).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="overdue")
    def overdue(self, request):
        today = timezone.now().date()
        overdue_qs = self.get_queryset().filter(return_date__isnull=True, due_date__date__lt=today)
        page = self.paginate_queryset(overdue_qs)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(overdue_qs, many=True)
        return Response(serializer.data)


@api_view(["GET"])
@permission_classes([IsAdminOrLibrarian])
def fines_summary(request):
    summary = (
        BorrowTransaction.objects.values("member__id", "member__full_name")
        .annotate(
            total_fine=Sum("fine_amount"),
            paid=Sum("payments__amount_paid"),
        )
    )
    data = []
    for row in summary:
        total = row["total_fine"] or Decimal("0.00")
        paid = row["paid"] or Decimal("0.00")
        data.append(
            {
                "member_id": row["member__id"],
                "member_full_name": row["member__full_name"],
                "total_fine": total,
                "paid": paid,
                "outstanding": max(Decimal("0.00"), total - paid),
            }
        )
    return Response(data)
