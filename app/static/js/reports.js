(function () {
  const yearSelect = document.getElementById('report-year');
  const errorBox = document.getElementById('reports-error-box');
  const kpiYears = document.querySelectorAll('.kpi-year');

  const kpiTotalRevenue = document.getElementById('kpi-total-revenue');
  const kpiNewMembers = document.getElementById('kpi-new-members');
  const kpiActiveMembers = document.getElementById('kpi-active-members');
  const kpiPendingAssignments = document.getElementById('kpi-pending-assignments');

  const newMembersNotice = document.getElementById('new-members-empty-notice');
  const newMembersChartError = document.getElementById('new-members-chart-error');
  const newMembersChartWrap = document.getElementById('new-members-chart-wrap');
  const newMembersCanvas = document.getElementById('new-members-chart');
  const newMembersTableBody = document.getElementById('new-members-table-body');

  const revenueNotice = document.getElementById('revenue-empty-notice');
  const revenueChartError = document.getElementById('revenue-chart-error');
  const revenueChartWrap = document.getElementById('revenue-chart-wrap');
  const revenueCanvas = document.getElementById('revenue-chart');
  const revenueTableBody = document.getElementById('revenue-table-body');

  const activeChartError = document.getElementById('active-members-chart-error');
  const activeChartWrap = document.getElementById('active-members-chart-wrap');
  const activeCanvas = document.getElementById('active-members-chart');
  const activeStatusTableBody = document.getElementById('active-status-table-body');
  const activePackageTableBody = document.getElementById('active-package-table-body');

  if (!yearSelect || !errorBox) {
    return;
  }

  const MONTH_LABELS = Array.from({ length: 12 }, function (_, idx) {
    return 'Tháng ' + (idx + 1);
  });

  let newMembersChart = null;
  let revenueChart = null;
  let activeMembersChart = null;

  function formatVnd(amount) {
    const num = Math.round(Number(amount || 0));
    return num.toLocaleString('vi-VN') + ' đ';
  }

  function clearError() {
    errorBox.className = 'alert alert-danger d-none mb-3';
    errorBox.replaceChildren();
  }

  function showError(message) {
    errorBox.className =
      'alert alert-danger d-flex justify-content-between align-items-center mb-3';
    const text = document.createElement('span');
    text.textContent = message;
    const retryBtn = document.createElement('button');
    retryBtn.type = 'button';
    retryBtn.className = 'btn btn-outline-danger btn-sm';
    retryBtn.textContent = 'Tải lại';
    retryBtn.addEventListener('click', function () {
      loadOverview(yearSelect.value);
    });
    errorBox.replaceChildren(text, retryBtn);
  }

  function setNotice(el, show, text) {
    if (!el) {
      return;
    }
    if (show) {
      el.textContent = text;
      el.classList.remove('d-none');
    } else {
      el.textContent = '';
      el.classList.add('d-none');
    }
  }

  function showChartFallback(errorEl, wrapEl, message) {
    if (errorEl) {
      errorEl.textContent = message;
      errorEl.classList.remove('d-none');
    }
    if (wrapEl) {
      wrapEl.classList.add('d-none');
    }
  }

  function hideChartFallback(errorEl, wrapEl) {
    if (errorEl) {
      errorEl.textContent = '';
      errorEl.classList.add('d-none');
    }
    if (wrapEl) {
      wrapEl.classList.remove('d-none');
    }
  }

  function normalizeMonthlyArray(values) {
    const out = [];
    for (let i = 0; i < 12; i += 1) {
      out.push(Array.isArray(values) && values[i] != null ? Number(values[i]) : 0);
    }
    return out;
  }

  function renderMonthlyTable(tbody, values, formatter, totalLabel) {
    const fragment = document.createDocumentFragment();
    let total = 0;
    values.forEach(function (val, idx) {
      total += Number(val || 0);
      const row = document.createElement('tr');
      const monthCell = document.createElement('td');
      monthCell.textContent = MONTH_LABELS[idx];
      const valCell = document.createElement('td');
      valCell.className = 'text-end';
      valCell.textContent = formatter(val);
      row.appendChild(monthCell);
      row.appendChild(valCell);
      fragment.appendChild(row);
    });

    const totalRow = document.createElement('tr');
    totalRow.className = 'table-light fw-bold';
    const totalNameCell = document.createElement('td');
    totalNameCell.textContent = totalLabel;
    const totalValCell = document.createElement('td');
    totalValCell.className = 'text-end';
    totalValCell.textContent = formatter(total);
    totalRow.appendChild(totalNameCell);
    totalRow.appendChild(totalValCell);
    fragment.appendChild(totalRow);

    tbody.replaceChildren(fragment);
  }

  function renderActiveTables(payload) {
    const byStatus = payload.activeByStatus || {};
    const activeCount = Number(byStatus.active || 0);
    const pendingCount = Number(byStatus.pendingAssignment || 0);
    const totalActive = Number(payload.activeMembers || 0);

    const statusRows = [
      ['Đang hoạt động (đã phân công HLV)', activeCount],
      ['Chờ phân công HLV (PENDING_ASSIGNMENT)', pendingCount],
    ];
    const statusFrag = document.createDocumentFragment();
    statusRows.forEach(function (item) {
      const row = document.createElement('tr');
      const labelCell = document.createElement('td');
      labelCell.textContent = item[0];
      const countCell = document.createElement('td');
      countCell.className = 'text-end';
      countCell.textContent = String(item[1]);
      row.appendChild(labelCell);
      row.appendChild(countCell);
      statusFrag.appendChild(row);
    });
    const totalRow = document.createElement('tr');
    totalRow.className = 'table-light fw-bold';
    const totalLabel = document.createElement('td');
    totalLabel.textContent = 'Tổng hội viên đang hoạt động';
    const totalVal = document.createElement('td');
    totalVal.className = 'text-end';
    totalVal.textContent = String(totalActive);
    totalRow.appendChild(totalLabel);
    totalRow.appendChild(totalVal);
    statusFrag.appendChild(totalRow);
    activeStatusTableBody.replaceChildren(statusFrag);

    const pkgList = Array.isArray(payload.activeByPackage)
      ? payload.activeByPackage
      : [];
    const pkgFrag = document.createDocumentFragment();
    if (!pkgList.length) {
      const emptyRow = document.createElement('tr');
      const cell = document.createElement('td');
      cell.colSpan = 2;
      cell.className = 'text-center text-muted py-3';
      cell.textContent = 'Chưa có hội viên nào đang còn hạn gói tập.';
      emptyRow.appendChild(cell);
      pkgFrag.appendChild(emptyRow);
    } else {
      pkgList.forEach(function (item) {
        const row = document.createElement('tr');
        const nameCell = document.createElement('td');
        nameCell.textContent = item.packageName || '—';
        const countCell = document.createElement('td');
        countCell.className = 'text-end';
        countCell.textContent = String(item.memberCount || 0);
        row.appendChild(nameCell);
        row.appendChild(countCell);
        pkgFrag.appendChild(row);
      });
    }
    activePackageTableBody.replaceChildren(pkgFrag);
  }

  function renderCharts(payload, monthlyNewMembers, monthlyRevenue) {
    if (typeof window.Chart !== 'function') {
      const msg =
        'Không thể tải thư viện Chart.js để hiển thị biểu đồ. Bảng số liệu chi tiết vẫn được hiển thị đầy đủ bên dưới.';
      showChartFallback(newMembersChartError, newMembersChartWrap, msg);
      showChartFallback(revenueChartError, revenueChartWrap, msg);
      showChartFallback(activeChartError, activeChartWrap, msg);
      return;
    }

    try {
      hideChartFallback(newMembersChartError, newMembersChartWrap);
      if (newMembersChart) {
        newMembersChart.destroy();
      }
      newMembersChart = new window.Chart(newMembersCanvas.getContext('2d'), {
        type: 'bar',
        data: {
          labels: MONTH_LABELS,
          datasets: [
            {
              label: 'Hội viên đăng ký mới',
              data: monthlyNewMembers,
              backgroundColor: 'rgba(13, 110, 253, 0.7)',
              borderColor: 'rgba(13, 110, 253, 1)',
              borderWidth: 1,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: {
              beginAtZero: true,
              ticks: { precision: 0 },
            },
          },
        },
      });
    } catch (_err) {
      showChartFallback(
        newMembersChartError,
        newMembersChartWrap,
        'Không thể khởi tạo biểu đồ hội viên mới. Bảng số liệu vẫn được giữ nguyên.'
      );
    }

    try {
      hideChartFallback(revenueChartError, revenueChartWrap);
      if (revenueChart) {
        revenueChart.destroy();
      }
      revenueChart = new window.Chart(revenueCanvas.getContext('2d'), {
        type: 'bar',
        data: {
          labels: MONTH_LABELS,
          datasets: [
            {
              label: 'Doanh thu (VNĐ)',
              data: monthlyRevenue,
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
      showChartFallback(
        revenueChartError,
        revenueChartWrap,
        'Không thể khởi tạo biểu đồ doanh thu. Bảng số liệu vẫn được giữ nguyên.'
      );
    }

    try {
      hideChartFallback(activeChartError, activeChartWrap);
      if (activeMembersChart) {
        activeMembersChart.destroy();
      }
      const byStatus = payload.activeByStatus || {};
      const activeCount = Number(byStatus.active || 0);
      const pendingCount = Number(byStatus.pendingAssignment || 0);
      const total = activeCount + pendingCount;
      activeMembersChart = new window.Chart(activeCanvas.getContext('2d'), {
        type: 'doughnut',
        data: {
          labels:
            total > 0
              ? ['Đã phân công HLV', 'Chờ phân công HLV']
              : ['Chưa có hội viên hoạt động'],
          datasets: [
            {
              data: total > 0 ? [activeCount, pendingCount] : [1],
              backgroundColor:
                total > 0
                  ? ['rgba(25, 135, 84, 0.8)', 'rgba(255, 193, 7, 0.85)']
                  : ['rgba(206, 212, 218, 0.8)'],
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
        },
      });
    } catch (_err) {
      showChartFallback(
        activeChartError,
        activeChartWrap,
        'Không thể khởi tạo biểu đồ hội viên đang hoạt động. Bảng số liệu vẫn được giữ nguyên.'
      );
    }
  }

  async function loadOverview(year) {
    clearError();
    kpiYears.forEach(function (el) {
      el.textContent = String(year);
    });

    try {
      const response = await fetch(
        '/api/reports/overview?year=' + encodeURIComponent(year),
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
            : 'Không thể tải dữ liệu báo cáo thống kê.';
        showError(msg);
        return;
      }

      const monthlyNewMembers = normalizeMonthlyArray(payload.newMembersByMonth);
      const monthlyRevenue = normalizeMonthlyArray(payload.monthlyRevenue);

      kpiTotalRevenue.textContent = formatVnd(payload.totalRevenue);
      kpiNewMembers.textContent = String(payload.totalNewMembers || 0) + ' hội viên';
      kpiActiveMembers.textContent = String(payload.activeMembers || 0) + ' hội viên';
      kpiPendingAssignments.textContent =
        String(payload.pendingAssignments || 0) + ' gói';

      setNotice(
        newMembersNotice,
        Boolean(payload.isNewMembersEmpty),
        'Chưa có dữ liệu hội viên đăng ký mới trong năm đã chọn.'
      );
      setNotice(
        revenueNotice,
        Boolean(payload.isRevenueEmpty),
        'Chưa có dữ liệu doanh thu trong năm đã chọn.'
      );

      // Luôn render bảng số liệu trước khi khởi tạo Chart.js
      renderMonthlyTable(
        newMembersTableBody,
        monthlyNewMembers,
        function (val) {
          return String(val);
        },
        'Tổng hội viên mới cả năm'
      );
      renderMonthlyTable(
        revenueTableBody,
        monthlyRevenue,
        formatVnd,
        'Tổng doanh thu cả năm'
      );
      renderActiveTables(payload);

      renderCharts(payload, monthlyNewMembers, monthlyRevenue);
    } catch (_err) {
      showError('Lỗi kết nối khi tải dữ liệu báo cáo thống kê.');
    }
  }

  yearSelect.addEventListener('change', function () {
    loadOverview(yearSelect.value);
  });

  loadOverview(yearSelect.value);
})();
