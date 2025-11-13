# Copyright (c) 2025, TBO and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import getdate, date_diff, nowdate, flt
from typing import List, Dict


def execute(filters=None):
	"""
	Due Payment Monitor Report - Enhanced ML Payment Segment Focus
	
	Shows payment status based on due date proximity:
	- Safe: Due > 15 days away
	- Near Due: 1-15 days left
	- Overdue: Due date passed
	- Critical: Overdue > 30 days
	- At Risk: Overdue > 60 days
	"""
	columns = get_columns()
	data = get_data(filters)
	chart = get_chart_data(data)
	summary = get_report_summary(data)
	
	return columns, data, None, chart, summary


def get_columns():
	"""Define report columns with proper widths and ordering"""
	return [
		{
			"fieldname": "customer",
			"label": _("Customer ID"),
			"fieldtype": "Link",
			"options": "Customer",
			"width": 140
		},
		{
			"fieldname": "customer_name",
			"label": _("Customer Name"),
			"fieldtype": "Data",
			"width": 220
		},
		{
			"fieldname": "territory",
			"label": _("Territory"),
			"fieldtype": "Link",
			"options": "Territory",
			"width": 110
		},
		{
			"fieldname": "customer_group",
			"label": _("Group"),
			"fieldtype": "Link",
			"options": "Customer Group",
			"width": 120
		},
		{
			"fieldname": "pending_amount",
			"label": _("Pending Amount"),
			"fieldtype": "Currency",
			"width": 140
		},
		{
			"fieldname": "overdue_days",
			"label": _("Overdue Days"),
			"fieldtype": "Int",
			"width": 100
		},
		{
			"fieldname": "status",
			"label": _("Payment Status"),
			"fieldtype": "Data",
			"width": 120
		},
		{
			"fieldname": "payment_segment",
			"label": _("ML Segment"),
			"fieldtype": "Data",
			"width": 220
		}
	]


def get_data(filters=None):
	"""Fetch customer payment data with status and ML segments"""
	
	# Build filter conditions
	conditions = ["si.docstatus = 1", "si.outstanding_amount > 0"]
	values = []
	
	# Due date range filter
	if filters:
		if filters.get("from_date"):
			conditions.append("si.due_date >= %s")
			values.append(filters["from_date"])
		
		if filters.get("to_date"):
			conditions.append("si.due_date <= %s")
			values.append(filters["to_date"])
		
		if filters.get("customer"):
			conditions.append("si.customer = %s")
			values.append(filters["customer"])
		
		if filters.get("territory"):
			conditions.append("c.territory = %s")
			values.append(filters["territory"])
		
		if filters.get("customer_group"):
			conditions.append("c.customer_group = %s")
			values.append(filters["customer_group"])
	
	where_clause = " AND ".join(conditions)
	
	# Get customer aggregated data
	query = f"""
		SELECT
			si.customer,
			c.customer_name,
			c.customer_group,
			c.territory,
			SUM(si.outstanding_amount) AS pending_amount,
			MIN(si.due_date) AS earliest_due_date,
			MAX(si.due_date) AS latest_due_date,
			COUNT(DISTINCT si.name) AS invoice_count
		FROM `tabSales Invoice` si
		INNER JOIN `tabCustomer` c ON c.name = si.customer
		WHERE {where_clause}
		GROUP BY si.customer, c.customer_name, c.customer_group, c.territory
		ORDER BY 
			CASE 
				WHEN DATEDIFF(CURDATE(), MIN(si.due_date)) >= 90 THEN 1
				WHEN DATEDIFF(CURDATE(), MIN(si.due_date)) >= 60 THEN 2
				WHEN DATEDIFF(CURDATE(), MIN(si.due_date)) > 30 THEN 3
				WHEN DATEDIFF(CURDATE(), MIN(si.due_date)) > 0 THEN 4
				WHEN DATEDIFF(CURDATE(), MIN(si.due_date)) >= -15 THEN 5
				ELSE 6
			END,
			SUM(si.outstanding_amount) DESC
	"""
	
	customers = frappe.db.sql(query, tuple(values), as_dict=True)
	
	# Check ML availability
	try:
		from ai_customer_analytics.api.model_api import predict_customer_segment
		ml_available = True
	except ImportError:
		frappe.logger().warning("ML model not available")
		ml_available = False
	
	# Process each customer
	result = []
	for customer in customers:
		row = process_customer_payment(customer, ml_available)
		
		# Apply post-fetch filters
		if filters:
			# Filter by status
			if filters.get("status") and row.get("status") != filters["status"]:
				continue
			
			# Filter by payment segment
			if filters.get("payment_segment") and row.get("payment_segment") != filters["payment_segment"]:
				continue
		
		result.append(row)
	
	return result


def process_customer_payment(customer: Dict, ml_available: bool) -> Dict:
	"""Process customer payment data and calculate status"""
	
	# Calculate days until/past due
	today = getdate(nowdate())
	earliest_due = getdate(customer["earliest_due_date"])
	days_diff = date_diff(today, earliest_due)
	
	# Determine status based on due date proximity
	status = determine_payment_status(days_diff)
	
	# Calculate overdue days (0 if not overdue)
	overdue_days = max(days_diff, 0)
	
	# Get ML payment segment prediction
	payment_segment = "Unknown"
	if ml_available:
		try:
			from ai_customer_analytics.api.model_api import predict_customer_segment
			
			segment_result = predict_customer_segment(customer["customer"])
			if segment_result and not segment_result.get("error"):
				payment_segment = segment_result.get("segment", "Unknown")
		except Exception as e:
			frappe.logger().warning(f"Segment prediction failed for {customer['customer']}: {str(e)}")
	
	# Return row in exact column order
	return {
		"customer": customer["customer"],
		"customer_name": customer["customer_name"],
		"territory": customer.get("territory", ""),
		"customer_group": customer.get("customer_group", ""),
		"pending_amount": flt(customer["pending_amount"]),
		"overdue_days": overdue_days,
		"status": status,
		"payment_segment": payment_segment
	}


def determine_payment_status(days_diff: int) -> str:
	"""
	Determine payment status based on days until/past due
	
	Args:
		days_diff: Negative if due in future, Positive if overdue
	
	Returns:
		Status string (formatted in JS)
	"""
	if days_diff >= 90:
		return "At Risk"
	elif days_diff >= 60:
		return "At Risk"
	elif days_diff > 30:
		return "Critical"
	elif days_diff > 0:
		return "Overdue"
	elif days_diff >= -15:
		return "Near Due"
	else:
		return "Safe"


def get_chart_data(data: List[Dict]) -> Dict:
	"""Generate chart data for status distribution"""
	
	if not data:
		return None
	
	# Count customers by status
	status_counts = {}
	for row in data:
		status = row.get("status", "Unknown")
		status_counts[status] = status_counts.get(status, 0) + 1
	
	# Sort by severity (most critical first)
	status_order = ["At Risk", "Critical", "Overdue", "Near Due", "Safe"]
	sorted_statuses = [s for s in status_order if s in status_counts]
	
	# Color mapping
	status_colors = {
		"At Risk": "#8b0000",
		"Critical": "#dc3545",
		"Overdue": "#f56565",
		"Near Due": "#ffc107",
		"Safe": "#28a745"
	}
	
	return {
		"data": {
			"labels": sorted_statuses,
			"datasets": [{
				"name": "Customers",
				"values": [status_counts[s] for s in sorted_statuses]
			}]
		},
		"type": "bar",
		"height": 300,
		"colors": [status_colors.get(s, "#1E88E5") for s in sorted_statuses]
	}


def get_report_summary(data: List[Dict]) -> List[Dict]:
	"""Generate report summary with key metrics"""
	
	if not data:
		return []
	
	# Calculate summary metrics
	total_customers = len(data)
	total_pending = sum([flt(row.get("pending_amount", 0)) for row in data])
	
	# Count by status
	at_risk = len([r for r in data if r.get("status") == "At Risk"])
	critical = len([r for r in data if r.get("status") == "Critical"])
	overdue = len([r for r in data if r.get("status") == "Overdue"])
	near_due = len([r for r in data if r.get("status") == "Near Due"])
	safe = len([r for r in data if r.get("status") == "Safe"])
	
	# Total at risk amount
	at_risk_amount = sum([flt(r.get("pending_amount", 0)) for r in data 
						  if r.get("status") in ["At Risk", "Critical", "Overdue"]])
	
	return [
		{
			"value": total_customers,
			"label": "Total Customers",
			"indicator": "blue",
			"datatype": "Int"
		},
		{
			"value": total_pending,
			"label": "Total Pending",
			"indicator": "orange",
			"datatype": "Currency"
		},
		{
			"value": at_risk + critical + overdue,
			"label": "High Risk Count",
			"indicator": "red",
			"datatype": "Int"
		},
		{
			"value": at_risk_amount,
			"label": "High Risk Amount",
			"indicator": "red",
			"datatype": "Currency"
		},
		{
			"value": near_due,
			"label": "Near Due",
			"indicator": "yellow",
			"datatype": "Int"
		},
		{
			"value": safe,
			"label": "Safe",
			"indicator": "green",
			"datatype": "Int"
		}
	]