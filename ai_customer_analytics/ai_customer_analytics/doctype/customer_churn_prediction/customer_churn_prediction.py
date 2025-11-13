# Copyright (c) 2025, TBO and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt, getdate, date_diff, nowdate, add_days
import json
from typing import Dict, Optional, Tuple

class CustomerChurnPrediction(Document):
	"""
	Customer Churn Prediction DocType - ML-Based Churn Analysis
	
	Features:
	- ML-based churn probability prediction
	- Customer behavior analysis
	- Churn risk indicators
	- Retention recommendations
	- Historical pattern analysis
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
			self.calculate_customer_metrics()
			self.predict_churn()
			self.analyze_churn_factors()
			self.generate_retention_strategy()
			self.db_update()
			
			frappe.logger().info(
				f"Churn Prediction submitted for {self.customer}"
			)
			
		except Exception as e:
			frappe.log_error(
				message=f"Error in on_submit for {self.customer}: {str(e)}",
				title="Customer Churn Prediction Error"
			)
			frappe.throw(
				f"Error calculating churn prediction: {str(e)}\n"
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
	
	def calculate_customer_metrics(self):
		"""Calculate comprehensive customer metrics for churn prediction"""
		try:
			# Main query for customer metrics
			query = """
				SELECT
					-- Invoice Metrics
					COUNT(DISTINCT si.name) AS total_invoices,
					SUM(si.grand_total) AS total_invoice_amount,
					SUM(si.grand_total - si.outstanding_amount) AS total_paid_amount,
					SUM(si.outstanding_amount) AS total_pending_amount,
					
					-- Payment Ratios
					CASE 
						WHEN SUM(si.grand_total) > 0 
						THEN (SUM(si.grand_total - si.outstanding_amount) / SUM(si.grand_total)) * 100
						ELSE 0
					END AS paid_ratio,
					CASE 
						WHEN SUM(si.grand_total) > 0 
						THEN (SUM(si.outstanding_amount) / SUM(si.grand_total)) * 100
						ELSE 0
					END AS pending_ratio,
					
					-- Time Metrics
					MAX(si.posting_date) AS last_invoice_date,
					DATEDIFF(CURDATE(), MAX(si.posting_date)) AS recency_days,
					
					-- Frequency & Monetary
					COUNT(DISTINCT si.name) AS frequency_value,
					SUM(si.grand_total) AS monetary_value,
					
					-- Returns/Refunds
					SUM(CASE WHEN si.is_return = 1 THEN 1 ELSE 0 END) AS return_count,
					
					-- Credit Utilization (pending / total ratio)
					CASE 
						WHEN SUM(si.grand_total) > 0 
						THEN (SUM(si.outstanding_amount) / SUM(si.grand_total)) * 100
						ELSE 0
					END AS credit_utilization_rate
					
				FROM `tabSales Invoice` si
				WHERE si.customer = %s
					AND si.docstatus = 1
				GROUP BY si.customer
			"""
			
			result = frappe.db.sql(query, (self.customer,), as_dict=True)
			
			if not result:
				frappe.msgprint(
					f"No invoice history found for {self.customer}. Churn prediction may be inaccurate.",
					indicator="orange", alert=True
				)
				self._set_default_metrics()
				return
			
			r = result[0]
			
			# Update metrics
			self.total_invoices = int(r.total_invoices or 0)
			self.total_invoice_amount = flt(r.total_invoice_amount or 0)
			self.total_paid_amount = flt(r.total_paid_amount or 0)
			self.total_pending_amount = flt(r.total_pending_amount or 0)
			self.paid_ratio = flt(r.paid_ratio or 0, 2)
			self.pending_ratio = flt(r.pending_ratio or 0, 2)
			self.recency_days = int(r.recency_days or 9999)
			self.last_invoice_date = r.last_invoice_date
			self.frequency_value = int(r.frequency_value or 0)
			self.monetary_value = flt(r.monetary_value or 0)
			self.return_refund_frequency = int(r.return_count or 0)
			self.credit_utilization_rate = flt(r.credit_utilization_rate or 0, 2)
			
			# Calculate additional metrics
			if self.total_invoices > 0:
				self.avg_invoice_value = flt(self.total_invoice_amount / self.total_invoices, 2)
			else:
				self.avg_invoice_value = 0
			
			frappe.logger().info(
				f"Customer metrics calculated for {self.customer}: "
				f"Invoices={self.total_invoices}, Recency={self.recency_days} days"
			)
			
		except Exception as e:
			frappe.log_error(
				message=f"Customer metrics error: {str(e)}",
				title="Customer Metrics Error"
			)
			raise
	
	def _set_default_metrics(self):
		"""Set default values when no data exists"""
		self.total_invoices = 0
		self.total_invoice_amount = 0
		self.total_paid_amount = 0
		self.total_pending_amount = 0
		self.paid_ratio = 0
		self.pending_ratio = 0
		self.recency_days = 9999
		self.frequency_value = 0
		self.monetary_value = 0
		self.return_refund_frequency = 0
		self.credit_utilization_rate = 0
		self.avg_invoice_value = 0
	
	# def predict_churn(self):
	# 	"""Predict churn probability using ML model"""
	# 	try:
	# 		app_path = frappe.get_app_path("ai_customer_analytics")
	# 		model_path = os.path.join(app_path, "models", "customer_churn_pipeline.pkl")
			
	# 		if not os.path.exists(model_path):
	# 			frappe.log_error(
	# 				f"Churn prediction model not found at: {model_path}",
	# 				"Model Missing"
	# 			)
	# 			self.churn_probability = 0
	# 			self.churn_risk_level = "Unknown - Model Not Found"
	# 			return
			
	# 		# Load model
	# 		with open(model_path, 'rb') as f:
	# 			churn_model = pickle.load(f)
			
	# 		# Prepare features based on model training
	# 		# Features: numeric + categorical
	# 		features_dict = {
	# 			'total_invoices': flt(self.total_invoices),
	# 			'avg_invoice_value': flt(self.avg_invoice_value),
	# 			'recency_days': flt(self.recency_days),
	# 			'paid_ratio': flt(self.paid_ratio),
	# 			'frequency_value': flt(self.frequency_value),
	# 			'monetary_value': flt(self.monetary_value),
	# 			'customer_group': self.customer_group or 'Unknown',
	# 			'territory': self.territory or 'Unknown'
	# 		}			# Convert to DataFrame (model expects DataFrame)
	# 		import pandas as pd
	# 		features_df = pd.DataFrame([features_dict])
			
	# 		# Predict probability
	# 		churn_proba = churn_model.predict_proba(features_df)[0]
			
	# 		# Get probability of churn (class 1)
	# 		if len(churn_proba) >= 2:
	# 			self.churn_probability = flt(churn_proba[1] * 100, 2)
	# 		else:
	# 			self.churn_probability = flt(churn_proba[0] * 100, 2)
			
	# 		# Determine risk level
	# 		self.churn_risk_level = self._determine_churn_risk(self.churn_probability)
			
	# 		# Set churn status
	# 		if self.churn_probability >= 50:
	# 			self.churn_status = "High Risk"
	# 		elif self.churn_probability >= 30:
	# 			self.churn_status = "Moderate Risk"
	# 		else:
	# 			self.churn_status = "Low Risk"
			
	# 		frappe.logger().info(
	# 			f"Churn predicted for {self.customer}: "
	# 			f"Probability={self.churn_probability}%, Level={self.churn_risk_level}"
	# 		)
			
	# 	except Exception as e:
	# 		frappe.log_error(
	# 			message=f"Churn prediction error: {str(e)}",
	# 			title="Churn Prediction Error"
	# 		)
	# 		self.churn_probability = 0
	# 		self.churn_risk_level = "Error - See Error Log"
	# 		self.churn_status = "Unknown"
	
	

	def predict_churn(self):
		"""Predict churn probability using ML model via model_api"""
		try:
			# Import the prediction function from model_api
			from ai_customer_analytics.api.model_api import predict_customer_churn
			
			# Prepare customer metrics from current document
			customer_metrics = {
				'total_invoices': float(self.total_invoices or 0),
				'avg_invoice_value': float(self.avg_invoice_value or 0),
				'recency_days': float(self.recency_days or 9999),
				'paid_ratio': float(self.paid_ratio or 0),
				'frequency_value': float(self.frequency_value or 0),
				'monetary_value': float(self.monetary_value or 0),
				'customer_group': self.customer_group or 'Unknown',
				'territory': self.territory or 'Unknown'
			}
			
			frappe.logger().info(f"[CHURN DOCTYPE] Calling API for {self.customer} with metrics: {customer_metrics}")
			
			# Call the centralized prediction function
			result = predict_customer_churn(
				customer_id=self.customer,
				customer_metrics=customer_metrics
			)
			
			if result.get('error'):
				frappe.logger().warning(f"[CHURN DOCTYPE] API returned error: {result['error']}")
				self.churn_probability = 0
				self.churn_risk_level = f"Error: {result['error']}"
				self.churn_status = "Unknown"
			else:
				# Update document fields with API results
				self.churn_probability = result.get('churn_probability', 0)
				self.churn_risk_level = result.get('churn_risk_level', 'Unknown')
				self.churn_status = result.get('churn_status', 'Unknown')
				
				frappe.logger().info(
					f"[CHURN DOCTYPE SUCCESS] {self.customer}: "
					f"Probability={self.churn_probability}%, "
					f"Status={self.churn_status}, "
					f"Risk={self.churn_risk_level}"
				)
			
		except ImportError as ie:
			frappe.log_error(
				message=f"Import error in churn prediction: {str(ie)}",
				title="Churn Prediction Import Error"
			)
			self.churn_probability = 0
			self.churn_risk_level = "Import Error"
			self.churn_status = "Unknown"
			
		except Exception as e:
			frappe.log_error(
				message=f"Churn prediction error for {self.customer}: {str(e)}",
				title="Churn Prediction Error"
			)
			self.churn_probability = 0
			self.churn_risk_level = "Error - See Error Log"
			self.churn_status = "Unknown"

	def _determine_churn_risk(self, probability: float) -> str:
		"""Determine churn risk level from probability"""
		if probability >= 70:
			return "Critical"
		elif probability >= 50:
			return "High"
		elif probability >= 30:
			return "Moderate"
		elif probability >= 15:
			return "Low"
		else:
			return "Very Low"
	
	def analyze_churn_factors(self):
		"""Analyze factors contributing to churn risk"""
		try:
			factors = []
			
			# High recency (not purchasing recently)
			if self.recency_days > 90:
				factors.append(f"No purchase in {self.recency_days} days")
			
			# Low frequency
			if self.frequency_value < 3:
				factors.append(f"Low purchase frequency ({self.frequency_value} orders)")
			
			# High pending ratio
			if self.pending_ratio > 50:
				factors.append(f"High pending amount ({self.pending_ratio:.1f}%)")
			
			# High credit utilization
			if self.credit_utilization_rate > 70:
				factors.append(f"High credit utilization ({self.credit_utilization_rate:.1f}%)")
			
			# Returns/refunds
			if self.return_refund_frequency > 2:
				factors.append(f"Multiple returns/refunds ({self.return_refund_frequency})")
			
			# Low monetary value
			if self.monetary_value < 10000:
				factors.append(f"Low lifetime value (₹{self.monetary_value:.2f})")
			
			# Decreasing engagement
			if self.recency_days > 60 and self.frequency_value < 5:
				factors.append("Declining engagement pattern")
			
			self.churn_factors = "\n".join([f"• {factor}" for factor in factors]) if factors else "No significant churn factors detected"
			
		except Exception as e:
			frappe.logger().warning(f"Churn factors analysis error: {str(e)}")
			self.churn_factors = "Unable to analyze factors"
	
	def generate_retention_strategy(self):
		"""Generate retention strategies based on churn risk"""
		try:
			risk_level = self.churn_risk_level or "Unknown"
			
			strategies = {
				"Critical": """🚨 IMMEDIATE ACTION REQUIRED:
1. Executive intervention - assign senior account manager
2. Schedule urgent meeting within 24-48 hours
3. Conduct exit risk assessment survey
4. Offer special retention package with significant incentives
5. Address all pending issues immediately
6. Consider C-level engagement
7. Implement daily monitoring
8. Prepare recovery plan if churn occurs""",
				
				"High": """⚠️ URGENT INTERVENTION NEEDED:
1. Assign dedicated relationship manager
2. Schedule meeting within 1 week
3. Conduct satisfaction survey
4. Review and address pain points
5. Offer loyalty incentives or discounts
6. Increase touchpoints (weekly check-ins)
7. Fast-track any pending issues
8. Consider custom solutions/packages""",
				
				"Moderate": """📊 PROACTIVE ENGAGEMENT REQUIRED:
1. Increase engagement frequency (bi-weekly check-ins)
2. Send personalized communications
3. Offer relevant product recommendations
4. Conduct quarterly business review
5. Share success stories and best practices
6. Provide training or support if needed
7. Monitor for warning signs
8. Consider loyalty program enrollment""",
				
				"Low": """✅ MAINTAIN & NURTURE:
1. Continue regular engagement (monthly touchpoints)
2. Share valuable content and updates
3. Request feedback periodically
4. Recognize and appreciate loyalty
5. Provide excellent service consistently
6. Monitor satisfaction metrics
7. Cross-sell/upsell appropriately""",
				
				"Very Low": """🌟 STRENGTHEN RELATIONSHIP:
1. Maintain standard engagement
2. Share relevant updates and news
3. Annual satisfaction check
4. Continue excellent service
5. Leverage as reference customer
6. Explore advocacy opportunities
7. Consider case study development"""
			}
			
			self.retention_strategy = strategies.get(
				risk_level,
				"Standard customer retention practices recommended"
			)
			
			# Additional quick wins
			quick_wins = []
			if self.pending_ratio > 30:
				quick_wins.append("• Offer payment plan for outstanding amount")
			if self.recency_days > 60:
				quick_wins.append("• Send personalized re-engagement campaign")
			if self.return_refund_frequency > 0:
				quick_wins.append("• Address product/service quality concerns")
			if self.frequency_value < 3:
				quick_wins.append("• Offer first-purchase incentive for next order")
			
			if quick_wins:
				self.quick_wins = "\n".join(quick_wins)
			else:
				self.quick_wins = "Continue current engagement approach"
			
		except Exception as e:
			frappe.logger().warning(f"Retention strategy error: {str(e)}")
			self.retention_strategy = "Unable to generate strategy"
			self.quick_wins = "Manual review recommended"


# Whitelisted API methods

@frappe.whitelist()
def get_customer_churn_prediction(customer: str) -> Dict:
	"""Get or create churn prediction for a customer"""
	try:
		existing = frappe.get_all(
			"Customer Churn Prediction",
			filters={"customer": customer},
			fields=["name", "docstatus"],
			order_by="modified desc",
			limit=1
		)
		
		if existing and existing[0].docstatus == 1:
			doc = frappe.get_doc("Customer Churn Prediction", existing[0].name)
			return doc.as_dict()
		else:
			doc = frappe.new_doc("Customer Churn Prediction")
			doc.customer = customer
			return doc.as_dict()
			
	except Exception as e:
		frappe.log_error(f"Get churn prediction error: {str(e)}")
		frappe.throw(f"Error: {str(e)}")


@frappe.whitelist()
def refresh_churn_prediction(docname: str) -> Dict:
	"""Refresh churn prediction by creating new document"""
	try:
		old_doc = frappe.get_doc("Customer Churn Prediction", docname)
		
		if old_doc.docstatus != 1:
			frappe.throw("Document must be submitted first")
		
		old_doc.cancel()
		
		new_doc = frappe.new_doc("Customer Churn Prediction")
		new_doc.customer = old_doc.customer
		new_doc.insert()
		new_doc.submit()
		
		frappe.msgprint(
			f"Churn prediction refreshed: {new_doc.name}",
			indicator="green", alert=True
		)
		
		return new_doc.as_dict()
		
	except Exception as e:
		frappe.log_error(f"Refresh error: {str(e)}")
		frappe.throw(f"Error: {str(e)}")


@frappe.whitelist()
def get_churn_risk_distribution() -> Dict:
	"""Get distribution of customers across churn risk levels"""
	try:
		risks = frappe.db.sql("""
			SELECT churn_risk_level, COUNT(*) as count,
				AVG(churn_probability) as avg_probability
			FROM `tabCustomer Churn Prediction`
			WHERE docstatus = 1 AND churn_risk_level IS NOT NULL
			GROUP BY churn_risk_level
			ORDER BY 
				CASE churn_risk_level
					WHEN 'Critical' THEN 1
					WHEN 'High' THEN 2
					WHEN 'Moderate' THEN 3
					WHEN 'Low' THEN 4
					WHEN 'Very Low' THEN 5
					ELSE 6
				END
		""", as_dict=True)
		
		total = sum([r["count"] for r in risks])
		
		distribution = []
		for risk in risks:
			distribution.append({
				"risk_level": risk["churn_risk_level"],
				"count": risk["count"],
				"percentage": round((risk["count"] / total * 100), 2) if total > 0 else 0,
				"avg_probability": round(risk["avg_probability"], 2)
			})
		
		return {"distribution": distribution, "total": total}
		
	except Exception as e:
		frappe.log_error(f"Churn distribution error: {str(e)}")
		return {}


@frappe.whitelist()
def bulk_generate_churn_predictions(customers: str = None) -> Dict:
	"""Generate churn predictions for multiple customers"""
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
					"Customer Churn Prediction",
					{"customer": customer, "docstatus": 1}
				)
				
				if not existing:
					doc = frappe.new_doc("Customer Churn Prediction")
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


@frappe.whitelist()
def get_high_risk_customers(limit: int = 20) -> Dict:
	"""Get list of high-risk churn customers"""
	try:
		customers = frappe.db.sql("""
			SELECT 
				customer, customer_name, churn_probability,
				churn_risk_level, churn_status, recency_days
			FROM `tabCustomer Churn Prediction`
			WHERE docstatus = 1
				AND churn_probability >= 50
			ORDER BY churn_probability DESC
			LIMIT %s
		""", (limit,), as_dict=True)
		
		return {"customers": customers, "count": len(customers)}
		
	except Exception as e:
		frappe.log_error(f"High risk customers error: {str(e)}")
		return {}