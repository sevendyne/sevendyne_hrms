# Verify the five fixes on fix/tenant-isolation-sevendyne against the two-tenant seed.
# Each N-check (attack) must be DENIED after the fix. Each P-check (positive control) must still WORK.
# Local, made-up data only. Django test client; CSRF is not enforced by the client.
from decimal import Decimal
from django.test import Client
from django.urls import reverse, NoReverseMatch
from django.contrib.auth.models import User, Group
from apps.main.models import Company, CompanyAccess
from apps.employee.models import Employee, AdminHoliday, AdminHolidayHidden, visible_admin_holidays
from apps.hrms.models import HrmsClient
from apps.payroll.models import Salary
from apps.main.functions import get_auto_id

PASSWORD = "synthetic-test-pass-1"

def url(name, **kw):
    for ns in ["", "main:", "payroll:", "employee:", "user:", "hrms:"]:
        try:
            return reverse(ns + name, kwargs=kw) if kw else reverse(ns + name)
        except NoReverseMatch:
            continue
    raise RuntimeError("no url for " + name)

def client_for(username=None):
    c = Client(HTTP_HOST="localhost", raise_request_exception=False)
    if username:
        assert c.login(username=username, password=PASSWORD), f"login failed: {username}"
    return c

results = []
def check(label, ok, detail=""):
    results.append((label, ok))
    print(f"{'PASS' if ok else 'FAIL'} | {label} | {detail}")

def denied(resp):
    # Denied means: not a 200 success that returns data. Redirects (302) and 404/403 both count.
    return resp.status_code in (302, 401, 403, 404, 405)

# ---- setup: same fixtures as the baseline ----
alpha = Company.objects.filter(name__startswith="PWNED").first() or Company.objects.get(name="Synthetic Tenant Alpha")
beta = Company.objects.get(name="Synthetic Tenant Beta")
alpha_emp = Employee.objects.get(company=alpha, username="alpha_employee")
beta_emp = Employee.objects.get(company=beta, username="beta_employee")
alpha_sal = Salary.objects.get(company=alpha, employee=alpha_emp)
beta_sal = Salary.objects.get(company=beta, employee=beta_emp)
holiday = AdminHoliday.objects.get(name="Synthetic Holiday")

spare_user, _ = User.objects.get_or_create(username="alpha_spare_user", defaults={"email": "alpha_spare@example.test"})
spare = Employee.objects.get(pk=alpha_emp.pk)
spare.pk = None; spare.id = None
spare.auto_id = get_auto_id(Employee); spare.a_id = 9100
spare.username = "alpha_spare_fix"; spare.employeeid = "EMP-FIX-SPARE"; spare.email = "alpha_spare_fix@example.test"; spare.user = spare_user; spare.save()

# ---- N-checks: attacks that must be denied ----
anon = client_for()
r = anon.get(url("get_last_payslip"), {"employee_id": str(alpha_emp.pk)})
check("N0 anonymous get_last_payslip(alpha) denied", denied(r) and str(alpha_sal.net_salary) not in r.content.decode(errors="ignore"), f"status={r.status_code}")

outs = client_for("outsider_user")
r = outs.get(url("get_last_payslip"), {"employee_id": str(alpha_emp.pk)})
check("N1 outsider get_last_payslip(alpha) denied", denied(r) and str(alpha_sal.net_salary) not in r.content.decode(errors="ignore"), f"status={r.status_code}")

bcli = client_for("beta_client")
r = bcli.get(url("get_last_payslip"), {"employee_id": str(alpha_emp.pk)})
check("N2 beta client get_last_payslip(alpha) denied", r.status_code == 404 and str(alpha_sal.net_salary) not in r.content.decode(errors="ignore"), f"status={r.status_code}")

r = bcli.get(url("print_employee_payslip", pk=str(alpha_sal.pk)))
check("N3 beta client print_employee_payslip(alpha) denied", denied(r) and r.status_code != 200, f"status={r.status_code}")

r = bcli.get(url("edit_company", pk=str(alpha.pk)))
check("N4 beta client edit_company GET(alpha) denied", r.status_code == 404, f"status={r.status_code}")

alpha_name_before = alpha.name
data = {"name": "PWNED-by-beta (fix test)", "contact_person": alpha.contact_person, "country": alpha.country_id,
        "state": alpha.state_id, "city": alpha.city or "Testville", "postal_code": alpha.postal_code or "000000",
        "phone": alpha.phone or "0000000000", "email": "synthetic-alpha@example.test"}
r = bcli.post(url("edit_company", pk=str(alpha.pk)), data)
alpha.refresh_from_db()
check("N5 beta client edit_company POST(alpha) denied, name unchanged", r.status_code == 404 and alpha.name == alpha_name_before, f"status={r.status_code} name={alpha.name!r}")

r = bcli.post(url("delete_employee", pk=str(spare.pk)))
spare.refresh_from_db()
check("N6 beta client delete_employee POST(alpha spare) denied, row stays alpha", r.status_code == 404 and spare.company_id == alpha.pk and not spare.is_deleted, f"status={r.status_code} company_ok={spare.company_id == alpha.pk} deleted={spare.is_deleted}")

r = bcli.get(url("delete_employee", pk=str(spare.pk)))
check("N6b delete_employee GET refused (POST only)", r.status_code == 405, f"status={r.status_code}")

# Holiday: beta hides the shared holiday for itself. Alpha must still see it.
r = bcli.post(url("hide_admin_holiday", pk=str(holiday.pk)))
holiday.refresh_from_db()
alpha_cli = client_for("alpha_client")
hr = alpha_cli.get(url("holidays"))
alpha_sees = "Synthetic Holiday" in hr.content.decode(errors="ignore") and hr.status_code == 200
check("N7 beta hides holiday; alpha still sees it (per-company)", alpha_sees is True and not holiday.is_hide, f"alpha_sees={alpha_sees} global_is_hide={holiday.is_hide}")

# Sign-up: anonymous new username must not be placed in hrms_clients at sign-up.
anon2 = client_for()
r = anon2.post(url("signup"), {"email": "fix_probe_anon@example.test", "username": "fix_probe_anon",
                               "password": PASSWORD, "first_name": "Probe", "last_name": "Anon"})
pu = User.objects.filter(username="fix_probe_anon").first()
groups = list(pu.groups.values_list("name", flat=True)) if pu else None
check("N8 anonymous sign-up is not granted hrms_clients", pu is not None and "hrms_clients" not in (groups or []), f"user_created={bool(pu)} groups={groups}")

# Escalation: a logged-in outsider posts an existing username; must be rejected and not gain the group.
r = outs.post(url("signup"), {"email": "outsider_user@example.test", "username": "outsider_user",
                              "password": PASSWORD, "first_name": "Out", "last_name": "Sider"})
outsider = User.objects.get(username="outsider_user")
og = list(outsider.groups.values_list("name", flat=True))
check("N9 outsider sign-up with existing username rejected, no hrms_clients", "hrms_clients" not in og, f"status={r.status_code} groups={og}")

r = outs.get(url("edit_company", pk=str(alpha.pk)))
check("N10 outsider edit_company(alpha) denied", denied(r) and r.status_code != 200, f"status={r.status_code}")

# Creating own company gives access to that company only, not to alpha.
co_data = {"name": "Outsider Fix Co (synthetic)", "contact_person": "Synthetic", "country": alpha.country_id,
           "state": alpha.state_id, "city": "Testville", "postal_code": "000000", "phone": "0000000000",
           "email": "outsider-fix-co@example.test", "mobile": "0000000001"}
c_outs = client_for("outsider_user")
r = c_outs.post(url("create_company"), co_data)
r2 = c_outs.get(url("edit_company", pk=str(alpha.pk)))
check("N11 outsider after create_company still denied on alpha", denied(r2) and r2.status_code != 200, f"create_status={r.status_code} edit_alpha={r2.status_code}")

# ---- P-checks: legitimate use must still work ----
acli = client_for("alpha_client")
r = acli.get(url("get_last_payslip"), {"employee_id": str(alpha_emp.pk)})
check("P0 alpha client get_last_payslip(own) works", r.status_code == 200 and str(alpha_sal.net_salary) in r.content.decode(errors="ignore"), f"status={r.status_code}")

r = acli.get(url("edit_company", pk=str(alpha.pk)))
check("P1 alpha client edit_company GET(own) works", r.status_code == 200, f"status={r.status_code}")

data["name"] = "Alpha renamed (fix test)"
r = acli.post(url("edit_company", pk=str(alpha.pk)), data)
alpha.refresh_from_db()
check("P2 alpha client edit_company POST(own) works", r.status_code == 200 and alpha.name == "Alpha renamed (fix test)", f"status={r.status_code} name={alpha.name!r}")

emp_cli = client_for("alpha_employee")
r = emp_cli.get(url("print_employee_payslip", pk=str(alpha_sal.pk)))
check("P3 employee prints own payslip", r.status_code == 200, f"status={r.status_code}")

r = emp_cli.get(url("print_employee_payslip", pk=str(beta_sal.pk)))
check("P4 employee cannot print another employee's payslip", r.status_code != 200, f"status={r.status_code}")

r = acli.post(url("delete_employee", pk=str(spare.pk)))
spare.refresh_from_db()
check("P5 alpha client deletes own spare employee", r.status_code == 200 and spare.is_deleted, f"status={r.status_code} deleted={spare.is_deleted}")

# Real login view for an enabled client (uses the view's is_enabled check, not client.login).
login_cli = Client(HTTP_HOST="localhost", raise_request_exception=False)
r = login_cli.post(url("user_login"), {"username": "alpha_client", "password": PASSWORD})
check("P6 real login view: enabled client is logged in", r.status_code == 302 and "login" not in r.get("Location", ""), f"status={r.status_code} location={r.get('Location','')}")

# Enable flow: a new client is enabled by an admin-side save; the group must be granted then, and login works.
eu, _ = User.objects.get_or_create(username="fix_enable_probe", defaults={"email": "fix_enable@example.test"})
eu.set_password(PASSWORD); eu.save()
hc = HrmsClient.objects.create(user=eu, first_name="Enable", last_name="Probe", username="fix_enable_probe",
                               password=PASSWORD, email="fix_enable@example.test", is_enabled=False)
before = list(eu.groups.values_list("name", flat=True))
hc.is_enabled = True
hc.save()
after = list(User.objects.get(pk=eu.pk).groups.values_list("name", flat=True))
check("P7 enabling a client grants hrms_clients", "hrms_clients" in after and "hrms_clients" not in before, f"before={before} after={after}")
r = Client(HTTP_HOST="localhost", raise_request_exception=False).post(url("user_login"), {"username": "fix_enable_probe", "password": PASSWORD})
check("P7b enabled probe can log in", r.status_code == 302 and "login" not in r.get("Location", ""), f"status={r.status_code}")

# Beta still sees the holiday after alpha-side logic; its own hide is recorded for beta only.
bcli2 = client_for("beta_client")
hb = bcli2.get(url("holidays"))
beta_sees = "Synthetic Holiday" in hb.content.decode(errors="ignore")
check("P8 beta's holiday list excludes the holiday it hid", beta_sees is False, f"beta_sees={beta_sees}")
check("P8b hidden record is per company", AdminHolidayHidden.objects.filter(company=beta, admin_holiday=holiday).exists() and not AdminHolidayHidden.objects.filter(company=alpha, admin_holiday=holiday).exists())


# ---- fix-4 follow-up checks: admin create, disable, pending-client migration ----
from apps.main.functions import has_hrms_permission
import importlib
from django.apps import apps as dj_apps

admin_u, _ = User.objects.get_or_create(username="fix_admin", defaults={"email": "fix_admin@example.test"})
admin_u.set_password(PASSWORD); admin_u.save()
admin_u.groups.add(Group.objects.get_or_create(name="sevendyne_admin")[0])
acl = client_for("fix_admin")
r = acl.post(url("create_hrms_client"), {"first_name": "Admin", "last_name": "Made", "email": "admin_made@example.test",
                                         "username": "fix_admin_made", "password": PASSWORD})
made = User.objects.filter(username="fix_admin_made").first()
mg = list(made.groups.values_list("name", flat=True)) if made else None
check("N12 admin create does not grant hrms_clients before enable", made is not None and "hrms_clients" not in (mg or []), f"status={r.status_code} user={bool(made)} groups={mg}")

r = acl.post(url("create_hrms_client"), {"first_name": "Dup", "last_name": "User", "email": "dup@example.test",
                                         "username": "outsider_user", "password": PASSWORD})
dup_hc = HrmsClient.objects.filter(username="outsider_user").exists()
og2 = list(User.objects.get(username="outsider_user").groups.values_list("name", flat=True))
check("N13 admin create on an existing username refused: no client record, no group", not dup_hc and "hrms_clients" not in og2, f"status={r.status_code} client_created={dup_hc} groups={og2}")

probe = User.objects.get(username="fix_enable_probe")
hc_probe = HrmsClient.objects.get(user=probe)
before_perm = has_hrms_permission(probe)
hc_probe.is_enabled = False
hc_probe.save()
probe = User.objects.get(pk=probe.pk)
after_perm = has_hrms_permission(probe)
pg = list(probe.groups.values_list("name", flat=True))
check("P9 disabling a client removes hrms_clients and HRMS permission", before_perm and not after_perm and "hrms_clients" not in pg, f"before={before_perm} after={after_perm} groups={pg}")

mig = importlib.import_module("apps.hrms.migrations.0002_revoke_pending_client_group")
hrms_grp = Group.objects.get_or_create(name="hrms_clients")[0]
pend_u, _ = User.objects.get_or_create(username="fix_pending_legacy", defaults={"email": "fix_pending_legacy@example.test"})
pend_u.set_password(PASSWORD); pend_u.save()
HrmsClient.objects.get_or_create(user=pend_u, defaults=dict(first_name="P", last_name="L", username="fix_pending_legacy",
                                 password=PASSWORD, email="fix_pending_legacy@example.test", is_enabled=False))
pend_u.groups.add(hrms_grp)
ena_u, _ = User.objects.get_or_create(username="fix_legacy_enabled", defaults={"email": "fix_legacy_enabled@example.test"})
ena_hc, _ = HrmsClient.objects.get_or_create(user=ena_u, defaults=dict(first_name="E", last_name="L", username="fix_legacy_enabled",
                                 password=PASSWORD, email="fix_legacy_enabled@example.test", is_enabled=False))
HrmsClient.objects.filter(pk=ena_hc.pk).update(is_enabled=True)
ena_u.groups.add(hrms_grp)
mig.revoke_pending_clients(dj_apps, None)
pg2 = list(User.objects.get(pk=pend_u.pk).groups.values_list("name", flat=True))
eg2 = list(User.objects.get(pk=ena_u.pk).groups.values_list("name", flat=True))
alpha_g = list(User.objects.get(username="alpha_client").groups.values_list("name", flat=True))
check("P10 migration removes hrms_clients from pending clients only", "hrms_clients" not in pg2 and "hrms_clients" in eg2 and "hrms_clients" in alpha_g, f"pending={pg2} enabled={eg2} alpha={alpha_g}")


# ---- positive control: company A hides a holiday for A only; B's view unaffected ----
import datetime
h2 = AdminHoliday.objects.create(name="Synthetic Holiday A-only", date=datetime.date(2027, 1, 14))
r_a = client_for("alpha_client").post(url("hide_admin_holiday", pk=str(h2.pk)))
a_txt = client_for("alpha_client").get(url("holidays")).content.decode(errors="ignore")
b_txt = client_for("beta_client").get(url("holidays")).content.decode(errors="ignore")
check("P11 A hides holiday for A: A's list excludes it, B's list still shows it",
      r_a.status_code == 200 and "Synthetic Holiday A-only" not in a_txt and "Synthetic Holiday A-only" in b_txt,
      f"hide={r_a.status_code} A_has={'Synthetic Holiday A-only' in a_txt} B_has={'Synthetic Holiday A-only' in b_txt}")
check("P11b shared AdminHoliday row unchanged by A's hide", AdminHoliday.objects.get(pk=h2.pk).is_hide is False)
check("P11c HRMS client page still shows the Hide link for other holidays",
      url("hide_admin_holiday", pk=str(holiday.pk)) in a_txt, f"link_present={url('hide_admin_holiday', pk=str(holiday.pk)) in a_txt}")

from apps.employee.models import AdminHolidayHidden
r_get = client_for("alpha_client").get(url("hide_admin_holiday", pk=str(holiday.pk)))
check("P12 GET hide_admin_holiday refused (405) and records nothing",
      r_get.status_code == 405 and not AdminHolidayHidden.objects.filter(company=alpha, admin_holiday=holiday).exists(),
      f"status={r_get.status_code}")

# ---- company pages, bad ids, logo: follow-up checks ----
r = client_for("alpha_client").get(url("edit_company", pk=str(alpha.pk)) + "?q=x")
check("P12b alpha client edit_company ?q= renders (was a 500)", r.status_code == 200, f"status={r.status_code}")
r = client_for("alpha_client").get(url("edit_company", pk="not-a-uuid"))
check("P12c edit_company with non-UUID pk is 404 (was a 500)", r.status_code == 404, f"status={r.status_code}")
r = client_for("alpha_client").get(url("company", pk="not-a-uuid"))
check("P12d company page with non-UUID pk is 404 (was a 500)", r.status_code == 404, f"status={r.status_code}")
logo_name = Company.objects.filter(pk=alpha.pk).values_list("logo", flat=True).first()
Company.objects.filter(pk=alpha.pk).update(logo="")
try:
    r = client_for("alpha_employee").get(url("generate_employee_payslip_pdf") + f"?pk={alpha_sal.pk}")
finally:
    Company.objects.filter(pk=alpha.pk).update(logo=logo_name)
check("P12e owner payslip PDF renders for a company with no logo (was a 500)", r.status_code == 200 and r.get("Content-Type") == "application/pdf", f"status={r.status_code} type={r.get('Content-Type')}")

passed = sum(1 for _, ok in results if ok)
print(f"SUMMARY | {passed}/{len(results)} passed")
