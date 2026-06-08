"""Stage 4: Brevo email sender."""

from __future__ import annotations

import os
import sys
import time
from datetime import datetime, timezone
from importlib import import_module
from pathlib import Path
from typing import Any, Dict, List

from models import Contact
from utils import load_dotenv_file, post_json

load_dotenv = None


BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


def _configure_console() -> None:
	for stream in (sys.stdout, sys.stderr):
		try:
			stream.reconfigure(encoding="utf-8")
		except Exception:
			pass


def _load_dotenv() -> None:
	global load_dotenv

	if load_dotenv is not None:
		load_dotenv(dotenv_path=Path(__file__).with_name(".env"))
		return

	try:
		dotenv_module = import_module("dotenv")
	except ImportError:
		load_dotenv_file(Path(__file__).with_name(".env"))
		return

	load_dotenv = getattr(dotenv_module, "load_dotenv", None)
	if load_dotenv is not None:
		load_dotenv(dotenv_path=Path(__file__).with_name(".env"))
	else:
		load_dotenv_file(Path(__file__).with_name(".env"))


def _timestamp() -> str:
	return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _first_name(full_name: str) -> str:
	parts = (full_name or "").strip().split()
	return parts[0] if parts else "there"


def build_email_body(first_name: str, company: str) -> str:
	return (
		"<html><head></head><body>"
		f"<p>Hi {first_name},</p>"
		f"<p>I'm Shivprasad Mahind, a final-year Computer Engineering undergrad "
		f"at PCCOE Pune with a published ML research paper and hands-on experience "
		f"building production AI systems.</p>"
		f"<p>I'm currently looking for internship opportunities in SDE, AI/ML, or "
		f"Backend Engineering, and {company} caught my attention as a company doing "
		f"interesting work in this space.</p>"
		"<p>A few things I've built recently:</p>"
		"<ul>"
		"<li>A multi-task deep learning framework for medical image classification "
		"(published research)</li>"
		"<li>An end-to-end RAG pipeline handling 2,000+ PDFs with sub-1s latency</li>"
		"<li>A Hinglish-first AI accounting assistant for Indian SMBs using "
		"Sarvam AI</li>"
		"</ul>"
		"<p>If there's an open internship role or someone I should speak with, "
		"I'd love the chance to connect.</p>"
		"<p>GitHub: github.com/shivprasad08<br>"
		"Portfolio: shivprasadportfolio.vercel.app</p>"
		"<p>Best regards,<br>"
		"Shivprasad Mahind<br>"
		"shivprasad.mahind@gmail.com<br>"
		"+91 8669820262</p>"
		"</body></html>"
	)


def _build_payload(contact: Contact, sender_name: str, sender_email: str) -> Dict[str, Any]:
	return {
		"sender": {
			"name": sender_name,
			"email": sender_email,
		},
		"to": [
			{
				"email": contact.email,
				"name": contact.name,
			}
		],
		"subject": f"Internship Inquiry — Shivprasad Mahind (CS Undergrad, PCCOE)",
		"htmlContent": build_email_body(_first_name(contact.name), contact.company),
	}


def _post_email(api_key: str, payload: Dict[str, Any]) -> Any:
	headers = {
		"accept": "application/json",
		"api-key": api_key,
		"content-type": "application/json",
	}
	return post_json(BREVO_API_URL, headers=headers, payload=payload, timeout=30)


def send_outreach(contacts: List[Contact]) -> dict:
	"""
	Sends personalized email to each contact.
	Returns summary: {"sent": n, "failed": n, "errors": [...]}
	"""

	try:
		print("──────────────────────────────────────────────────")
		print("  STAGE 4 OF 4 — Sending Outreach (Brevo)")
		print("──────────────────────────────────────────────────")
		stage_start = time.time()
		_configure_console()
		_load_dotenv()

		api_key = os.getenv("BREVO_API_KEY", "").strip()
		sender_email = os.getenv("BREVO_SENDER_EMAIL", "").strip()
		sender_name = os.getenv("BREVO_SENDER_NAME", "Vocallabs").strip() or "Vocallabs"

		if not api_key:
			raise RuntimeError("Missing BREVO_API_KEY in environment")

		if not sender_email:
			raise RuntimeError("Missing BREVO_SENDER_EMAIL in environment")

		sent = 0
		failed = 0
		errors: List[str] = []

		for contact in contacts:
			try:
				print(f"[{_timestamp()}] Sending to {contact.email} ({contact.company})")
				payload = _build_payload(contact, sender_name, sender_email)

				attempts = 0
				while True:
					response = _post_email(api_key, payload)

					if response.status_code == 429:
						if attempts >= 1:
							raise RuntimeError(f"Brevo rate limit persisted for {contact.email}")
						time.sleep(2 ** attempts)
						attempts += 1
						continue

					if response.status_code == 401:
						raise RuntimeError("Brevo API authentication failed: invalid BREVO_API_KEY")

					if not response.ok:
						raise RuntimeError(f"Brevo send failed with HTTP {response.status_code}: {response.text}")

					break

				sent += 1

			except RuntimeError:
				raise
			except Exception as exc:
				failed += 1
				error_message = f"{contact.email}: {exc}"
				errors.append(error_message)
				print(f"   ❌ {error_message}", file=sys.stderr)
			finally:
				time.sleep(1)

		print(f"✅ Sent: {sent}  |  ❌ Failed: {failed}")
		elapsed = round(time.time() - stage_start, 1)
		print(f"  ⏱  Stage 4 completed in {elapsed}s")
		return {"sent": sent, "failed": failed, "errors": errors}

	except RuntimeError:
		raise
	except Exception as exc:
		return {"sent": 0, "failed": len(contacts), "errors": [str(exc)]}


if __name__ == "__main__":
	_configure_console()

	sender_email = os.getenv("BREVO_SENDER_EMAIL", "").strip()
	test_recipient = os.getenv("BREVO_TEST_RECIPIENT_EMAIL", sender_email).strip()

	if not sender_email:
		print("❌ Set BREVO_SENDER_EMAIL in your .env before running this test block.")
		raise SystemExit(1)

	if not test_recipient:
		print("❌ Set BREVO_TEST_RECIPIENT_EMAIL or BREVO_SENDER_EMAIL before running this test block.")
		raise SystemExit(1)

	test_contact = Contact(
		name=os.getenv("BREVO_TEST_RECIPIENT_NAME", "Test Recipient").strip() or "Test Recipient",
		title="Test",
		email=test_recipient,
		company=os.getenv("BREVO_TEST_COMPANY", "Vocallabs").strip() or "Vocallabs",
		domain=os.getenv("BREVO_TEST_DOMAIN", "vocallabs.com").strip() or "vocallabs.com",
	)

	result = send_outreach([test_contact])
	print(result)
