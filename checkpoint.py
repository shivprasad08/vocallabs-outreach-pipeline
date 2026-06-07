"""Safety checkpoint before sending outreach emails."""

from __future__ import annotations

from typing import List

from models import Contact


def confirm_send(contacts: List[Contact]) -> bool:
	"""
	Prints a summary of all contacts about to be emailed.
	Returns True if user confirms, False if user cancels.
	"""

	print("=" * 60)
	print("📋 OUTREACH SUMMARY — Ready to send")
	print("=" * 60)

	for index, contact in enumerate(contacts, start=1):
		print(f" {index}. {contact.name} | {contact.title} | {contact.company} | {contact.email}")

	print("=" * 60)
	print(f"Total: {len(contacts)} contacts")
	print("⚠️  Emails will be sent immediately after confirmation.")

	answer = input(f"Send to {len(contacts)} contacts? (y/n): ").strip().lower()
	if answer != "y":
		print("Aborted. No emails sent.")
		return False

	return True
