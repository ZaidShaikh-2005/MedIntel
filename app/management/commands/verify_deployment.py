from contextlib import closing
from secrets import token_urlsafe
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.test import Client
from django.urls import reverse

from app.models import HealthRecord, Patient, UserProfile


class Command(BaseCommand):
    help = "Check the public page, sign-in, a synthetic record and private image storage."

    def handle(self, *args, **options):
        if settings.STORAGES["default"]["BACKEND"] != "app.private_media.PrivateBlobStorage":
            raise CommandError("Deployment verification requires private Blob storage")

        test_host = settings.ALLOWED_HOSTS[0]
        request_options = {"secure": True, "HTTP_HOST": test_host, "HTTP_ORIGIN": f"https://{test_host}"}
        browser = Client(enforce_csrf_checks=True)
        response = browser.get("/", **request_options)
        if response.status_code != 200 or b"View demo" not in response.content:
            raise CommandError("Public MedIntel homepage unavailable")
        report_bytes = (settings.BASE_DIR / "app/static/app/images/apple-touch-icon.png").read_bytes()
        with transaction.atomic():
            try:
                username = f"medintel-smoke-{uuid4().hex}"
                password = token_urlsafe(32)
                user = get_user_model().objects.create_user(username=username, password=password)
                UserProfile.objects.create(user=user, role="PATIENT")
                patient = Patient.objects.create(user=user)
                self.verify_user_flow(browser, request_options, username, password, patient, report_bytes)
            finally:
                transaction.set_rollback(True)

        self.stdout.write(self.style.SUCCESS("Verified homepage, sign-in, record creation and private Blob upload/read."))

    def verify_user_flow(self, browser, request_options, username, password, patient, report_bytes):
        login = reverse("login")
        if browser.get(login, **request_options).status_code != 200:
            raise CommandError("Login page did not load")
        csrf_token = browser.cookies["csrftoken"].value
        response = browser.post(login, {
            "username": username, "password": password, "csrfmiddlewaretoken": csrf_token,
        }, **request_options)
        dashboard = browser.get(reverse("patient-dashboard"), **request_options)
        if response.status_code != 302 or dashboard.status_code != 200:
            raise CommandError("Test account could not sign in or reach the patient dashboard")

        upload = browser.post(reverse("add-health-record"), {
            "csrfmiddlewaretoken": browser.cookies["csrftoken"].value,
            "heart_rate": 70, "temperature": 36.5, "glucose_level": 100, "oxygen_level": 98,
            "systolic_bp": 120, "diastolic_bp": 80, "weight": 70,
            "ecg_image": SimpleUploadedFile("synthetic-report.png", report_bytes, content_type="image/png"),
        }, **request_options)
        if upload.status_code != 302:
            raise CommandError("Synthetic health report could not be submitted")

        record = HealthRecord.objects.get(patient=patient)
        try:
            report_url = record.ecg_image.url
            with closing(browser.get(report_url, **request_options)) as report:
                if report.status_code != 200 or b"".join(report.streaming_content) != report_bytes:
                    raise CommandError("Authorized report read returned unexpected content")
            if Client().get(report_url, **request_options).status_code != 302:
                raise CommandError("The private report route did not require authentication")
        finally:
            record.ecg_image.delete(save=False)
