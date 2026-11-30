/**
 * YatraSetu V2: Accessible Vanilla JavaScript Interactions
 * - Responsive navigation drawer toggle
 * - Accessible delete & edit modals with Tab focus trapping and Escape handling
 * - Password visibility toggle for Admin Login
 * - Flash alert dismissal, Add First Stop navigation, client validation, and filter reset
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Mobile Navigation Toggle
    const navToggleBtn = document.getElementById('navToggleBtn');
    const primaryNav = document.getElementById('primaryNav');
    if (navToggleBtn && primaryNav) {
        navToggleBtn.addEventListener('click', function () {
            const isOpen = primaryNav.classList.toggle('open');
            navToggleBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
        });
    }

    // 2. Flash alert close button
    document.querySelectorAll('.alert-close').forEach(btn => {
        btn.addEventListener('click', function () {
            const alert = this.closest('.alert');
            if (alert) {
                alert.style.opacity = '0';
                setTimeout(() => alert.remove(), 180);
            }
        });
    });

    // 3. Shared Accessible Modal Controller with Focus Trapping & Escape Handling
    function setupModal(modalEl, triggerSelector, cancelBtn, onOpen) {
        if (!modalEl) return null;
        let lastTrigger = null;
        modalEl.setAttribute('aria-hidden', 'true');

        function getFocusableElements() {
            return Array.from(
                modalEl.querySelectorAll(
                    'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
                )
            ).filter(el => el.offsetParent !== null);
        }

        function close() {
            modalEl.classList.remove('active');
            modalEl.setAttribute('aria-hidden', 'true');
            if (lastTrigger && typeof lastTrigger.focus === 'function') {
                lastTrigger.focus();
            }
        }

        document.querySelectorAll(triggerSelector).forEach(trigger => {
            trigger.addEventListener('click', function (e) {
                e.preventDefault();
                lastTrigger = this;
                if (typeof onOpen === 'function') {
                    onOpen(this);
                }
                modalEl.classList.add('active');
                modalEl.setAttribute('aria-hidden', 'false');

                const focusable = getFocusableElements();
                if (cancelBtn && typeof cancelBtn.focus === 'function') {
                    cancelBtn.focus();
                } else if (focusable.length > 0) {
                    focusable[0].focus();
                }
            });
        });

        if (cancelBtn) {
            cancelBtn.addEventListener('click', close);
        }

        modalEl.addEventListener('click', function (e) {
            if (e.target === modalEl) {
                close();
            }
        });

        modalEl.addEventListener('keydown', function (e) {
            if (!modalEl.classList.contains('active')) return;
            if (e.key === 'Escape') {
                e.preventDefault();
                close();
                return;
            }
            if (e.key === 'Tab') {
                const focusable = getFocusableElements();
                if (focusable.length === 0) return;
                const first = focusable[0];
                const last = focusable[focusable.length - 1];
                if (e.shiftKey && document.activeElement === first) {
                    e.preventDefault();
                    last.focus();
                } else if (!e.shiftKey && document.activeElement === last) {
                    e.preventDefault();
                    first.focus();
                }
            }
        });

        return { close };
    }

    // Delete Confirmation Modal
    const deleteModal = document.getElementById('deleteConfirmModal');
    const deleteForm = document.getElementById('deleteConfirmForm');
    const deleteItemNameSpan = document.getElementById('deleteItemName');
    const deleteCancelBtn = document.getElementById('deleteCancelBtn');
    const deleteWarningText = document.getElementById('deleteWarningText');
    const modalTitle = document.getElementById('modalTitle');

    setupModal(deleteModal, '.btn-delete-trigger', deleteCancelBtn, function (trigger) {
        const actionUrl = trigger.getAttribute('data-action');
        const itemName = trigger.getAttribute('data-name') || 'this item';
        const warningMsg = trigger.getAttribute('data-warning') || 'This action cannot be undone.';
        const customTitle = trigger.getAttribute('data-title') || 'Confirm Deletion';

        if (deleteForm) deleteForm.setAttribute('action', actionUrl);
        if (deleteItemNameSpan) deleteItemNameSpan.textContent = itemName;
        if (deleteWarningText) deleteWarningText.textContent = warningMsg;
        if (modalTitle) modalTitle.textContent = customTitle;
    });

    // Edit Stop Modal
    const editStopModal = document.getElementById('editStopModal');
    const editStopForm = document.getElementById('editStopForm');
    const editStopPlaceName = document.getElementById('editStopPlaceName');
    const modalPlannedDays = document.getElementById('modal_planned_days');
    const modalStopNotes = document.getElementById('modal_stop_notes');
    const editStopCancelBtn = document.getElementById('editStopCancelBtn');

    setupModal(editStopModal, '.btn-edit-stop', modalPlannedDays || editStopCancelBtn, function (trigger) {
        const actionUrl = trigger.getAttribute('data-action');
        const placeName = trigger.getAttribute('data-name') || 'Destination';
        const order = trigger.getAttribute('data-order') || '';
        const days = trigger.getAttribute('data-days') || '1';
        const notes = trigger.getAttribute('data-notes') || '';

        if (editStopForm) editStopForm.setAttribute('action', actionUrl);
        if (editStopPlaceName) editStopPlaceName.textContent = `#${order}: ${placeName}`;
        if (modalPlannedDays) {
            modalPlannedDays.value = days;
            setTimeout(() => modalPlannedDays.select(), 10);
        }
        if (modalStopNotes) modalStopNotes.value = notes;
    });

    // Ensure Edit Stop cancel button closes cleanly
    if (editStopCancelBtn && editStopModal) {
        editStopCancelBtn.addEventListener('click', function () {
            editStopModal.classList.remove('active');
            editStopModal.setAttribute('aria-hidden', 'true');
        });
    }

    // 4. Accessible Password Visibility Toggle (Admin Login)
    const togglePasswordBtn = document.getElementById('togglePasswordBtn');
    const adminPasswordInput = document.getElementById('admin_password');
    if (togglePasswordBtn && adminPasswordInput) {
        togglePasswordBtn.addEventListener('click', function () {
            const isHidden = adminPasswordInput.getAttribute('type') === 'password';
            adminPasswordInput.setAttribute('type', isHidden ? 'text' : 'password');
            togglePasswordBtn.setAttribute('aria-pressed', isHidden ? 'true' : 'false');
            togglePasswordBtn.setAttribute('aria-label', isHidden ? 'Hide password' : 'Show password');
            const eyeOpen = togglePasswordBtn.querySelector('.icon-eye-open');
            const eyeClosed = togglePasswordBtn.querySelector('.icon-eye-closed');
            if (eyeOpen && eyeClosed) {
                eyeOpen.hidden = isHidden;
                eyeClosed.hidden = !isHidden;
            }
        });
    }

    // 5. "Add First Stop" Smooth Navigation and Focus Handler
    const addFirstStopBtn = document.getElementById('addFirstStopBtn');
    if (addFirstStopBtn) {
        addFirstStopBtn.addEventListener('click', function (e) {
            e.preventDefault();
            const targetSection = document.getElementById('addStopSection');
            const destSelect = document.getElementById('destination_id');

            if (targetSection) {
                targetSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
                targetSection.classList.add('highlight-section');
                setTimeout(() => targetSection.classList.remove('highlight-section'), 2000);
            }

            if (destSelect) {
                setTimeout(() => {
                    destSelect.focus({ preventScroll: true });
                }, 320);
            }
        });
    }

    // 6. Client-side form validation helper
    document.querySelectorAll('.needs-validation').forEach(form => {
        form.addEventListener('submit', function (e) {
            let isValid = true;
            const requiredInputs = form.querySelectorAll('[required]');

            requiredInputs.forEach(input => {
                if (!input.value.trim()) {
                    isValid = false;
                    input.classList.add('is-invalid');
                } else {
                    input.classList.remove('is-invalid');
                }
            });

            form.querySelectorAll('input[type="number"][name*="days"]').forEach(input => {
                if (parseInt(input.value, 10) <= 0) {
                    isValid = false;
                    input.classList.add('is-invalid');
                }
            });

            if (!isValid) {
                e.preventDefault();
                const firstInvalid = form.querySelector('.is-invalid');
                if (firstInvalid) firstInvalid.focus();
            }
        });
    });

    // 7. Quick filter reset helper
    const clearFilterBtn = document.getElementById('clearFiltersBtn');
    if (clearFilterBtn) {
        clearFilterBtn.addEventListener('click', function () {
            const form = this.closest('form');
            if (form) {
                form.querySelectorAll('input[type="text"]').forEach(i => i.value = '');
                form.querySelectorAll('select').forEach(s => s.selectedIndex = 0);
                form.submit();
            }
        });
    }
});
