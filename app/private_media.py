from pathlib import PurePosixPath
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.core.files.storage import Storage, default_storage
from django.db.models import Q
from django.http import FileResponse, Http404
from django.urls import reverse
from django.views.decorators.http import require_safe
from vercel.blob import BlobNotFoundError, sync as blob

from .models import Appointment, Doctor, HealthRecord, Patient


IMAGE_TYPES = {
    ".bmp": "image/bmp",
    ".gif": "image/gif",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


class PrivateBlobStorage(Storage):
    def get_available_name(self, name, max_length=None):
        pathname = PurePosixPath(name)
        return str(pathname.with_name(f"{uuid4().hex}{pathname.suffix.lower()}"))

    def _save(self, name, content):
        media_type = IMAGE_TYPES.get(PurePosixPath(name).suffix, "application/octet-stream")
        if hasattr(content, "seek"):
            content.seek(0)
        return blob.put_blob(name, content.read(), access="private", content_type=media_type).pathname

    def _open(self, name, mode="rb"):
        try:
            download = blob.get_blob(name, access="private")
        except BlobNotFoundError as exc:
            raise FileNotFoundError(name) from exc
        if download is None:
            raise FileNotFoundError(name)
        return ContentFile(download.body, name=name)

    def exists(self, name):
        try:
            return blob.head_blob(name) is not None
        except BlobNotFoundError:
            return False

    def delete(self, name):
        blob.delete_blob(name)

    def size(self, name):
        return blob.head_blob(name).size

    def url(self, name):
        return reverse("private-media", kwargs={"pathname": name})


@login_required
@require_safe
def private_media(request, pathname):
    if settings.STORAGES["default"]["BACKEND"] != "app.private_media.PrivateBlobStorage":
        raise Http404

    folder, _, _ = pathname.partition("/")
    patients_of_doctor = Appointment.objects.filter(doctor__user=request.user).values("patient_id")
    if folder == "ecg_images":
        allowed = HealthRecord.objects.filter(ecg_image=pathname).filter(
            Q(patient__user=request.user) | Q(patient_id__in=patients_of_doctor)
        ).exists()
    elif folder == "patient_photos":
        allowed = Patient.objects.filter(photo=pathname).filter(
            Q(user=request.user) | Q(id__in=patients_of_doctor)
        ).exists()
    elif folder == "doctor_photos":
        allowed = Doctor.objects.filter(photo=pathname).exists()
    else:
        raise Http404
    if not allowed:
        raise Http404

    try:
        file = default_storage.open(pathname, "rb")
    except FileNotFoundError as exc:
        raise Http404 from exc
    media_type = IMAGE_TYPES.get(PurePosixPath(pathname).suffix, "application/octet-stream")
    response = FileResponse(file, content_type=media_type)
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
