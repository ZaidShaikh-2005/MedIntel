"""Regression checks for the public tour, forms and signed-in views."""
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Appointment, Doctor, HealthRecord, Patient, Symptom, UserProfile


class InterfaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        patient = User.objects.create_user('sample_patient')
        doctor = User.objects.create_user('sample_doctor')
        UserProfile.objects.update_or_create(user=patient, defaults={'role':'PATIENT'})
        UserProfile.objects.update_or_create(user=doctor, defaults={'role':'DOCTOR'})
        cls.patient, _ = Patient.objects.get_or_create(user=patient)
        cls.doctor, _ = Doctor.objects.get_or_create(user=doctor)

    def test_home_is_public_and_uses_only_sample_data(self):
        response = self.client.get('/')
        self.assertTemplateUsed(response, 'app/landing.html')
        self.assertContains(response, 'View demo')
        self.assertContains(response, reverse('login'))
        self.assertNotContains(response, 'sample_patient')

    def test_signed_in_home_still_routes_by_role(self):
        for owner, route in [(self.doctor, 'doctor-dashboard'), (self.patient, 'patient-dashboard')]:
            self.client.force_login(owner.user)
            self.assertRedirects(self.client.get('/'), reverse(route))

    def test_dashboards_still_require_authentication(self):
        for view in ['patient-dashboard','doctor-dashboard','patient-symptoms','add-health-record']:
            route = reverse(view)
            self.assertRedirects(self.client.get(route),reverse('login')+'?next='+route)

    def test_authentication_pages(self):
        for route in ['login', 'select-registration', 'password_reset', 'password_reset_done', 'password_reset_complete']:
            self.assertContains(self.client.get(reverse(route)), 'MedIntel')
        for role in ['DOCTOR','PATIENT']:
            self.assertContains(self.client.get(reverse('registration'),{'role':role}), 'name="username"')
        self.assertContains(self.client.post(reverse('login'),{}),'errorlist')

    def test_patient_records(self):
        self.client.force_login(self.patient.user)
        self.assertContains(self.client.get(reverse('patient-dashboard')), 'first record')
        record = dict(heart_rate=72, temperature=36.7, oxygen_level=98, glucose_level=105,
                      systolic_bp=110, diastolic_bp=75, weight=66)
        self.assertRedirects(self.client.post(reverse('add-health-record'),record),reverse('patient-dashboard'))
        entry = HealthRecord.objects.get(patient=self.patient)
        self.assertContains(self.client.get(reverse('record-detail',args=[entry.id])), '110/75')
        self.assertContains(self.client.get(reverse('patient-dashboard')), '110/75')

    def test_symptom_selection(self):
        self.client.force_login(self.patient.user)
        symptom = Symptom.objects.create(name='Headache')
        self.assertContains(self.client.get(reverse('patient-symptoms')), 'Headache')
        self.assertRedirects(self.client.post(reverse('patient-symptoms'),{'symptoms':[symptom.id]}),reverse('patient-dashboard'))
        self.assertContains(self.client.get(reverse('patient-dashboard')), 'Headache')
        self.assertContains(self.client.get(reverse('ai-analyzer')), 'Symptom matches')

    def test_appointment_views(self):
        self.client.force_login(self.patient.user)
        self.assertContains(self.client.get(reverse('doctor-list')), 'sample_doctor')
        visit = reverse('book-appointment',args=[self.doctor.id])
        self.assertContains(self.client.get(visit), 'appointment_date')
        day = timezone.localdate()+timedelta(days=3)
        self.client.post(visit, {'appointment_date':day.isoformat(),'appointment_time':'10:30'})
        self.assertTrue(Appointment.objects.filter(doctor=self.doctor,patient=self.patient).exists())
        self.client.force_login(self.doctor.user)
        self.assertContains(self.client.get(reverse('doctor-dashboard')), 'sample_patient')
        self.assertContains(self.client.get(reverse('doctor-patient-detail',args=[self.patient.id])), 'sample_patient')

    def test_profile_pages(self):
        for owner, role in [(self.doctor,'doctor'),(self.patient,'patient')]:
            self.client.force_login(owner.user)
            for view in [role+'-profile',role+'-view-profile','passwordchange','passwordchangedone']:
                self.assertContains(self.client.get(reverse(view)), 'MedIntel')
