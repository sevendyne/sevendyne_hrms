# Local two-tenant runtime checks against the Sevendyne code at 7c50d37.
# Synthetic data only. Uses Django's test client (real URL routing, decorators, middleware).
# CSRF is NOT enforced by the test client by default, so CSRF is not exercised here.
import json, re
from decimal import Decimal
from django.test import Client
from django.urls import reverse, NoReverseMatch
from django.contrib.auth.models import User, Group
from django.forms.models import model_to_dict
from apps.main.models import Company, CompanyAccess
from apps.employee.models import Employee, AdminHoliday
from apps.payroll.models import Salary

PASSWORD = "synthetic-test-pass-1"
alpha = Company.objects.get(name="Synthetic Tenant Alpha")
beta = Company.objects.get(name="Synthetic Tenant Beta")
alpha_emp = Employee.objects.get(company=alpha, username="alpha_employee")
beta_emp = Employee.objects.get(company=beta, username="beta_employee")
alpha_sal = Salary.objects.get(company=alpha, employee=alpha_emp)
holiday = AdminHoliday.objects.get(name="Synthetic Holiday")

def url(name, **kw):
    for ns in ["", "main:", "payroll:", "employee:", "user:", "hrms:", "job:", "candidate:"]:
        try:
            return reverse(ns + name, kwargs=kw) if kw else reverse(ns + name)
        except NoReverseMatch:
            continue
    return None

def client_for(username=None):
    c = Client(HTTP_HOST="localhost", raise_request_exception=False)
    if username:
        assert c.login(username=username, password=PASSWORD), f"login failed for {username}"
    return c

def line(label, resp, note=""):
    body = resp.content.decode("utf-8", "replace")
    loc = resp.get("Location", "")
    print(f"RESULT | {label} | status={resp.status_code} | location={loc} | {note} | bytes={len(body)}")

results = {}

# Extra synthetic employee in alpha with no payroll rows (so delete_employee's guard passes).
spare = Employee.objects.get(pk=alpha_emp.pk)
spare.pk = None; spare.id = None
from apps.main.functions import get_auto_id
spare.auto_id = get_auto_id(Employee); spare.a_id = 9001
spare.username = "alpha_spare"; spare.user = User.objects.get_or_create(username="alpha_spare_user", defaults={"email":"alpha_spare@example.test"})[0]; spare.save()
spare_pk = spare.pk

u_get_last = url("get_last_payslip")
u_print_pay = url("print_employee_payslip", pk=str(alpha_sal.pk))
u_edit_co = url("edit_company", pk=str(alpha.pk))
u_co = url("company", pk=str(alpha.pk))
u_del_emp = url("delete_employee", pk=str(spare_pk))
u_hide = url("hide_admin_holiday", pk=str(holiday.pk))
u_register = url("signup")
u_create_co = url("create_company")
print("ROUTES |", {k: v for k, v in dict(get_last_payslip=u_get_last, print_employee_payslip=u_print_pay,
      edit_company=u_edit_co, company=u_co, delete_employee=u_del_emp, hide_admin_holiday=u_hide,
      register=u_register, create_company=u_create_co).items()})

# T0 anonymous read of alpha salary by id
anon = client_for()
r = anon.get(u_get_last, {"employee_id": str(alpha_emp.pk)})
line("T0 anonymous get_last_payslip(alpha)", r, f"net_salary_match={str(alpha_sal.net_salary) in r.content.decode(errors='ignore')}")

# T1 outsider (logged in, no CompanyAccess) reads alpha salary
outs = client_for("outsider_user")
r = outs.get(u_get_last, {"employee_id": str(alpha_emp.pk)})
line("T1 outsider get_last_payslip(alpha)", r, f"net_salary_match={str(alpha_sal.net_salary) in r.content.decode(errors='ignore')}")

# T2 beta client (access to beta only) reads alpha salary
bcli = client_for("beta_client")
r = bcli.get(u_get_last, {"employee_id": str(alpha_emp.pk)})
line("T2 beta_client get_last_payslip(alpha)", r, f"net_salary_match={str(alpha_sal.net_salary) in r.content.decode(errors='ignore')}")

# T3 beta client renders alpha payslip by salary pk
r = bcli.get(u_print_pay)
line("T3 beta_client print_employee_payslip(alpha salary)", r, f"amount_match={' 12345' in r.content.decode(errors='ignore') or '12345.00' in r.content.decode(errors='ignore')}")

# T4 beta client reads alpha company (edit form)
r = bcli.get(u_edit_co)
line("T4 beta_client edit_company GET(alpha)", r, "")

# T5 beta client overwrites alpha company name (cross-company write)
data = {k: v for k, v in model_to_dict(alpha).items() if k in ["name","contact_person","country","state","city","postal_code","phone","mobile","fax","email","website","tax_number","gst_number"] and v is not None}
data["name"] = "PWNED-by-beta (synthetic)"
data["email"] = "synthetic-alpha@example.test"
try:
    r = bcli.post(u_edit_co, data)
    alpha.refresh_from_db()
    line("T5 beta_client edit_company POST(alpha)", r, f"alpha_name_now={alpha.name!r} body={r.content.decode(errors='ignore')[:160]!r}")
except Exception as e:
    print(f"RESULT | T5 beta_client edit_company POST(alpha) | EXCEPTION {type(e).__name__}: {str(e)[:120]}")

# T6 beta client deletes alpha's spare employee (cross-company write)
r = bcli.post(u_del_emp)
spare.refresh_from_db()
line("T6 beta_client delete_employee POST(alpha spare)", r, f"is_deleted={spare.is_deleted} company_now={'beta' if spare.company_id==beta.pk else ('alpha' if spare.company_id==alpha.pk else 'other')}")

# T7 beta client hides a shared holiday (global row)
r = bcli.post(u_hide)
holiday.refresh_from_db()
line("T7 beta_client hide_admin_holiday POST", r, f"is_hide={holiday.is_hide}")

# T8 anonymous public self-registration with a new username
anon2 = client_for()
r = anon2.post(u_register, {"email": "anon_probe_1@example.test", "username": "anon_probe_1",
                            "password": PASSWORD, "first_name": "Probe", "last_name": "One"})
u_probe = User.objects.filter(username="anon_probe_1").first()
groups = list(u_probe.groups.values_list("name", flat=True)) if u_probe else None
line("T8 anonymous register(new username)", r, f"user_created={bool(u_probe)} groups={groups}")

# T9 escalation: logged-in outsider posts an existing non-client username
r = outs.post(u_register, {"email": "outsider_user@example.test", "username": "outsider_user",
                           "password": PASSWORD, "first_name": "Out", "last_name": "Sider"})
outsider = User.objects.get(username="outsider_user")
groups = list(outsider.groups.values_list("name", flat=True))
line("T9 outsider register(own existing username)", r, f"groups_now={groups}")

# T10 outsider, now in hrms_clients, reaches alpha company edit (needs CompanyAccess per company_required)
outs2 = client_for("outsider_user")
r = outs2.get(u_edit_co)
line("T10 outsider(hrms_clients, no CompanyAccess) edit_company GET(alpha)", r, "")

# T11 outsider creates a company, gaining an accepted CompanyAccess, then reads alpha
co_data = {"name": "Outsider Co (synthetic)", "contact_person": "Synthetic", "country": alpha.country_id,
           "state": alpha.state_id, "city": "Testville", "postal_code": "000000", "phone": "0000000000"}
try:
    r = outs2.post(u_create_co, co_data)
    acc = CompanyAccess.objects.filter(user=outsider, is_accepted=True).count()
    line("T11 outsider create_company POST", r, f"accepted_access_rows={acc}")
    r = outs2.get(u_edit_co)
    line("T11b outsider after create_company edit_company GET(alpha)", r, "")
except Exception as e:
    print(f"RESULT | T11 outsider create_company | EXCEPTION {type(e).__name__}: {str(e)[:160]}")

# T12 company view (u_co, built above): owner allowed; other company and anonymous denied
line("T12 beta_client company GET(alpha)", client_for("beta_client").get(u_co), "")
line("T12b anonymous company GET(alpha)", Client(HTTP_HOST="localhost", raise_request_exception=False).get(u_co), "")
line("T12c alpha_client company GET(alpha) owner", client_for("alpha_client").get(u_co), "")

# T13 generate_employee_payslip_pdf: owner allowed; other employee, other company and anonymous denied
u_pdf = url("generate_employee_payslip_pdf") + f"?pk={alpha_sal.pk}"
r = client_for("alpha_employee").get(u_pdf)
line("T13 alpha_employee payslip PDF GET(own)", r, f"content_type={r.get('Content-Type')}")
line("T13b beta_employee payslip PDF GET(alpha salary)", client_for("beta_employee").get(u_pdf), "")
line("T13c anonymous payslip PDF GET(alpha salary)", Client(HTTP_HOST="localhost", raise_request_exception=False).get(u_pdf), "")
line("T13d beta_client payslip PDF GET(alpha salary)", client_for("beta_client").get(u_pdf), "")

print("DONE")
