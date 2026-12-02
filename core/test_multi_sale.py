from datetime import timedelta
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import Medication, Patient, Allergy, Sale, StockEntry


class MultiMedicationSaleTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user(username="manager_sales", password="test-pass"))
        future = timezone.localdate() + timedelta(days=60)
        self.panadol = Medication.objects.create(name="Panadol", quantity=10, minimum_quantity=2,
            price="2.00", expiry_date=future, location="A1")
        self.ibuprofen = Medication.objects.create(name="Ibuprofen", quantity=5, minimum_quantity=1,
            price="3.50", expiry_date=future, location="A2")
        StockEntry.objects.create(medication=self.panadol, quantity=10, expiry_date=future)
        StockEntry.objects.create(medication=self.ibuprofen, quantity=5, expiry_date=future)

    def sell(self, rows, **extra):
        data = {"pharmacist": "Demo", "medication": [r[0] for r in rows], "quantity": [r[1] for r in rows]}
        data.update(extra)
        return self.client.post(reverse("sale_create"), data)

    def test_one_sale_with_two_medications(self):
        response = self.sell([(self.panadol.pk, 3), (self.ibuprofen.pk, 2)])
        self.assertEqual(response.status_code, 302)
        sale = Sale.objects.get()
        self.assertEqual(sale.lines.count(), 2)
        self.assertEqual(str(sale.total), "13.00")
        self.panadol.refresh_from_db()
        self.ibuprofen.refresh_from_db()
        self.assertEqual(self.panadol.quantity, 7)
        self.assertEqual(self.ibuprofen.quantity, 3)

    def test_receipt_lists_every_medication(self):
        self.sell([(self.panadol.pk, 1), (self.ibuprofen.pk, 1)])
        response = self.client.get(reverse("sale_receipt", args=[Sale.objects.get().pk]))
        self.assertContains(response, "Panadol")
        self.assertContains(response, "Ibuprofen")

    def test_same_medication_twice_is_combined(self):
        self.sell([(self.panadol.pk, 2), (self.panadol.pk, 3)])
        self.panadol.refresh_from_db()
        self.assertEqual(self.panadol.quantity, 5)

    def test_one_bad_line_cancels_whole_sale(self):
        response = self.sell([(self.panadol.pk, 2), (self.ibuprofen.pk, 99)])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Sale.objects.count(), 0)
        self.panadol.refresh_from_db()
        self.assertEqual(self.panadol.quantity, 10)

    def test_allergy_on_any_line_blocks_sale(self):
        patient = Patient.objects.create(full_name="Allergic", phone="1", date_of_birth="1990-01-01")
        Allergy.objects.create(patient=patient, substance="ibuprofen", reaction="rash", severity="severe")
        self.sell([(self.panadol.pk, 1), (self.ibuprofen.pk, 1)], patient=patient.pk)
        self.assertEqual(Sale.objects.count(), 0)

    def test_single_medication_still_works(self):
        response = self.client.post(reverse("sale_create"), {"medication": self.panadol.pk, "quantity": 4, "pharmacist": "Demo"})
        self.assertEqual(response.status_code, 302)
        self.panadol.refresh_from_db()
        self.assertEqual(self.panadol.quantity, 6)