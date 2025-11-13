// Copyright (c) 2025, TBO and contributors
// For license information, please see license.txt

frappe.ui.form.on('Customer Purchase Analytics', {
	refresh: function(frm) {
		// Add custom buttons
		if (frm.doc.docstatus === 1) {
			// Refresh Analytics button
			frm.add_custom_button(__('Refresh Analytics'), function() {
				frappe.call({
					method: 'customer_payment_analytics.customer_payment_analytics.doctype.customer_purchase_analytics.customer_purchase_analytics.refresh_purchase_analytics',
					args: {
						docname: frm.doc.name
					},
					callback: function(r) {
						if (r.message) {
							frappe.msgprint(__('Purchase analytics refreshed successfully'));
							frappe.set_route('Form', 'Customer Purchase Analytics', r.message.name);
						}
					}
				});
			});
			
			// View Customer button
			frm.add_custom_button(__('View Customer'), function() {
				frappe.set_route('Form', 'Customer', frm.doc.customer);
			});
		}
		
		// Set page indicators based on segment
		if (frm.doc.docstatus === 1) {
			set_segment_indicator(frm);
			set_rfm_indicators(frm);
			set_trend_indicator(frm);
		}
		
		// Add dashboard if submitted
		if (frm.doc.docstatus === 1) {
			show_purchase_dashboard(frm);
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
					}
				}
			});
			
			// Show purchase summary
			show_customer_purchase_summary(frm);
		}
	},
	
	before_submit: function(frm) {
		frappe.show_alert({
			message: __('Calculating purchase analytics... Please wait.'),
			indicator: 'blue'
		}, 5);
	}
});

function set_segment_indicator(frm) {
	// Set indicator for ML-based segment
	if (frm.doc.purchase_behavior_segment) {
		let indicator = 'blue';
		let segment = frm.doc.purchase_behavior_segment;
		
		if (segment.includes('Loyal') || segment.includes('VIP')) {
			indicator = 'green';
		} else if (segment.includes('At-Risk') || segment.includes('Lost')) {
			indicator = 'red';
		} else if (segment.includes('Potential')) {
			indicator = 'orange';
		} else if (segment.includes('Low-Value')) {
			indicator = 'gray';
		}
		
		frm.page.set_indicator(segment, indicator);
	}
}

function set_rfm_indicators(frm) {
	// Color code RFM scores
	if (frm.doc.rfm_score) {
		let $rfm_field = frm.get_field('rfm_score').$wrapper;
		let color = get_rfm_color(frm.doc.rfm_score);
		$rfm_field.find('.control-value').css({
			'color': color,
			'font-weight': 'bold',
			'font-size': '16px'
		});
	}
	
	// Color code customer segment
	if (frm.doc.customer_segment) {
		let $segment_field = frm.get_field('customer_segment').$wrapper;
		let color = get_segment_color(frm.doc.customer_segment);
		$segment_field.find('.control-value').css({
			'color': color,
			'font-weight': 'bold'
		});
	}
}

function get_rfm_color(score) {
	if (score >= 4) return '#2ecc71'; // Green
	if (score >= 3) return '#3498db'; // Blue
	if (score >= 2) return '#f39c12'; // Orange
	return '#e74c3c'; // Red
}

function get_segment_color(segment) {
	const colors = {
		'Champions': '#2ecc71',
		'Loyal Customers': '#27ae60',
		'Potential Loyalists': '#3498db',
		'Recent Customers': '#1abc9c',
		'At Risk': '#f39c12',
		"Can't Lose Them": '#e74c3c',
		'Hibernating': '#95a5a6',
		'Lost': '#7f8c8d',
		'Promising': '#9b59b6'
	};
	return colors[segment] || '#34495e';
}

function set_trend_indicator(frm) {
	if (frm.doc.purchase_trend) {
		let $trend_field = frm.get_field('purchase_trend').$wrapper;
		let color = '#95a5a6';
		
		if (frm.doc.purchase_trend === 'Increasing') {
			color = '#2ecc71';
		} else if (frm.doc.purchase_trend === 'Decreasing') {
			color = '#e74c3c';
		} else if (frm.doc.purchase_trend === 'Stable') {
			color = '#3498db';
		}
		
		$trend_field.find('.control-value').css({
			'color': color,
			'font-weight': 'bold'
		});
	}
}

function show_customer_purchase_summary(frm) {
	if (!frm.doc.customer) return;
	
	frappe.call({
		method: 'frappe.client.get_list',
		args: {
			doctype: 'Sales Invoice',
			filters: {
				customer: frm.doc.customer,
				docstatus: 1
			},
			fields: ['name', 'grand_total']
		},
		callback: function(r) {
			if (r.message && r.message.length > 0) {
				let count = r.message.length;
				let total = r.message.reduce((sum, inv) => sum + (inv.grand_total || 0), 0);
				frappe.show_alert({
					message: __('Customer has {0} invoices worth {1}', 
						[count, format_currency(total)]),
					indicator: 'blue'
				}, 5);
			}
		}
	});
}

function show_purchase_dashboard(frm) {
	// Create dashboard HTML
	let html = `
		<div class="purchase-analytics-dashboard" style="margin-top: 15px;">
			<div class="row">
				<div class="col-md-3">
					<div class="dashboard-card" style="background: #ecf0f1; padding: 15px; border-radius: 5px; text-align: center;">
						<div style="font-size: 12px; color: #7f8c8d;">TOTAL PURCHASES</div>
						<div style="font-size: 24px; font-weight: bold; color: #2c3e50;">${frm.doc.total_purchases || 0}</div>
					</div>
				</div>
				<div class="col-md-3">
					<div class="dashboard-card" style="background: #ecf0f1; padding: 15px; border-radius: 5px; text-align: center;">
						<div style="font-size: 12px; color: #7f8c8d;">TOTAL VALUE</div>
						<div style="font-size: 24px; font-weight: bold; color: #2c3e50;">${format_currency(frm.doc.total_amount || 0)}</div>
					</div>
				</div>
				<div class="col-md-3">
					<div class="dashboard-card" style="background: #ecf0f1; padding: 15px; border-radius: 5px; text-align: center;">
						<div style="font-size: 12px; color: #7f8c8d;">AVG ORDER VALUE</div>
						<div style="font-size: 24px; font-weight: bold; color: #2c3e50;">${format_currency(frm.doc.average_order_value || 0)}</div>
					</div>
				</div>
				<div class="col-md-3">
					<div class="dashboard-card" style="background: ${get_recency_color(frm.doc.recency_days)}; padding: 15px; border-radius: 5px; text-align: center;">
						<div style="font-size: 12px; color: #fff;">DAYS SINCE LAST PURCHASE</div>
						<div style="font-size: 24px; font-weight: bold; color: #fff;">${frm.doc.recency_days || 0}</div>
					</div>
				</div>
			</div>
			<div class="row" style="margin-top: 15px;">
				<div class="col-md-12">
					<div style="background: #fff; padding: 15px; border: 1px solid #ddd; border-radius: 5px;">
						<h5 style="margin-top: 0;">RFM Score Breakdown</h5>
						<div class="row">
							<div class="col-md-4">
								<div style="text-align: center; padding: 10px;">
									<div style="font-size: 12px; color: #7f8c8d;">RECENCY</div>
									<div style="font-size: 18px; font-weight: bold;">${frm.doc.recency_days || 0} days</div>
								</div>
							</div>
							<div class="col-md-4">
								<div style="text-align: center; padding: 10px;">
									<div style="font-size: 12px; color: #7f8c8d;">FREQUENCY</div>
									<div style="font-size: 18px; font-weight: bold; color: ${get_rfm_color(frm.doc.frequency_score)};">${(frm.doc.frequency_score || 0).toFixed(2)}</div>
								</div>
							</div>
							<div class="col-md-4">
								<div style="text-align: center; padding: 10px;">
									<div style="font-size: 12px; color: #7f8c8d;">MONETARY</div>
									<div style="font-size: 18px; font-weight: bold; color: ${get_rfm_color(frm.doc.monetary_score)};">${(frm.doc.monetary_score || 0).toFixed(2)}</div>
								</div>
							</div>
						</div>
					</div>
				</div>
			</div>
		</div>
	`;
	
	// Add to form
	frm.dashboard.add_section(html, __('Purchase Analytics Overview'));
}

function get_recency_color(days) {
	if (days <= 30) return '#2ecc71'; // Green
	if (days <= 90) return '#3498db'; // Blue
	if (days <= 180) return '#f39c12'; // Orange
	return '#e74c3c'; // Red
}

// Helper functions
frappe.ui.form.on('Customer Purchase Analytics', {
	onload: function(frm) {
		// Set queries for link fields if needed
		frm.set_query('customer', function() {
			return {
				filters: {
					disabled: 0
				}
			};
		});
	}
});

// Chart for RFM visualization (optional enhancement)
function show_rfm_chart(frm) {
	if (!frm.doc.docstatus === 1) return;
	
	let data = {
		labels: ['Recency', 'Frequency', 'Monetary'],
		datasets: [{
			name: 'RFM Scores',
			values: [
				5 - (frm.doc.recency_days / 100), // Normalize recency
				frm.doc.frequency_score || 0,
				frm.doc.monetary_score || 0
			]
		}]
	};
	
	let chart = new frappe.Chart('#rfm-chart', {
		data: data,
		type: 'bar',
		height: 250,
		colors: ['#3498db']
	});
}

// Utility function to format currency
function format_currency(value) {
	return frappe.format(value, {fieldtype: 'Currency'});
}