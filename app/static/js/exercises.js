(function () {
  const form = document.getElementById('exercise-form');
  const formTitle = document.getElementById('exercise-form-title');
  const idInput = document.getElementById('exercise_id');
  const nameInput = document.getElementById('name');
  const muscleGroupInput = document.getElementById('muscle_group');
  const descriptionInput = document.getElementById('description');
  const isActiveInput = document.getElementById('is_active');
  const cancelBtn = document.getElementById('cancel-edit-btn');
  const tableBody = document.getElementById('exercises-table-body');
  const messageBox = document.getElementById('exercises-message');
  const deleteForm = document.getElementById('exercise-delete-form');

  if (!form || !tableBody || !messageBox) {
    return;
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
    cell.colSpan = 6;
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

  function enterEditMode(exercise) {
    idInput.value = String(exercise.id);
    nameInput.value = exercise.name || '';
    muscleGroupInput.value = exercise.muscle_group || '';
    descriptionInput.value = exercise.description || '';
    isActiveInput.disabled = false;
    isActiveInput.checked = Boolean(exercise.is_active);
    formTitle.textContent = 'Sửa bài tập';
    cancelBtn.classList.remove('d-none');
    nameInput.focus();
  }

  function resetToCreateMode() {
    idInput.value = '';
    nameInput.value = '';
    muscleGroupInput.value = '';
    descriptionInput.value = '';
    isActiveInput.checked = true;
    isActiveInput.disabled = true;
    formTitle.textContent = 'Thêm bài tập';
    cancelBtn.classList.add('d-none');
  }

  function renderExercises(exercises) {
    if (!exercises.length) {
      setStatusRow('Chưa có bài tập nào.');
      return;
    }

    const fragment = document.createDocumentFragment();
    exercises.forEach(function (exercise) {
      const row = document.createElement('tr');

      const nameCell = document.createElement('td');
      nameCell.className = 'fw-semibold';
      nameCell.textContent = exercise.name || '—';
      row.appendChild(nameCell);

      const muscleCell = document.createElement('td');
      muscleCell.textContent = exercise.muscle_group || '—';
      row.appendChild(muscleCell);

      const descCell = document.createElement('td');
      descCell.textContent = exercise.description || '—';
      row.appendChild(descCell);

      const statusCell = document.createElement('td');
      statusCell.appendChild(
        exercise.is_active
          ? createBadge('Đang áp dụng', 'badge bg-success')
          : createBadge('Ngừng áp dụng', 'badge bg-secondary')
      );
      row.appendChild(statusCell);

      const usedCell = document.createElement('td');
      usedCell.appendChild(
        exercise.is_used
          ? createBadge('Đã dùng trong lịch', 'badge bg-info text-dark')
          : createBadge('Chưa dùng', 'badge bg-light text-dark border')
      );
      row.appendChild(usedCell);

      const actionCell = document.createElement('td');
      actionCell.className = 'text-end text-nowrap';
      const editBtn = document.createElement('button');
      editBtn.type = 'button';
      editBtn.className = 'btn btn-outline-primary btn-sm me-1';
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

  if (cancelBtn) {
    cancelBtn.addEventListener('click', resetToCreateMode);
  }

  loadExercises();
})();
