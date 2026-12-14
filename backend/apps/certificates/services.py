import io
import uuid

from django.utils import timezone

from .models import Certificate


def issue_certificate(enrollment) -> Certificate:
    existing = Certificate.objects.filter(student=enrollment.student, course=enrollment.course).first()
    if existing:
        return existing
    while True:
        cid = "RL-" + uuid.uuid4().hex[:10].upper()
        if not Certificate.objects.filter(certificate_id=cid).exists():
            break
    cert = Certificate.objects.create(certificate_id=cid, student=enrollment.student, course=enrollment.course)
    from apps.community.services import notify

    notify(enrollment.student, "CERTIFICATE", "Certificate earned", f"Your certificate for {enrollment.course.title} is ready.", "/student/certificates/")
    return cert


def render_pdf(cert: Certificate) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfgen import canvas

    from apps.system.services import get_setting

    buf = io.BytesIO()
    w, h = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(w, h))
    c.setStrokeColor(colors.HexColor("#0f766e"))
    c.setLineWidth(6)
    c.rect(24, 24, w - 48, h - 48)
    c.setLineWidth(1)
    c.rect(36, 36, w - 72, h - 72)
    c.setFillColor(colors.HexColor("#0f766e"))
    c.setFont("Helvetica-Bold", 22)
    c.drawCentredString(w / 2, h - 90, str(get_setting("institution_name")).upper())
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 34)
    c.drawCentredString(w / 2, h - 150, "Certificate of Completion")
    c.setFont("Helvetica", 14)
    c.drawCentredString(w / 2, h - 195, "This certifies that")
    c.setFont("Helvetica-Bold", 30)
    c.drawCentredString(w / 2, h - 240, cert.student.full_name)
    c.setFont("Helvetica", 14)
    c.drawCentredString(w / 2, h - 280, "has successfully completed the course")
    c.setFont("Helvetica-Bold", 22)
    c.drawCentredString(w / 2, h - 315, cert.course.title)
    c.setFont("Helvetica", 12)
    c.drawCentredString(w / 2, h - 350, f"Completion date: {timezone.localtime(cert.issued_at):%d %B %Y}")
    c.line(80, 110, 280, 110)
    c.drawString(80, 94, str(get_setting("certificate_authority")))
    c.setFont("Helvetica", 10)
    c.drawRightString(w - 80, 110, f"Certificate ID: {cert.certificate_id}")
    c.drawRightString(w - 80, 94, "Verify at: /verify-certificate/" + cert.certificate_id + "/")
    c.showPage()
    c.save()
    return buf.getvalue()
