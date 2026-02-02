from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.db import transaction

from library.models import Member, Book


class Command(BaseCommand):
    help = "Seed initial data for Kist Library"

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()

        admin_user, created = User.objects.get_or_create(
            username="kist",
            defaults={
                "role": "ADMIN",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            admin_user.set_password("kist1234")
            admin_user.save()
            self.stdout.write(self.style.SUCCESS("Created admin user (kist/kist1234)"))
        else:
            self.stdout.write("Admin user already exists")

        librarian_user, created = User.objects.get_or_create(
            username="librarian",
            defaults={
                "role": "LIBRARIAN",
                "is_staff": True,
                "is_superuser": False,
            },
        )
        if created:
            librarian_user.set_password("lib1234")
            librarian_user.save()
            self.stdout.write(self.style.SUCCESS("Created librarian user (librarian/lib1234)"))
        else:
            self.stdout.write("Librarian user already exists")

        # Seed members
        members = [
            {"full_name": "Alice Johnson", "phone": "555-1000"},
            {"full_name": "Bob Smith", "phone": "555-1001"},
            {"full_name": "Charlie Lee", "phone": "555-1002"},
        ]
        for data in members:
            Member.objects.get_or_create(phone=data["phone"], defaults=data)
        self.stdout.write(self.style.SUCCESS("Seeded members"))

        # Seed books
        books = [
            {"title": "Django for APIs", "author": "William S. Vincent", "total_copies": 5},
            {"title": "Clean Code", "author": "Robert C. Martin", "total_copies": 3},
            {"title": "Python Crash Course", "author": "Eric Matthes", "total_copies": 4},
        ]
        for b in books:
            Book.objects.get_or_create(
                title=b["title"],
                author=b["author"],
                defaults={
                    "total_copies": b["total_copies"],
                    "available_copies": b["total_copies"],
                },
            )
        self.stdout.write(self.style.SUCCESS("Seeded books"))
        self.stdout.write(self.style.SUCCESS("Seeding complete"))
