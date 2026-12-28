(function () {
  'use strict';

  var form = document.getElementById('plan-form');
  var tbody = document.getElementById('plan-items-body');
  var template = document.getElementById('plan-item-template');
  var addBtn = document.getElementById('add-plan-item-btn');

  if (!form || !tbody || !template || !addBtn) {
    return;
  }

  var nextIndex = parseInt(tbody.dataset.nextIndex || '0', 10);
  if (Number.isNaN(nextIndex)) {
    nextIndex = tbody.children.length;
  }

  function addRow() {
    var fragment = template.content.cloneNode(true);
    fragment.querySelectorAll('[name]').forEach(function (element) {
      element.name = element.name.replace('__INDEX__', String(nextIndex));
    });
    nextIndex += 1;
    tbody.appendChild(fragment);
    tbody.dataset.nextIndex = String(nextIndex);
  }

  addBtn.addEventListener('click', addRow);

  tbody.addEventListener('click', function (event) {
    var removeBtn = event.target.closest('.remove-plan-item-btn');
    if (!removeBtn) {
      return;
    }
    var row = removeBtn.closest('tr');
    if (row) {
      row.remove();
    }
  });
})();
