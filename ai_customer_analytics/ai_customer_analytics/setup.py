import frappe

def create_default_customer_types():
	"""Create default customer type records"""
	default_types = [
		{"type_name": "Individual", "description": "Individual customers", "sort_order": 1},
		{"type_name": "Company", "description": "Corporate customers", "sort_order": 2},
		{"type_name": "Government", "description": "Government organizations", "sort_order": 3},
		{"type_name": "Non-Profit", "description": "Non-profit organizations", "sort_order": 4},
		{"type_name": "Retail", "description": "Retail customers", "sort_order": 5},
		{"type_name": "Wholesale", "description": "Wholesale customers", "sort_order": 6},
	]
	
	for customer_type in default_types:
		if not frappe.db.exists("Customer Type", customer_type["type_name"]):
			doc = frappe.new_doc("Customer Type")
			doc.update(customer_type)
			doc.insert()
			frappe.db.commit()
			print(f"Created Customer Type: {customer_type['type_name']}")
		else:
			print(f"Customer Type already exists: {customer_type['type_name']}")