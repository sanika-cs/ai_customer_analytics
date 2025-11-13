# Copyright (c) 2025, TBO and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt, getdate, date_diff, nowdate, add_days
import pickle
import numpy as np
import os
import json
from typing import Dict, List, Optional


class CustomerPurchaseAnalytics(Document):
	"""
	Customer Purchase Analytics DocType - RFM Analysis & ML Segmentation
	
	Features:
	- RFM (Recency, Frequency, Monetary) metrics calculation
	- ML-based customer segmentation (5 segments)
	- Purchase behavior insights and trends
	- Customer lifetime value analysis
	- Product recommendation support
	- Predictive analytics for next purchase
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
			self.calculate_purchase_metrics()
			self.calculate_rfm_scores()
			self.predict_segment()
			self.analyze_purchase_trend()
			self.predict_next_purchase()
			self.generate_recommendations()
			self.db_update()
			
			frappe.logger().info(
				f"Purchase Analytics submitted for {self.customer}"
			)
			
		except Exception as e:
			frappe.log_error(
				message=f"Error in on_submit for {self.customer}: {str(e)}",
				title="Customer Purchase Analytics Error"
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
	
	def calculate_purchase_metrics(self):
		"""Calculate comprehensive purchase metrics from Sales Invoices"""
		try:
			# Main query for purchase metrics
			query = """
				SELECT
					COUNT(DISTINCT si.name) AS total_invoices,
					SUM(si.grand_total) AS total_purchase_value,
					AVG(si.grand_total) AS avg_order_value,
					MAX(si.posting_date) AS last_purchase_date,
					DATEDIFF(CURDATE(), MAX(si.posting_date)) AS recency_days,
					MIN(si.posting_date) AS first_purchase_date,
					DATEDIFF(MAX(si.posting_date), MIN(si.posting_date)) AS customer_lifetime_days,
					COUNT(DISTINCT DATE_FORMAT(si.posting_date, '%%Y-%%m')) AS active_months,
					
					-- Purchase frequency calculation
					CASE 
						WHEN DATEDIFF(MAX(si.posting_date), MIN(si.posting_date)) > 0
						THEN COUNT(DISTINCT si.name) / (DATEDIFF(MAX(si.posting_date), MIN(si.posting_date)) / 30.0)
						ELSE COUNT(DISTINCT si.name)
					END AS avg_invoices_per_month,
					
					-- Recent revenue trends
					SUM(CASE WHEN si.posting_date >= DATE_SUB(CURDATE(), INTERVAL 3 MONTH) 
						THEN si.grand_total ELSE 0 END) AS last_3m_revenue,
					SUM(CASE WHEN si.posting_date >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH) 
						THEN si.grand_total ELSE 0 END) AS last_6m_revenue,
					SUM(CASE WHEN si.posting_date >= DATE_SUB(CURDATE(), INTERVAL 12 MONTH) 
						THEN si.grand_total ELSE 0 END) AS last_12m_revenue
					
				FROM `tabSales Invoice` si
				WHERE si.customer = %s
					AND si.docstatus = 1
				GROUP BY si.customer
			"""
			
			result = frappe.db.sql(query, (self.customer,), as_dict=True)
			
			if not result:
				frappe.msgprint(
					f"No purchase history found for {self.customer}",
					indicator="orange", alert=True
				)
				self._set_default_metrics()
				return
			
			r = result[0]
			
			# Update basic metrics
			self.total_purchases = int(r.total_invoices)
			self.total_amount = flt(r.total_purchase_value)
			self.average_order_value = flt(r.avg_order_value)
			self.last_purchase_date = r.last_purchase_date
			self.recency_days = int(r.recency_days)
			self.first_purchase_date = r.first_purchase_date
			
			# Calculate purchase frequency
			if r.customer_lifetime_days and r.customer_lifetime_days > 0:
				freq_days = flt(r.customer_lifetime_days / r.total_invoices, 2)
				self.purchase_frequency = f"Every {freq_days} days"
			else:
				self.purchase_frequency = "One-time customer"
			
			frappe.logger().info(
				f"Purchase metrics calculated for {self.customer}: "
				f"Total Orders={self.total_purchases}, "
				f"Total Value={self.total_amount}, "
				f"Recency={self.recency_days} days"
			)
			
		except Exception as e:
			frappe.log_error(
				message=f"Purchase metrics error: {str(e)}",
				title="Purchase Metrics Error"
			)
			raise
	
	def _set_default_metrics(self):
		"""Set default values when no purchase history exists"""
		self.total_purchases = 0
		self.total_amount = 0
		self.average_order_value = 0
		self.recency_days = 9999
		self.purchase_frequency = "No purchases"
		self.frequency_score = 0
		self.monetary_score = 0
		self.rfm_score = 0
	
	def calculate_rfm_scores(self):
		"""Calculate RFM (Recency, Frequency, Monetary) scores"""
		try:
			if not self.total_purchases or self.total_purchases == 0:
				self._set_default_metrics()
				return
			
			# Get all customers' RFM data for percentile calculation
			all_customers = frappe.db.sql("""
				SELECT 
					customer,
					COUNT(DISTINCT name) as frequency,
					SUM(grand_total) as monetary,
					DATEDIFF(CURDATE(), MAX(posting_date)) as recency
				FROM `tabSales Invoice`
				WHERE docstatus = 1
				GROUP BY customer
			""", as_dict=True)
			
			if not all_customers or len(all_customers) < 5:
				# Not enough data for percentile calculation
				self.frequency_score = flt(self.total_purchases / 10, 2)
				self.monetary_score = flt(self.total_amount / 1000, 2)
				self.rfm_score = flt((self.frequency_score + self.monetary_score) / 2, 2)
				return
			
			# Extract arrays for percentile calculation
			recencies = [c['recency'] for c in all_customers]
			frequencies = [c['frequency'] for c in all_customers]
			monetaries = [c['monetary'] for c in all_customers]
			
			# Calculate percentile scores (1-5 scale)
			# Recency: Lower is better (invert the score)
			recency_percentile = self._calculate_percentile_rank(self.recency_days, recencies)
			recency_score = 5 - (recency_percentile * 4)  # Invert: lower recency = higher score
			
			# Frequency: Higher is better
			frequency_percentile = self._calculate_percentile_rank(self.total_purchases, frequencies)
			frequency_score = 1 + (frequency_percentile * 4)
			
			# Monetary: Higher is better
			monetary_percentile = self._calculate_percentile_rank(self.total_amount, monetaries)
			monetary_score = 1 + (monetary_percentile * 4)
			
			# Set scores
			self.frequency_score = flt(frequency_score, 2)
			self.monetary_score = flt(monetary_score, 2)
			
			# Calculate composite RFM score
			self.rfm_score = flt((recency_score + frequency_score + monetary_score) / 3, 2)
			
			# Determine customer segment based on RFM
			self.customer_segment = self._determine_rfm_segment(
				recency_score, frequency_score, monetary_score
			)
			
			frappe.logger().info(
				f"RFM scores calculated for {self.customer}: "
				f"R={recency_score:.2f}, F={self.frequency_score}, M={self.monetary_score}, "
				f"RFM={self.rfm_score}"
			)
			
		except Exception as e:
			frappe.log_error(
				message=f"RFM calculation error: {str(e)}",
				title="RFM Calculation Error"
			)
			raise
	
	def _calculate_percentile_rank(self, value: float, values_list: List[float]) -> float:
		"""Calculate percentile rank of a value in a list (0-1 scale)"""
		if not values_list:
			return 0.5
		
		sorted_values = sorted(values_list)
		count_below = sum(1 for v in sorted_values if v < value)
		count_equal = sum(1 for v in sorted_values if v == value)
		
		percentile = (count_below + 0.5 * count_equal) / len(sorted_values)
		return percentile
	
	def _determine_rfm_segment(self, r_score: float, f_score: float, m_score: float) -> str:
		"""Determine customer segment based on RFM scores"""
		# Champions: High R, F, M
		if r_score >= 4 and f_score >= 4 and m_score >= 4:
			return "Champions"
		
		# Loyal Customers: High F, M
		elif f_score >= 4 and m_score >= 4:
			return "Loyal Customers"
		
		# Potential Loyalists: High R, moderate F, M
		elif r_score >= 4 and f_score >= 2 and m_score >= 2:
			return "Potential Loyalists"
		
		# Recent Customers: High R, low F, M
		elif r_score >= 4:
			return "Recent Customers"
		
		# At Risk: Low R, high F, M
		elif r_score < 3 and f_score >= 3 and m_score >= 3:
			return "At Risk"
		
		# Can't Lose Them: Very low R, high F, M
		elif r_score < 2 and f_score >= 4 and m_score >= 4:
			return "Can't Lose Them"
		
		# Hibernating: Low R, F, M
		elif r_score < 3 and f_score < 3:
			return "Hibernating"
		
		# Lost: Very low R, F, M
		elif r_score < 2 and f_score < 2 and m_score < 2:
			return "Lost"
		
		else:
			return "Promising"
	
	def predict_segment(self):
		"""Predict customer segment using ML model from model_api"""
		try:
			from ai_customer_analytics.api.model_api import predict_customer_purchase_segment
			# Call centralized model_api with customer id
			segment_result = predict_customer_purchase_segment(self.customer)
			# model_api returns dict like {"segment": "..."} or {"error":...}
			if isinstance(segment_result, dict):
				seg = segment_result.get("segment") or segment_result.get("error") or "Unknown"
			else:
				seg = segment_result or "Unknown"
			self.purchase_behavior_segment = seg
			frappe.logger().info(
				f"Segment predicted for {self.customer}: {self.purchase_behavior_segment}"
			)
		except Exception as e:
			import traceback
			tb = traceback.format_exc()
			frappe.log_error(
				message=f"Segment prediction error: {str(e)}\nTraceback:\n{tb}",
				title="Segment Prediction Error"
			)
			self.purchase_behavior_segment = "Error - See Error Log"
	
	def analyze_purchase_trend(self):
		"""Analyze purchase trend over time"""
		try:
			if not self.total_purchases or self.total_purchases < 2:
				self.purchase_trend = "New Customer" if self.total_purchases == 1 else "Inactive"
				return
			
			# Get revenue for recent periods
			query = """
				SELECT
					SUM(CASE WHEN posting_date >= DATE_SUB(CURDATE(), INTERVAL 3 MONTH)
						THEN grand_total ELSE 0 END) as recent_3m,
					SUM(CASE WHEN posting_date >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
						AND posting_date < DATE_SUB(CURDATE(), INTERVAL 3 MONTH)
						THEN grand_total ELSE 0 END) as prev_3m,
					SUM(CASE WHEN posting_date >= DATE_SUB(CURDATE(), INTERVAL 12 MONTH)
						AND posting_date < DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
						THEN grand_total ELSE 0 END) as prev_6m
				FROM `tabSales Invoice`
				WHERE customer = %s AND docstatus = 1
			"""
			
			result = frappe.db.sql(query, (self.customer,), as_dict=True)
			
			if not result:
				self.purchase_trend = "Inactive"
				return
			
			r = result[0]
			recent_3m = flt(r.recent_3m)
			prev_3m = flt(r.prev_3m)
			
			# Determine trend
			if self.recency_days > 180:
				self.purchase_trend = "Inactive"
			elif recent_3m > prev_3m * 1.2:
				self.purchase_trend = "Increasing"
			elif recent_3m < prev_3m * 0.8 and prev_3m > 0:
				self.purchase_trend = "Decreasing"
			else:
				self.purchase_trend = "Stable"
			
		except Exception as e:
			frappe.log_error(
				message=f"Trend analysis error: {str(e)}",
				title="Trend Analysis Error"
			)
			self.purchase_trend = "Unknown"
	
	def predict_next_purchase(self):
		"""Predict next purchase date based on historical patterns"""
		try:
			if not self.total_purchases or self.total_purchases < 2:
				self.next_purchase_prediction = None
				return
			
			# Get all invoice dates for this customer
			invoice_dates = frappe.db.sql("""
				SELECT posting_date
				FROM `tabSales Invoice`
				WHERE customer = %s AND docstatus = 1
				ORDER BY posting_date
			""", (self.customer,), as_dict=True)
			
			if len(invoice_dates) < 2:
				return
			
			# Calculate average days between purchases
			total_days = 0
			count = 0
			
			for i in range(1, len(invoice_dates)):
				days_diff = date_diff(
					invoice_dates[i].posting_date,
					invoice_dates[i-1].posting_date
				)
				if days_diff > 0:
					total_days += days_diff
					count += 1
			
			if count > 0:
				avg_days_between = total_days / count
				next_date = add_days(self.last_purchase_date, int(avg_days_between))
				self.next_purchase_prediction = getdate(next_date)
			
		except Exception as e:
			frappe.log_error(
				message=f"Next purchase prediction error: {str(e)}",
				title="Next Purchase Prediction Error"
			)
			self.next_purchase_prediction = None
	
	def generate_recommendations(self):
		"""Generate product and marketing recommendations"""
		try:
			# Product recommendations based on purchase history
			self._generate_product_recommendations()
			
			# Marketing recommendations based on segment
			self._generate_marketing_recommendations()
			
		except Exception as e:
			frappe.log_error(
				message=f"Recommendations generation error: {str(e)}",
				title="Recommendations Error"
			)
	
	def _generate_product_recommendations(self):
		"""Generate product recommendations based on purchase history"""
		try:
			# Get top purchased items
			top_items = frappe.db.sql("""
				SELECT 
					sii.item_code,
					sii.item_name,
					SUM(sii.qty) as total_qty,
					COUNT(DISTINCT si.name) as order_count
				FROM `tabSales Invoice` si
				INNER JOIN `tabSales Invoice Item` sii ON si.name = sii.parent
				WHERE si.customer = %s AND si.docstatus = 1
				GROUP BY sii.item_code, sii.item_name
				ORDER BY total_qty DESC
				LIMIT 5
			""", (self.customer,), as_dict=True)
			
			if top_items:
				recommendations = []
				for item in top_items:
					recommendations.append(
						f"• {item.item_name} (ordered {item.order_count}x)"
					)
				
				self.product_recommendations = "\n".join(recommendations)
			else:
				self.product_recommendations = "No purchase history available"
			
		except Exception as e:
			frappe.logger().warning(f"Product recommendations error: {str(e)}")
			self.product_recommendations = "Unable to generate recommendations"
	
	def _generate_marketing_recommendations(self):
		"""Generate marketing recommendations based on segment"""
		segment = self.purchase_behavior_segment or self.customer_segment
		
		recommendations_map = {
			"Champions": "VIP treatment, early access to new products, exclusive offers",
			"Loyal Customers": "Loyalty rewards, referral programs, appreciation gifts",
			"Potential Loyalists": "Membership programs, product education, cross-sell opportunities",
			"Recent Customers": "Onboarding campaigns, product recommendations, satisfaction surveys",
			"At Risk": "Win-back campaigns, special offers, feedback requests",
			"Can't Lose Them": "Urgent intervention, dedicated account manager, special pricing",
			"Hibernating": "Re-engagement campaigns, new product announcements, limited-time offers",
			"Lost": "Win-back incentives, survey for exit reasons, competitive analysis",
			"Promising": "Nurture campaigns, educational content, cross-sell suggestions",
			"Potential Loyal": "Engagement programs, loyalty incentives, personalized offers",
			"Low-Value / Occasional": "Value bundles, promotional offers, product education",
			"Loyal / VIP": "Premium service, exclusive access, strategic partnership opportunities"
		}
		
		self.custom_recommendations = recommendations_map.get(
			segment,
			"Standard engagement and monitoring recommended"
		)


# Whitelisted API methods

@frappe.whitelist()
def get_customer_purchase_analytics(customer: str) -> Dict:
	"""Get or create purchase analytics for a customer"""
	try:
		existing = frappe.get_all(
			"Customer Purchase Analytics",
			filters={"customer": customer},
			fields=["name", "docstatus"],
			order_by="modified desc",
			limit=1
		)
		
		if existing and existing[0].docstatus == 1:
			doc = frappe.get_doc("Customer Purchase Analytics", existing[0].name)
			return doc.as_dict()
		else:
			doc = frappe.new_doc("Customer Purchase Analytics")
			doc.customer = customer
			return doc.as_dict()
			
	except Exception as e:
		frappe.log_error(f"Get purchase analytics error: {str(e)}")
		frappe.throw(f"Error: {str(e)}")


@frappe.whitelist()
def refresh_purchase_analytics(docname: str) -> Dict:
	"""Refresh purchase analytics by creating new document"""
	try:
		old_doc = frappe.get_doc("Customer Purchase Analytics", docname)
		
		if old_doc.docstatus != 1:
			frappe.throw("Document must be submitted first")
		
		old_doc.cancel()
		
		new_doc = frappe.new_doc("Customer Purchase Analytics")
		new_doc.customer = old_doc.customer
		new_doc.insert()
		new_doc.submit()
		
		frappe.msgprint(
			f"Purchase analytics refreshed: {new_doc.name}",
			indicator="green", alert=True
		)
		
		return new_doc.as_dict()
		
	except Exception as e:
		frappe.log_error(f"Refresh error: {str(e)}")
		frappe.throw(f"Error: {str(e)}")


@frappe.whitelist()
def get_rfm_distribution() -> Dict:
	"""Get distribution of customers across RFM segments"""
	try:
		segments = frappe.db.sql("""
			SELECT customer_segment, COUNT(*) as count
			FROM `tabCustomer Purchase Analytics`
			WHERE docstatus = 1 AND customer_segment IS NOT NULL
			GROUP BY customer_segment
			ORDER BY count DESC
		""", as_dict=True)
		
		total = sum([s["count"] for s in segments])
		
		distribution = []
		for segment in segments:
			distribution.append({
				"segment": segment["customer_segment"],
				"count": segment["count"],
				"percentage": round((segment["count"] / total * 100), 2) if total > 0 else 0
			})
		
		return {"distribution": distribution, "total": total}
		
	except Exception as e:
		frappe.log_error(f"RFM distribution error: {str(e)}")
		return {}


@frappe.whitelist()
def bulk_generate_purchase_analytics(customers: str = None) -> Dict:
	"""Generate purchase analytics for multiple customers"""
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
					"Customer Purchase Analytics",
					{"customer": customer, "docstatus": 1}
				)
				
				if not existing:
					doc = frappe.new_doc("Customer Purchase Analytics")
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