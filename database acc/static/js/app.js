// Multi-Site Accounting System - Frontend JavaScript

document.addEventListener('DOMContentLoaded', function() {
  // Auto-dismiss alerts after 5 seconds
  const alerts = document.querySelectorAll('.alert.alert-dismissible');
  alerts.forEach(alert => {
    setTimeout(() => {
      const bsAlert = new bootstrap.Alert(alert);
      bsAlert.close();
    }, 5000);
  });

  // Format money inputs
  const moneyInputs = document.querySelectorAll('input[type="number"][step="0.01"]');
  moneyInputs.forEach(input => {
    input.addEventListener('blur', function() {
      if (this.value) {
        this.value = parseFloat(this.value).toFixed(2);
      }
    });
  });

  // Confirm destructive actions
  const deleteForms = document.querySelectorAll('form[data-confirm]');
  deleteForms.forEach(form => {
    form.addEventListener('submit', function(e) {
      if (!confirm(this.getAttribute('data-confirm'))) {
        e.preventDefault();
      }
    });
  });

  // Auto-calculate totals in new transaction form
  const amountInputs = document.querySelectorAll('input[name="line_amount"]');
  amountInputs.forEach(input => {
    input.addEventListener('input', updateLineTotals);
  });

  const sideSelects = document.querySelectorAll('select[name="line_side"]');
  sideSelects.forEach(select => {
    select.addEventListener('change', updateLineTotals);
  });

  function updateLineTotals() {
    // Could add real-time total calculation here
  }

  // Initialize tooltips
  const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
  tooltipTriggerList.map(function (tooltipTriggerEl) {
    return new bootstrap.Tooltip(tooltipTriggerEl);
  });
});
