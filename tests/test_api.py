from decimal import Decimal
from django.utils import timezone
from rest_framework.test import APITestCase
from accounts.models import User
from library.models import Member, Book, BorrowTransaction


class LibraryApiTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin",
            password="admin1234",
            role="ADMIN",
            is_staff=True,
            is_superuser=True,
        )
        self.librarian = User.objects.create_user(
            username="librarian",
            password="lib1234",
            role="LIBRARIAN",
            is_staff=True,
        )
        self.member = Member.objects.create(full_name="Test Member", phone="999")
        self.book = Book.objects.create(title="Test Book", author="Author", total_copies=2, available_copies=2)

    def test_librarian_cannot_create_users(self):
        self.client.force_authenticate(user=self.librarian)
        res = self.client.post("/api/users/", {"username": "x", "password": "password123", "role": "LIBRARIAN"})
        self.assertEqual(res.status_code, 403)

    def test_librarian_cannot_create_books(self):
        self.client.force_authenticate(user=self.librarian)
        res = self.client.post(
            "/api/books/",
            {"title": "New Book", "author": "Some", "total_copies": 1, "available_copies": 1},
        )
        self.assertEqual(res.status_code, 403)

    def _issue_book(self):
        self.client.force_authenticate(user=self.librarian)
        res = self.client.post(
            "/api/transactions/issue/",
            {"member_id": self.member.id, "book_id": self.book.id},
        )
        self.assertEqual(res.status_code, 201)
        return BorrowTransaction.objects.get(id=res.data["id"])

    def test_issue_decreases_availability(self):
        txn = self._issue_book()
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 1)

    def test_return_increases_availability_and_fine(self):
        txn = self._issue_book()
        # make overdue by 1 day
        txn.due_date = timezone.now() - timezone.timedelta(days=1)
        txn.save(update_fields=["due_date"])

        res = self.client.post(f"/api/transactions/{txn.id}/return/")
        self.assertEqual(res.status_code, 200)
        self.book.refresh_from_db()
        txn.refresh_from_db()
        self.assertEqual(self.book.available_copies, 2)
        self.assertEqual(txn.fine_amount, Decimal("5.00"))
        self.assertEqual(txn.fine_status, "UNPAID")

    def test_payment_updates_fine_status(self):
        txn = self._issue_book()
        txn.due_date = timezone.now() - timezone.timedelta(days=2)
        txn.save(update_fields=["due_date"])
        self.client.post(f"/api/transactions/{txn.id}/return/")
        txn.refresh_from_db()
        self.assertEqual(txn.fine_amount, Decimal("10.00"))

        res = self.client.post(f"/api/transactions/{txn.id}/pay/", {"amount_paid": "4.00"})
        self.assertEqual(res.status_code, 201)
        txn.refresh_from_db()
        self.assertEqual(txn.fine_status, "PARTIAL")

        res = self.client.post(f"/api/transactions/{txn.id}/pay/", {"amount_paid": "6.00"})
        self.assertEqual(res.status_code, 201)
        txn.refresh_from_db()
        self.assertEqual(txn.fine_status, "PAID")
