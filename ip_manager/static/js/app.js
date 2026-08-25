document.querySelectorAll('[data-confirm]').forEach((form) => {
  form.addEventListener('submit', (event) => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
});
(() => {
  const storageKey = 'it-equipment-manager.ui-preferences.v1';
  const defaults = { fontSize: 'standard', fontFamily: 'kai', theme: 'dark' };
  const allowed = {
    fontSize: ['small', 'standard', 'large', 'xlarge'],
    fontFamily: ['system', 'kai', 'ming', 'times'],
    theme: ['dark', 'light', 'contrast'],
  };

  const normalizePreferences = (value = {}) => ({
    fontSize: allowed.fontSize.includes(value.fontSize) ? value.fontSize : defaults.fontSize,
    fontFamily: allowed.fontFamily.includes(value.fontFamily) ? value.fontFamily : defaults.fontFamily,
    theme: allowed.theme.includes(value.theme) ? value.theme : defaults.theme,
  });

  const readPreferences = () => {
    try {
      return normalizePreferences(JSON.parse(window.localStorage.getItem(storageKey) || '{}'));
    } catch (_error) {
      return { ...defaults };
    }
  };

  const applyPreferences = (preferences) => {
    const value = normalizePreferences(preferences);
    document.documentElement.dataset.fontSize = value.fontSize;
    document.documentElement.dataset.fontFamily = value.fontFamily;
    document.documentElement.dataset.theme = value.theme;
    return value;
  };

  let savedPreferences = readPreferences();
  applyPreferences(savedPreferences);

  const overlay = document.querySelector('#ui-preferences-overlay');
  const openButton = document.querySelector('#ui-preferences-open');
  const closeButton = document.querySelector('#ui-preferences-close');
  const cancelButton = document.querySelector('#ui-preferences-cancel');
  const resetButton = document.querySelector('#ui-preferences-reset');
  const form = document.querySelector('#ui-preferences-form');
  if (!overlay || !openButton || !form) return;

  const syncForm = (preferences) => {
    const value = normalizePreferences(preferences);
    form.elements.fontSize.value = value.fontSize;
    form.elements.fontFamily.value = value.fontFamily;
    form.elements.theme.value = value.theme;
  };

  const formPreferences = () => normalizePreferences({
    fontSize: form.elements.fontSize.value,
    fontFamily: form.elements.fontFamily.value,
    theme: form.elements.theme.value,
  });

  const openDialog = () => {
    savedPreferences = readPreferences();
    syncForm(savedPreferences);
    overlay.hidden = false;
    document.body.classList.add('preferences-open');
    closeButton?.focus();
  };

  const closeDialog = (restore = true) => {
    if (restore) applyPreferences(savedPreferences);
    overlay.hidden = true;
    document.body.classList.remove('preferences-open');
    openButton.focus();
  };

  openButton.addEventListener('click', openDialog);
  closeButton?.addEventListener('click', () => closeDialog());
  cancelButton?.addEventListener('click', () => closeDialog());
  overlay.addEventListener('click', (event) => {
    if (event.target === overlay) closeDialog();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !overlay.hidden) closeDialog();
  });
  form.addEventListener('change', () => applyPreferences(formPreferences()));
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    savedPreferences = applyPreferences(formPreferences());
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(savedPreferences));
    } catch (_error) {
      // Storage may be disabled; the current page can still use the selected preferences.
    }
    closeDialog(false);
  });
  resetButton?.addEventListener('click', () => {
    syncForm(defaults);
    applyPreferences(defaults);
  });
})();
document.querySelectorAll('[data-auto-submit]').forEach((control) => {
  control.addEventListener('change', () => control.form?.requestSubmit());
});

(() => {
  const form = document.querySelector('[data-bulk-delete-form]');
  const selectPage = document.querySelector('[data-select-page]');
  const itemCheckboxes = [...document.querySelectorAll('[data-device-select]')];
  const deleteButton = document.querySelector('[data-bulk-delete-button]');
  const selectedCount = document.querySelector('[data-selected-count]');
  if (!form || !selectPage || !deleteButton || !selectedCount) return;

  const refreshSelection = () => {
    const checkedCount = itemCheckboxes.filter((checkbox) => checkbox.checked).length;
    selectedCount.textContent = String(checkedCount);
    deleteButton.disabled = checkedCount === 0;
    selectPage.checked = itemCheckboxes.length > 0 && checkedCount === itemCheckboxes.length;
    selectPage.indeterminate = checkedCount > 0 && checkedCount < itemCheckboxes.length;
  };

  selectPage.addEventListener('change', () => {
    itemCheckboxes.forEach((checkbox) => {
      checkbox.checked = selectPage.checked;
    });
    refreshSelection();
  });
  itemCheckboxes.forEach((checkbox) => checkbox.addEventListener('change', refreshSelection));
  form.addEventListener('submit', (event) => {
    const checkedCount = itemCheckboxes.filter((checkbox) => checkbox.checked).length;
    if (!checkedCount) {
      event.preventDefault();
      window.alert('請至少選擇一筆設備資料。');
      return;
    }
    const message = (form.dataset.bulkConfirm || '').replace('{count}', String(checkedCount));
    if (!window.confirm(message)) event.preventDefault();
  });
  refreshSelection();
})();
