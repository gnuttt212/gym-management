(function () {
  const roleSelect = document.getElementById('role');
  const trainerSection = document.getElementById('trainer-fields-section');
  const maxMembersInput = document.getElementById('max_members');

  if (!roleSelect || !trainerSection) {
    return;
  }

  function syncTrainerSection() {
    const isTrainer = roleSelect.value === 'TRAINER';
    trainerSection.classList.toggle('d-none', !isTrainer);
    if (maxMembersInput) {
      maxMembersInput.required = isTrainer;
      if (isTrainer && !maxMembersInput.value) {
        maxMembersInput.value = '15';
      }
    }
  }

  roleSelect.addEventListener('change', syncTrainerSection);
  syncTrainerSection();
})();
