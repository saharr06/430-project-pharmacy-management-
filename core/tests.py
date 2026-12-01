from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import Medication


class MedicationTests(TestCase):
    def setUp(self):
        self.med = Medication.objects.create(name="Paracetamol", quantity=3, minimum_quantity=5, price=Decimal("2.50"), expiry_date=timezone.localdate() + timedelta(days=10), location="A1")

    def test_low_stock_at_threshold(self):
        self.assertTrue(self.med.is_low_stock)
        self.med.quantity = 5
        self.assertTrue(self.med.is_low_stock)
        self.med.quantity = 6
        self.assertFalse(self.med.is_low_stock)

    def test_expiry_boundaries(self):
        self.assertTrue(self.med.is_near_expiry)
        self.med.expiry_date = timezone.localdate() - timedelta(days=1)
        self.assertTrue(self.med.is_expired)
        self.assertFalse(self.med.is_near_expiry)
        self.med.expiry_date = timezone.localdate() + timedelta(days=15)
        self.assertFalse(self.med.is_near_expiry)

    def test_search(self):
        response = self.client.get(reverse("medication_list"), {"q": "para"})
        self.assertContains(response, "Paracetamol")

    def test_add_medication(self):
        next_year = timezone.localdate() + timedelta(days=365)
        response = self.client.post(reverse("medication_add"), {"name": "Ibuprofen", "quantity": 12, "minimum_quantity": 4, "price": "3.75", "expiry_date": next_year.isoformat(), "location": "B2"})
        self.assertRedirects(response, reverse("medication_list"))
        self.assertEqual(Medication.objects.count(), 2)

    def test_invalid_negative_quantity(self):
        next_year = timezone.localdate() + timedelta(days=365)
        response = self.client.post(reverse("medication_add"), {"name": "Bad", "quantity": -1, "minimum_quantity": 4, "price": "3.75", "expiry_date": next_year.isoformat(), "location": "B2"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Medication.objects.count(), 1)

    def test_missing_expiry_is_safe(self):
        self.med.expiry_date = None
        self.assertFalse(self.med.is_expired)
        self.assertFalse(self.med.is_near_expiry)
        self.assertIsNone(self.med.days_remaining)
        self.med.save()
        response = self.client.get(reverse("notifications"))
        self.assertEqual(response.status_code, 200)

    def test_dashboard_counts_threshold(self):
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Low stock")
        self.assertEqual(response.context["low_count"], 1)

    def test_cannot_add_expired_medication(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        response = self.client.post(reverse("medication_add"), {"name": "Old", "quantity": 5, "minimum_quantity": 2, "price": "1.00", "expiry_date": yesterday.isoformat(), "location": "A2"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already expired")
        self.assertEqual(Medication.objects.count(), 1)

    def test_can_add_medication_expiring_today(self):
        today = timezone.localdate()
        response = self.client.post(reverse("medication_add"), {"name": "Today", "quantity": 5, "minimum_quantity": 2, "price": "1.00", "expiry_date": today.isoformat(), "location": "A2"})
        self.assertRedirects(response, reverse("medication_list"))
        self.assertEqual(Medication.objects.count(), 2)

    def test_can_edit_expired_medication_without_changing_date(self):
        old_date = timezone.localdate() - timedelta(days=3)
        self.med.expiry_date = old_date
        self.med.save()
        response = self.client.post(reverse("medication_edit", args=[self.med.pk]), {"name": "Paracetamol", "quantity": 0, "minimum_quantity": 5, "price": "2.50", "expiry_date": old_date.isoformat(), "location": "A1"})
        self.assertRedirects(response, reverse("medication_list"))
        self.med.refresh_from_db()
        self.assertEqual(self.med.quantity, 0)

    def test_cannot_edit_date_to_the_past(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        response = self.client.post(reverse("medication_edit", args=[self.med.pk]), {"name": "Paracetamol", "quantity": 3, "minimum_quantity": 5, "price": "2.50", "expiry_date": yesterday.isoformat(), "location": "A1"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already expired")
        self.med.refresh_from_db()
        self.assertNotEqual(self.med.expiry_date, yesterday)


class AssignedFeatureTests(TestCase):
    def setUp(self):
        self.med = Medication.objects.create(name="Test medicine", quantity=5,
            minimum_quantity=5, price="2.50", location="A1")

    def test_alert_boundary_and_restock(self):
        response = self.client.get(reverse("notifications"))
        self.assertEqual(list(response.context["low"]), [self.med])
        self.assertEqual(response.context["stock_alert_count"], 1)
        self.med.quantity = 6
        self.med.save()
        response = self.client.get(reverse("notifications"))
        self.assertEqual(list(response.context["low"]), [])
        self.assertEqual(response.context["stock_alert_count"], 0)
        self.assertContains(response, "No low-stock items.")

    def test_zero_threshold_and_out_of_stock(self):
        self.med.quantity = self.med.minimum_quantity = 0
        self.med.save()
        response = self.client.get(reverse("notifications"))
        self.assertContains(response, "Out of stock")
        self.assertEqual(response.context["stock_alert_count"], 1)

    def test_edit_changes_notification(self):
        response = self.client.post(reverse("medication_edit", args=[self.med.pk]), {
            "name": self.med.name, "quantity": 10, "minimum_quantity": 4,
            "price": "2.50", "expiry_date": "", "location": " a1 "})
        self.assertRedirects(response, reverse("medication_list"))
        self.med.refresh_from_db()
        self.assertEqual(self.med.location, "A1")
        self.assertFalse(self.med.is_low_stock)
        self.assertEqual(self.client.get(reverse("dashboard")).context["low_count"], 0)

    def test_finder_search_and_empty_states(self):
        self.assertEqual(len(self.client.get(reverse("location_finder")).context["medications"]), 0)
        response = self.client.get(reverse("location_finder"), {"q": "  TEST  "})
        self.assertContains(response, 'data-location="A1"')
        self.assertEqual(list(response.context["medications"]), [self.med])
        self.assertContains(self.client.get(reverse("location_finder"), {"q": "missing"}), "No medication found")

    def test_finder_keeps_unavailable_items_identifiable(self):
        self.med.quantity = 0
        self.med.expiry_date = timezone.localdate() - timedelta(days=1)
        self.med.location = "Storage room"
        self.med.save()
        response = self.client.get(reverse("location_finder"), {"q": "Test"})
        self.assertContains(response, "Out of stock")
        self.assertContains(response, "Expired")
        self.assertContains(response, "Storage room")

    def test_medication_name_is_escaped_and_string_works(self):
        self.med.name = '<script>alert(1)</script>'
        self.med.save()
        self.assertEqual(str(self.med), self.med.name)
        response = self.client.get(reverse("location_finder"), {"q": "script"})
        self.assertNotContains(response, self.med.name)
        self.assertContains(response, '&lt;script&gt;')

class ExpandedFeaturesTests(TestCase):
    def setUp(self):
        from .models import Patient, StockEntry
        self.patient = Patient.objects.create(full_name="Demo Patient", phone="12345", date_of_birth="2000-01-01")
        self.med = Medication.objects.create(name="Demo Medicine", quantity=8, minimum_quantity=2,
            price="5.00", expiry_date=timezone.localdate() + timedelta(days=60), location="A2")
        StockEntry.objects.create(medication=self.med, quantity=8, expiry_date=self.med.expiry_date)

    def test_patient_details(self):
        self.assertContains(self.client.get(reverse("patient_detail", args=[self.patient.pk])), "Demo Patient")

    def test_sale_reduces_stock(self):
        from .models import Sale
        response = self.client.post(reverse("sale_create"), {"patient": self.patient.pk,
            "medication": self.med.pk, "quantity": 3, "pharmacist": "Demo"})
        self.assertEqual(response.status_code, 302)
        self.med.refresh_from_db()
        self.assertEqual(self.med.quantity, 5)
        self.assertEqual(Sale.objects.count(), 1)

    def test_sale_rejects_excess_quantity(self):
        response = self.client.post(reverse("sale_create"), {"medication": self.med.pk,
            "quantity": 999, "pharmacist": "Demo"})
        self.assertEqual(response.status_code, 200)
        self.med.refresh_from_db()
        self.assertEqual(self.med.quantity, 8)

    def test_queue_ticket(self):
        from .models import QueueTicket
        self.client.post(reverse("queue_take"))
        self.client.post(reverse("queue_next"))
        self.assertEqual(QueueTicket.objects.get(number=1).status, "called")

    def test_reports_export(self):
        response = self.client.get(reverse("reports"), {"format": "csv"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])


class PatientDeletionAndStockExpiryTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from .models import Patient, StockEntry
        self.manager = User.objects.create_user(username="manager_test", password="test-password")
        self.receptionist = User.objects.create_user(username="receptionist_test", password="test-password")
        self.pharmacist = User.objects.create_user(username="pharmacist_test", password="test-password")
        self.client.force_login(self.manager)
        self.today = timezone.localdate()
        self.patient = Patient.objects.create(full_name="Test Patient", phone="12345", date_of_birth="2000-01-01")
        self.med = Medication.objects.create(name="Panadol", quantity=10, minimum_quantity=2,
            price="5.00", expiry_date=self.today + timedelta(days=7), location="A1")
        self.old = StockEntry.objects.create(medication=self.med, quantity=10, expiry_date=self.med.expiry_date)

    def test_patient_delete_requires_confirmation_and_preserves_sales(self):
        from .models import Patient, Allergy, Sale
        Allergy.objects.create(patient=self.patient, substance="Aspirin", reaction="Rash", severity="mild")
        sale = Sale.objects.create(patient=self.patient, pharmacist="Demo")
        url = reverse("patient_delete", args=[self.patient.pk])
        self.client.force_login(self.receptionist)
        self.assertContains(self.client.get(reverse("patients")), url)
        self.assertContains(self.client.get(url), "Confirm delete")
        self.assertTrue(Patient.objects.filter(pk=self.patient.pk).exists())
        self.assertRedirects(self.client.post(url), reverse("patients"))
        self.assertFalse(Patient.objects.filter(pk=self.patient.pk).exists())
        self.assertFalse(Allergy.objects.exists())
        sale.refresh_from_db()
        self.assertIsNone(sale.patient_id)

    def test_pharmacist_cannot_delete_patient(self):
        from .models import Patient
        self.client.force_login(self.pharmacist)
        self.assertEqual(self.client.post(reverse("patient_delete", args=[self.patient.pk])).status_code, 403)
        self.assertTrue(Patient.objects.filter(pk=self.patient.pk).exists())

    def test_restock_preserves_old_expiry_and_shows_both_statuses(self):
        url = reverse("medication_add_stock", args=[self.med.pk])
        self.assertRedirects(self.client.post(url, {"quantity": 30, "expiry_date": self.today + timedelta(days=90)}),
                             reverse("medication_detail", args=[self.med.pk]))
        self.old.refresh_from_db()
        self.med.refresh_from_db()
        self.assertEqual(self.old.expiry_date, self.today + timedelta(days=7))
        self.assertEqual(self.med.quantity, 40)
        response = self.client.get(reverse("medication_detail", args=[self.med.pk]))
        self.assertContains(response, "Nearly Expired")
        self.assertContains(response, "Not Near Expiry")
        result = response.context["medication"]
        self.assertEqual((result.near_quantity, result.good_quantity), (10, 30))
        self.assertEqual(len(response.context["medication"].stock_rows), 2)

    def test_expired_entry_does_not_hide_new_stock_in_search(self):
        from .models import StockEntry
        self.old.expiry_date = self.today - timedelta(days=1)
        self.old.save()
        self.med.expiry_date = self.old.expiry_date
        self.med.quantity = 40
        self.med.save()
        StockEntry.objects.create(medication=self.med, quantity=30, expiry_date=self.today + timedelta(days=90))
        response = self.client.get(reverse("medication_list"), {"q": "Panadol"})
        self.assertContains(response, "Panadol")
        result = response.context["medications"][0]
        self.assertEqual((result.expired_quantity, result.available_quantity), (10, 30))

    def test_warning_period_and_all_remaining_entries(self):
        from .models import StockEntry, PharmacySetting
        setting = PharmacySetting.current()
        setting.expiry_warning_days = 3
        setting.save()
        for days in (0, 3, 4, 50):
            StockEntry.objects.create(medication=self.med, quantity=1, expiry_date=self.today + timedelta(days=days))
        self.med.quantity = 14
        self.med.save()
        response = self.client.get(reverse("medication_detail", args=[self.med.pk]))
        rows = response.context["medication"].stock_rows
        self.assertEqual(len(rows), 5)
        self.assertEqual([row["status"] for row in rows], ["near", "near", "good", "good", "good"])

    def test_sale_of_last_unit_keeps_required_expiry_date(self):
        response = self.client.post(reverse("sale_create"), {"medication": self.med.pk, "quantity": 10, "pharmacist": "Demo"})
        self.assertEqual(response.status_code, 302)
        self.med.refresh_from_db()
        self.assertEqual(self.med.quantity, 0)
        self.assertFalse(self.med.stock_entries.exists())


class PatientMinimumAgeTests(TestCase):
    def setUp(self):
        from datetime import date
        from unittest.mock import patch
        self.today = date(2026, 12, 1)
        patcher = patch("core.forms.timezone.localdate", return_value=self.today)
        patcher.start()
        self.addCleanup(patcher.stop)

    def make_form(self, dob, instance=None):
        from .forms import PatientForm
        return PatientForm(data={"full_name": "Test Patient", "phone": "12345678",
                                 "date_of_birth": dob}, instance=instance)

    def test_exactly_sixteen_is_allowed(self):
        self.assertTrue(self.make_form("2010-12-01").is_valid())

    def test_older_than_sixteen_is_allowed(self):
        self.assertTrue(self.make_form("2000-01-01").is_valid())

    def test_one_day_under_sixteen_is_rejected(self):
        form = self.make_form("2010-12-02")
        self.assertFalse(form.is_valid())
        self.assertIn("Patient must be at least 16 years old.", form.errors["date_of_birth"])

    def test_future_birth_date_is_rejected(self):
        form = self.make_form("2026-12-02")
        self.assertFalse(form.is_valid())
        self.assertIn("Date of birth cannot be in the future.", form.errors["date_of_birth"])

    def test_date_picker_uses_age_cutoff(self):
        from .forms import PatientForm
        self.assertEqual(PatientForm().fields["date_of_birth"].widget.attrs["max"], "2010-12-01")

    def test_edit_rejects_underage_birth_date(self):
        from .models import Patient
        patient = Patient.objects.create(full_name="Test Patient", phone="12345678", date_of_birth="2000-01-01")
        form = self.make_form("2015-01-01", instance=patient)
        self.assertFalse(form.is_valid())
        patient.refresh_from_db()
        self.assertEqual(patient.date_of_birth.isoformat(), "2000-01-01")

    def test_leap_day_cutoff(self):
        from datetime import date
        from .forms import latest_eligible_birth_date
        self.assertEqual(latest_eligible_birth_date(date(2116, 2, 29)), date(2100, 2, 28))
