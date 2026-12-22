# Synthetic two-tenant seed for a LOCAL test database only.
# All names, emails and salaries are made up. Passwords are local test values.
import datetime
from decimal import Decimal
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User, Group
from apps.main.models import Company, CompanyAccess
from apps.employee.models import Department, Designation, Employee, AdminHoliday
from apps.hrms.models import HrmsClient
from apps.payroll.models import Salary
from apps.main.functions import get_auto_id

PASSWORD = "synthetic-test-pass-1"
demo = Company.objects.get(name="Sevendyne Demo Corp")
hrms_group = Group.objects.get(name="hrms_clients")
emp_group, _ = Group.objects.get_or_create(name="employee_group")
demo_dept = Department.objects.first()
demo_desig = Designation.objects.first()
demo_emp = Employee.objects.first()

def make_user(username, first, last, groups=()):
    u, created = User.objects.get_or_create(username=username, defaults={
        "email": f"{username}@example.test", "first_name": first, "last_name": last,
        "password": make_password(PASSWORD)})
    if created:
        u.set_password(PASSWORD)
        u.save()
    for g in groups:
        u.groups.add(g)
    return u

import base64
from django.core.files.base import ContentFile
_PNG_1X1 = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==')

def make_company(name):
    c, _ = Company.objects.get_or_create(name=name, defaults={
        "contact_person": "Synthetic Contact", "country": demo.country, "state": demo.state,
        "city": "Testville", "postal_code": "000000", "phone": "0000000000",
        "auto_id": get_auto_id(Company), "creator": User.objects.get(username="admin"), "updator": User.objects.get(username="admin")})
    if not c.logo:
        c.logo.save('synthetic_logo.png', ContentFile(_PNG_1X1), save=True)
    return c

def clone(obj, **overrides):
    obj.pk = None
    obj.id = None
    if hasattr(obj, "auto_id"):
        obj.auto_id = get_auto_id(type(obj))
    if hasattr(obj, "a_id"):
        obj.a_id = 1000 + type(obj).objects.count()
    for k, v in overrides.items():
        setattr(obj, k, v)
    obj.save()
    return obj

out = {}
for label, cname in [("alpha", "Synthetic Tenant Alpha"), ("beta", "Synthetic Tenant Beta")]:
    comp = make_company(cname)
    cli = make_user(f"{label}_client", label.title(), "Client", groups=[hrms_group])
    HrmsClient.objects.get_or_create(user=cli, defaults={
        "first_name": label.title(), "last_name": "Client", "username": cli.username,
        "password": PASSWORD, "email": cli.email, "is_enabled": True})
    HrmsClient.objects.filter(user=cli).update(is_enabled=True)
    CompanyAccess.objects.get_or_create(user=cli, company=comp, defaults={
        "group": hrms_group, "is_accepted": True, "is_default": True})
    dept = clone(demo_dept, company=comp, name=f"{label} dept")
    desig = clone(demo_desig, company=comp, name=f"{label} role")
    emp_user = make_user(f"{label}_employee", label.title(), "Worker", groups=[emp_group])
    emp = clone(demo_emp, company=comp, user=emp_user, firstname=label.title(), lastname="Worker",
                username=f"{label}_employee", password=PASSWORD, department=dept, designation=desig,
                email=emp_user.email)
    sal = Salary.objects.create(company=comp, employee=emp, auto_id=get_auto_id(Salary), a_id=1000 + Salary.objects.count(), net_salary=Decimal("12345.00"),
                                date=datetime.date.today(), creator=cli, updator=cli)
    out[label] = {"company": comp.pk, "client": cli.username, "employee": emp.pk, "salary": sal.pk}

outsider = make_user("outsider_user", "Out", "Sider")  # no groups, no CompanyAccess
out["outsider"] = outsider.username
holiday, _ = AdminHoliday.objects.get_or_create(name="Synthetic Holiday", defaults={"date": datetime.date.today(), "is_hide": False})
out["holiday"] = holiday.pk
print("SEED_OK", out)
