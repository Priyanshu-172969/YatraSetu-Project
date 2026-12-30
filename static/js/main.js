/**
 * YatraSetu V2: Accessible Vanilla JavaScript Interactions
 * - Responsive navigation drawer toggle with Escape & outside-click dismissal
 * - Accessible delete & edit modals with body scroll lock, Tab trapping, and focus restore
 * - Blocked-delete state handling for destinations in active itineraries
 * - Accessible form validation with inline messages, aria-describedby, and polite summary
 * - Progressive auto-submit, filter reset, password toggle, and reduced-motion-safe reveals
 */

(function () {
    'use strict';

    const motionQuery = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
    const prefersReducedMotion = Boolean(motionQuery && motionQuery.matches);

    if (!prefersReducedMotion && 'IntersectionObserver' in window) {
        document.documentElement.classList.add('js-motion-ready');
    }

    document.addEventListener('DOMContentLoaded', function () {
        // 1. Mobile Navigation Toggle + Escape + Outside Click
        const navToggleBtn = document.getElementById('navToggleBtn');
        const primaryNav = document.getElementById('primaryNav');
        const navbar = document.querySelector('.navbar');

        function setNavOpen(isOpen) {
            if (!navToggleBtn || !primaryNav) return;
            primaryNav.classList.toggle('open', isOpen);
            navToggleBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
        }

        if (navToggleBtn && primaryNav) {
            navToggleBtn.addEventListener('click', function () {
                const isOpen = !primaryNav.classList.contains('open');
                setNavOpen(isOpen);
            });

            document.addEventListener('keydown', function (e) {
                if (e.key === 'Escape' && primaryNav.classList.contains('open')) {
                    const activeModal = document.querySelector('.modal-overlay.active');
                    if (activeModal) return;
                    setNavOpen(false);
                    navToggleBtn.focus();
                }
            });

            document.addEventListener('click', function (e) {
                if (!primaryNav.classList.contains('open')) return;
                if (navbar && !navbar.contains(e.target)) {
                    setNavOpen(false);
                }
            });
        }

        // 2. Flash Alert Dismissal
        document.querySelectorAll('.alert-close').forEach(function (btn) {
            btn.addEventListener('click', function () {
                const alert = this.closest('.alert');
                if (!alert) return;
                if (prefersReducedMotion) {
                    alert.remove();
                    return;
                }
                alert.style.opacity = '0';
                window.setTimeout(function () {
                    alert.remove();
                }, 180);
            });
        });

        // 3. Shared Accessible Modal Controller
        function setupModal(modalEl, triggerSelector, cancelBtn, onOpen, options) {
            if (!modalEl) return null;
            const opts = options || {};
            let lastTrigger = null;
            modalEl.setAttribute('aria-hidden', 'true');

            function getFocusableElements() {
                return Array.from(
                    modalEl.querySelectorAll(
                        'a[href], button:not([disabled]):not([hidden]), textarea:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
                    )
                ).filter(function (el) {
                    if (el.hidden || el.closest('[hidden]')) return false;
                    return (el.offsetParent !== null || el.getClientRects().length > 0) &&
                        window.getComputedStyle(el).visibility !== 'hidden';
                });
            }

            function close() {
                modalEl.classList.remove('active');
                modalEl.setAttribute('aria-hidden', 'true');
                if (!document.querySelector('.modal-overlay.active')) {
                    document.body.classList.remove('modal-open');
                }
                if (lastTrigger && typeof lastTrigger.focus === 'function') {
                    lastTrigger.focus();
                }
                lastTrigger = null;
            }

            document.querySelectorAll(triggerSelector).forEach(function (trigger) {
                trigger.addEventListener('click', function (e) {
                    e.preventDefault();
                    lastTrigger = this;

                    if (typeof onOpen === 'function') {
                        onOpen(this);
                    }

                    modalEl.classList.add('active');
                    modalEl.setAttribute('aria-hidden', 'false');
                    document.body.classList.add('modal-open');
                    void modalEl.offsetHeight;

                    const focusable = getFocusableElements();
                    const focusTarget = (opts.initialFocusEl && !opts.initialFocusEl.disabled)
                        ? opts.initialFocusEl
                        : (cancelBtn && !cancelBtn.hidden && !cancelBtn.disabled ? cancelBtn : focusable[0]);

                    if (focusTarget && typeof focusTarget.focus === 'function') {
                        focusTarget.focus();
                        if (opts.selectInitialFocus && typeof focusTarget.select === 'function') {
                            focusTarget.select();
                        }
                        window.requestAnimationFrame(function () {
                            if (modalEl.classList.contains('active') && document.activeElement !== focusTarget) {
                                focusTarget.focus();
                                if (opts.selectInitialFocus && typeof focusTarget.select === 'function') {
                                    focusTarget.select();
                                }
                            }
                        });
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

            document.addEventListener('keydown', function (e) {
                if (!modalEl.classList.contains('active')) return;
                if (e.key === 'Escape') {
                    e.preventDefault();
                    close();
                    return;
                }
                if (e.key === 'Tab') {
                    const activeFocusable = getFocusableElements();
                    if (activeFocusable.length === 0) return;
                    const first = activeFocusable[0];
                    const last = activeFocusable[activeFocusable.length - 1];
                    if (e.shiftKey && (document.activeElement === first || !modalEl.contains(document.activeElement))) {
                        e.preventDefault();
                        last.focus();
                    } else if (!e.shiftKey && (document.activeElement === last || !modalEl.contains(document.activeElement))) {
                        e.preventDefault();
                        first.focus();
                    }
                }
            });

            return { close: close };
        }

        // Delete Confirmation Modal (with Blocked-Delete Support)
        const deleteModal = document.getElementById('deleteConfirmModal');
        const deleteForm = document.getElementById('deleteConfirmForm');
        const deleteItemNameSpan = document.getElementById('deleteItemName');
        const deleteItemPrompt = document.getElementById('deleteItemPrompt');
        const deleteCancelBtn = document.getElementById('deleteCancelBtn');
        const deleteWarningText = document.getElementById('deleteWarningText');
        const deleteConfirmSubmitBtn = document.getElementById('deleteConfirmSubmitBtn');
        const modalTitle = document.getElementById('modalTitle');

        setupModal(deleteModal, '.btn-delete-trigger', deleteCancelBtn, function (trigger) {
            const actionUrl = trigger.getAttribute('data-action') || '';
            const itemName = trigger.getAttribute('data-name') || 'this item';
            const warningMsg = trigger.getAttribute('data-warning') || 'This action cannot be undone.';
            const customTitle = trigger.getAttribute('data-title') || 'Confirm Deletion';
            const isBlocked = trigger.dataset.blocked === 'true';

            if (deleteItemNameSpan) deleteItemNameSpan.textContent = itemName;
            if (deleteItemPrompt) deleteItemPrompt.toggleAttribute('hidden', isBlocked);
            if (deleteWarningText) deleteWarningText.textContent = warningMsg;
            if (modalTitle) modalTitle.textContent = customTitle;

            if (isBlocked) {
                if (deleteForm) deleteForm.removeAttribute('action');
                if (deleteConfirmSubmitBtn) {
                    deleteConfirmSubmitBtn.hidden = true;
                    deleteConfirmSubmitBtn.disabled = true;
                }
                if (deleteCancelBtn) {
                    deleteCancelBtn.textContent = 'Close';
                }
            } else {
                if (deleteForm && actionUrl) deleteForm.setAttribute('action', actionUrl);
                if (deleteConfirmSubmitBtn) {
                    deleteConfirmSubmitBtn.hidden = false;
                    deleteConfirmSubmitBtn.disabled = false;
                    deleteConfirmSubmitBtn.textContent = 'Delete';
                }
                if (deleteCancelBtn) {
                    deleteCancelBtn.textContent = 'Cancel';
                }
            }
        });

        // Edit Stop Modal (Fixed: cancel button is editStopCancelBtn, focus goes to modalPlannedDays)
        const editStopModal = document.getElementById('editStopModal');
        const editStopForm = document.getElementById('editStopForm');
        const editStopPlaceName = document.getElementById('editStopPlaceName');
        const modalPlannedDays = document.getElementById('modal_planned_days');
        const modalStopNotes = document.getElementById('modal_stop_notes');
        const editStopCancelBtn = document.getElementById('editStopCancelBtn');

        setupModal(
            editStopModal,
            '.btn-edit-stop',
            editStopCancelBtn,
            function (trigger) {
                const actionUrl = trigger.getAttribute('data-action') || '';
                const placeName = trigger.getAttribute('data-name') || 'Destination';
                const order = trigger.getAttribute('data-order') || '';
                const days = trigger.getAttribute('data-days') || '1';
                const notes = trigger.getAttribute('data-notes') || '';

                if (editStopForm && actionUrl) editStopForm.setAttribute('action', actionUrl);
                if (editStopPlaceName) editStopPlaceName.textContent = '#' + order + ': ' + placeName;
                if (modalPlannedDays) modalPlannedDays.value = days;
                if (modalStopNotes) modalStopNotes.value = notes;
            },
            {
                initialFocusEl: modalPlannedDays,
                selectInitialFocus: true
            }
        );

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
                    eyeOpen.toggleAttribute('hidden', isHidden);
                    eyeClosed.toggleAttribute('hidden', !isHidden);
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
                    targetSection.scrollIntoView({
                        behavior: prefersReducedMotion ? 'auto' : 'smooth',
                        block: 'start'
                    });
                    if (!prefersReducedMotion) {
                        targetSection.classList.add('highlight-section');
                        window.setTimeout(function () {
                            targetSection.classList.remove('highlight-section');
                        }, 1850);
                    }
                }

                if (destSelect) {
                    window.setTimeout(function () {
                        destSelect.focus({ preventScroll: true });
                    }, prefersReducedMotion ? 0 : 280);
                }
            });
        }

        // 6. Accessible Client-Side Form Validation (.needs-validation)
        function isValidHttpUrl(raw) {
            if (!raw || /\s/.test(raw) || /[;,]/.test(raw)) {
                return false;
            }
            try {
                const parsed = new URL(raw);
                return (parsed.protocol === 'http:' || parsed.protocol === 'https:') && Boolean(parsed.hostname);
            } catch (err) {
                return false;
            }
        }

        function getFieldLabel(input) {
            const formGroup = input.closest('.form-group');
            const label = formGroup ? formGroup.querySelector('label[for="' + input.id + '"], label') : null;
            if (!label) return 'This field';
            return label.textContent.replace(/\s*\*\s*$/, '').trim();
        }

        function validateControl(input) {
            const raw = input.value.trim();
            const label = getFieldLabel(input);

            if (input.hasAttribute('required') && !raw) {
                return label + ' is required.';
            }

            if (raw && input.type === 'email') {
                const emailRe = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
                if (!emailRe.test(raw)) {
                    return 'Enter a valid email address, like name@example.com.';
                }
            }

            if (raw && input.hasAttribute('minlength')) {
                const minLen = parseInt(input.getAttribute('minlength'), 10);
                if (!Number.isNaN(minLen) && raw.length < minLen) {
                    return label + ' must be at least ' + minLen + ' characters.';
                }
            }

            if (raw && input.hasAttribute('maxlength')) {
                const maxLen = parseInt(input.getAttribute('maxlength'), 10);
                if (!Number.isNaN(maxLen) && raw.length > maxLen) {
                    return label + ' must be no more than ' + maxLen + ' characters.';
                }
            }

            if (raw && input.name === 'confirm_password' && input.form) {
                const pwField = input.form.querySelector('input[name="password"], input[name="new_password"]');
                if (pwField && input.value !== pwField.value) {
                    return 'Passwords do not match.';
                }
            }

            if (raw && input.type === 'number') {
                const num = Number(raw);
                const minAttr = input.getAttribute('min');
                const maxAttr = input.getAttribute('max');
                const hasMin = minAttr !== null && minAttr !== '';
                const hasMax = maxAttr !== null && maxAttr !== '';
                const min = hasMin ? Number(minAttr) : null;
                const max = hasMax ? Number(maxAttr) : null;

                if (Number.isNaN(num)) {
                    return label + ' must be a valid number.';
                }
                if (hasMin && hasMax && (num < min || num > max)) {
                    return label + ' must be between ' + min + ' and ' + max + '.';
                }
                if (hasMin && num < min) {
                    return label + ' must be at least ' + min + '.';
                }
                if (hasMax && num > max) {
                    return label + ' must be no more than ' + max + '.';
                }
            }

            if (raw && input.getAttribute('data-url-type') === 'http') {
                if (!isValidHttpUrl(raw)) {
                    return label + ' must start with https:// or http://.';
                }
            }

            if (raw && input.getAttribute('data-url-list') === 'http') {
                const parts = raw.split(/[|;]/).map(function (s) { return s.trim(); }).filter(Boolean);
                const invalidPart = parts.find(function (part) { return !isValidHttpUrl(part); });
                if (parts.length === 0 || invalidPart) {
                    return 'Each URL in ' + label + ' must start with https:// or http://.';
                }
            }

            return '';
        }

        function setFieldError(input, message) {
            const formGroup = input.closest('.form-group');
            const errorId = (input.id || input.name || 'field') + '-error';
            let errorEl = formGroup ? formGroup.querySelector('#' + CSS.escape(errorId)) : null;

            const existingDescribedBy = (input.getAttribute('aria-describedby') || '')
                .split(/\s+/)
                .filter(function (id) { return id && id !== errorId; });

            if (message) {
                input.classList.add('is-invalid');
                input.setAttribute('aria-invalid', 'true');

                if (formGroup) {
                    if (!errorEl) {
                        errorEl = document.createElement('span');
                        errorEl.id = errorId;
                        errorEl.className = 'form-error-msg';
                        formGroup.appendChild(errorEl);
                    }
                    errorEl.textContent = message;
                    existingDescribedBy.push(errorId);
                }
            } else {
                input.classList.remove('is-invalid');
                input.removeAttribute('aria-invalid');
                if (errorEl) {
                    errorEl.remove();
                }
            }

            if (existingDescribedBy.length > 0) {
                input.setAttribute('aria-describedby', existingDescribedBy.join(' '));
            } else {
                input.removeAttribute('aria-describedby');
            }
        }

        function updateErrorSummary(form, invalidCount) {
            let summary = form.querySelector('[data-error-summary], .form-error-summary');
            if (invalidCount > 0) {
                if (!summary) {
                    summary = document.createElement('div');
                    summary.className = 'form-error-summary';
                    summary.setAttribute('aria-live', 'polite');
                    form.insertBefore(summary, form.firstChild);
                }
                summary.hidden = false;
                summary.textContent = invalidCount === 1
                    ? 'Please correct the highlighted field below before submitting.'
                    : 'Please correct the ' + invalidCount + ' highlighted fields below before submitting.';
            } else if (summary) {
                summary.textContent = '';
                summary.hidden = true;
            }
        }

        document.querySelectorAll('.needs-validation').forEach(function (form) {
            form.setAttribute('novalidate', '');
            const controls = Array.from(
                form.querySelectorAll('input:not([type="hidden"]), select, textarea')
            );

            controls.forEach(function (input) {
                const clearIfValid = function () {
                    if (!input.classList.contains('is-invalid')) return;
                    const err = validateControl(input);
                    setFieldError(input, err);
                    const remaining = form.querySelectorAll('.is-invalid').length;
                    updateErrorSummary(form, remaining);
                };
                input.addEventListener('input', clearIfValid);
                input.addEventListener('change', clearIfValid);
            });

            form.addEventListener('submit', function (e) {
                let firstInvalid = null;
                let invalidCount = 0;

                controls.forEach(function (input) {
                    if (input.disabled) return;
                    const err = validateControl(input);
                    setFieldError(input, err);
                    if (err) {
                        invalidCount += 1;
                        if (!firstInvalid) firstInvalid = input;
                    }
                });

                updateErrorSummary(form, invalidCount);

                if (invalidCount > 0) {
                    e.preventDefault();
                    if (firstInvalid) {
                        const proxyId = firstInvalid.getAttribute('data-combobox-input');
                        const focusEl = proxyId ? document.getElementById(proxyId) : firstInvalid;
                        if (focusEl && typeof focusEl.focus === 'function') focusEl.focus();
                    }
                }
            });
        });

        // 7. Quick Filter Reset Helper
        const clearFilterBtn = document.getElementById('clearFiltersBtn');
        if (clearFilterBtn) {
            clearFilterBtn.addEventListener('click', function () {
                const form = this.closest('form');
                if (!form) return;
                form.querySelectorAll('input[type="text"], input[type="search"]').forEach(function (i) {
                    i.value = '';
                });
                form.querySelectorAll('select').forEach(function (s) {
                    s.selectedIndex = 0;
                });
                form.submit();
            });
        }

        // 9. Page Reload Trigger (e.g., Branded 400 Error Page)
        document.querySelectorAll('[data-reload-page="true"]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                window.location.reload();
            });
        });

        // 10. Safe Progressive Scroll Reveals (Opt-In Only, Reduced-Motion Guarded)
        const revealEls = Array.from(document.querySelectorAll('.reveal-on-scroll'));
        if (revealEls.length > 0 && !prefersReducedMotion && 'IntersectionObserver' in window) {
            const revealObserver = new IntersectionObserver(function (entries, observer) {
                entries.forEach(function (entry) {
                    if (entry.isIntersecting) {
                        entry.target.classList.add('is-revealed');
                        observer.unobserve(entry.target);
                    }
                });
            }, { threshold: 0.05 });

            revealEls.forEach(function (el) {
                const rect = el.getBoundingClientRect();
                if (rect.top < window.innerHeight * 0.98 && rect.bottom > 0) {
                    el.classList.add('is-revealed');
                } else {
                    revealObserver.observe(el);
                }
            });
        } else {
            revealEls.forEach(function (el) {
                el.classList.add('is-revealed');
            });
        }
        // 10. Prevent Double Submission on POST Forms (D8)
        document.addEventListener('submit', function (e) {
            const form = e.target;
            if (!form || e.defaultPrevented || form.classList.contains('js-save-dest-form')) return;
            if ((form.getAttribute('method') || '').toLowerCase() !== 'post') return;
            if (form.dataset.submitting === 'true') {
                e.preventDefault();
                return;
            }
            form.dataset.submitting = 'true';
            form.setAttribute('aria-busy', 'true');
            const submitBtns = Array.from(form.querySelectorAll('button[type="submit"], input[type="submit"]'));
            window.setTimeout(function () {
                submitBtns.forEach(function (btn) {
                    btn.disabled = true;
                });
            }, 0);
        });

        window.addEventListener('pageshow', function () {
            document.querySelectorAll('form[data-submitting="true"]').forEach(function (form) {
                delete form.dataset.submitting;
                form.removeAttribute('aria-busy');
                form.querySelectorAll('button[type="submit"], input[type="submit"]').forEach(function (btn) {
                    btn.disabled = false;
                });
            });
        });
    });
})();
