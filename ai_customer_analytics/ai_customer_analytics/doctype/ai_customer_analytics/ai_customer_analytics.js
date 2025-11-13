// Copyright (c) 2025, TBO and contributors
// For license information, please see license.txt

frappe.ui.form.on('AI Customer Analytics', {
	refresh: function(frm) {
		// Add custom buttons
		if (frm.doc.docstatus === 1) {
			add_custom_buttons(frm);
		}
		
		// Set indicators and styling
		if (frm.doc.docstatus === 1) {
			set_page_indicators(frm);
			style_fields(frm);
			show_analytics_dashboard(frm);
		}
	},
	
	customer: function(frm) {
		if (frm.doc.customer) {
			// Fetch customer basics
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
		}
	},
	
	before_submit: function(frm) {
		frappe.show_alert({
			message: __('Calculating AI customer analytics... Please wait.'),
			indicator: 'blue'
		}, 5);
	}
});

function add_custom_buttons(frm) {
	// Refresh Analytics button
	frm.add_custom_button(__('Refresh Analytics'), function() {
		frappe.call({
			method: 'ai_customer_analytics.ai_customer_analytics.doctype.ai_customer_analytics.ai_customer_analytics.refresh_analytics',
			args: {
				docname: frm.doc.name
			},
			callback: function(r) {
				if (r.message) {
					frappe.msgprint(__('Analytics refreshed successfully'));
					frm.reload_doc();
				}
			}
		});
	}, __('Actions'));
	
	// View Customer button
	frm.add_custom_button(__('View Customer'), function() {
		frappe.set_route('Form', 'Customer', frm.doc.customer);
	}, __('Actions'));
	
	// Generate Report button
	frm.add_custom_button(__('Generate Report'), function() {
		show_analytics_report(frm);
	}, __('Reports'));
	
	// View High-Risk Customers button
	frm.add_custom_button(__('View High-Risk Customers'), function() {
		frappe.call({
			method: 'ai_customer_analytics.ai_customer_analytics.doctype.ai_customer_analytics.ai_customer_analytics.get_at_risk_customers',
			args: {
				risk_threshold: 50,
				limit: 50
			},
			callback: function(r) {
				if (r.message) {
					show_risk_customers_dialog(r.message);
				}
			}
		});
	}, __('Reports'));
}

function set_page_indicators(frm) {
	// Churn risk indicator
	if (frm.doc.churn_probability !== null && frm.doc.churn_probability !== undefined) {
		let churn_color = get_churn_color(frm.doc.churn_probability);
		frm.page.set_indicator(
			__('Churn Risk: {0}%', [frm.doc.churn_probability.toFixed(1)]),
			churn_color
		);
	}
	
	// Health status indicator (secondary)
	if (frm.doc.health_status) {
		let health_color = get_health_color(frm.doc.health_status);
		frm.dashboard.add_indicator(
			__('Health: {0}', [frm.doc.health_status]),
			health_color
		);
	}
	
	// Value tier indicator
	if (frm.doc.value_tier) {
		let value_color = get_value_color(frm.doc.value_tier);
		frm.dashboard.add_indicator(
			__('Tier: {0}', [frm.doc.value_tier]),
			value_color
		);
	}
}

function style_fields(frm) {
	// Style churn probability
	if (frm.doc.churn_probability !== null && frm.doc.churn_probability !== undefined) {
		let $churn_field = frm.get_field('churn_probability').$wrapper;
		let color = get_churn_color(frm.doc.churn_probability);
		$churn_field.find('.control-value').css({
			'color': color,
			'font-weight': 'bold',
			'font-size': '18px'
		});
	}
	
	// Style health score
	if (frm.doc.customer_health_score !== null && frm.doc.customer_health_score !== undefined) {
		let $health_field = frm.get_field('customer_health_score').$wrapper;
		let color = get_health_score_color(frm.doc.customer_health_score);
		$health_field.find('.control-value').css({
			'color': color,
			'font-weight': 'bold',
			'font-size': '18px'
		});
	}
	
	// Style CLV
	if (frm.doc.customer_lifetime_value !== null && frm.doc.customer_lifetime_value !== undefined) {
		let $clv_field = frm.get_field('customer_lifetime_value').$wrapper;
		$clv_field.find('.control-value').css({
			'font-weight': 'bold',
			'font-size': '16px',
			'color': '#2ecc71'
		});
	}
	
	// Style AI insights field
	let $insights_field = frm.get_field('ai_insights').$wrapper;
	$insights_field.find('.control-value').css({
		'background': '#f0f8ff',
		'border-left': '4px solid #4169e1',
		'padding': '12px',
		'border-radius': '4px',
		'font-style': 'italic'
	});
	
	// Style recommendations field
	let $reco_field = frm.get_field('action_recommendations').$wrapper;
	$reco_field.find('.control-value').css({
		'background': '#fffacd',
		'border-left': '4px solid #ffa500',
		'padding': '12px',
		'border-radius': '4px',
		'white-space': 'pre-line'
	});
}

function show_analytics_dashboard(frm) {
	let churn_prob = frm.doc.churn_probability || 0;
	let health_score = frm.doc.customer_health_score || 0;
	let clv = frm.doc.customer_lifetime_value || 0;
	
	let html = `
		<div class="ai-analytics-dashboard" style="margin-top: 15px;">
			<!-- Alert Banner for High Risk -->
			${churn_prob >= 50 ? `
			<div class="alert alert-danger" style="margin-bottom: 15px;">
				<strong>⚠️ HIGH CHURN RISK DETECTED!</strong> This customer requires immediate attention.
			</div>
			` : ''}
			
			${frm.doc.health_status === 'Critical' || frm.doc.health_status === 'Poor' ? `
			<div class="alert alert-warning" style="margin-bottom: 15px;">
				<strong>⚡ POOR CUSTOMER HEALTH!</strong> Customer relationship needs improvement.
			</div>
			` : ''}
			
			<!-- Main Metrics Cards -->
			<div class="row">
				<!-- Churn Risk Card -->
				<div class="col-md-3">
					<div style="background: ${get_churn_color(churn_prob)}; padding: 20px; border-radius: 8px; text-align: center; color: white; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
						<div style="font-size: 12px; opacity: 0.9; text-transform: uppercase;">CHURN RISK</div>
						<div style="font-size: 36px; font-weight: bold; margin: 10px 0;">${churn_prob.toFixed(1)}%</div>
						<div style="font-size: 12px; opacity: 0.8;">${frm.doc.churn_risk_level || 'Unknown'}</div>
					</div>
				</div>
				
				<!-- Health Score Card -->
				<div class="col-md-3">
					<div style="background: ${get_health_score_color(health_score)}; padding: 20px; border-radius: 8px; text-align: center; color: white; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
						<div style="font-size: 12px; opacity: 0.9; text-transform: uppercase;">HEALTH SCORE</div>
						<div style="font-size: 36px; font-weight: bold; margin: 10px 0;">${health_score.toFixed(0)}</div>
						<div style="font-size: 12px; opacity: 0.8;">${frm.doc.health_status || 'Unknown'}</div>
					</div>
				</div>
				
				<!-- CLV Card -->
				<div class="col-md-3">
					<div style="background: ${get_value_tier_bg(frm.doc.value_tier)}; padding: 20px; border-radius: 8px; text-align: center; color: white; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
						<div style="font-size: 12px; opacity: 0.9; text-transform: uppercase;">LIFETIME VALUE</div>
						<div style="font-size: 28px; font-weight: bold; margin: 10px 0;">${format_currency(clv)}</div>
						<div style="font-size: 12px; opacity: 0.8;">${frm.doc.value_tier || 'Unknown'}</div>
					</div>
				</div>
				
				<!-- Engagement Card -->
				<div class="col-md-3">
					<div style="background: ${get_engagement_color(frm.doc.engagement_status)}; padding: 20px; border-radius: 8px; text-align: center; color: white; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
						<div style="font-size: 12px; opacity: 0.9; text-transform: uppercase;">ENGAGEMENT</div>
						<div style="font-size: 24px; font-weight: bold; margin: 10px 0;">${frm.doc.engagement_status || 'Unknown'}</div>
						<div style="font-size: 12px; opacity: 0.8;">${frm.doc.recency_days || 0} days ago</div>
					</div>
				</div>
			</div>
			
			<!-- Secondary Metrics Row -->
			<div class="row" style="margin-top: 15px;">
				<div class="col-md-2">
					<div class="metric-card">
						<div class="metric-label">TOTAL ORDERS</div>
						<div class="metric-value">${frm.doc.total_orders || 0}</div>
					</div>
				</div>
				<div class="col-md-2">
					<div class="metric-card">
						<div class="metric-label">TOTAL REVENUE</div>
						<div class="metric-value">${format_currency(frm.doc.total_revenue || 0)}</div>
					</div>
				</div>
				<div class="col-md-2">
					<div class="metric-card">
						<div class="metric-label">AVG ORDER</div>
						<div class="metric-value">${format_currency(frm.doc.average_order_value || 0)}</div>
					</div>
				</div>
				<div class="col-md-2">
					<div class="metric-card">
						<div class="metric-label">OUTSTANDING</div>
						<div class="metric-value" style="color: ${frm.doc.outstanding_ratio > 30 ? '#e74c3c' : '#2c3e50'};">
							${format_currency(frm.doc.total_outstanding || 0)}
						</div>
					</div>
				</div>
				<div class="col-md-2">
					<div class="metric-card">
						<div class="metric-label">PAYMENT RISK</div>
						<div class="metric-value" style="color: ${get_payment_risk_color(frm.doc.payment_risk_level)};">
							${frm.doc.payment_risk_level || 'Unknown'}
						</div>
					</div>
				</div>
				<div class="col-md-2">
					<div class="metric-card">
						<div class="metric-label">REPEAT RATE</div>
						<div class="metric-value">${(frm.doc.repeat_purchase_rate || 0).toFixed(0)}%</div>
					</div>
				</div>
			</div>
			
			<!-- Health Score Gauge -->
			<div class="row" style="margin-top: 15px;">
				<div class="col-md-12">
					<div style="background: #fff; padding: 15px; border: 1px solid #ddd; border-radius: 5px;">
						<h5 style="margin-top: 0;">Customer Health Gauge</h5>
						<div id="health-gauge"></div>
					</div>
				</div>
			</div>
		</div>
		
		<style>
		.metric-card {
			background: #f8f9fa;
			padding: 12px;
			border-radius: 5px;
			text-align: center;
			border: 1px solid #e9ecef;
		}
		.metric-label {
			font-size: 10px;
			color: #6c757d;
			text-transform: uppercase;
			font-weight: 600;
		}
		.metric-value {
			font-size: 18px;
			font-weight: bold;
			color: #2c3e50;
			margin-top: 5px;
		}
		</style>
	`;
	
	frm.dashboard.add_section(html, __('AI Customer Analytics Dashboard'));
	
	// Draw health gauge
	setTimeout(function() {
		draw_health_gauge(health_score);
	}, 100);
}

function draw_health_gauge(score) {
	let gauge_container = document.getElementById('health-gauge');
	if (!gauge_container) return;
	
	let color = get_health_score_color(score);
	gauge_container.innerHTML = `
		<div style="position: relative; height: 40px; background: #ecf0f1; border-radius: 20px; overflow: hidden;">
			<div style="position: absolute; left: 0; top: 0; height: 100%; width: ${score}%; background: ${color}; transition: width 1s ease;"></div>
			<div style="position: absolute; width: 100%; text-align: center; line-height: 40px; font-weight: bold; color: #2c3e50;">
				${score.toFixed(0)}/100 - ${get_health_status_from_score(score)}
			</div>
		</div>
		<div style="display: flex; justify-content: space-between; margin-top: 5px; font-size: 11px; color: #7f8c8d;">
			<span>0 (Critical)</span>
			<span>25</span>
			<span>50</span>
			<span>75</span>
			<span>100 (Excellent)</span>
		</div>
	`;
}

function show_analytics_report(frm) {
	let html = `
		<div style="font-family: Arial, sans-serif; padding: 20px;">
			<h2 style="color: #2c3e50; border-bottom: 3px solid #3498db; padding-bottom: 10px;">
				${frm.doc.customer_name || frm.doc.customer}
			</h2>
			
			<div style="background: #f0f8ff; padding: 15px; border-left: 4px solid #4169e1; margin: 20px 0;">
				<h4 style="margin-top: 0;">AI Insights</h4>
				<p style="font-style: italic;">${frm.doc.ai_insights || 'No insights available'}</p>
			</div>
			
			<h3 style="color: #e74c3c; margin-top: 30px;">Risk Assessment</h3>
			<table style="width: 100%; border-collapse: collapse; margin-bottom: 20px;">
				<tr style="background: #ecf0f1;">
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Churn Risk</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${frm.doc.churn_probability || 0}% - ${frm.doc.churn_risk_level || 'Unknown'}</td>
				</tr>
				<tr>
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Payment Risk</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${frm.doc.payment_risk_level || 'Unknown'}</td>
				</tr>
				<tr style="background: #ecf0f1;">
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Health Score</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${frm.doc.customer_health_score || 0}/100 - ${frm.doc.health_status || 'Unknown'}</td>
				</tr>
			</table>
			
			<h3 style="color: #2ecc71; margin-top: 30px;">Value Metrics</h3>
			<table style="width: 100%; border-collapse: collapse; margin-bottom: 20px;">
				<tr style="background: #ecf0f1;">
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Lifetime Value</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${format_currency(frm.doc.customer_lifetime_value || 0)}</td>
				</tr>
				<tr>
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Total Revenue</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${format_currency(frm.doc.total_revenue || 0)}</td>
				</tr>
				<tr style="background: #ecf0f1;">
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Value Tier</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${frm.doc.value_tier || 'Unknown'}</td>
				</tr>
			</table>
			
			<h3 style="color: #9b59b6; margin-top: 30px;">ML Predictions</h3>
			<table style="width: 100%; border-collapse: collapse; margin-bottom: 20px;">
				<tr style="background: #ecf0f1;">
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Payment Segment</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${frm.doc.payment_segment || 'Unknown'}</td>
				</tr>
				<tr>
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Purchase Segment</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${frm.doc.purchase_segment || 'Unknown'}</td>
				</tr>
			</table>
			
			<div style="background: #fffacd; padding: 15px; border-left: 4px solid #ffa500; margin: 20px 0;">
				<h4 style="margin-top: 0;">Recommended Actions</h4>
				<pre style="white-space: pre-wrap; font-family: Arial;">${frm.doc.action_recommendations || 'No recommendations available'}</pre>
			</div>
		</div>
	`;
	
	let dialog = new frappe.ui.Dialog({
		title: __('AI Customer Analytics Report'),
		size: 'large',
		fields: [
			{
				fieldtype: 'HTML',
				fieldname: 'report',
				options: html
			}
		],
		primary_action_label: __('Print'),
		primary_action: function() {
			let w = window.open();
			w.document.write(html);
			w.print();
			w.close();
		}
	});
	
	dialog.show();
}

function show_risk_customers_dialog(customers) {
	let html = '<table class="table table-bordered"><thead><tr><th>Customer</th><th>Churn %</th><th>Health</th><th>CLV</th><th>Action</th></tr></thead><tbody>';
	
	customers.forEach(function(cust) {
		html += `<tr>
			<td>${cust.customer_name}</td>
			<td style="color: ${get_churn_color(cust.churn_probability)}; font-weight: bold;">
				${cust.churn_probability.toFixed(1)}%
			</td>
			<td><span class="indicator ${get_indicator_class(cust.churn_risk_level)}">${cust.churn_risk_level}</span></td>
			<td>${format_currency(cust.customer_lifetime_value || 0)}</td>
			<td><a href="/app/customer/${cust.customer}">View</a></td>
		</tr>`;
	});
	
	html += '</tbody></table>';
	
	frappe.msgprint({
		title: __('High-Risk Customers'),
		message: html,
		wide: true
	});
}

// Helper Functions

function get_churn_color(probability) {
	if (probability >= 70) return '#c0392b'; // Dark Red
	if (probability >= 50) return '#e74c3c'; // Red
	if (probability >= 30) return '#f39c12'; // Orange
	if (probability >= 15) return '#f1c40f'; // Yellow
	return '#27ae60'; // Green
}

function get_health_score_color(score) {
	if (score >= 80) return '#27ae60'; // Green
	if (score >= 60) return '#2ecc71'; // Light Green
	if (score >= 40) return '#f39c12'; // Orange
	if (score >= 20) return '#e67e22'; // Dark Orange
	return '#e74c3c'; // Red
}

function get_health_color(status) {
	const colors = {
		'Excellent': 'green',
		'Good': 'blue',
		'Fair': 'orange',
		'Poor': 'red',
		'Critical': 'red'
	};
	return colors[status] || 'gray';
}

function get_value_color(tier) {
	const colors = {
		'VIP': 'purple',
		'High Value': 'green',
		'Medium Value': 'blue',
		'Low Value': 'orange',
		'New/Inactive': 'gray'
	};
	return colors[tier] || 'gray';
}

function get_value_tier_bg(tier) {
	const colors = {
		'VIP': '#8e44ad',
		'High Value': '#27ae60',
		'Medium Value': '#3498db',
		'Low Value': '#f39c12',
		'New/Inactive': '#95a5a6'
	};
	return colors[tier] || '#95a5a6';
}

function get_engagement_color(status) {
	const colors = {
		'Highly Active': '#27ae60',
		'Active': '#2ecc71',
		'Moderate': '#3498db',
		'At Risk': '#f39c12',
		'Inactive': '#e74c3c'
	};
	return colors[status] || '#95a5a6';
}

function get_payment_risk_color(level) {
	const colors = {
		'Low': '#27ae60',
		'Medium': '#f39c12',
		'High': '#e67e22',
		'Critical': '#e74c3c'
	};
	return colors[level] || '#7f8c8d';
}

function get_health_status_from_score(score) {
	if (score >= 80) return 'Excellent';
	if (score >= 60) return 'Good';
	if (score >= 40) return 'Fair';
	if (score >= 20) return 'Poor';
	return 'Critical';
}

function get_indicator_class(level) {
	const classes = {
		'Critical': 'red',
		'High': 'orange',
		'Moderate': 'yellow',
		'Low': 'blue',
		'Very Low': 'green'
	};
	return classes[level] || 'gray';
}

function format_currency(value) {
	return frappe.format(value, {fieldtype: 'Currency'});
}

// Set query filters
frappe.ui.form.on('AI Customer Analytics', {
	onload: function(frm) {
		frm.set_query('customer', function() {
			return {
				filters: {
					disabled: 0
				}
			};
		});
	}
});