import frappe

SETTINGS = "Fleet Pulse Settings"


def setting(fieldname):
	"""Honor explicit zeros, including when only some Single fields have been saved."""
	settings = frappe.get_cached_doc(SETTINGS)
	value = settings.get(fieldname)
	if value in (None, ""):
		return settings.meta.get_field(fieldname).default
	return value


def get_alert_recipients():
	"""Only enabled Desk users explicitly selected or assigned the configured role."""
	users = set()
	if role := setting("alert_role"):
		users.update(frappe.get_all("Has Role", filters={"role": role, "parenttype": "User"}, pluck="parent"))
	if user := setting("alert_user"):
		users.add(user)
	if not users:
		return []
	return frappe.get_all(
		"User", filters={"name": ["in", list(users)], "enabled": 1, "user_type": "System User"}, pluck="name"
	)


def expiry_fields():
	return {
		df.fieldname: df.label
		for df in frappe.get_meta("Fleet Vehicle").fields
		if df.fieldtype == "Date" and df.fieldname.endswith("_expiry")
	}
