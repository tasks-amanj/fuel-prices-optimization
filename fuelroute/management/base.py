import csv
import os
from collections.abc import Iterable

from django.core.management.base import BaseCommand, CommandError
from django.db import models, transaction


class CSVImportCommand(BaseCommand):
    """Base command to replace all the records of a model with the rows of a CSV file."""

    model: type[models.Model]
    default_file: os.PathLike

    def add_arguments(self, parser):
        parser.add_argument("-f", "--file", type=str, default=str(self.default_file), help="Path to the CSV file.")

    def build_instances(self, rows: Iterable[dict]) -> Iterable[models.Model]:
        raise NotImplementedError("Method `build_instances` must be implemented.")

    def handle(self, *args, **options):
        file_path = options["file"]
        if not os.path.isfile(file_path):
            raise CommandError(f"File {file_path} does not exist or is not a file.")

        with open(file_path, newline="", encoding="utf-8-sig") as file:
            instances = list(self.build_instances(csv.DictReader(file)))

        with transaction.atomic():
            self.model.objects.all().delete()
            self.model.objects.bulk_create(instances)

        label = self.model._meta.verbose_name_plural
        self.stdout.write(self.style.SUCCESS(f"Imported {len(instances)} {label}."))
