# Copyright (c) 2025, TBO and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt, getdate, date_diff, nowdate, add_days, fmt_money
from typing import Dict, List, Optional
import json


class AICustomerAnalytics(Document):
	"""Comprehensive AI-Powered Customer Analytics
	
	This DocType provides a complete 360° view of customer behavior, combining:
	- Purchase & payment analytics
	- ML-based predictions (churn, risk, segmentation)
	- Customer value metrics (CLV, loyalty, RFM)
	- AI-generated insights and recommendations
	- Engagement tracking and trend analysis
	"""
	
	def validate(self):
		"""Validate before saving"""
		if not self.customer:
			frappe.throw("Customer is required")
		
		if not frappe.db.exists("Customer", self.customer):
			frappe.throw(f"Customer {self.customer} does not exist")
	
	def before_save(self):
		"""Actions before saving"""
		if self.customer and not self.customer_name:
			self.fetch_customer_details()
	
	def on_submit(self):
		"""Calculate all analytics on submit"""
		try:
			self.calculate_all_analytics()
			self.db_update()
			
			frappe.msgprint(
				f"AI Customer Analytics completed for {self.customer_name}",
				indicator="green", alert=True
			)
			
		except Exception as e:
			frappe.log_error(
				message=f"Error in on_submit for {self.customer}: {str(e)}",
				title="AI Customer Analytics Error"
			)
			frappe.throw(f"Error calculating analytics: {str(e)}")
	
	def calculate_all_analytics(self):
		"""Main orchestration method for all analytics"""
		try:
			# Step 1: Basic Info
			self.fetch_customer_details()
			
			# Step 2: Calculate Metrics
			self.calculate_purchase_metrics()
			# Fetch ML predictions early so downstream metrics can use ML outputs
			self.fetch_ml_predictions()
			self.calculate_payment_metrics()
			self.calculate_profitability_metrics()
			self.calculate_engagement_metrics()
			
			# Step 3: ML Predictions
			self.fetch_ml_predictions()
			
			# Step 4: Value Calculations
			self.calculate_customer_value()
			self.calculate_health_score()
			
			# Step 5: AI Insights
			self.generate_insights()
			self.generate_recommendations()
			
			frappe.logger().info(f"Analytics completed for {self.customer}")
			
		except Exception as e:
			frappe.log_error(f"Analytics error for {self.customer}: {str(e)}")
			raise
	
	def fetch_customer_details(self):
		"""Fetch basic customer information"""
		try:
			customer_doc = frappe.get_doc("Customer", self.customer)
			
			self.customer_name = customer_doc.customer_name
			self.territory = customer_doc.get("territory", "")
			self.customer_group = customer_doc.get("customer_group", "")
			
			# Customer age
			if customer_doc.creation:
				self.customer_since = getdate(customer_doc.creation)
				self.customer_age_days = date_diff(nowdate(), self.customer_since)
			
		except Exception as e:
			frappe.log_error(f"Error fetching customer details: {str(e)}")
	
	def calculate_purchase_metrics(self):
		"""Calculate comprehensive purchase analytics"""
		try:
			query = """
				SELECT
					COUNT(DISTINCT name) as total_orders,
					SUM(grand_total) as total_revenue,
					AVG(grand_total) as avg_order_value,
					MIN(posting_date) as first_order_date,
					MAX(posting_date) as last_order_date,
					SUM(CASE WHEN is_return = 1 THEN 1 ELSE 0 END) as return_count,
					SUM(CASE WHEN posting_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY) 
						THEN grand_total ELSE 0 END) as revenue_30d,
					SUM(CASE WHEN posting_date >= DATE_SUB(CURDATE(), INTERVAL 90 DAY) 
						THEN grand_total ELSE 0 END) as revenue_90d,
					COUNT(DISTINCT CASE WHEN posting_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY) 
						THEN name END) as orders_30d,
					COUNT(DISTINCT CASE WHEN posting_date >= DATE_SUB(CURDATE(), INTERVAL 90 DAY) 
						THEN name END) as orders_90d
				FROM `tabSales Invoice`
				WHERE customer = %s AND docstatus = 1
			"""
			
			result = frappe.db.sql(query, (self.customer,), as_dict=True)
			
			if result and result[0].total_orders:
				r = result[0]
				
				# Basic metrics
				self.total_orders = int(r.total_orders or 0)
				self.total_revenue = flt(r.total_revenue or 0)
				self.average_order_value = flt(r.avg_order_value or 0)
				self.first_order_date = r.first_order_date
				self.last_order_date = r.last_order_date
				self.return_count = int(r.return_count or 0)
				
				# Recency
				if self.last_order_date:
					self.recency_days = date_diff(nowdate(), self.last_order_date)
				else:
					self.recency_days = 9999
				
				# Frequency
				self.frequency_score = self.total_orders
				
				# Monetary
				self.monetary_value = self.total_revenue
				
				# Recent activity
				self.revenue_last_30_days = flt(r.revenue_30d or 0)
				self.revenue_last_90_days = flt(r.revenue_90d or 0)
				self.orders_last_30_days = int(r.orders_30d or 0)
				self.orders_last_90_days = int(r.orders_90d or 0)
				
				# Return rate
				if self.total_orders > 0:
					self.return_rate = flt((self.return_count / self.total_orders) * 100, 2)
				
				# Purchase trend
				self.determine_purchase_trend()
				
			else:
				self._set_default_purchase_metrics()
			
			# Most purchased items
			self.get_top_products()
			
		except Exception as e:
			frappe.log_error(f"Purchase metrics error: {str(e)}")
			self._set_default_purchase_metrics()
	
	def _set_default_purchase_metrics(self):
		"""Set default values when no purchase data"""
		self.total_orders = 0
		self.total_revenue = 0
		self.average_order_value = 0
		self.recency_days = 9999
		self.frequency_score = 0
		self.monetary_value = 0
		self.return_count = 0
		self.return_rate = 0
		self.revenue_last_30_days = 0
		self.revenue_last_90_days = 0
		self.orders_last_30_days = 0
		self.orders_last_90_days = 0
		self.purchase_trend = "No Data"
	
	def determine_purchase_trend(self):
		"""Determine purchase trend based on recent activity"""
		if self.recency_days > 180:
			self.purchase_trend = "Inactive"
		elif self.revenue_last_30_days > 0 and self.revenue_last_90_days > 0:
			# Compare recent vs previous period
			prev_60d = self.revenue_last_90_days - self.revenue_last_30_days
			if prev_60d > 0:
				change_rate = ((self.revenue_last_30_days - prev_60d) / prev_60d) * 100
				if change_rate > 20:
					self.purchase_trend = "Growing"
				elif change_rate < -20:
					self.purchase_trend = "Declining"
				else:
					self.purchase_trend = "Stable"
			else:
				self.purchase_trend = "Stable"
		elif self.revenue_last_30_days > 0:
			self.purchase_trend = "Active"
		else:
			self.purchase_trend = "Inactive"
	
	def get_top_products(self):
		"""Get top 3 purchased products"""
		try:
			products = frappe.db.sql("""
				SELECT sii.item_code, SUM(sii.qty) as total_qty, SUM(sii.amount) as total_amount
				FROM `tabSales Invoice Item` sii
				JOIN `tabSales Invoice` si ON si.name = sii.parent
				WHERE si.customer = %s AND si.docstatus = 1
				GROUP BY sii.item_code
				ORDER BY total_amount DESC
				LIMIT 3
			""", (self.customer,), as_dict=True)
			
			if products:
				self.top_products = "\n".join([
					f"• {p.item_code} ({fmt_money(p.total_amount)})"
					for p in products
				])
			
		except Exception as e:
			frappe.logger().warning(f"Error getting top products: {str(e)}")
	
	def calculate_payment_metrics(self):
		"""Calculate payment behavior metrics"""
		try:
			query = """
				SELECT
					SUM(si.grand_total) as total_invoice_amount,
					SUM(si.grand_total - si.outstanding_amount) as total_paid,
					SUM(si.outstanding_amount) as total_outstanding,
					COUNT(DISTINCT si.name) as invoice_count,
					AVG(CASE 
						WHEN si.due_date IS NOT NULL AND pe.posting_date IS NOT NULL
						THEN DATEDIFF(pe.posting_date, si.due_date)
						ELSE NULL
					END) as avg_payment_delay,
					SUM(CASE 
						WHEN si.outstanding_amount > 0 AND si.due_date < CURDATE()
						THEN 1 ELSE 0
					END) as overdue_count,
					MAX(pe.posting_date) as last_payment_date
				FROM `tabSales Invoice` si
				LEFT JOIN `tabPayment Entry Reference` per ON per.reference_name = si.name
				LEFT JOIN `tabPayment Entry` pe ON pe.name = per.parent AND pe.docstatus = 1
				WHERE si.customer = %s AND si.docstatus = 1
				GROUP BY si.customer
			"""
			
			result = frappe.db.sql(query, (self.customer,), as_dict=True)
			
			if result:
				r = result[0]
				
				self.total_invoiced = flt(r.total_invoice_amount or 0)
				self.total_paid = flt(r.total_paid or 0)
				self.total_outstanding = flt(r.total_outstanding or 0)
				self.average_payment_delay = flt(r.avg_payment_delay or 0, 2)
				self.overdue_invoices = int(r.overdue_count or 0)
				self.last_payment_date = r.last_payment_date
				
				# Payment ratios
				if self.total_invoiced > 0:
					self.payment_completion_rate = flt((self.total_paid / self.total_invoiced) * 100, 2)
					self.outstanding_ratio = flt((self.total_outstanding / self.total_invoiced) * 100, 2)
				
				# Payment risk level
				# Prefer ML-predicted risk when available (set by fetch_ml_predictions)
				try:
					if getattr(self, 'predicted_risk_level', None) and self.predicted_risk_level not in ("", "Unknown", None):
						# Normalize common ML labels to DocType options
						pr = str(self.predicted_risk_level).strip().lower()
						mapping = {
							'very low': 'Low',
							'very low risk': 'Low',
							'low': 'Low',
							'low risk': 'Low',
							'moderate': 'Medium',
							'medium': 'Medium',
							'medium risk': 'Medium',
							'high': 'High',
							'high risk': 'High',
							'critical': 'Critical',
							'critical risk': 'Critical'
						}
						normalized = mapping.get(pr, None)
						if not normalized:
							# Title-case a reasonable default and map unknown -> Unknown
							candidate = pr.title()
							normalized = candidate if candidate in ("Low", "Medium", "High", "Critical", "Unknown") else "Unknown"
						self.payment_risk_level = normalized
					else:
						# Fallback: use existing rule-based method
						self.determine_payment_risk()
				except Exception as e:
					frappe.logger().warning(f"Error applying ML predicted risk: {str(e)}")
					self.determine_payment_risk()
				
			else:
				self._set_default_payment_metrics()
			
		except Exception as e:
			frappe.log_error(f"Payment metrics error: {str(e)}")
			self._set_default_payment_metrics()
	
	def _set_default_payment_metrics(self):
		"""Set default payment metrics"""
		self.total_invoiced = 0
		self.total_paid = 0
		self.total_outstanding = 0
		self.average_payment_delay = 0
		self.overdue_invoices = 0
		self.payment_completion_rate = 0
		self.outstanding_ratio = 0
		self.payment_risk_level = "Unknown"
	
	def calculate_profitability_metrics(self):
		"""Calculate COGS, Gross Profit, and Final Profit with penalties"""
		try:
			# Get net revenue and discount from Sales Invoices
			revenue_query = """
				SELECT 
					SUM(net_total) AS total_net_revenue,
					SUM(discount_amount) AS total_discount
				FROM `tabSales Invoice`
				WHERE customer = %s AND docstatus = 1
			"""
			revenue_result = frappe.db.sql(revenue_query, (self.customer,), as_dict=True)
			
			if revenue_result and revenue_result[0]:
				self.net_revenue = flt(revenue_result[0].total_net_revenue or 0)
				self.total_discount_given = flt(revenue_result[0].total_discount or 0)
			else:
				self.net_revenue = 0
				self.total_discount_given = 0
			
			# Calculate COGS from Stock Ledger Entry
			cogs_query = """
				SELECT SUM(ABS(sle.stock_value_difference)) AS total_cogs
				FROM `tabStock Ledger Entry` sle
				LEFT JOIN `tabSales Invoice` si 
					ON sle.voucher_no = si.name
				LEFT JOIN `tabDelivery Note` dn
					ON sle.voucher_no = dn.name
				WHERE (si.customer = %s OR dn.customer = %s)
					AND sle.voucher_type IN ('Sales Invoice', 'Delivery Note', 'Stock Entry')
					AND si.docstatus = 1
			"""
			cogs_result = frappe.db.sql(cogs_query, (self.customer, self.customer), as_dict=True)
			self.cogs = flt(cogs_result[0].total_cogs if cogs_result and cogs_result[0].total_cogs else 0)
			
			# Gross Profit = Net Revenue - COGS
			self.gross_profit = flt(self.net_revenue - self.cogs)
			
			# Profit Margin %
			if self.net_revenue > 0:
				self.profit_margin_percent = flt((self.gross_profit / self.net_revenue) * 100, 2)
			else:
				self.profit_margin_percent = 0
			
			# Calculate overdue penalty
			self.overdue_penalty = self._calculate_overdue_penalty()
			
			# Final Profit = Gross Profit - Overdue Penalty
			self.final_profit = flt(self.gross_profit - self.overdue_penalty)
			
			# Determine profitability segment
			self.determine_profitability_segment()
			
		except Exception as e:
			frappe.log_error(
				message=f"Profitability metrics error: {str(e)}",
				title="AI Analytics Profitability Error"
			)
			self.cogs = 0
			self.gross_profit = 0
			self.profit_margin_percent = 0
			self.overdue_penalty = 0
			self.final_profit = 0
			self.profitability_segment = "Unknown"
			self.profitability_risk_indicator = "Gray"
	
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
			frappe.log_error(message=str(e), title="AI Analytics Penalty Error")
			return 0.0
	
	def determine_profitability_segment(self):
		"""Segment customers based on profitability and risk"""
		try:
			# Get average overdue days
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
				self.profitability_risk_indicator = "Green"
			elif self.final_profit > 0 and overdue_days >= 15:
				self.profitability_segment = "Profitable but Risky"
				self.profitability_risk_indicator = "Orange"
			elif overdue_days > 30 or self.outstanding_ratio > 50:
				self.profitability_segment = "High Risk"
				self.profitability_risk_indicator = "Red"
			elif self.final_profit <= 0:
				self.profitability_segment = "Non-Profitable"
				self.profitability_risk_indicator = "Red"
			else:
				self.profitability_segment = "Standard"
				self.profitability_risk_indicator = "Blue"
			
		except Exception as e:
			frappe.log_error(f"Profitability segment error: {str(e)}")
			self.profitability_segment = "Unknown"
			self.profitability_risk_indicator = "Gray"
	
	def determine_payment_risk(self):
		"""Determine payment risk level"""
		risk_score = 0
		
		# Factor 1: Payment delay
		if self.average_payment_delay > 30:
			risk_score += 40
		elif self.average_payment_delay > 15:
			risk_score += 25
		elif self.average_payment_delay > 7:
			risk_score += 15
		
		# Factor 2: Outstanding ratio
		if self.outstanding_ratio > 50:
			risk_score += 30
		elif self.outstanding_ratio > 30:
			risk_score += 20
		elif self.outstanding_ratio > 15:
			risk_score += 10
		
		# Factor 3: Overdue invoices
		if self.overdue_invoices > 5:
			risk_score += 30
		elif self.overdue_invoices > 2:
			risk_score += 20
		elif self.overdue_invoices > 0:
			risk_score += 10
		
		# Determine level
		if risk_score >= 70:
			self.payment_risk_level = "Critical"
		elif risk_score >= 50:
			self.payment_risk_level = "High"
		elif risk_score >= 30:
			self.payment_risk_level = "Medium"
		else:
			self.payment_risk_level = "Low"
	
	def calculate_engagement_metrics(self):
		"""Calculate customer engagement metrics"""
		try:
			# Repeat purchase rate
			if self.total_orders > 1:
				self.repeat_purchase_rate = flt(((self.total_orders - 1) / self.total_orders) * 100, 2)
			else:
				self.repeat_purchase_rate = 0
			
			# Average order frequency
			if self.customer_age_days > 0 and self.total_orders > 1:
				days_between_orders = self.customer_age_days / (self.total_orders - 1)
				self.avg_order_frequency_days = flt(days_between_orders, 0)
			else:
				self.avg_order_frequency_days = 0
			
			# Engagement status
			if self.recency_days <= 30:
				self.engagement_status = "Highly Active"
			elif self.recency_days <= 60:
				self.engagement_status = "Active"
			elif self.recency_days <= 90:
				self.engagement_status = "Moderate"
			elif self.recency_days <= 180:
				self.engagement_status = "At Risk"
			else:
				self.engagement_status = "Inactive"
			
		except Exception as e:
			frappe.log_error(f"Engagement metrics error: {str(e)}")
	
	def fetch_ml_predictions(self):
		"""Fetch all ML model predictions"""
		try:
			from ai_customer_analytics.api.model_api import (
				predict_customer_churn,
				predict_customer_segment,
				predict_customer_purchase_segment,
				predict_customer_risk
			)
			
			# Churn prediction
			try:
				churn_result = predict_customer_churn(self.customer)
				if churn_result and not churn_result.get('error'):
					self.churn_probability = flt(churn_result.get('churn_probability', 0))
					self.churn_risk_level = self.normalize_risk_level(
						churn_result.get('churn_risk_level', 'Moderate')
					)
			except Exception as e:
				frappe.logger().warning(f"Churn prediction failed: {str(e)}")
				self.churn_probability = 0
				self.churn_risk_level = "Unknown"
			
			# Payment segment
			try:
				segment_result = predict_customer_segment(self.customer)
				if segment_result and not segment_result.get('error'):
					self.payment_segment = segment_result.get('segment', 'Unknown')
			except Exception as e:
				frappe.logger().warning(f"Payment segment failed: {str(e)}")
				self.payment_segment = "Unknown"
			
			# Purchase segment
			try:
				purchase_result = predict_customer_purchase_segment(self.customer)
				if purchase_result and not purchase_result.get('error'):
					self.purchase_segment = purchase_result.get('segment', 'Unknown')
			except Exception as e:
				frappe.logger().warning(f"Purchase segment failed: {str(e)}")
				self.purchase_segment = "Unknown"
			
			# Risk prediction
			try:
				risk_result = predict_customer_risk(self.customer)
				if risk_result and not risk_result.get('error'):
					self.predicted_risk_level = risk_result.get('risk_level', 'Unknown')
			except Exception as e:
				frappe.logger().warning(f"Risk prediction failed: {str(e)}")
				self.predicted_risk_level = "Unknown"
			
		except ImportError:
			frappe.logger().warning("Model API not available")
			self.churn_probability = 0
			self.churn_risk_level = "Unknown"
			self.payment_segment = "Unknown"
			self.purchase_segment = "Unknown"
			self.predicted_risk_level = "Unknown"
	
	@staticmethod
	def normalize_risk_level(level: str) -> str:
		"""Normalize risk level to standard categories"""
		allowed = {"Very Low", "Low", "Moderate", "High", "Critical", "Unknown"}
		
		if not level:
			return "Moderate"
		
		label = str(level).strip()
		mapping = {
			"critical risk": "Critical",
			"high risk": "High",
			"moderate risk": "Moderate",
			"medium": "Moderate",
			"medium risk": "Moderate",
			"low risk": "Low",
			"very low risk": "Very Low",
			"very low": "Very Low",
		}
		
		normalized = mapping.get(label.lower(), label.title())
		return normalized if normalized in allowed else "Moderate"
	
	def calculate_customer_value(self):
		"""Calculate customer lifetime value and related metrics"""
		try:
			# Simple CLV calculation
			if self.customer_age_days > 0:
				# Average monthly revenue
				months = max(self.customer_age_days / 30.0, 1)
				monthly_revenue = self.total_revenue / months
				
				# Estimate retention months based on churn
				retention_probability = 1 - (self.churn_probability / 100.0)
				estimated_lifetime_months = 12 * retention_probability
				
				self.customer_lifetime_value = flt(monthly_revenue * estimated_lifetime_months, 2)
			else:
				self.customer_lifetime_value = self.total_revenue
			
			# Value tier
			if self.customer_lifetime_value >= 100000:
				self.value_tier = "VIP"
			elif self.customer_lifetime_value >= 50000:
				self.value_tier = "High Value"
			elif self.customer_lifetime_value >= 20000:
				self.value_tier = "Medium Value"
			elif self.customer_lifetime_value >= 5000:
				self.value_tier = "Low Value"
			else:
				self.value_tier = "New/Inactive"
			
		except Exception as e:
			frappe.log_error(f"CLV calculation error: {str(e)}")
			self.customer_lifetime_value = 0
			self.value_tier = "Unknown"
	
	def calculate_health_score(self):
		"""Calculate overall customer health score (0-100)"""
		try:
			score = 0
			
			# Recency (25 points)
			if self.recency_days <= 30:
				score += 25
			elif self.recency_days <= 60:
				score += 20
			elif self.recency_days <= 90:
				score += 15
			elif self.recency_days <= 180:
				score += 10
			else:
				score += 5
			
			# Frequency (25 points)
			if self.total_orders >= 10:
				score += 25
			elif self.total_orders >= 5:
				score += 20
			elif self.total_orders >= 3:
				score += 15
			elif self.total_orders >= 1:
				score += 10
			
			# Monetary (25 points)
			if self.total_revenue >= 100000:
				score += 25
			elif self.total_revenue >= 50000:
				score += 20
			elif self.total_revenue >= 20000:
				score += 15
			elif self.total_revenue >= 5000:
				score += 10
			elif self.total_revenue > 0:
				score += 5
			
			# Payment behavior (25 points)
			if self.payment_risk_level == "Low":
				score += 25
			elif self.payment_risk_level == "Medium":
				score += 15
			elif self.payment_risk_level == "High":
				score += 10
			elif self.payment_risk_level == "Critical":
				score += 5
			
			self.customer_health_score = flt(score, 2)
			
			# Health status
			if self.customer_health_score >= 80:
				self.health_status = "Excellent"
			elif self.customer_health_score >= 60:
				self.health_status = "Good"
			elif self.customer_health_score >= 40:
				self.health_status = "Fair"
			elif self.customer_health_score >= 20:
				self.health_status = "Poor"
			else:
				self.health_status = "Critical"
			
		except Exception as e:
			frappe.log_error(f"Health score error: {str(e)}")
			self.customer_health_score = 50
			self.health_status = "Unknown"
	
	def generate_insights(self):
		"""Generate AI-powered insights"""
		try:
			insights = []
			
			# Value insights
			insights.append(f"{self.value_tier} customer")
			
			# Health insights
			if self.health_status in ["Excellent", "Good"]:
				insights.append(f"{self.health_status.lower()} health")
			elif self.health_status in ["Poor", "Critical"]:
				insights.append(f"{self.health_status.lower()} health - needs attention")
			
			# Engagement insights
			if self.engagement_status == "Highly Active":
				insights.append("highly engaged")
			elif self.engagement_status in ["At Risk", "Inactive"]:
				insights.append(f"{self.engagement_status.lower()} engagement")
			
			# Payment insights
			if self.payment_risk_level == "Critical":
				insights.append("critical payment issues")
			elif self.payment_risk_level == "High":
				insights.append("payment delays detected")
			elif self.payment_risk_level == "Low":
				insights.append("excellent payment behavior")
			
			# Churn insights
			if self.churn_probability >= 70:
				insights.append(f"{self.churn_probability:.0f}% churn risk - URGENT")
			elif self.churn_probability >= 50:
				insights.append(f"{self.churn_probability:.0f}% churn risk")
			
			# Trend insights
			if self.purchase_trend == "Growing":
				insights.append("growing purchases")
			elif self.purchase_trend == "Declining":
				insights.append("declining purchases")
			
			# Generate summary
			self.ai_insights = f"{insights[0].capitalize()} with {', '.join(insights[1:3])}"
			if len(insights) > 3:
				self.ai_insights += f". {insights[3].capitalize()}"
			if len(insights) > 4:
				self.ai_insights += f" and {insights[4]}"
			self.ai_insights += "."
			
		except Exception as e:
			frappe.log_error(f"Insights generation error: {str(e)}")
			self.ai_insights = "Unable to generate insights."
	
	def generate_recommendations(self):
		"""Generate actionable recommendations"""
		try:
			recommendations = []
			
			# Critical churn risk
			if self.churn_probability >= 70:
				recommendations.append("🚨 URGENT: Executive intervention required within 24-48 hours")
				recommendations.append("💰 Offer special retention package (minimum 20% discount)")
			elif self.churn_probability >= 50:
				recommendations.append("📞 Schedule retention call within 1 week")
				recommendations.append("🎁 Send personalized loyalty rewards")
			elif self.churn_probability >= 30:
				recommendations.append("📧 Increase engagement with personalized communications")
			
			# Payment issues
			if self.payment_risk_level == "Critical":
				recommendations.append("💳 Urgent: Restructure payment terms or offer payment plan")
				recommendations.append("📋 Review and adjust credit limits immediately")
			elif self.payment_risk_level == "High":
				recommendations.append("⏰ Implement automated payment reminders")
				recommendations.append("💬 Discuss payment challenges with customer")
			
			# Engagement issues
			if self.engagement_status == "Inactive":
				recommendations.append("📧 Launch re-engagement campaign with special offer")
				recommendations.append("📞 Personal outreach call to understand inactivity")
			elif self.engagement_status == "At Risk":
				recommendations.append("🛍️ Send personalized product recommendations")
				recommendations.append("🔍 Investigate recent satisfaction issues")
			
			# Growth opportunities
			if self.value_tier == "VIP":
				recommendations.append("⭐ Assign dedicated VIP account manager")
				recommendations.append("🎯 Present premium product line/upgrades")
			elif self.purchase_trend == "Growing":
				recommendations.append("📈 Upsell complementary products")
				recommendations.append("🏆 Enroll in loyalty/rewards program")
			
			# Returns
			if self.return_rate > 10:
				recommendations.append("🔍 Investigate high return rate - quality concerns?")
			
			self.action_recommendations = "\n".join([
				f"{i+1}. {rec}" 
				for i, rec in enumerate(recommendations[:8])
			])
			
		except Exception as e:
			frappe.log_error(f"Recommendations error: {str(e)}")
			self.action_recommendations = "Manual review recommended."


# API Methods

@frappe.whitelist()
def get_customer_analytics_summary(customer: str) -> Dict:
	"""Get comprehensive analytics summary for a customer"""
	try:
		# Check for existing analytics
		existing = frappe.get_all(
			"AI Customer Analytics",
			filters={"customer": customer},
			fields=["name", "modified"],
			order_by="modified desc",
			limit=1
		)
		
		if existing:
			doc = frappe.get_doc("AI Customer Analytics", existing[0].name)
			return doc.as_dict()
		else:
			return {"message": "No analytics found. Please create new analytics document."}
	
	except Exception as e:
		frappe.log_error(f"Get analytics error: {str(e)}")
		return {"error": str(e)}


@frappe.whitelist()
def refresh_analytics(docname: str) -> Dict:
	"""Refresh analytics for existing document"""
	try:
		doc = frappe.get_doc("AI Customer Analytics", docname)
		doc.calculate_all_analytics()
		doc.save()
		
		frappe.msgprint("Analytics refreshed successfully", indicator="green", alert=True)
		return doc.as_dict()
	
	except Exception as e:
		frappe.log_error(f"Refresh error: {str(e)}")
		frappe.throw(f"Error: {str(e)}")


@frappe.whitelist()
def bulk_generate_analytics(customers: str = None, limit: int = 100) -> Dict:
	"""Generate analytics for multiple customers"""
	try:
		if customers:
			customer_list = json.loads(customers)
		else:
			customer_list = frappe.db.sql_list("""
				SELECT DISTINCT customer
				FROM `tabSales Invoice`
				WHERE docstatus = 1
				LIMIT %s
			""", (limit,))
		
		results = {"total": len(customer_list), "success": 0, "failed": 0, "errors": []}
		
		for customer in customer_list:
			try:
				# Check if already exists
				exists = frappe.db.exists("AI Customer Analytics", {"customer": customer})
				
				if not exists:
					doc = frappe.new_doc("AI Customer Analytics")
					doc.customer = customer
					doc.insert()
					doc.submit()
					results["success"] += 1
				else:
					results["success"] += 1
			
			except Exception as e:
				results["failed"] += 1
				results["errors"].append({"customer": customer, "error": str(e)})
		
		return results
	
	except Exception as e:
		frappe.log_error(f"Bulk generation error: {str(e)}")
		frappe.throw(f"Error: {str(e)}")


@frappe.whitelist()
def get_top_customers(limit: int = 20, sort_by: str = "clv") -> List[Dict]:
	"""Get top customers by various metrics"""
	try:
		sort_field = {
			"clv": "customer_lifetime_value",
			"revenue": "total_revenue",
			"orders": "total_orders",
			"health": "customer_health_score"
		}.get(sort_by, "customer_lifetime_value")
		
		customers = frappe.get_all(
			"AI Customer Analytics",
			fields=[
				"customer", "customer_name", "customer_lifetime_value",
				"total_revenue", "total_orders", "customer_health_score",
				"churn_probability", "value_tier", "health_status"
			],
			order_by=f"{sort_field} desc",
			limit=limit
		)
		
		return customers
	
	except Exception as e:
		frappe.log_error(f"Top customers error: {str(e)}")
		return []


@frappe.whitelist()
def get_at_risk_customers(risk_threshold: float = 50, limit: int = 50) -> List[Dict]:
	"""Get customers at high risk of churning"""
	try:
		customers = frappe.get_all(
			"AI Customer Analytics",
			filters=[
				["churn_probability", ">=", risk_threshold]
			],
			fields=[
				"customer", "customer_name", "churn_probability",
				"churn_risk_level", "customer_lifetime_value",
				"engagement_status", "payment_risk_level"
			],
			order_by="churn_probability desc",
			limit=limit
		)
		
		return customers
	
	except Exception as e:
		frappe.log_error(f"At-risk customers error: {str(e)}")
		return []