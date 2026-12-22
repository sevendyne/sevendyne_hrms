# Build an existing environment on the UNFIXED baseline: a pending sign-up (baseline sign-up grants
# hrms_clients), an enabled client, and a holiday hidden the old global way (AdminHoliday.is_hide).
from django.test import Client
from django.urls import reverse
PASSWORD = "synthetic-test-pass-1"
c = Client(HTTP_HOST="localhost", raise_request_exception=False)
r = c.post(reverse("user:signup"), {"email": "pending.legacy@example.test", "username": "pending_legacy",
           "password": PASSWORD, "first_name": "Pending", "last_name": "Legacy"})
print("SIGNUP status", r.status_code)
from apps.employee.models import AdminHoliday
h = AdminHoliday.objects.get(name="Synthetic Holiday")
beta = Client(HTTP_HOST="localhost", raise_request_exception=False)
print("beta login", beta.login(username="beta_client", password=PASSWORD))
r2 = beta.get(reverse("employee:hide_admin_holiday", kwargs={"pk": str(h.pk)}))
print("GLOBAL_HIDE status", r2.status_code)
