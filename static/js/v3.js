/**
 * YatraSetu V3: Progressive-Enhancement Vanilla JavaScript
 * - Accessible Account Dropdown (click, Escape, outside-click, aria-expanded)
 * - Optimistic Save/Unsave Destination Toggle with real failure rollback & toast (MFM #10)
 * - Live Password Strength Checklist & Confirm-Match Feedback
 * - Account Delete Guard (explains disabled state via aria-describedby — MFM #19)
 * - Feature-detected View Transition helper & scroll-position restoration (MFM #02, #14)
 */

(function () {
    'use strict';

    const motionQuery = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
    const prefersReducedMotion = Boolean(motionQuery && motionQuery.matches);

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    }

    function showToast(message, type) {
        let region = document.getElementById('ysToastRegion');
        if (!region) {
            region = document.createElement('div');
            region.id = 'ysToastRegion';
            region.className = 'toast-region';
            region.setAttribute('role', 'status');
            region.setAttribute('aria-live', 'polite');
            document.body.appendChild(region);
        }
        const toast = document.createElement('div');
        toast.className = 'ys-toast' + (type === 'error' ? ' ys-toast--error' : (type === 'success' ? ' ys-toast--success' : ''));
        const span = document.createElement('span');
        span.textContent = message;
        const closeBtn = document.createElement('button');
        closeBtn.type = 'button';
        closeBtn.className = 'toast-close-btn';
        closeBtn.setAttribute('aria-label', 'Dismiss message');
        closeBtn.textContent = '\u00d7';
        closeBtn.addEventListener('click', function () {
            toast.remove();
        });
        toast.appendChild(span);
        toast.appendChild(closeBtn);
        region.appendChild(toast);

        window.setTimeout(function () {
            if (toast.parentNode) toast.remove();
        }, type === 'error' ? 6000 : 3800);
    }

    document.addEventListener('DOMContentLoaded', function () {
        // 1. Account Dropdown Controller
        const menuTrigger = document.getElementById('accountMenuBtn');
        const menuPanel = document.getElementById('accountDropdownPanel');
        if (menuTrigger && menuPanel) {
            function setMenuOpen(open) {
                menuPanel.hidden = !open;
                menuTrigger.setAttribute('aria-expanded', open ? 'true' : 'false');
            }

            menuTrigger.addEventListener('click', function (e) {
                e.stopPropagation();
                setMenuOpen(menuPanel.hidden);
            });

            document.addEventListener('click', function (e) {
                if (!menuPanel.hidden && !menuPanel.contains(e.target) && !menuTrigger.contains(e.target)) {
                    setMenuOpen(false);
                }
            });

            document.addEventListener('keydown', function (e) {
                if (e.key === 'Escape' && !menuPanel.hidden) {
                    setMenuOpen(false);
                    menuTrigger.focus();
                }
            });
        }

        // 2. Optimistic Save/Unsave Destination Toggle with Rollback (MFM #01 & #10)
        document.querySelectorAll('.js-save-dest-form').forEach(function (form) {
            form.addEventListener('submit', function (e) {
                e.preventDefault();
                const btn = form.querySelector('.btn-save-dest');
                if (!btn || btn.disabled) return;

                const prevPressed = btn.getAttribute('aria-pressed') === 'true';
                const prevLabel = btn.getAttribute('aria-label') || '';
                const textEl = btn.querySelector('.js-save-label');
                const prevText = textEl ? textEl.textContent : '';
                const placeName = btn.getAttribute('data-place-name') || 'Destination';

                function applySavedState(saved) {
                    btn.setAttribute('aria-pressed', saved ? 'true' : 'false');
                    btn.classList.toggle('is-saved', saved);
                    btn.setAttribute('aria-label', (saved ? 'Remove ' : 'Save ') + placeName + (saved ? ' from saved places' : ' to saved places'));
                    if (textEl) {
                        textEl.textContent = saved ? 'Saved' : 'Save';
                    }
                }

                // Capture & apply optimistic state immediately (< 16ms)
                const nextState = !prevPressed;
                applySavedState(nextState);
                btn.disabled = true;

                const actionUrl = form.getAttribute('action');
                const body = new URLSearchParams(new FormData(form));

                fetch(actionUrl, {
                    method: 'POST',
                    headers: {
                        'X-Requested-With': 'fetch',
                        'Accept': 'application/json',
                        'X-CSRF-Token': getCsrfToken()
                    },
                    body: body,
                    credentials: 'same-origin'
                })
                    .then(function (resp) {
                        if (resp.status === 401) {
                            throw new Error('Please sign in to save destinations.');
                        }
                        if (!resp.ok) {
                            throw new Error('Could not update saved place. Please try again.');
                        }
                        return resp.json();
                    })
                    .then(function (data) {
                        if (!data || !data.ok) {
                            throw new Error((data && data.error) || 'Could not update saved place.');
                        }
                        applySavedState(Boolean(data.saved));
                        if (!prefersReducedMotion) {
                            btn.classList.remove('is-pulse-confirm');
                            void btn.offsetWidth;
                            btn.classList.add('is-pulse-confirm');
                        }
                        showToast(data.message || (data.saved ? 'Saved to your places.' : 'Removed from saved places.'), 'success');
                        if (form.getAttribute('data-remove-card-on-unsave') === 'true' && !data.saved) {
                            const card = form.closest('article.card');
                            if (card) card.remove();
                        }
                    })
                    .catch(function (err) {
                        // Rollback strictly to previous verified state on failure
                        btn.setAttribute('aria-pressed', prevPressed ? 'true' : 'false');
                        btn.classList.toggle('is-saved', prevPressed);
                        btn.setAttribute('aria-label', prevLabel);
                        if (textEl) textEl.textContent = prevText;
                        showToast(err && err.message ? err.message : 'Network error. Your previous state was restored.', 'error');
                    })
                    .finally(function () {
                        btn.disabled = false;
                    });
            });
        });

        // 3. Password Toggle for Any Auth Form ([data-pw-toggle])
        document.querySelectorAll('[data-pw-toggle]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                const targetId = btn.getAttribute('aria-controls');
                const input = targetId ? document.getElementById(targetId) : null;
                if (!input) return;
                const show = input.getAttribute('type') === 'password';
                input.setAttribute('type', show ? 'text' : 'password');
                btn.setAttribute('aria-pressed', show ? 'true' : 'false');
                btn.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
                const eyeOpen = btn.querySelector('.icon-eye-open');
                const eyeClosed = btn.querySelector('.icon-eye-closed');
                if (eyeOpen && eyeClosed) {
                    eyeOpen.hidden = show;
                    eyeClosed.hidden = !show;
                }
            });
        });

        // 4. Live Password Policy Checklist (Registration / Reset / Security)
        document.querySelectorAll('[data-pw-meter]').forEach(function (pwInput) {
            const listId = pwInput.getAttribute('data-pw-meter');
            const listEl = listId ? document.getElementById(listId) : null;
            if (!listEl) return;

            function update() {
                const val = pwInput.value || '';
                const checks = {
                    length: val.length >= 8,
                    letter: /[A-Za-z]/.test(val),
                    number: /[0-9]/.test(val)
                };
                Object.keys(checks).forEach(function (key) {
                    const item = listEl.querySelector('[data-rule="' + key + '"]');
                    if (item) item.classList.toggle('is-met', checks[key]);
                });
            }

            pwInput.addEventListener('input', update);
            update();
        });

        // 5. Register Submit Guard — Explains Disabled State (MFM #19)
        const termsBox = document.getElementById('accept_terms');
        const registerBtn = document.getElementById('registerSubmitBtn');
        const termsHelper = document.getElementById('registerSubmitHelp');
        if (termsBox && registerBtn) {
            function syncTermsGuard() {
                const ok = termsBox.checked;
                registerBtn.disabled = !ok;
                registerBtn.setAttribute('aria-disabled', ok ? 'false' : 'true');
                if (termsHelper) {
                    termsHelper.textContent = ok
                        ? 'Ready to create your account.'
                        : 'Accept the Terms of Service and Privacy Policy above to continue.';
                }
            }
            termsBox.addEventListener('change', syncTermsGuard);
            syncTermsGuard();
        }

        // 6. Account Delete Guard — Explains Disabled State (MFM #17 & #19)
        const deleteConfirmInput = document.getElementById('confirm_delete_text');
        const deleteAccountBtn = document.getElementById('deleteAccountSubmitBtn');
        const deleteAccountHelp = document.getElementById('deleteAccountHelp');
        if (deleteConfirmInput && deleteAccountBtn) {
            function syncDeleteGuard() {
                const ok = (deleteConfirmInput.value || '').trim() === 'DELETE';
                deleteAccountBtn.disabled = !ok;
                deleteAccountBtn.setAttribute('aria-disabled', ok ? 'false' : 'true');
                if (deleteAccountHelp) {
                    deleteAccountHelp.textContent = ok
                        ? 'Confirmation matched. Submitting permanently removes your account and trips.'
                        : 'Type DELETE in uppercase above to enable permanent account deletion.';
                }
            }
            deleteConfirmInput.addEventListener('input', syncDeleteGuard);
            syncDeleteGuard();
        }

        // 7. Scroll Position Restoration on Explorer Back Navigation (MFM #14)
        const scrollKey = 'ys_scroll_' + window.location.pathname + window.location.search;
        if (document.body.getAttribute('data-preserve-scroll') === 'true') {
            try {
                const savedY = window.sessionStorage.getItem(scrollKey);
                if (savedY) {
                    window.requestAnimationFrame(function () {
                        window.scrollTo(0, parseInt(savedY, 10) || 0);
                    });
                }
            } catch (e) {
                // Storage blocked — degrade silently
            }
            window.addEventListener('pagehide', function () {
                try {
                    window.sessionStorage.setItem(scrollKey, String(window.scrollY || 0));
                } catch (e) {
                    // ignore
                }
            });
        }

        // 8. CSP-Safe Progress & Budget Bar Width Hydration
        document.querySelectorAll('[data-bar-width]').forEach(function (el) {
            const raw = parseFloat(el.getAttribute('data-bar-width'));
            if (!Number.isNaN(raw)) {
                const clamped = Math.max(0, Math.min(100, raw));
                el.style.width = clamped + '%';
            }
        });

        // 9. Pointer Spotlight Micro-Interaction (React Bits SpotlightCard-JS-CSS adaptation)
        // Strictly gated to hover-capable fine pointers & reduced-motion off
        if (!prefersReducedMotion && window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
            document.querySelectorAll('.collection-plate').forEach(function (card) {
                let rafId = 0;
                let lastX = 0;
                let lastY = 0;
                card.addEventListener('pointermove', function (e) {
                    const rect = card.getBoundingClientRect();
                    lastX = Math.round(e.clientX - rect.left);
                    lastY = Math.round(e.clientY - rect.top);
                    if (rafId) return;
                    rafId = window.requestAnimationFrame(function () {
                        card.style.setProperty('--mx', lastX + 'px');
                        card.style.setProperty('--my', lastY + 'px');
                        rafId = 0;
                    });
                });
            });
        }

        // 10. Feature-detected View Transition Enhancement for Collection/Nav Tabs (MFM #02)
        if (typeof document.startViewTransition === 'function' && !prefersReducedMotion) {
            document.querySelectorAll('a[data-vt="true"]').forEach(function (link) {
                link.addEventListener('click', function () {
                    try {
                        document.startViewTransition(function () {});
                    } catch (e) {
                        // Safe no-op fallback
                    }
                });
            });
        }
    });
})();
