# Copyright (c) 2025, TBO and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt, getdate, date_diff, nowdate
import pickle
import numpy as np
import os
import json
from typing import Dict, Optional


class CustomerPaymentAnalytics(Document):
	"""
	Customer Payment Analytics DocType - ML-Powered Customer Analysis
	
	Features:
	- Automatic payment metrics calculation from Sales Invoices
	- ML-based customer segmentation (4 segments)
	- ML-based risk scoring with probability
	- Behavioral insights and recommended actions
	- Real-time risk metrics monitoring
	"""
	
	def validate(self):
		"""Validate before saving"""
		if not self.customer:
			frappe.throw("Customer is required")
		
		if not frappe.db.exists("Customer", self.customer):
			frappe.throw(f"Customer {self.customer} does not exist")
	
	def before_save(self):
		"""Actions before saving the document"""
		if self.customer and not self.customer_name:
			self.fetch_customer_details()
	
	def on_submit(self):
		"""Calculate all analytics when document is submitted"""
		try:
			self.calculate_payment_metrics()
			self.calculate_risk_metrics()
			self.predict_segment()
			self.predict_risk_score()
			self.set_behaviour_and_recommendations()
			self.db_update()
			
			frappe.logger().info(
				f"Analytics submitted for {self.customer}"
			)
			
		except Exception as e:
			frappe.log_error(
				message=f"Error in on_submit for {self.customer}: {str(e)}",
				title="Customer Payment Analytics Error"
			)
			frappe.throw(
				f"Error calculating analytics: {str(e)}\n"
				f"Please check Error Log for details."
			)
	
	def fetch_customer_details(self):
		"""Fetch and populate customer details"""
		if not self.customer:
			return
		
		try:
			customer_doc = frappe.get_doc("Customer", self.customer)
			self.customer_name = customer_doc.customer_name
			self.territory = customer_doc.territory
			self.customer_group = customer_doc.customer_group
		except Exception as e:
			frappe.log_error(
				message=f"Error fetching customer details: {str(e)}",
				title="Customer Details Error"
			)
	
	def calculate_payment_metrics(self):
		"""Calculate payment metrics from Sales Invoices"""
		try:
			invoices = frappe.get_all(
				"Sales Invoice",
				filters={
					"customer": self.customer,
					"docstatus": 1
				},
				fields=[
					"name", "grand_total", "outstanding_amount",
					"paid_amount", "posting_date", "due_date",
					"net_total", "total", "discount_amount"
				]
			)
			
			if not invoices:
				frappe.msgprint(
					f"No invoices found for {self.customer}",
					indicator="orange", alert=True
				)
			
			total_invoice = 0
			total_paid = 0
			total_pending = 0
			total_net_revenue = 0
			total_discount = 0
			
			for inv in invoices:
				total_invoice += flt(inv.grand_total)
				total_pending += flt(inv.outstanding_amount)
				total_paid += flt(inv.grand_total) - flt(inv.outstanding_amount)
				total_net_revenue += flt(inv.net_total)
				total_discount += flt(inv.discount_amount)
			
			self.total_invoice_amount = total_invoice
			self.total_paid_amount = total_paid
			self.total_pending_amount = total_pending
			self.net_revenue = total_net_revenue
			self.total_discount_given = total_discount
			
			if total_invoice > 0:
				self.paid_ratio = (total_paid / total_invoice) * 100
				self.pending_ratio = (total_pending / total_invoice) * 100
			else:
				self.paid_ratio = 0
				self.pending_ratio = 0
			
			# Calculate profitability metrics
			self.calculate_profitability_metrics()
			
		except Exception as e:
			frappe.log_error(
				message=f"Payment metrics error: {str(e)}",
				title="Payment Metrics Error"
			)
			raise
	
	def calculate_profitability_metrics(self):
		"""Calculate COGS, Gross Profit, and Final Profit with penalties"""
		try:
			# Calculate COGS from Sales Invoice Items
			cogs_query = """
			SELECT SUM(ABS(sle.stock_value_difference)) AS total_cogs
			FROM `tabStock Ledger Entry` sle
			LEFT JOIN `tabSales Invoice` si 
				ON sle.voucher_no = si.name
			LEFT JOIN `tabDelivery Note` dn
				ON sle.voucher_no = dn.name
			WHERE (si.customer = %s OR dn.customer = %s)
			AND sle.voucher_type IN ('Sales Invoice', 'Delivery Note', 'Stock Entry')
		"""
			cogs_result = frappe.db.sql(cogs_query, (self.customer, self.customer), as_dict=True)
			self.cogs = flt(cogs_result[0].total_cogs if cogs_result else 0)
			
			# Gross Profit = Net Revenue - COGS
			self.gross_profit = flt(self.net_revenue - self.cogs)
			
			
			
			# Calculate overdue penalty
			self.overdue_penalty = self._calculate_overdue_penalty()
			
			# Final Profit = Gross Profit - Overdue Penalty
			self.final_profit = flt(self.gross_profit - self.overdue_penalty)
			# Profit Margin %
			if self.net_revenue > 0:
				self.profit_margin_percent = flt((self.final_profit / self.net_revenue) * 100, 2)
			else:
				self.profit_margin_percent = 0
			# Determine profitability segment
			self.determine_profitability_segment()
			
		except Exception as e:
			frappe.log_error(
				message=f"Profitability metrics error: {str(e)}",
				title="Profitability Metrics Error"
			)
			self.cogs = 0
			self.gross_profit = 0
			self.profit_margin_percent = 0
			self.overdue_penalty = 0
			self.final_profit = 0
	
	def _calculate_overdue_penalty(self) -> float:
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
			""", (self.customer,), as_dict=True)

			overdue_days = flt(result[0].avg_overdue_days) if result and result[0].avg_overdue_days else 0
			pending_amount = flt(result[0].total_pending) if result and result[0].total_pending else 0

			
			# If no overdue or pending → no penalty
			if overdue_days <= 0 or pending_amount <= 0:
				return 0.0

			# Penalty calculation
			penalty = pending_amount * overdue_days * penalty_rate_per_day
			return round(penalty, 2)

		except Exception as e:
			frappe.log_error(message=str(e), title="Penalty Calculation Error")
			return 0.0



	
	def determine_profitability_segment(self):
		"""Segment customers based on profitability and risk"""
		try:
			# Criteria:
			# 1. Profitable: Final Profit > 0, Low overdue
			# 2. Non-Profitable: Final Profit <= 0
			# 3. High Risk: High overdue penalty or critical payment issues
			result = frappe.db.sql("""
				SELECT
					ROUND(AVG(DATEDIFF(CURDATE(), si.due_date)), 2) AS avg_overdue_days
				FROM `tabSales Invoice` si
				WHERE si.customer = %s
					AND si.docstatus = 1
					AND si.outstanding_amount > 0
					AND si.due_date < CURDATE()
			""", (self.customer,), as_dict=True)

			overdue_days = flt(result[0].avg_overdue_days) if result and result[0].avg_overdue_days else 0
			
			if self.final_profit > 0 and overdue_days < 15:
				self.profitability_segment = "Profitable"
			elif self.final_profit > 0 and overdue_days >= 15:
				self.profitability_segment = "Profitable but Risky"
			elif overdue_days > 30 or self.pending_ratio > 50:
				self.profitability_segment = "High Risk"
			elif self.final_profit <= 0:
				self.profitability_segment = "Non-Profitable"
			else:
				self.profitability_segment = "Standard"
			
			# Set risk indicator
			if self.profitability_segment in ["High Risk", "Non-Profitable"]:
				self.profitability_risk_indicator = "Red"
			elif self.profitability_segment == "Profitable but Risky":
				self.profitability_risk_indicator = "Orange"
			elif self.profitability_segment == "Profitable":
				self.profitability_risk_indicator = "Green"
			else:
				self.profitability_risk_indicator = "Blue"
			
		except Exception as e:
			frappe.log_error(f"Profitability segment error: {str(e)}")
			self.profitability_segment = "Unknown"
			self.profitability_risk_indicator = "Gray"
	
	def calculate_risk_metrics(self):
		"""Calculate risk metrics from overdue invoices"""
		try:
			today = getdate(nowdate())
			
			overdue_invoices = frappe.get_all(
				"Sales Invoice",
				filters={
					"customer": self.customer,
					"docstatus": 1,
					"outstanding_amount": [">", 0],
					"due_date": ["<", today]
				},
				fields=["name", "due_date", "posting_date", "outstanding_amount"]
			)
			
			self.total_overdue_invoices = len(overdue_invoices)
			
			if overdue_invoices:
				total_days_overdue = 0
				for inv in overdue_invoices:
					days_overdue = date_diff(today, inv.due_date)
					total_days_overdue += days_overdue
				
				self.average_days_overdue = flt(
					total_days_overdue / len(overdue_invoices), 2
				)
				self.average_payment_delay_days = self._calculate_payment_delays()
			else:
				self.average_days_overdue = 0
				self.average_payment_delay_days = self._calculate_payment_delays()
			
		except Exception as e:
			frappe.log_error(
				message=f"Risk metrics error: {str(e)}",
				title="Risk Metrics Error"
			)
			raise
	
	def _calculate_payment_delays(self) -> float:
		"""Calculate average payment delay from all paid invoices"""
		try:
			paid_invoices = frappe.db.sql("""
				SELECT 
					si.name, si.due_date,
					MIN(pe.posting_date) as first_payment_date
				FROM `tabSales Invoice` si
				INNER JOIN `tabPayment Entry Reference` per
					ON si.name = per.reference_name
				INNER JOIN `tabPayment Entry` pe
					ON per.parent = pe.name
				WHERE si.customer = %s
					AND si.docstatus = 1
					AND pe.docstatus = 1
				GROUP BY si.name, si.due_date
			""", (self.customer,), as_dict=True)
			
			if not paid_invoices:
				return 0
			
			total_delay = 0
			count = 0
			
			for inv in paid_invoices:
				due_date = getdate(inv.due_date)
				payment_date = getdate(inv.first_payment_date)
				delay = date_diff(payment_date, due_date)
				
				if delay > 0:
					total_delay += delay
					count += 1
			
			return flt(total_delay / count, 2) if count > 0 else 0
			
		except Exception as e:
			frappe.logger().warning(f"Payment delay calculation error: {str(e)}")
			return 0
	
	def predict_segment(self):
		"""Predict customer segment using KMeans model"""
		try:
			# Use the predict_customer_segment API function
			from ...api.model_api import predict_customer_segment
			
			prediction = predict_customer_segment(self.customer)
			if not prediction:
				self.segment = "Error - Prediction Failed"
				self.risk_level = "Unknown"
				self.risk_probability = 0
				return
			
			# Update document with prediction results
			self.segment = prediction.get("segment", "Unknown")
			self.risk_level = prediction.get("risk_level", "Unknown")
			self.risk_probability = prediction.get("risk_probability", 0)
			
		except Exception as e:
			frappe.log_error(
				message=f"Segment prediction error: {str(e)}",
				title="Segment Prediction Error"
			)
			self.segment = "Error - See Error Log"
	def predict_risk_score(self):
		"""Predict customer risk using trained ML model with required features"""
		try:
			# Use the predict_customer_risk API function
			from ...api.model_api import predict_customer_risk
			
			prediction = predict_customer_risk(self.customer)
			if not prediction:
				self.risk_level = "Error - Prediction Failed"
				return
			
			# Update document with prediction results
			self.risk_level = prediction.get("risk_level", "Unknown")
			
		except Exception as e:
			frappe.log_error(
				message=f"Risk prediction error: {str(e)}",
				title="Risk Prediction Error"
			)
			self.risk_level = "Error - See Logs"
	
	def set_behaviour_and_recommendations(self):
		"""Set behaviour and recommendations based on segment"""
		behaviour_map = {
			"Prompt Payers (Low Risk)": (
				"Consistently pays on time with minimal delays. Excellent payment discipline "
				"and low outstanding amounts. Demonstrates strong financial health and reliability. "
				"Low risk of default."
			),
			"Chronic Late Payers (High Risk)": (
				"Chronic payment delays across most invoices. High outstanding amounts with "
				"poor payment history. Shows persistent cash flow issues or unwillingness to pay. "
				"High risk of bad debt and requires urgent intervention."
			),
			"High-Value – Medium Risk": (
				"High transaction volume with significant revenue contribution but shows "
				"occasional payment delays. Large outstanding amounts may pose risk despite "
				"overall value. Requires careful monitoring to maintain profitability."
			),
			"Defaulters / Inactive Customers": (
				"Critical payment defaults or complete inactivity. Multiple overdue invoices "
				"with no payment activity. May have ceased operations or avoiding payment. "
				"Highest risk category requiring immediate action."
			),
			"Occasional Late Payers (Medium Risk)": (
				"Generally reliable with occasional payment delays. Moderate transaction volume "
				"with mostly good payment patterns. Some late payments but not chronic. "
				"Medium risk requires monitoring and gentle reminders."
			)
		}
		
		recommendation_map = {
			"Prompt Payers (Low Risk)": """1. ✅ Maintain excellent service quality
2. 🎁 Offer loyalty benefits or volume discounts
3. 📈 Explore upselling and cross-selling opportunities
4. 💬 Keep regular communication and relationship building
5. 💳 Consider extended credit terms if requested
6. 🌟 Prioritize for new product launches
7. 📊 Use as reference for credit decisions""",
			
			"Chronic Late Payers (High Risk)": """1. 🚨 URGENT: Stop further credit immediately
2. 💰 Require advance payment or COD only
3. 📞 Initiate formal collections process
4. ⚖️ Legal action may be necessary for recovery
5. 🏢 Consider third-party collection agency
6. 📝 Document all communication thoroughly
7. 🔍 Review customer relationship viability
8. ❌ Consider terminating business relationship
9. 🔒 Block future orders until payment received""",
			
			"High-Value – Medium Risk": """1. 💼 Assign dedicated account manager
2. 📊 Monitor payment patterns closely
3. 📞 Schedule regular payment follow-ups
4. 💳 Review and adjust credit limits carefully
5. ⏰ Implement automated payment reminders
6. 🤝 Strengthen relationship through personal touch
7. 💰 Consider early payment incentives
8. 📋 Set up structured payment plans if needed
9. 🎯 Balance risk with revenue opportunity""",
			
			"Defaulters / Inactive Customers": """1. 🔴 CRITICAL: Freeze all credit immediately
2. 📞 Urgent contact attempt - phone and email
3. 🏢 Send formal demand letter
4. ⚖️ Begin legal proceedings without delay
5. 💼 Engage collection agency
6. 📝 Prepare for write-off if unrecoverable
7. 🚫 Block all future transactions
8. 📊 Document for bad debt provision
9. 🔍 Investigate reason for default
10. ❌ Terminate customer relationship""",
			
			"Occasional Late Payers (Medium Risk)": """1. ⏰ Implement automated payment reminders 5 days before due
2. 📞 Friendly follow-up calls for late payments
3. 💳 Review credit limit - maintain current or slight reduction
4. 💰 Consider early payment discount incentives
5. 📊 Monitor for pattern changes monthly
6. 📧 Send payment due date confirmations
7. 🤝 Maintain good customer relationship
8. 📋 Offer payment plan options if requested
9. 🔍 Understand reasons for occasional delays"""
		}
		
		self.behaviour = behaviour_map.get(
			self.segment,
			"Unable to determine behaviour pattern. Standard monitoring required."
		)
		
		self.recommended_action = recommendation_map.get(
			self.segment,
			"Standard monitoring and payment follow-up required."
		)


# Whitelisted API methods

@frappe.whitelist()
def get_customer_analytics(customer: str) -> Dict:
	"""Get or create analytics for a customer"""
	try:
		existing = frappe.get_all(
			"Customer Payment Analytics",
			filters={"customer": customer},
			fields=["name", "docstatus"],
			order_by="modified desc",
			limit=1
		)
		
		if existing and existing[0].docstatus == 1:
			doc = frappe.get_doc("Customer Payment Analytics", existing[0].name)
			return doc.as_dict()
		else:
			doc = frappe.new_doc("Customer Payment Analytics")
			doc.customer = customer
			return doc.as_dict()
			
	except Exception as e:
		frappe.log_error(f"Get analytics error: {str(e)}")
		frappe.throw(f"Error: {str(e)}")


@frappe.whitelist()
def refresh_analytics(docname: str) -> Dict:
	"""Refresh analytics by creating new document"""
	try:
		old_doc = frappe.get_doc("Customer Payment Analytics", docname)
		
		if old_doc.docstatus != 1:
			frappe.throw("Document must be submitted first")
		
		old_doc.cancel()
		
		new_doc = frappe.new_doc("Customer Payment Analytics")
		new_doc.customer = old_doc.customer
		new_doc.insert()
		new_doc.submit()
		
		frappe.msgprint(
			f"Analytics refreshed: {new_doc.name}",
			indicator="green", alert=True
		)
		
		return new_doc.as_dict()
		
	except Exception as e:
		frappe.log_error(f"Refresh error: {str(e)}")
		frappe.throw(f"Error: {str(e)}")


@frappe.whitelist()
def get_segment_distribution() -> Dict:
	"""Get customer distribution across segments"""
	try:
		segments = frappe.db.sql("""
			SELECT segment, COUNT(*) as count
			FROM `tabCustomer Payment Analytics`
			WHERE docstatus = 1
			GROUP BY segment
			ORDER BY count DESC
		""", as_dict=True)
		
		total = sum([s["count"] for s in segments])
		
		distribution = []
		for segment in segments:
			distribution.append({
				"segment": segment["segment"],
				"count": segment["count"],
				"percentage": round((segment["count"] / total * 100), 2) if total > 0 else 0
			})
		
		return {"distribution": distribution, "total": total}
		
	except Exception as e:
		frappe.log_error(f"Distribution error: {str(e)}")
		return {}


@frappe.whitelist()
def bulk_generate_analytics(customers: str = None) -> Dict:
	"""Generate analytics for multiple customers"""
	try:
		if customers:
			customer_list = json.loads(customers)
		else:
			customer_list = frappe.db.sql_list("""
				SELECT DISTINCT customer
				FROM `tabSales Invoice`
				WHERE docstatus = 1
			""")
		
		results = {"total": len(customer_list), "success": 0, "failed": 0, "errors": []}
		
		for customer in customer_list:
			try:
				existing = frappe.db.exists(
					"Customer Payment Analytics",
					{"customer": customer, "docstatus": 1}
				)
				
				if not existing:
					doc = frappe.new_doc("Customer Payment Analytics")
					doc.customer = customer
					doc.insert()
					doc.submit()
				
				results["success"] += 1
					
			except Exception as e:
				results["failed"] += 1
				results["errors"].append({"customer": customer, "error": str(e)})
		
		return results
		
	except Exception as e:
		frappe.log_error(f"Bulk generation error: {str(e)}")
		frappe.throw(f"Error: {str(e)}")