from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """The project's own user model.

    It adds nothing yet, but replacing Django's after the first migration is much harder.
    """
