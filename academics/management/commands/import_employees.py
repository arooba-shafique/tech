import openpyxl
from datetime import datetime
from django.core.management.base import BaseCommand
from academics.models import TeacherProfile


class Command(BaseCommand):
    help = 'Import employees from an Excel file into TeacherProfile'

    def add_arguments(self, parser):
        parser.add_argument('excel_path', type=str, help='Path to the Excel file')

    def parse_date(self, value):
        if value is None:
            return None
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, str):
            value = value.strip()
            for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%m/%d/%Y', '%d-%m-%y'):
                try:
                    return datetime.strptime(value, fmt).date()
                except ValueError:
                    continue
        return None

    def handle(self, *args, **options):
        path = options['excel_path']
        wb = openpyxl.load_workbook(path)
        ws = wb.active

        headers = [cell.value for cell in ws[1]]
        self.stdout.write(f"Found {ws.max_row - 1} rows with columns: {headers}")

        created = 0
        skipped = 0
        errors = []

        for i, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            data = dict(zip(headers, row))

            full_name = f"{(data.get('first_name') or '').strip()} {(data.get('last_name') or '').strip()}".strip()
            if not full_name:
                errors.append(f"Row {i}: empty name, skipped")
                skipped += 1
                continue

            gender_raw = (data.get('gender') or '').strip().lower()
            gender = 'F' if gender_raw.startswith('f') else 'M'

            designation_raw = (data.get('designation') or '').strip().lower()
            designation_map = {
                'group head': 'group_head',
                'manager': 'manager',
                'coordinator': 'coordinator',
                'section head': 'manager',
                'assistant manager': 'manager',
                'vp': 'vp',
            }
            designation = 'teacher'
            for key, val in designation_map.items():
                if key in designation_raw:
                    designation = val
                    break

            emp_status_raw = (data.get('employment_status') or '').strip().lower()
            employment_type = 'permanent'
            if 'contract' in emp_status_raw:
                employment_type = 'contract'
            elif 'daily' in emp_status_raw or 'wager' in emp_status_raw:
                employment_type = 'daily_wager'

            reg_no = (data.get('registration_no') or '').strip() if data.get('registration_no') else None
            if reg_no and TeacherProfile.objects.filter(employee_id=reg_no).exists():
                errors.append(f"Row {i}: employee_id '{reg_no}' already exists, skipped")
                skipped += 1
                continue

            address = (data.get('permanent_address') or data.get('present_address') or '').strip()

            try:
                TeacherProfile.objects.create(
                    full_name=full_name,
                    gender=gender,
                    designation=designation,
                    employment_type=employment_type,
                    employee_id=reg_no,
                    email=(data.get('email') or '').strip() if data.get('email') else None,
                    joining_date=self.parse_date(data.get('hire_date')),
                    phone=str(data.get('phone') or '').strip(),
                    cnic=(data.get('cnic') or '').strip() if data.get('cnic') else '',
                    date_of_birth=self.parse_date(data.get('dob')),
                    father_name=(data.get('father_name') or '').strip() if data.get('father_name') else '',
                    address=address,
                )
                created += 1
            except Exception as e:
                errors.append(f"Row {i} ({full_name}): {e}")

        self.stdout.write(self.style.SUCCESS(
            f"\nDone! Created: {created}, Skipped: {skipped}"
        ))
        if errors:
            self.stdout.write(self.style.WARNING("Errors:"))
            for err in errors:
                self.stdout.write(f"  - {err}")
