# Dump the rows the data migrations touch, plus what each company sees in the holiday list.
import json, sys
from django.test import Client
from django.urls import reverse
from django.contrib.auth.models import User
from apps.hrms.models import HrmsClient
from apps.employee.models import AdminHoliday
PASSWORD = "synthetic-test-pass-1"
label = "BEFORE" if "BEFORE" in globals() else "AFTER"
rows = {}
for u in ["pending_legacy", "alpha_client", "beta_client"]:
    usr = User.objects.get(username=u)
    hc = HrmsClient.objects.filter(user=usr).first()
    rows[u] = {"groups": sorted(usr.groups.values_list("name", flat=True)), "hrms_is_enabled": hc.is_enabled if hc else None}
h = AdminHoliday.objects.get(name="Synthetic Holiday")
rows["holiday"] = {"is_hide": h.is_hide, "is_deleted": h.is_deleted}
for cn, u in [("alpha", "alpha_client"), ("beta", "beta_client")]:
    cl = Client(HTTP_HOST="localhost", raise_request_exception=False)
    cl.login(username=u, password=PASSWORD)
    body = cl.get(reverse("employee:holidays")).content.decode(errors="ignore")
    rows["holiday_visible_to_" + cn] = "Synthetic Holiday" in body
print(label, json.dumps(rows, sort_keys=True))
