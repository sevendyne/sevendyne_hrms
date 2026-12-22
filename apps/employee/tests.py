import json
from datetime import date
from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from apps.employee.models import AttendanceRegister, Department, Designation, Employee
from apps.main.models import Company, CompanyAccess, Country, State


class AttendanceExportCSVTest(TestCase):
    def setUp(self):
        self.group = Group.objects.create(name="hrms_clients")

        self.user = User.objects.create_user(
            username="client",
            password="password123",
        )
        self.user.groups.add(self.group)

        self.country = Country.objects.create(
            name="Nepal",
            iso3="NPL",
            iso2="NP",
            numeric_code="524",
            phone_code="977",
            capital="Kathmandu",
            currency="NPR",
            currency_symbol="Rs",
            tld=".np",
            native="Nepali",
            region="Asia",
            subregion="South Asia",
            latitude="28",
            longitude="84",
        )

        self.state = State.objects.create(
            country=self.country,
            name="Bagmati",
            country_code="NP",
            state_code="BA",
            latitude="27",
            longitude="85",
        )

        self.company = Company.objects.create(
            auto_id=1,
            creator=self.user,
            updator=self.user,
            name="Demo Company",
            contact_person="Admin",
            address="Kathmandu",
            country=self.country,
            state=self.state,
            city="Kathmandu",
            postal_code="44600",
            email="demo@test.com",
            phone="9800000000",
        )

        CompanyAccess.objects.create(
            user=self.user,
            company=self.company,
            group=self.group,
            is_accepted=True,
            is_default=True,
        )

        self.department = Department.objects.create(
            auto_id=1,
            a_id=1,
            creator=self.user,
            updator=self.user,
            company=self.company,
            name="Engineering",
        )

        self.designation = Designation.objects.create(
            auto_id=1,
            a_id=1,
            creator=self.user,
            updator=self.user,
            company=self.company,
            department=self.department,
            name="Developer",
        )

        self.employee = Employee.objects.create(
            auto_id=1,
            a_id=1,
            creator=self.user,
            updator=self.user,
            company=self.company,
            user=self.user,
            firstname="Danger",
            lastname="Doe",
            username="client",
            password="password123",
            email="demo@test.com",
            phone="9800000000",
            department=self.department,
            designation=self.designation,
            employeeid="EMP001",
            joindate=date.today(),
        )

        AttendanceRegister.objects.create(
            auto_id=1,
            a_id=1,
            creator=self.user,
            updator=self.user,
            company=self.company,
            employee=self.employee,
            date=date.today(),
            status="present",
        )

    def test_export_attendance_csv(self):
        self.client.login(
            username="client",
            password="password123",
        )

        session = self.client.session
        session["current_company"] = str(self.company.pk)
        session.save()

        response = self.client.get(
            reverse("employee:export_attendance_register_csv")
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")

        content = response.content.decode()

        self.assertIn("Employee,Date,Status", content)
        self.assertIn("Danger Doe", content)
        self.assertIn("Present", content)


class AttendanceTakeCompanyScopeTest(TestCase):
    """The take-attendance pages and their POSTs only touch the current company's employees.

    Synthetic data only. Each company has one employee; the session is set to alpha.
    """

    PASSWORD = "password123"

    def setUp(self):
        self.group, _ = Group.objects.get_or_create(name="hrms_clients")
        self.country = Country.objects.create(
            name="Nepal", iso3="NPL", iso2="NP", numeric_code="524", phone_code="977",
            capital="Kathmandu", currency="NPR", currency_symbol="Rs", tld=".np",
            native="Nepali", region="Asia", subregion="South Asia", latitude="28", longitude="84",
        )
        self.state = State.objects.create(
            country=self.country, name="Bagmati", country_code="NP", state_code="BA",
            latitude="27", longitude="85",
        )
        self.alpha_user = self._make_user("alpha_user")
        self.beta_user = self._make_user("beta_user")
        self.alpha = self._make_company(1, self.alpha_user, "Alpha Attendance Co")
        self.beta = self._make_company(2, self.beta_user, "Beta Attendance Co")
        self.alpha_emp = self._make_employee(self.alpha, self.alpha_user, "Alpha", "Worker", "EMP-A1")
        self.beta_emp = self._make_employee(self.beta, self.beta_user, "Beta", "Worker", "EMP-B1")

        self.client.login(username="alpha_user", password=self.PASSWORD)
        session = self.client.session
        session["current_company"] = str(self.alpha.pk)
        session.save()

    def _make_user(self, username):
        user = User.objects.create_user(username=username, password=self.PASSWORD)
        user.groups.add(self.group)
        return user

    def _make_company(self, auto_id, user, name):
        company = Company.objects.create(
            auto_id=auto_id, creator=user, updator=user, name=name,
            contact_person="Admin", address="Kathmandu", country=self.country, state=self.state,
            city="Kathmandu", postal_code="44600", email=f"company{auto_id}@example.test", phone="9800000000",
        )
        CompanyAccess.objects.create(
            user=user, company=company, group=self.group, is_accepted=True, is_default=True,
        )
        return company

    def _make_employee(self, company, user, first, last, employeeid):
        n = Employee.objects.count() + 1
        department = Department.objects.create(
            auto_id=n, a_id=n, creator=user, updator=user, company=company, name=f"Dept {company.pk}",
        )
        designation = Designation.objects.create(
            auto_id=n, a_id=n, creator=user, updator=user, company=company,
            department=department, name=f"Role {company.pk}",
        )
        return Employee.objects.create(
            auto_id=n, a_id=n, creator=user, updator=user, company=company, user=user,
            firstname=first, lastname=last, username=employeeid.lower(), password=self.PASSWORD,
            email=f"{employeeid.lower()}@example.test", phone="9800000000",
            department=department, designation=designation, employeeid=employeeid,
            joindate=date.today(),
        )

    def _attendance_post(self, url_name, employee, employee_pk=None, **url_kwargs):
        data = {
            "date": date.today().strftime("%Y-%m-%d"),
            "an_fn": "FN",
            "attendanceregister_formset-TOTAL_FORMS": "1",
            "attendanceregister_formset-INITIAL_FORMS": "0",
            "attendanceregister_formset-MIN_NUM_FORMS": "0",
            "attendanceregister_formset-MAX_NUM_FORMS": "1000",
            "attendanceregister_formset-0-employee_name": employee.get_full_name,
            "attendanceregister_formset-0-employee_pk": str(employee.pk if employee_pk is None else employee_pk),
            "attendanceregister_formset-0-is_attended": "True",
        }
        return self.client.post(reverse(url_name, kwargs=url_kwargs), data)

    def test_take_attendance_page_renders_and_lists_only_current_company(self):
        response = self.client.get(reverse("employee:create_attendance_register"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn("Alpha Worker", content)
        self.assertNotIn("Beta Worker", content)

    def test_edit_attendance_page_renders_and_lists_only_current_company(self):
        response = self.client.get(reverse("employee:edit_attendance_register", kwargs={"pk": "0"}))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn("Alpha Worker", content)
        self.assertNotIn("Beta Worker", content)

    def test_post_records_attendance_for_current_company_employee(self):
        response = self._attendance_post("employee:create_attendance_register", self.alpha_emp)
        self.assertEqual(json.loads(response.content)["status"], "true", response.content)
        self.assertTrue(
            AttendanceRegister.objects.filter(employee=self.alpha_emp, company=self.alpha).exists()
        )

    def test_create_post_rejects_other_company_employee(self):
        response = self._attendance_post("employee:create_attendance_register", self.beta_emp)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)["status"], "false")
        self.assertFalse(AttendanceRegister.objects.filter(employee=self.beta_emp).exists())

    def test_create_post_rejects_malformed_employee_pk(self):
        response = self._attendance_post(
            "employee:create_attendance_register", self.alpha_emp, employee_pk="not-a-uuid",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)["status"], "false")
        self.assertFalse(AttendanceRegister.objects.filter(company=self.alpha).exists())

    def test_edit_post_rejects_other_company_employee(self):
        response = self._attendance_post("employee:edit_attendance_register", self.beta_emp, pk="0")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)["status"], "false")
        self.assertFalse(AttendanceRegister.objects.filter(employee=self.beta_emp).exists())