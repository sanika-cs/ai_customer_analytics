// Copyright (c) 2025, TBO and contributors
// For license information, please see license.txt

frappe.ui.form.on('Customer Payment Analytics', {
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
			message: __('Calculating payment analytics and profitability... Please wait.'),
			indicator: 'blue'
		}, 5);
	}
});

function add_custom_buttons(frm) {
	// Refresh Analytics button
	frm.add_custom_button(__('Refresh Analytics'), function() {
		frappe.call({
			method: 'ai_customer_analytics.ai_customer_analytics.doctype.customer_payment_analytics.customer_payment_analytics.refresh_analytics',
			args: {
				docname: frm.doc.name
			},
			callback: function(r) {
				if (r.message) {
					frappe.msgprint(__('Analytics refreshed successfully'));
					frappe.set_route('Form', 'Customer Payment Analytics', r.message.name);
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
		show_profitability_report(frm);
	}, __('Reports'));
}

function set_page_indicators(frm) {
	// Primary indicator - Profitability Segment
	if (frm.doc.profitability_segment) {
		let color = get_profitability_color(frm.doc.profitability_segment);
		frm.page.set_indicator(frm.doc.profitability_segment, color);
	}
	
	// Secondary indicators in dashboard
	if (frm.doc.segment) {
		let segment_color = get_segment_color(frm.doc.segment);
		frm.dashboard.add_indicator(__('Payment: {0}', [frm.doc.segment]), segment_color);
	}
	
	if (frm.doc.risk_level) {
		let risk_color = get_risk_color(frm.doc.risk_level);
		frm.dashboard.add_indicator(__('Risk: {0}', [frm.doc.risk_level]), risk_color);
	}
}

function style_fields(frm) {
	// Style profitability segment
	if (frm.doc.profitability_segment) {
		let $prof_field = frm.get_field('profitability_segment').$wrapper;
		let color = get_profitability_text_color(frm.doc.profitability_segment);
		$prof_field.find('.control-value').css({
			'color': color,
			'font-weight': 'bold',
			'font-size': '16px'
		});
	}
	
	// Style final profit
	if (frm.doc.final_profit !== null && frm.doc.final_profit !== undefined) {
		let $profit_field = frm.get_field('final_profit').$wrapper;
		let color = frm.doc.final_profit >= 0 ? '#27ae60' : '#e74c3c';
		$profit_field.find('.control-value').css({
			'color': color,
			'font-weight': 'bold',
			'font-size': '18px'
		});
	}
	
	// Style profit margin
	if (frm.doc.profit_margin_percent !== null && frm.doc.profit_margin_percent !== undefined) {
		let $margin_field = frm.get_field('profit_margin_percent').$wrapper;
		let color = frm.doc.profit_margin_percent > 40 ? '#27ae60' :    // 🟢 Excellent (>40%)
					frm.doc.profit_margin_percent >= 25 ? '#27ae60' :    // 🟢 Good (25%-40%)
					frm.doc.profit_margin_percent >= 15 ? '#f1c40f' :    // 🟡 Moderate (15%-25%)
					frm.doc.profit_margin_percent >= 5 ? '#e67e22' :     // 🟠 Low (5%-15%)
					'#e74c3c';                                           // 🔴 Critical (<5%)
		$margin_field.find('.control-value').css({
			'color': color,
			'font-weight': 'bold'
		});
	}
	
	// Style risk level
	if (frm.doc.risk_level) {
		let $risk_field = frm.get_field('risk_level').$wrapper;
		let color = get_risk_text_color(frm.doc.risk_level);
		$risk_field.find('.control-value').css({
			'color': color,
			'font-weight': 'bold'
		});
	}
	
	// Style overdue penalty (if > 0)
	if (frm.doc.overdue_penalty > 0) {
		let $penalty_field = frm.get_field('overdue_penalty').$wrapper;
		$penalty_field.find('.control-value').css({
			'color': '#e74c3c',
			'font-weight': 'bold'
		});
	}
}

function show_analytics_dashboard(frm) {
	let final_profit = frm.doc.final_profit || 0;
	let profit_margin = frm.doc.profit_margin_percent || 0;
	let gross_profit = frm.doc.gross_profit || 0;
	
	let html = `
		<div class="payment-analytics-dashboard" style="margin-top: 15px;">
			<!-- Alert Banners -->
			${frm.doc.profitability_segment === 'High Risk' ? `
			<div class="alert alert-danger" style="margin-bottom: 15px;">
				<strong>🚨 HIGH RISK CUSTOMER!</strong> Immediate action required - Critical payment issues detected.
			</div>
			` : ''}
			
			${frm.doc.profitability_segment === 'Non-Profitable' ? `
			<div class="alert alert-warning" style="margin-bottom: 15px;">
				<strong>⚠️ NON-PROFITABLE CUSTOMER!</strong> This customer is generating losses.
			</div>
			` : ''}
			
			<!-- Main Profitability Cards -->
			<div class="row">
				<!-- Final Profit Card -->
				<div class="col-md-3">
					<div style="background: ${final_profit >= 0 ? '#27ae60' : '#e74c3c'}; padding: 20px; border-radius: 8px; text-align: center; color: white; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
						<div style="font-size: 12px; opacity: 0.9; text-transform: uppercase;">FINAL PROFIT</div>
						<div style="font-size: 32px; font-weight: bold; margin: 10px 0;">${format_currency(final_profit)}</div>
						<div style="font-size: 12px; opacity: 0.8;">${final_profit >= 0 ? 'Profitable' : 'Loss Making'}</div>
					</div>
				</div>
				
				<!-- Profit Margin Card -->
				<div class="col-md-3">
					<div style="background: ${get_margin_color(profit_margin)}; padding: 20px; border-radius: 8px; text-align: center; color: white; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
						<div style="font-size: 12px; opacity: 0.9; text-transform: uppercase;">PROFIT MARGIN</div>
						<div style="font-size: 32px; font-weight: bold; margin: 10px 0;">${profit_margin.toFixed(1)}%</div>
						<div style="font-size: 12px; opacity: 0.8;">${get_margin_label(profit_margin)}</div>
					</div>
				</div>
				
				<!-- Profitability Segment Card -->
				<div class="col-md-3">
					<div style="background: ${get_profitability_bg(frm.doc.profitability_segment)}; padding: 20px; border-radius: 8px; text-align: center; color: white; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
						<div style="font-size: 12px; opacity: 0.9; text-transform: uppercase;">SEGMENT</div>
						<div style="font-size: 20px; font-weight: bold; margin: 10px 0;">${frm.doc.profitability_segment || 'Unknown'}</div>
						<div style="font-size: 12px; opacity: 0.8;">Profitability Status</div>
					</div>
				</div>
				
				<!-- Gross Profit Card -->
				<div class="col-md-3">
					<div style="background: #3498db; padding: 20px; border-radius: 8px; text-align: center; color: white; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
						<div style="font-size: 12px; opacity: 0.9; text-transform: uppercase;">GROSS PROFIT</div>
						<div style="font-size: 28px; font-weight: bold; margin: 10px 0;">${format_currency(gross_profit)}</div>
						<div style="font-size: 12px; opacity: 0.8;">Before Penalties</div>
					</div>
				</div>
			</div>
			
			<!-- Profitability Breakdown -->
			<div class="row" style="margin-top: 15px;">
				<div class="col-md-12">
					<div style="background: #fff; padding: 15px; border: 1px solid #ddd; border-radius: 5px;">
						<h5 style="margin-top: 0;">💰 Profitability Breakdown</h5>
						<div class="row">
							<div class="col-md-3">
								<div class="metric-card">
									<div class="metric-label">NET REVENUE</div>
									<div class="metric-value">${format_currency(frm.doc.net_revenue || 0)}</div>
									<div class="metric-sub">After Discounts</div>
								</div>
							</div>
							<div class="col-md-3">
								<div class="metric-card">
									<div class="metric-label">COGS</div>
									<div class="metric-value" style="color: #e74c3c;">${format_currency(frm.doc.cogs || 0)}</div>
									<div class="metric-sub">Cost of Goods</div>
								</div>
							</div>
							<div class="col-md-3">
								<div class="metric-card">
									<div class="metric-label">OVERDUE PENALTY</div>
									<div class="metric-value" style="color: ${frm.doc.overdue_penalty > 0 ? '#e74c3c' : '#27ae60'};">${format_currency(frm.doc.overdue_penalty || 0)}</div>
									<div class="metric-sub">${frm.doc.average_days_overdue || 0} Days Avg</div>
								</div>
							</div>
							<div class="col-md-3">
								<div class="metric-card">
									<div class="metric-label">DISCOUNTS</div>
									<div class="metric-value" style="color: #f39c12;">${format_currency(frm.doc.total_discount_given || 0)}</div>
									<div class="metric-sub">Total Given</div>
								</div>
							</div>
						</div>
					</div>
				</div>
			</div>
			
			<!-- Payment & Risk Summary -->
			<div class="row" style="margin-top: 15px;">
				<div class="col-md-6">
					<div style="background: #fff; padding: 15px; border: 1px solid #ddd; border-radius: 5px;">
						<h6 style="margin-top: 0;">📊 Payment Summary</h6>
						<div class="row">
							<div class="col-md-6">
								<div class="metric-card-sm">
									<div class="metric-label-sm">TOTAL INVOICED</div>
									<div class="metric-value-sm">${format_currency(frm.doc.total_invoice_amount || 0)}</div>
								</div>
							</div>
							<div class="col-md-6">
								<div class="metric-card-sm">
									<div class="metric-label-sm">PAID RATIO</div>
									<div class="metric-value-sm" style="color: ${frm.doc.paid_ratio >= 80 ? '#27ae60' : '#e74c3c'};">${(frm.doc.paid_ratio || 0).toFixed(1)}%</div>
								</div>
							</div>
						</div>
					</div>
				</div>
				<div class="col-md-6">
					<div style="background: #fff; padding: 15px; border: 1px solid #ddd; border-radius: 5px;">
						<h6 style="margin-top: 0;">⚠️ Risk Summary</h6>
						<div class="row">
							<div class="col-md-6">
								<div class="metric-card-sm">
									<div class="metric-label-sm">RISK LEVEL</div>
									<div class="metric-value-sm" style="color: ${get_risk_text_color(frm.doc.risk_level)};">${frm.doc.risk_level || 'Unknown'}</div>
								</div>
							</div>
							<div class="col-md-6">
								<div class="metric-card-sm">
									<div class="metric-label-sm">OVERDUE INVOICES</div>
									<div class="metric-value-sm" style="color: ${frm.doc.total_overdue_invoices > 0 ? '#e74c3c' : '#27ae60'};">${frm.doc.total_overdue_invoices || 0}</div>
								</div>
							</div>
						</div>
					</div>
				</div>
			</div>
		</div>
		
		<style>
		.metric-card {
			background: #f8f9fa;
			padding: 15px;
			border-radius: 5px;
			text-align: center;
			border: 1px solid #e9ecef;
			height: 120px;
			display: flex;
			flex-direction: column;
			justify-content: center;
		}
		.metric-label {
			font-size: 11px;
			color: #6c757d;
			text-transform: uppercase;
			font-weight: 600;
			margin-bottom: 8px;
		}
		.metric-value {
			font-size: 22px;
			font-weight: bold;
			color: #2c3e50;
		}
		.metric-sub {
			font-size: 10px;
			color: #95a5a6;
			margin-top: 5px;
		}
		.metric-card-sm {
			background: #f8f9fa;
			padding: 10px;
			border-radius: 4px;
			text-align: center;
			margin-bottom: 5px;
		}
		.metric-label-sm {
			font-size: 10px;
			color: #6c757d;
			text-transform: uppercase;
			font-weight: 600;
		}
		.metric-value-sm {
			font-size: 18px;
			font-weight: bold;
			color: #2c3e50;
			margin-top: 5px;
		}
		</style>
	`;
	
	frm.dashboard.add_section(html, __('Payment Analytics Dashboard'));
}

function show_profitability_report(frm) {
	let html = `
		<div style="font-family: Arial, sans-serif; padding: 20px;">
			<h2 style="color: #2c3e50; border-bottom: 3px solid #3498db; padding-bottom: 10px;">
				Payment & Profitability Report
			</h2>
			<h3 style="color: #7f8c8d; margin-top: 5px;">${frm.doc.customer_name || frm.doc.customer}</h3>
			
			<div style="background: ${get_profitability_bg(frm.doc.profitability_segment)}; color: white; padding: 15px; border-radius: 5px; margin: 20px 0;">
				<h4 style="margin: 0; color: white;">Profitability Status: ${frm.doc.profitability_segment || 'Unknown'}</h4>
			</div>
			
			<h3 style="color: #27ae60; margin-top: 30px;">Profitability Metrics</h3>
			<table style="width: 100%; border-collapse: collapse; margin-bottom: 20px;">
				<tr style="background: #ecf0f1;">
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Metric</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Amount</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Description</td>
				</tr>
				<tr>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">Net Revenue</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${format_currency(frm.doc.net_revenue || 0)}</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">Sales after discount (net_total)</td>
				</tr>
				<tr style="background: #ecf0f1;">
					<td style="padding: 10px; border: 1px solid #bdc3c7;">COGS</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7; color: #e74c3c;">${format_currency(frm.doc.cogs || 0)}</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">Cost of Goods Sold</td>
				</tr>
				<tr>
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Gross Profit</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">${format_currency(frm.doc.gross_profit || 0)}</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">Revenue - COGS</td>
				</tr>
				<tr style="background: #ecf0f1;">
					<td style="padding: 10px; border: 1px solid #bdc3c7;">Profit Margin</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${(frm.doc.profit_margin_percent || 0).toFixed(2)}%</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">(Gross Profit / Net Revenue) × 100</td>
				</tr>
				<tr>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">Overdue Penalty</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7; color: #e74c3c;">${format_currency(frm.doc.overdue_penalty || 0)}</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">0.1% per day × ${frm.doc.average_days_overdue || 0} days</td>
				</tr>
				<tr style="background: #d5f4e6;">
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold; font-size: 16px;">Final Profit</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold; font-size: 16px; color: ${frm.doc.final_profit >= 0 ? '#27ae60' : '#e74c3c'};">${format_currency(frm.doc.final_profit || 0)}</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">Gross Profit - Penalty</td>
				</tr>
			</table>
			
			<h3 style="color: #3498db; margin-top: 30px;">Payment Analytics</h3>
			<table style="width: 100%; border-collapse: collapse; margin-bottom: 20px;">
				<tr style="background: #ecf0f1;">
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Payment Segment</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${frm.doc.segment || 'Unknown'}</td>
				</tr>
				<tr>
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Risk Level</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${frm.doc.risk_level || 'Unknown'}</td>
				</tr>
				<tr style="background: #ecf0f1;">
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Total Invoiced</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${format_currency(frm.doc.total_invoice_amount || 0)}</td>
				</tr>
				<tr>
					<td style="padding: 10px; border: 1px solid #bdc3c7; font-weight: bold;">Paid Ratio</td>
					<td style="padding: 10px; border: 1px solid #bdc3c7;">${(frm.doc.paid_ratio || 0).toFixed(1)}%</td>
				</tr>
			</table>
			
			<div style="background: #fffacd; padding: 15px; border-left: 4px solid #ffa500; margin: 20px 0;">
				<h4 style="margin-top: 0;">💡 Recommended Actions</h4>
				<pre style="white-space: pre-wrap; font-family: Arial;">${frm.doc.recommended_action || 'No recommendations available'}</pre>
			</div>
		</div>
	`;
	
	let dialog = new frappe.ui.Dialog({
		title: __('Profitability Report'),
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

// Helper Functions

function get_profitability_color(segment) {
	const colors = {
		'Profitable': 'green',
		'Profitable but Risky': 'orange',
		'Non-Profitable': 'red',
		'High Risk': 'red',
		'Standard': 'blue'
	};
	return colors[segment] || 'gray';
}

function get_profitability_text_color(segment) {
	const colors = {
		'Profitable': '#27ae60',
		'Profitable but Risky': '#f39c12',
		'Non-Profitable': '#e74c3c',
		'High Risk': '#c0392b',
		'Standard': '#3498db'
	};
	return colors[segment] || '#7f8c8d';
}

function get_profitability_bg(segment) {
	const colors = {
		'Profitable': '#27ae60',
		'Profitable but Risky': '#f39c12',
		'Non-Profitable': '#e74c3c',
		'High Risk': '#c0392b',
		'Standard': '#3498db'
	};
	return colors[segment] || '#95a5a6';
}

function get_margin_color(margin) {
	if (margin > 40) return '#27ae60';      // 🟢 Excellent (>40%)
	if (margin >= 25) return '#27ae60';     // 🟢 Good (25%-40%)
	if (margin >= 15) return '#f1c40f';     // 🟡 Moderate (15%-25%)
	if (margin >= 5) return '#e67e22';      // 🟠 Low (5%-15%)
	return '#e74c3c';                       // 🔴 Critical (<5%)
}

function get_margin_label(margin) {
	if (margin > 40) return 'Excellent';    // 🟢 Excellent (>40%)
	if (margin >= 25) return 'Good';        // 🟢 Good (25%-40%)
	if (margin >= 15) return 'Moderate';    // 🟡 Moderate (15%-25%)
	if (margin >= 5) return 'Low';          // 🟠 Low (5%-15%)
	return 'Critical';                      // 🔴 Critical (<5%)
}

function get_segment_color(segment) {
	if (segment && segment.includes('Low Risk')) return 'green';
	if (segment && segment.includes('High Risk')) return 'red';
	if (segment && segment.includes('Medium Risk')) return 'orange';
	return 'blue';
}

function get_risk_color(level) {
	const colors = {
		'Low Risk': 'green',
		'Medium Risk': 'orange',
		'High Risk': 'red'
	};
	return colors[level] || 'gray';
}

function get_risk_text_color(level) {
	const colors = {
		'Low Risk': '#27ae60',
		'Medium Risk': '#f39c12',
		'High Risk': '#e74c3c'
	};
	return colors[level] || '#7f8c8d';
}

function format_currency(value) {
	return frappe.format(value, {fieldtype: 'Currency'});
}

// Set query filters
frappe.ui.form.on('Customer Payment Analytics', {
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