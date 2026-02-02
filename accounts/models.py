from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Roles(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        LIBRARIAN = "LIBRARIAN", "Librarian"

    role = models.CharField(
        max_length=20,
        choices=Roles.choices,
        default=Roles.LIBRARIAN,
    )

    def is_admin(self):
        return self.role == self.Roles.ADMIN

    def is_librarian(self):
        return self.role == self.Roles.LIBRARIAN

    def __str__(self):
        return f"{self.username} ({self.role})"
