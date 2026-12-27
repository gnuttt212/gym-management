(function () {
  'use strict';

  function formatVnd(rawValue) {
    var digits = String(rawValue || '').replace(/\D/g, '');
    var formatted = digits.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
    return (formatted || '0') + ' đ';
  }

  var packageSelect = document.getElementById('package_id');
  var endDateInput = document.getElementById('projected-end-date');
  var totalPriceInput = document.getElementById('total-price');

  function updatePackageSummary() {
    if (!packageSelect || !endDateInput || !totalPriceInput) {
      return;
    }
    var option = packageSelect.options[packageSelect.selectedIndex];
    if (!option) {
      return;
    }
    endDateInput.textContent = option.dataset.endDate || '';
    endDateInput.value = option.dataset.endDate || '';
    totalPriceInput.textContent = formatVnd(option.dataset.price);
    totalPriceInput.value = formatVnd(option.dataset.price);
  }

  if (packageSelect) {
    packageSelect.addEventListener('change', updatePackageSummary);
    updatePackageSummary();
  }

  var customerSelect = document.getElementById('customer_id');
  var searchForm = document.getElementById('customer-search-form');
  if (customerSelect && searchForm) {
    customerSelect.addEventListener('change', function () {
      searchForm.submit();
    });
  }
})();
