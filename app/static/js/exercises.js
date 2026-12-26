(function () {
  const form = document.getElementById('exercise-form');
  const formTitle = document.getElementById('exercise-form-title');
  const modalElement = document.getElementById('exercise-modal');
  const idInput = document.getElementById('exercise_id');
  const nameInput = document.getElementById('name');
  const muscleGroupInput = document.getElementById('muscle_group');
  const descriptionInput = document.getElementById('description');
  const isActiveInput = document.getElementById('is_active');
  const addBtn = document.getElementById('add-exercise-btn');
  const tableBody = document.getElementById('exercises-table-body');
  const messageBox = document.getElementById('exercises-message');
  const deleteForm = document.getElementById('exercise-delete-form');

  if (!form || !tableBody || !messageBox) {
    return;
  }

  let modal = null;
  if (modalElement && window.bootstrap && window.bootstrap.Modal) {
    modal = window.bootstrap.Modal.getOrCreateInstance(modalElement);
  }

  function showModal() {
    if (modal) {
      modal.show();
      return;
    }
    if (modalElement) {
      modalElement.classList.add('show');
      modalElement.style.display = 'block';
      modalElement.removeAttribute('aria-hidden');
    }
  }

  function clearMessage() {
    messageBox.className = 'mb-3 d-none';
    messageBox.replaceChildren();
  }

  function showError(text) {
    messageBox.className = 'alert alert-danger d-flex justify-content-between align-items-center mb-3';
    const textSpan = document.createElement('span');
    textSpan.textContent = text;
    const retryBtn = document.createElement('button');
    retryBtn.type = 'button';
    retryBtn.className = 'btn btn-outline-danger btn-sm';
    retryBtn.textContent = 'Thử lại';
    retryBtn.addEventListener('click', loadExercises);
    messageBox.replaceChildren(textSpan, retryBtn);
  }

  function setStatusRow(text) {
    const row = document.createElement('tr');
    const cell = document.createElement('td');
    cell.colSpan = 4;
    cell.className = 'text-center text-muted py-4';
    cell.textContent = text;
    row.appendChild(cell);
    tableBody.replaceChildren(row);
  }

  function createBadge(text, className) {
    const badge = document.createElement('span');
    badge.className = className;
    badge.textContent = text;
    return badge;
  }

  function resetToCreateMode() {
    idInput.value = '';
    nameInput.value = '';
    muscleGroupInput.value = '';
    descriptionInput.value = '';
    isActiveInput.checked = true;
    isActiveInput.disabled = true;
    formTitle.textContent = 'Thêm bài tập';
  }

  function openCreateModal() {
    resetToCreateMode();
    showModal();
  }

  function enterEditMode(exercise) {
    idInput.value = String(exercise.id);
    nameInput.value = exercise.name || '';
    muscleGroupInput.value = exercise.muscle_group || '';
    descriptionInput.value = exercise.description || '';
    isActiveInput.disabled = false;
    isActiveInput.checked = Boolean(exercise.is_active);
    formTitle.textContent = 'Sửa bài tập';
    showModal();
  }

  function renderExercises(exercises) {
    if (!exercises.length) {
      setStatusRow('Chưa có bài tập nào.');
      return;
    }

    const fragment = document.createDocumentFragment();
    exercises.forEach(function (exercise, index) {
      const row = document.createElement('tr');

      const indexCell = document.createElement('td');
      indexCell.className = 'text-center';
      indexCell.textContent = String(index + 1);
      row.appendChild(indexCell);

      const nameCell = document.createElement('td');
      const nameLine = document.createElement('div');
      nameLine.className = 'fw-semibold';
      nameLine.textContent = exercise.name || '—';
      nameCell.appendChild(nameLine);

      if (exercise.description) {
        const descriptionLine = document.createElement('div');
        descriptionLine.className = 'small text-muted';
        descriptionLine.textContent = exercise.description;
        nameCell.appendChild(descriptionLine);
      }

      const badges = document.createElement('div');
      badges.className = 'd-flex flex-wrap gap-1 mt-1';
      if (!exercise.is_active) {
        badges.appendChild(
          createBadge('Ngừng áp dụng', 'badge bg-secondary')
        );
      }
      if (exercise.is_used) {
        badges.appendChild(
          createBadge('Đã dùng trong lịch', 'badge bg-info text-dark')
        );
      }
      if (badges.childElementCount) {
        nameCell.appendChild(badges);
      }
      row.appendChild(nameCell);

      const muscleCell = document.createElement('td');
      muscleCell.textContent = exercise.muscle_group || '—';
      row.appendChild(muscleCell);

      const actionCell = document.createElement('td');
      actionCell.className = 'text-center text-nowrap';
      const editBtn = document.createElement('button');
      editBtn.type = 'button';
      editBtn.className = 'btn btn-outline-secondary btn-sm me-1';
      editBtn.textContent = 'Sửa';
      editBtn.addEventListener('click', function () {
        enterEditMode(exercise);
      });
      actionCell.appendChild(editBtn);

      const deleteBtn = document.createElement('button');
      deleteBtn.type = 'button';
      deleteBtn.className = 'btn btn-outline-danger btn-sm';
      deleteBtn.textContent = 'Xóa';
      deleteBtn.addEventListener('click', function () {
        if (!deleteForm) {
          return;
        }
        if (window.confirm('Bạn có chắc muốn xóa bài tập này?')) {
          deleteForm.action = '/admin/exercises/' + exercise.id + '/delete';
          deleteForm.submit();
        }
      });
      actionCell.appendChild(deleteBtn);
      row.appendChild(actionCell);

      fragment.appendChild(row);
    });

    tableBody.replaceChildren(fragment);
  }

  async function loadExercises() {
    clearMessage();
    setStatusRow('Đang tải danh sách bài tập...');
    try {
      const response = await fetch('/api/admin/exercises', {
        headers: { Accept: 'application/json' },
      });
      let payload = null;
      try {
        payload = await response.json();
      } catch (_err) {
        payload = null;
      }
      if (!response.ok) {
        const msg =
          payload && payload.error
            ? payload.error
            : 'Không thể tải danh sách bài tập.';
        setStatusRow('Không thể tải dữ liệu.');
        showError(msg);
        return;
      }
      const list = payload && Array.isArray(payload.exercises)
        ? payload.exercises
        : [];
      renderExercises(list);
    } catch (_error) {
      setStatusRow('Không thể tải dữ liệu.');
      showError('Không thể tải danh sách bài tập.');
    }
  }

  if (addBtn) {
    addBtn.addEventListener('click', openCreateModal);
  }

  if (modalElement) {
    modalElement.addEventListener('shown.bs.modal', function () {
      nameInput.focus();
    });
    modalElement.addEventListener('hidden.bs.modal', resetToCreateMode);
    if (modalElement.dataset.autoOpen === 'true') {
      showModal();
    }
  }

  loadExercises();
})();
