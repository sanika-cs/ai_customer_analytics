# Copyright (c) 2025, TBO and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, getdate, date_diff, nowdate
from typing import List, Dict, Any


def execute(filters: Dict = None) -> tuple:
	"""
	Customer 360 Performance Report - ML Predictions Focus
	
	Applies ML models to all customers and displays:
	- Payment segment predictions
	- Purchase segment predictions
	- Profitability analysis
	- Churn risk predictions
	- Key operational metrics
	"""
	columns = get_columns()
	data = get_data(filters)
	chart = get_chart_data(data)
	
	return columns, data, None, chart


def get_columns() -> List[Dict]:
	"""Define report columns"""
	return [
		{
			"fieldname": "customer",
			"label": _("Customer"),
			"fieldtype": "Link",
			"options": "Customer",
			"width": 150
		},
		{
			"fieldname": "customer_name",
			"label": _("Customer Name"),
			"fieldtype": "Data",
			"width": 180
		},
		{
			"fieldname": "customer_group",
			"label": _("Customer Group"),
			"fieldtype": "Link",
			"options": "Customer Group",
			"width": 120
		},
		{
			"fieldname": "territory",
			"label": _("Territory"),
			"fieldtype": "Link",
			"options": "Territory",
			"width": 120
		},
		{
			"fieldname": "payment_segment",
			"label": _("Payment Segment"),
			"fieldtype": "Data",
			"width": 180
		},
		{
			"fieldname": "purchase_segment",
			"label": _("Purchase Segment"),
			"fieldtype": "Data",
			"width": 180
		},
		{
			"fieldname": "profitability_segment",
			"label": _("Profitability"),
			"fieldtype": "Data",
			"width": 150
		},
		{
			"fieldname": "churn_risk_level",
			"label": _("Churn Risk Level"),
			"fieldtype": "Data",
			"width": 140
		},
		{
			"fieldname": "total_sales",
			"label": _("Total Sales"),
			"fieldtype": "Currency",
			"width": 130
		},
		{
			"fieldname": "total_invoices",
			"label": _("Total Invoices"),
			"fieldtype": "Int",
			"width": 110
		},
		{
			"fieldname": "avg_invoice_value",
			"label": _("Avg Invoice Value"),
			"fieldtype": "Currency",
			"width": 140
		},
		{
			"fieldname": "last_purchase",
			"label": _("Last Purchase"),
			"fieldtype": "Date",
			"width": 110
		},
		{
			"fieldname": "recency",
			"label": _("Recency (Days)"),
			"fieldtype": "Int",
			"width": 120
		},
		{
			"fieldname": "pending_amount",
			"label": _("Pending Amount"),
			"fieldtype": "Currency",
			"width": 140
		},
		{
			"fieldname": "overdue_invoices",
			"label": _("Overdue Invoices"),
			"fieldtype": "Int",
			"width": 130
		},
		{
			"fieldname": "overdue_days",
			"label": _("Avg Overdue Days"),
			"fieldtype": "Float",
			"width": 140,
			"precision": 1
		}
	]


def get_data(filters: Dict = None) -> List[Dict]:
	"""Fetch customers and apply ML predictions"""
	
	# Build filter conditions
	conditions = ["si.docstatus = 1"]
	values = []
	
	# Customer filter
	if filters and filters.get("customer"):
		conditions.append("c.name = %s")
		values.append(filters["customer"])
	
	# Customer Group filter
	if filters and filters.get("customer_group"):
		conditions.append("c.customer_group = %s")
		values.append(filters["customer_group"])
	
	# Territory filter
	if filters and filters.get("territory"):
		conditions.append("c.territory = %s")
		values.append(filters["territory"])
	
	where_clause = " AND ".join(conditions)
	
	# Get all customers with sales data
	query = f"""
		SELECT
			c.name as customer,
			c.customer_name,
			c.customer_group,
			c.territory,
			COUNT(DISTINCT si.name) as total_invoices,
			SUM(si.grand_total) as total_sales,
			AVG(si.grand_total) as avg_invoice_value,
			MAX(si.posting_date) as last_purchase,
			SUM(si.outstanding_amount) as pending_amount,
			SUM(CASE WHEN si.outstanding_amount > 0 AND si.due_date < CURDATE() THEN 1 ELSE 0 END) as overdue_invoices,
			ROUND(AVG(CASE WHEN si.outstanding_amount > 0 AND si.due_date < CURDATE() 
				THEN DATEDIFF(CURDATE(), si.due_date) ELSE NULL END), 1) as overdue_days
		FROM `tabCustomer` c
		INNER JOIN `tabSales Invoice` si ON si.customer = c.name
		WHERE {where_clause}
		GROUP BY c.name, c.customer_name, c.customer_group, c.territory
		ORDER BY total_sales DESC
	"""
	
	customers = frappe.db.sql(query, tuple(values), as_dict=True)
	
	# Import ML prediction functions
	try:
		from ai_customer_analytics.api.model_api import (
			predict_customer_segment,
			predict_customer_purchase_segment,
			predict_customer_risk
		)
		ml_available = True
	except ImportError:
		frappe.logger().warning("ML models not available")
		ml_available = False
	
	# Process each customer with ML predictions
	result = []
	for customer in customers:
		row = process_customer_with_ml(customer, ml_available, filters)
		
		# Apply post-fetch filters
		if filters:
			# Filter by payment segment
			if filters.get("payment_segment") and row.get("payment_segment") != filters["payment_segment"]:
				continue
			
			# Filter by purchase segment
			if filters.get("purchase_segment") and row.get("purchase_segment") != filters["purchase_segment"]:
				continue
			
			# Filter by profitability
			if filters.get("profitability_segment") and row.get("profitability_segment") != filters["profitability_segment"]:
				continue
			
			# Filter by churn risk level
			if filters.get("churn_risk_level") and row.get("churn_risk_level") != filters["churn_risk_level"]:
				continue
		
		result.append(row)
	
	return result


def process_customer_with_ml(customer: Dict, ml_available: bool, filters: Dict = None) -> Dict:
	"""Apply ML predictions to customer data"""
	
	# Calculate recency
	recency = 9999
	if customer.get("last_purchase"):
		recency = date_diff(nowdate(), customer["last_purchase"])
	
	# Initialize row
	row = {
		"customer": customer["customer"],
		"customer_name": customer["customer_name"],
		"customer_group": customer.get("customer_group", ""),
		"territory": customer.get("territory", ""),
		"total_sales": flt(customer.get("total_sales", 0)),
		"total_invoices": int(customer.get("total_invoices", 0)),
		"avg_invoice_value": flt(customer.get("avg_invoice_value", 0)),
		"last_purchase": customer.get("last_purchase"),
		"recency": recency,
		"pending_amount": flt(customer.get("pending_amount", 0)),
		"overdue_invoices": int(customer.get("overdue_invoices", 0)),
		"overdue_days": flt(customer.get("overdue_days", 0), 1),
		"payment_segment": "Unknown",
		"purchase_segment": "Unknown",
		"profitability_segment": "Unknown",
		"churn_risk_level": "Unknown"
	}
	
	if not ml_available:
		return row
	
	# Apply ML predictions
	try:
		from ai_customer_analytics.api.model_api import (
			predict_customer_segment,
			predict_customer_purchase_segment,
			predict_customer_risk
		)
		
		# Payment segment prediction
		try:
			payment_result = predict_customer_segment(customer["customer"])
			if payment_result and not payment_result.get("error"):
				row["payment_segment"] = payment_result.get("segment", "Unknown")
		except Exception as e:
			frappe.logger().warning(f"Payment segment failed for {customer['customer']}: {str(e)}")
		
		# Purchase segment prediction
		try:
			purchase_result = predict_customer_purchase_segment(customer["customer"])
			if purchase_result and not purchase_result.get("error"):
				row["purchase_segment"] = purchase_result.get("segment", "Unknown")
		except Exception as e:
			frappe.logger().warning(f"Purchase segment failed for {customer['customer']}: {str(e)}")
		
		# Risk prediction
		try:
			risk_result = predict_customer_risk(customer["customer"])
			if risk_result and not risk_result.get("error"):
				row["churn_risk_level"] = risk_result.get("risk_level", "Unknown")
		except Exception as e:
			frappe.logger().warning(f"Risk prediction failed for {customer['customer']}: {str(e)}")
	
	except Exception as e:
		frappe.logger().warning(f"ML prediction error for {customer['customer']}: {str(e)}")
	
	# Calculate profitability segment directly (don't rely on AI Customer Analytics)
	try:
		row["profitability_segment"] = calculate_profitability_segment(customer["customer"])
	except Exception as e:
		frappe.logger().warning(f"Profitability calculation failed for {customer['customer']}: {str(e)}")
		row["profitability_segment"] = "Unknown"
	
	return row


def calculate_profitability_segment(customer: str) -> str:
	"""Calculate profitability segment based on profit and payment behavior"""
	try:
		# Get invoice data
		invoice_data = frappe.db.sql("""
			SELECT 
				SUM(net_total) AS net_revenue,
				SUM(outstanding_amount) AS outstanding,
				SUM(grand_total) AS total_amount,
				COUNT(*) AS invoice_count
			FROM `tabSales Invoice`
			WHERE customer = %s AND docstatus = 1
		""", (customer,), as_dict=True)
		
		if not invoice_data or not invoice_data[0] or not invoice_data[0].net_revenue:
			# No invoice data - cannot determine profitability
			return "Unknown"
		
		net_revenue = flt(invoice_data[0].net_revenue or 0)
		outstanding = flt(invoice_data[0].outstanding or 0)
		total_amount = flt(invoice_data[0].total_amount or 0)
		
		if net_revenue <= 0:
			return "Unknown"
		
		# Try to get COGS - if fails or returns 0, we'll use simplified logic
		cogs = 0
		try:
			cogs_data = frappe.db.sql("""
				SELECT SUM(ABS(sle.stock_value_difference)) AS total_cogs
				FROM `tabStock Ledger Entry` sle
				INNER JOIN `tabSales Invoice` si ON sle.voucher_no = si.name
				WHERE si.customer = %s 
					AND si.docstatus = 1
					AND sle.voucher_type = 'Sales Invoice'
			""", (customer,), as_dict=True)
			
			if cogs_data and cogs_data[0] and cogs_data[0].total_cogs:
				cogs = flt(cogs_data[0].total_cogs)
		except Exception as cogs_error:
			frappe.logger().warning(f"COGS calculation failed for {customer}: {str(cogs_error)}")
			cogs = 0
		
		# Calculate profit (if COGS unavailable, use net_revenue as proxy)
		gross_profit = net_revenue - cogs
		
		# Calculate overdue metrics
		overdue_data = frappe.db.sql("""
			SELECT
				AVG(DATEDIFF(CURDATE(), due_date)) AS avg_overdue_days,
				COUNT(*) AS overdue_count
			FROM `tabSales Invoice`
			WHERE customer = %s
				AND docstatus = 1
				AND outstanding_amount > 0
				AND due_date < CURDATE()
		""", (customer,), as_dict=True)
		
		overdue_days = flt(overdue_data[0].avg_overdue_days if overdue_data and overdue_data[0].avg_overdue_days else 0)
		overdue_count = int(overdue_data[0].overdue_count if overdue_data and overdue_data[0].overdue_count else 0)
		
		# Calculate overdue penalty (0.2% per day)
		overdue_penalty = 0
		if overdue_days > 0 and outstanding > 0:
			overdue_penalty = outstanding * overdue_days * 0.002
		
		# Final profit
		final_profit = gross_profit - overdue_penalty
		
		# Calculate outstanding ratio
		outstanding_ratio = 0
		if total_amount > 0:
			outstanding_ratio = (outstanding / total_amount) * 100
		
		# Determine segment based on profit and payment behavior
		if final_profit > 0 and overdue_days < 15:
			return "Profitable"
		elif final_profit > 0 and overdue_days >= 15:
			return "Profitable but Risky"
		elif overdue_days > 30 or outstanding_ratio > 50:
			return "High Risk"
		elif final_profit <= 0:
			return "Non-Profitable"
		elif overdue_count == 0 and outstanding_ratio < 30:
			return "Profitable"  # Good payment behavior
		else:
			return "Standard"
	
	except Exception as e:
		frappe.log_error(
			message=f"Profitability error for {customer}: {str(e)}\n{frappe.get_traceback()}",
			title="Report Profitability Error"
		)
		return "Unknown"


def calculate_overdue_penalty(customer: str) -> float:
	"""Calculate overdue penalty based on unpaid overdue invoices"""
	try:
		penalty_rate_per_day = 0.002  # 0.2% per day

		# Fetch overdue days and pending amount in one query
		result = frappe.db.sql("""
			SELECT
				ROUND(AVG(DATEDIFF(CURDATE(), si.due_date)), 2) AS avg_overdue_days,
				SUM(si.outstanding_amount) AS total_pending
			FROM `tabSales Invoice` si
			WHERE si.customer = %s
				AND si.docstatus = 1
				AND si.outstanding_amount > 0
				AND si.due_date < CURDATE()
		""", (customer,), as_dict=True)

		overdue_days = flt(result[0].avg_overdue_days) if result and result[0].avg_overdue_days else 0
		pending_amount = flt(result[0].total_pending) if result and result[0].total_pending else 0

		# If no overdue or pending → no penalty
		if overdue_days <= 0 or pending_amount <= 0:
			return 0.0

		# Penalty calculation
		penalty = pending_amount * overdue_days * penalty_rate_per_day
		return round(penalty, 2)

	except Exception as e:
		frappe.log_error(
			message=f"Penalty calculation error for {customer}: {str(e)}",
			title="Penalty Calculation Error"
		)
		return 0.0


def get_chart_data(data: List[Dict]) -> Dict:
	"""Generate chart data for visualization"""
	
	if not data:
		return None
	
	# Count by payment segment
	payment_segments = {}
	for row in data:
		segment = row.get("payment_segment", "Unknown")
		payment_segments[segment] = payment_segments.get(segment, 0) + 1
	
	# Count by purchase segment
	purchase_segments = {}
	for row in data:
		segment = row.get("purchase_segment", "Unknown")
		purchase_segments[segment] = purchase_segments.get(segment, 0) + 1
	
	# Count by profitability
	profitability_segments = {}
	for row in data:
		segment = row.get("profitability_segment", "Unknown")
		profitability_segments[segment] = profitability_segments.get(segment, 0) + 1
	
	# Count by churn risk level
	churn_levels = {}
	for row in data:
		level = row.get("churn_risk_level", "Unknown")
		churn_levels[level] = churn_levels.get(level, 0) + 1
	
	# Build chart configuration
	chart = {
		"data": {
			"labels": [],
			"datasets": []
		},
		"type": "bar",
		"colors": ["#7CD6FD", "#743ee2", "#5e64ff", "#f56565", "#38bdf8"]
	}
	
	# Combine all charts data (we'll use multiple charts in JS)
	return {
		"payment_segments": payment_segments,
		"purchase_segments": purchase_segments,
		"profitability_segments": profitability_segments,
		"churn_levels": churn_levels
	}

