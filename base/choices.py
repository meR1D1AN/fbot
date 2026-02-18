from typing import ClassVar

from django.db import models


class BaseTextChoice(models.TextChoices):
    choices: ClassVar[tuple[tuple[str, str], ...]]
