from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = (
        "Ensure the database schema is usable. If a required table is missing "
        "(inconsistent DB where migrations are marked applied but tables are "
        "gone), reset the public schema so `migrate` can recreate everything."
    )

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            self.stdout.write("Not PostgreSQL; nothing to do.")
            return

        tables = connection.introspection.table_names()
        if "accounts_role" in tables:
            self.stdout.write(self.style.SUCCESS("Schema OK (accounts_role present)."))
            return

        self.stdout.write(
            self.style.WARNING(
                "Inconsistent database detected (accounts_role missing). "
                "Resetting public schema so migrations can run..."
            )
        )
        with connection.cursor() as cursor:
            cursor.execute("DROP SCHEMA public CASCADE")
            cursor.execute("CREATE SCHEMA public")
        self.stdout.write(
            self.style.SUCCESS("Schema reset complete. Proceeding to migrate.")
        )