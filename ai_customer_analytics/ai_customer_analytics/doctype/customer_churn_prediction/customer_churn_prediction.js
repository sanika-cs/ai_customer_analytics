// Copyright (c) 2025, TBO and contributors
// For license information, please see license.txt

frappe.ui.form.on('Customer Churn Prediction', {
	refresh: function(frm) {
		// Add custom buttons
		if (frm.doc.docstatus === 1) {
			// Refresh Prediction button
			frm.add_custom_button(__('Refresh Prediction'), function() {
				frappe.call({
					method: 'customer_payment_analytics.customer_payment_analytics.doctype.customer_churn_prediction.customer_churn_prediction.refresh_churn_prediction',
					args: {
						docname: frm.doc.name
					},
					callback: function(r) {
						if (r.message) {
							frappe.msgprint(__('Churn prediction refreshed successfully'));
							frappe.set_route('Form', 'Customer Churn Prediction', r.message.name);
						}
					}
				});
			}, __('Actions'));
			
			// View Customer button
			frm.add_custom_button(__('View Customer'), function() {
				frappe.set_route('Form', 'Customer', frm.doc.customer);
			}, __('Actions'));
			
			// Show High Risk Customers
			frm.add_custom_button(__('View All High Risk'), function() {
				frappe.call({
					method: 'customer_payment_analytics.customer_payment_analytics.doctype.customer_churn_prediction.customer_churn_prediction.get_high_risk_customers',
					args: {
						limit: 50
					},
					callback: function(r) {
						if (r.message && r.message.customers) {
							show_high_risk_dialog(r.message.customers);
						}
					}
				});
			}, __('Reports'));
		}
		
		// Set indicators and styling
		if (frm.doc.docstatus === 1) {
			set_churn_indicators(frm);
			show_churn_dashboard(frm);
		}
	},
	
	customer: function(frm) {
		// Fetch customer details when customer is selected
		if (frm.doc.customer) {
			frappe.call({
				method: 'frappe.client.get',
				args: {
					doctype: 'Customer',
					name: frm.doc.customer
				},
				callback: function(r) {
					if (r.message) {
						frm.set_value('customer_name', r.message.customer_name);
						frm.set_value('territory', r.message.territory);
						frm.set_value('customer_group', r.message.customer_group);
						frm.set_value('customer_type', r.message.customer_type);
					}
				}
			});
		}
	},
	
	before_submit: function(frm) {
		frappe.show_alert({
			message: __('Predicting churn probability... Please wait.'),
			indicator: 'blue'
		}, 5);
	}
});

function set_churn_indicators(frm) {
	// Set page indicator based on churn risk
	if (frm.doc.churn_risk_level) {
		let indicator = 'blue';
		let risk = frm.doc.churn_risk_level;
		
		if (risk === 'Critical' || risk === 'High') {
			indicator = 'red';
		} else if (risk === 'Moderate') {
			indicator = 'orange';
		} else if (risk === 'Low') {
			indicator = 'blue';
		} else if (risk === 'Very Low') {
			indicator = 'green';
		}
		
		frm.page.set_indicator(risk + ' Risk', indicator);
	}
	
	// Color code churn probability
	if (frm.doc.churn_probability !== null && frm.doc.churn_probability !== undefined) {
		let $prob_field = frm.get_field('churn_probability').$wrapper;
		let color = get_churn_color(frm.doc.churn_probability);
		$prob_field.find('.control-value').css({
			'color': color,
			'font-weight': 'bold',
			'font-size': '18px'
		});
	}
	
	// Color code risk level
	if (frm.doc.churn_risk_level) {
		let $risk_field = frm.get_field('churn_risk_level').$wrapper;
		let color = get_risk_level_color(frm.doc.churn_risk_level);
		$risk_field.find('.control-value').css({
			'color': color,
			'font-weight': 'bold',
			'font-size': '16px'
		});
	}
}

function get_churn_color(probability) {
	if (probability >= 70) return '#e74c3c'; // Critical - Red
	if (probability >= 50) return '#e67e22'; // High - Orange-Red
	if (probability >= 30) return '#f39c12'; // Moderate - Orange
	if (probability >= 15) return '#3498db'; // Low - Blue
	return '#2ecc71'; // Very Low - Green
}

function get_risk_level_color(risk_level) {
	const colors = {
		'Critical': '#e74c3c',
		'High': '#e67e22',
		'Moderate': '#f39c12',
		'Low': '#3498db',
		'Very Low': '#2ecc71'
	};
	return colors[risk_level] || '#95a5a6';
}

function show_churn_dashboard(frm) {
	// Create dashboard HTML
	let churn_prob = frm.doc.churn_probability || 0;
	let risk_level = frm.doc.churn_risk_level || 'Unknown';
	let recency = frm.doc.recency_days || 0;
	
	let html = `
		<div class="churn-prediction-dashboard" style="margin-top: 15px;">
			<!-- Alert Banner for High Risk -->
			${churn_prob >= 50 ? `
			<div class="alert alert-danger" style="margin-bottom: 15px;">
				<strong>⚠️ HIGH CHURN RISK DETECTED!</strong> Immediate action required to retain this customer.
			</div>
			` : ''}
			
			<!-- Main Metrics Row -->
			<div class="row">
				<div class="col-md-4">
					<div class="dashboard-card" style="background: ${get_churn_color(churn_prob)}; padding: 20px; border-radius: 5px; text-align: center; color: white;">
						<div style="font-size: 14px; opacity: 0.9;">CHURN PROBABILITY</div>
						<div style="font-size: 36px; font-weight: bold; margin: 10px 0;">${churn_prob.toFixed(1)}%</div>
						<div style="font-size: 12px; opacity: 0.8;">${risk_level} Risk</div>
					</div>
				</div>
				<div class="col-md-4">
					<div class="dashboard-card" style="background: ${get_recency_color(recency)}; padding: 20px; border-radius: 5px; text-align: center; color: white;">
						<div style="font-size: 14px; opacity: 0.9;">DAYS SINCE LAST PURCHASE</div>
						<div style="font-size: 36px; font-weight: bold; margin: 10px 0;">${recency}</div>
						<div style="font-size: 12px; opacity: 0.8;">${get_recency_label(recency)}</div>
					</div>
				</div>
				<div class="col-md-4">
					<div class="dashboard-card" style="background: #34495e; padding: 20px; border-radius: 5px; text-align: center; color: white;">
						<div style="font-size: 14px; opacity: 0.9;">TOTAL PURCHASES</div>
						<div style="font-size: 36px; font-weight: bold; margin: 10px 0;">${frm.doc.total_invoices || 0}</div>
						<div style="font-size: 12px; opacity: 0.8;">Orders</div>
					</div>
				</div>
			</div>
			
			<!-- Secondary Metrics Row -->
			<div class="row" style="margin-top: 15px;">
				<div class="col-md-3">
					<div style="background: #ecf0f1; padding: 15px; border-radius: 5px; text-align: center;">
						<div style="font-size: 11px; color: #7f8c8d;">LIFETIME VALUE</div>
						<div style="font-size: 20px; font-weight: bold; color: #2c3e50;">${format_currency(frm.doc.monetary_value || 0)}</div>
					</div>
				</div>
				<div class="col-md-3">
					<div style="background: #ecf0f1; padding: 15px; border-radius: 5px; text-align: center;">
						<div style="font-size: 11px; color: #7f8c8d;">PENDING RATIO</div>
						<div style="font-size: 20px; font-weight: bold; color: ${frm.doc.pending_ratio > 50 ? '#e74c3c' : '#2c3e50'};">${(frm.doc.pending_ratio || 0).toFixed(1)}%</div>
					</div>
				</div>
				<div class="col-md-3">
					<div style="background: #ecf0f1; padding: 15px; border-radius: 5px; text-align: center;">
						<div style="font-size: 11px; color: #7f8c8d;">CREDIT UTILIZATION</div>
						<div style="font-size: 20px; font-weight: bold; color: ${frm.doc.credit_utilization_rate > 70 ? '#e74c3c' : '#2c3e50'};">${(frm.doc.credit_utilization_rate || 0).toFixed(1)}%</div>
					</div>
				</div>
				<div class="col-md-3">
					<div style="background: #ecf0f1; padding: 15px; border-radius: 5px; text-align: center;">
						<div style="font-size: 11px; color: #7f8c8d;">RETURNS/REFUNDS</div>
						<div style="font-size: 20px; font-weight: bold; color: ${frm.doc.return_refund_frequency > 2 ? '#e74c3c' : '#2c3e50'};">${frm.doc.return_refund_frequency || 0}</div>
					</div>
				</div>
			</div>
			
			<!-- Risk Gauge Chart -->
			<div class="row" style="margin-top: 15px;">
				<div class="col-md-12">
					<div style="background: #fff; padding: 15px; border: 1px solid #ddd; border-radius: 5px;">
						<h5 style="margin-top: 0;">Churn Risk Gauge</h5>
						<div id="churn-risk-gauge"></div>
					</div>
				</div>
			</div>
		</div>
	`;
	
	// Add to form
	frm.dashboard.add_section(html, __('Churn Prediction Overview'));
	
	// Draw gauge chart
	setTimeout(function() {
		draw_churn_gauge(churn_prob);
	}, 100);
}

function get_recency_color(days) {
	if (days <= 30) return '#2ecc71'; // Green
	if (days <= 60) return '#3498db'; // Blue
	if (days <= 90) return '#f39c12'; // Orange
	return '#e74c3c'; // Red
}

function get_recency_label(days) {
	if (days <= 30) return 'Active Customer';
	if (days <= 60) return 'Recent Customer';
	if (days <= 90) return 'At Risk of Inactivity';
	return 'Inactive - Urgent!';
}

function draw_churn_gauge(probability) {
	let gauge_container = document.getElementById('churn-risk-gauge');
	if (!gauge_container) return;
	
	// Simple progress bar gauge
	let color = get_churn_color(probability);
	gauge_container.innerHTML = `
		<div style="position: relative; height: 40px; background: #ecf0f1; border-radius: 20px; overflow: hidden;">
			<div style="position: absolute; left: 0; top: 0; height: 100%; width: ${probability}%; background: ${color}; transition: width 1s ease;"></div>
			<div style="position: absolute; width: 100%; text-align: center; line-height: 40px; font-weight: bold; color: #2c3e50;">
				${probability.toFixed(1)}% Churn Risk
			</div>
		</div>
		<div style="display: flex; justify-content: space-between; margin-top: 5px; font-size: 11px; color: #7f8c8d;">
			<span>0% (Safe)</span>
			<span>25%</span>
			<span>50%</span>
			<span>75%</span>
			<span>100% (Critical)</span>
		</div>
	`;
}

function show_high_risk_dialog(customers) {
	// Create dialog to show high risk customers
	let html = '<table class="table table-bordered"><thead><tr><th>Customer</th><th>Churn %</th><th>Risk Level</th><th>Recency</th><th>Action</th></tr></thead><tbody>';
	
	customers.forEach(function(customer) {
		html += `<tr>
			<td>${customer.customer_name}</td>
			<td style="color: ${get_churn_color(customer.churn_probability)}; font-weight: bold;">${customer.churn_probability.toFixed(1)}%</td>
			<td><span class="indicator ${get_indicator_class(customer.churn_risk_level)}">${customer.churn_risk_level}</span></td>
			<td>${customer.recency_days} days</td>
			<td><a href="/app/customer/${customer.customer}">View</a></td>
		</tr>`;
	});
	
	html += '</tbody></table>';
	
	frappe.msgprint({
		title: __('High Risk Customers'),
		message: html,
		wide: true
	});
}

function get_indicator_class(risk_level) {
	const classes = {
		'Critical': 'red',
		'High': 'orange',
		'Moderate': 'yellow',
		'Low': 'blue',
		'Very Low': 'green'
	};
	return classes[risk_level] || 'gray';
}

// Utility function to format currency
function format_currency(value) {
	return frappe.format(value, {fieldtype: 'Currency'});
}

// Helper to set query filters
frappe.ui.form.on('Customer Churn Prediction', {
	onload: function(frm) {
		// Set query for customer
		frm.set_query('customer', function() {
			return {
				filters: {
					disabled: 0
				}
			};
		});
	}
});