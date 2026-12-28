(function () {
  const forms = document.querySelectorAll('.assignment-form');

  function evaluateCapacity(selectEl) {
    const selected = selectEl.options[selectEl.selectedIndex];
    if (!selected || !selected.value) {
      return { overCapacity: false, message: '' };
    }
    const currentTrainerId = selectEl.dataset.currentTrainerId || '';
    if (selected.value === currentTrainerId) {
      return { overCapacity: false, message: '' };
    }
    const activeCount = Number(selected.dataset.activeCount || 0);
    const maxMembers = Number(selected.dataset.maxMembers || 0);
    if (maxMembers > 0 && activeCount >= maxMembers) {
      return {
        overCapacity: true,
        message:
          'Cảnh báo: HLV đã đạt/vượt sức chứa (' +
          activeCount +
          '/' +
          maxMembers +
          ' hội viên). Phân công sẽ vượt giới hạn tối đa.',
      };
    }
    return { overCapacity: false, message: '' };
  }

  forms.forEach(function (form) {
    const selectEl = form.querySelector('.trainer-select');
    const warningEl = form.querySelector('.capacity-warning');
    if (!selectEl || !warningEl) {
      return;
    }

    function updateWarning() {
      const check = evaluateCapacity(selectEl);
      if (check.overCapacity) {
        warningEl.textContent = check.message;
        warningEl.classList.remove('d-none');
      } else {
        warningEl.textContent = '';
        warningEl.classList.add('d-none');
      }
    }

    selectEl.addEventListener('change', updateWarning);
    form.addEventListener('submit', function (event) {
      const check = evaluateCapacity(selectEl);
      if (check.overCapacity) {
        const confirmed = window.confirm(
          check.message + '\nBạn có chắc vẫn muốn tiếp tục phân công?'
        );
        if (!confirmed) {
          event.preventDefault();
        }
      }
    });

    updateWarning();
  });
})();
