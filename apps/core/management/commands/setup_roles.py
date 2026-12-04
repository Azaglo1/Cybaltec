from django.core.management.base import BaseCommand
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth.models import Permission
from django.db import transaction

from apps.core.permissions import SYSTEM_ROLES, ROLE_PERMISSIONS
from apps.core.models import RolePermission
from apps.accounts.models import Role


class Command(BaseCommand):
    help = "Set up system roles and permissions"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Reset all roles and permissions",
        )

    def handle(self, *args, **options):
        if options["reset"]:
            self.stdout.write("Resetting roles and permissions...")
            RolePermission.objects.all().delete()
            Role.objects.filter(is_system=True).delete()

        with transaction.atomic():
            self.create_roles()
            self.assign_permissions()

        self.stdout.write(self.style.SUCCESS("Roles and permissions setup complete"))

    def create_roles(self):
        for role_key, role_data in SYSTEM_ROLES.items():
            role, created = Role.objects.get_or_create(
                name=role_key,
                defaults=role_data,
            )
            if created:
                self.stdout.write(f"Created role: {role.display_name}")
            else:
                self.stdout.write(f"Role exists: {role.display_name}")

    def assign_permissions(self):
        all_perms = Permission.objects.select_related("content_type").all()
        perm_map = {}
        for perm in all_perms:
            key = f"{perm.content_type.app_label}.{perm.codename}"
            perm_map[key] = perm

        for role_key, perm_list in ROLE_PERMISSIONS.items():
            try:
                role = Role.objects.get(name=role_key)
            except Role.DoesNotExist:
                self.stdout.write(self.style.WARNING(f"Role not found: {role_key}"))
                continue

            if perm_list == ["*"]:
                perms_to_assign = all_perms
            else:
                perms_to_assign = []
                for pattern in perm_list:
                    if pattern.endswith(".*"):
                        app_label = pattern[:-2]
                        perms_to_assign.extend([p for k, p in perm_map.items() if k.startswith(app_label + ".")])
                    else:
                        if pattern in perm_map:
                            perms_to_assign.append(perm_map[pattern])
                        else:
                            self.stdout.write(self.style.WARNING(f"Permission not found: {pattern}"))

            for perm in perms_to_assign:
                rp, created = RolePermission.objects.get_or_create(
                    role=role,
                    permission=perm,
                    defaults={"content_type": perm.content_type},
                )
                if created:
                    self.stdout.write(f"  Assigned {perm.codename} to {role.name}")