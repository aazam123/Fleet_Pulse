import frappe


def allow_settlement_voucher_cancellation(doc, method=None):
	"""Accounts may cancel a linked voucher before cancelling its settlement."""
	if frappe.db.exists("Driver Settlement", {"journal_entry": doc.name, "docstatus": 1}):
		doc.ignore_linked_doctypes = tuple(set(tuple(doc.get("ignore_linked_doctypes") or ()) + ("Driver Settlement",)))
