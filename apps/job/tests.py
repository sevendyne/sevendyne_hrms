from django.contrib.auth.models import Group, User
from django.test import Client, TestCase
from django.urls import reverse

from apps.candidate.models import Candidate
from apps.job.models import CandidateJob
from apps.main.models import Company, CompanyAccess, Country, State


class CandidateJobDeleteCompanyScopeTest(TestCase):
    """delete_candidate_job only deletes offers that belong to the current company.

    Synthetic data only. Alpha and beta each have a client user; the offer belongs to alpha.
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
        self.alpha_user = self._make_user("alpha_client")
        self.beta_user = self._make_user("beta_client")
        self.outsider = User.objects.create_user(username="outsider", password=self.PASSWORD)

        self.alpha = self._make_company(1, self.alpha_user, "Alpha Offer Co")
        self.beta = self._make_company(2, self.beta_user, "Beta Offer Co")

        self.candidate = Candidate.objects.create(
            first_name="Synthetic", last_name="Candidate", email="candidate@example.test",
            phone_number="9800000000", skills="synthetic",
        )
        self.offer = CandidateJob.objects.create(
            company=self.alpha, candidate=self.candidate, job_title="Synthetic Analyst",
        )

    def _make_user(self, username):
        user = User.objects.create_user(username=username, password=self.PASSWORD)
        user.groups.add(self.group)
        return user

    def _make_company(self, auto_id, user, name):
        company = Company.objects.create(
            auto_id=auto_id, creator=user, updator=user, name=name,
            contact_person="Admin", address="Kathmandu", country=self.country, state=self.state,
            city="Kathmandu", postal_code="44600", email=f"company{auto_id}@example.test",
            phone="9800000000",
        )
        CompanyAccess.objects.create(
            user=user, company=company, group=self.group, is_accepted=True, is_default=True,
        )
        return company

    def _login_as(self, username, company):
        self.client.login(username=username, password=self.PASSWORD)
        session = self.client.session
        session["current_company"] = str(company.pk)
        session.save()

    def _delete_url(self):
        return reverse("job:delete_candidate_job", kwargs={"pk": str(self.offer.pk)})

    def test_other_company_client_cannot_delete_offer(self):
        self._login_as("beta_client", self.beta)
        response = self.client.post(self._delete_url())
        self.assertEqual(response.status_code, 404)
        self.offer.refresh_from_db()
        self.assertFalse(self.offer.is_deleted)
        self.assertEqual(self.offer.job_title, "Synthetic Analyst")

    def test_owner_company_client_can_delete_offer(self):
        self._login_as("alpha_client", self.alpha)
        response = self.client.post(self._delete_url())
        self.assertEqual(response.status_code, 200)
        self.offer.refresh_from_db()
        self.assertTrue(self.offer.is_deleted)
        self.assertTrue(self.offer.job_title.startswith("Synthetic Analyst_deleted_"))

    def test_delete_offer_refuses_get(self):
        self._login_as("alpha_client", self.alpha)
        response = self.client.get(self._delete_url())
        self.assertEqual(response.status_code, 405)
        self.offer.refresh_from_db()
        self.assertFalse(self.offer.is_deleted)

    def test_delete_offer_without_csrf_token_is_refused(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.login(username="alpha_client", password=self.PASSWORD)
        session = csrf_client.session
        session["current_company"] = str(self.alpha.pk)
        session.save()
        response = csrf_client.post(self._delete_url())
        self.assertEqual(response.status_code, 403)
        self.offer.refresh_from_db()
        self.assertFalse(self.offer.is_deleted)

    def test_user_without_client_group_cannot_delete_offer(self):
        self.client.login(username="outsider", password=self.PASSWORD)
        response = self.client.post(self._delete_url())
        self.assertEqual(response.status_code, 302)
        self.offer.refresh_from_db()
        self.assertFalse(self.offer.is_deleted)
