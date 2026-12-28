(function () {
  const yearSelect = document.getElementById('revenue-year');
  const yearLabel = document.getElementById('revenue-year-label');
  const totalYearEl = document.getElementById('revenue-total-year');
  const apiErrorBox = document.getElementById('revenue-api-error');
  const emptyAlert = document.getElementById('revenue-empty-alert');
  const chartFallback = document.getElementById('revenue-chart-fallback');
  const canvasWrap = document.getElementById('revenue-canvas-wrap');
  const canvasEl = document.getElementById('revenue-bar-chart');
  const tbody = document.getElementById('revenue-months-tbody');

  if (!yearSelect || !tbody || !apiErrorBox) {
    return;
  }

  const MONTH_LABELS = Array.from({ length: 12 }, function (_, idx) {
    return 'Tháng ' + (idx + 1);
  });

  let chartInstance = null;

  function formatVnd(amount) {
    const num = Math.round(Number(amount || 0));
    return num.toLocaleString('vi-VN') + ' đ';
  }

  function clearApiError() {
    apiErrorBox.className = 'alert alert-danger d-none mb-3';
    apiErrorBox.replaceChildren();
  }

  function showApiError(message) {
    apiErrorBox.className =
      'alert alert-danger d-flex justify-content-between align-items-center mb-3';
    const text = document.createElement('span');
    text.textContent = message;
    const retryBtn = document.createElement('button');
    retryBtn.type = 'button';
    retryBtn.className = 'btn btn-outline-danger btn-sm';
    retryBtn.textContent = 'Tải lại';
    retryBtn.addEventListener('click', function () {
      loadRevenue(yearSelect.value);
    });
    apiErrorBox.replaceChildren(text, retryBtn);
  }

  function renderTable(monthlyData, totalYear) {
    const fragment = document.createDocumentFragment();
    monthlyData.forEach(function (amount, idx) {
      const row = document.createElement('tr');
      const monthCell = document.createElement('td');
      monthCell.textContent = MONTH_LABELS[idx];
      const valCell = document.createElement('td');
      valCell.className = 'text-end';
      valCell.textContent = formatVnd(amount);
      row.appendChild(monthCell);
      row.appendChild(valCell);
      fragment.appendChild(row);
    });

    const totalRow = document.createElement('tr');
    totalRow.className = 'table-light fw-bold';
    const totalLabelCell = document.createElement('td');
    totalLabelCell.textContent = 'Tổng doanh thu cả năm';
    const totalValCell = document.createElement('td');
    totalValCell.className = 'text-end';
    totalValCell.textContent = formatVnd(totalYear);
    totalRow.appendChild(totalLabelCell);
    totalRow.appendChild(totalValCell);
    fragment.appendChild(totalRow);

    tbody.replaceChildren(fragment);
  }

  function renderChart(monthlyData) {
    if (typeof window.Chart !== 'function') {
      chartFallback.textContent =
        'Không thể tải thư viện Chart.js để hiển thị biểu đồ. Bảng số liệu chi tiết vẫn được hiển thị đầy đủ bên dưới.';
      chartFallback.classList.remove('d-none');
      canvasWrap.classList.add('d-none');
      return;
    }

    try {
      chartFallback.textContent = '';
      chartFallback.classList.add('d-none');
      canvasWrap.classList.remove('d-none');
      if (chartInstance) {
        chartInstance.destroy();
      }
      chartInstance = new window.Chart(canvasEl.getContext('2d'), {
        type: 'bar',
        data: {
          labels: MONTH_LABELS,
          datasets: [
            {
              label: 'Doanh thu (VNĐ)',
              data: monthlyData,
              backgroundColor: 'rgba(25, 135, 84, 0.7)',
              borderColor: 'rgba(25, 135, 84, 1)',
              borderWidth: 1,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: { beginAtZero: true },
          },
        },
      });
    } catch (_err) {
      chartFallback.textContent =
        'Không thể khởi tạo biểu đồ doanh thu. Bảng số liệu chi tiết vẫn được hiển thị đầy đủ bên dưới.';
      chartFallback.classList.remove('d-none');
      canvasWrap.classList.add('d-none');
    }
  }

  async function loadRevenue(year) {
    clearApiError();
    yearLabel.textContent = String(year);

    try {
      const response = await fetch(
        '/api/reports/revenue?year=' + encodeURIComponent(year),
        {
          headers: { Accept: 'application/json' },
          cache: 'no-store',
        }
      );
      let payload = null;
      try {
        payload = await response.json();
      } catch (_err) {
        payload = null;
      }
      if (!response.ok || !payload) {
        const msg =
          payload && payload.error
            ? payload.error
            : 'Không thể tải báo cáo doanh thu.';
        showApiError(msg);
        return;
      }

      const monthlyData = Array.from({ length: 12 }, function (_, idx) {
        return Array.isArray(payload.monthlyData) &&
          payload.monthlyData[idx] != null
          ? Number(payload.monthlyData[idx])
          : 0;
      });
      const totalYear = Number(payload.totalYear || 0);
      totalYearEl.textContent = formatVnd(totalYear);

      if (payload.isEmpty) {
        emptyAlert.textContent = 'Chưa có dữ liệu doanh thu trong năm đã chọn.';
        emptyAlert.classList.remove('d-none');
      } else {
        emptyAlert.textContent = '';
        emptyAlert.classList.add('d-none');
      }

      renderTable(monthlyData, totalYear);
      renderChart(monthlyData);
    } catch (_err) {
      showApiError('Lỗi kết nối khi tải báo cáo doanh thu.');
    }
  }

  yearSelect.addEventListener('change', function () {
    loadRevenue(yearSelect.value);
  });

  loadRevenue(yearSelect.value);
})();
