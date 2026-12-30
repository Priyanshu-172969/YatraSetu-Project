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
        // 0. Subtle frosted scroll-state toggle on sticky header
        const navbarEl = document.querySelector('.navbar');
        if (navbarEl) {
            function syncNavbarScroll() {
                navbarEl.classList.toggle('is-scrolled', (window.scrollY || 0) > 24);
            }
            window.addEventListener('scroll', syncNavbarScroll, { passive: true });
            syncNavbarScroll();
        }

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
                        return resp.json()
                            .catch(function () { return null; })
                            .then(function (data) {
                                if (resp.status === 401) {
                                    throw new Error((data && data.error) || 'Please sign in to save destinations.');
                                }
                                if (!resp.ok) {
                                    throw new Error((data && data.error) || 'Could not update saved place. Please try again.');
                                }
                                return data;
                            });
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
                        if (typeof data.saved_count === 'number') {
                            document.querySelectorAll('[data-saved-count]').forEach(function (el) {
                                el.textContent = String(data.saved_count);
                            });
                        }
                        if (form.getAttribute('data-remove-card-on-unsave') === 'true' && !data.saved) {
                            const grid = form.closest('.card-grid');
                            const card = form.closest('article.card');
                            if (card) card.remove();
                            const remainingCount = (typeof data.saved_count === 'number')
                                ? data.saved_count
                                : (grid ? grid.querySelectorAll('article.card').length : 0);
                            const totalPages = Math.max(1, Math.ceil(remainingCount / 12));
                            const pagNav = document.querySelector('[data-saved-pagination]');
                            const pagInfo = document.getElementById('savedPaginationInfo');
                            if (pagInfo) {
                                const curPage = parseInt(pagNav ? pagNav.getAttribute('data-current-page') : '1', 10) || 1;
                                const shownPage = Math.min(curPage, totalPages);
                                pagInfo.textContent = 'Page ' + shownPage + ' of ' + totalPages + ' (' + remainingCount + ' total)';
                            }
                            if (pagNav && totalPages <= 1) {
                                pagNav.hidden = true;
                            }
                            if (grid && grid.querySelectorAll('article.card').length === 0) {
                                grid.hidden = true;
                                const emptyEl = document.getElementById('savedEmptyState');
                                if (emptyEl) emptyEl.hidden = false;
                                if (pagNav) pagNav.hidden = remainingCount === 0 || totalPages <= 1;
                            }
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
                    eyeOpen.toggleAttribute('hidden', show);
                    eyeClosed.toggleAttribute('hidden', !show);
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

        // 7. CSP-Safe Progress & Budget Bar Width Hydration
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

        // 10.5 Mobile Budget Comparison City Tabs (progressive enhancement)
        document.querySelectorAll('[data-budget-city-tabs]').forEach(function (tablist) {
            const tabs = Array.prototype.slice.call(tablist.querySelectorAll('[role="tab"]'));
            const wrap = document.getElementById('budgetMatrixWrap');
            if (!tabs.length || !wrap) return;

            function selectTab(targetTab) {
                const col = targetTab.getAttribute('data-city-col') || '1';
                wrap.setAttribute('data-active-city-col', col);
                tabs.forEach(function (t) {
                    const active = t === targetTab;
                    t.setAttribute('aria-selected', active ? 'true' : 'false');
                    t.classList.toggle('is-active', active);
                    t.tabIndex = active ? 0 : -1;
                });
            }

            tabs.forEach(function (tab, idx) {
                tab.tabIndex = idx === 0 ? 0 : -1;
                tab.addEventListener('click', function () {
                    selectTab(tab);
                });
                tab.addEventListener('keydown', function (e) {
                    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
                        e.preventDefault();
                        const nextIdx = (idx + (e.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length;
                        selectTab(tabs[nextIdx]);
                        tabs[nextIdx].focus();
                    }
                });
            });
        });

        // 11. Original Reelipse-Inspired Destination Orbit (Vanilla JS, rAF transform-only)
        // Supports pointer drag, touch swipe, Prev/Next buttons, Arrow keys, Pause/Resume,
        // hover/focus pause, and strict prefers-reduced-motion compliance.
        const orbitStage = document.getElementById('destinationOrbit');
        if (orbitStage) {
            const items = Array.prototype.slice.call(orbitStage.querySelectorAll('[data-orbit-item]'));
            const total = items.length;
            if (total > 0) {
                const band = orbitStage.closest('[data-orbit-band]') || document;
                const prevBtn = band.querySelector('[data-orbit-prev]');
                const nextBtn = band.querySelector('[data-orbit-next]');
                const toggleBtn = band.querySelector('[data-orbit-toggle]');
                const announceEl = band.querySelector('[data-orbit-announce]');
                const counterEl = band.querySelector('[data-orbit-counter]');
                const titleEl = band.querySelector('[data-orbit-title]');
                const locEl = band.querySelector('[data-orbit-location]');
                const ctaEl = band.querySelector('[data-orbit-cta]');
                const creditEl = band.querySelector('[data-orbit-credit]');

                const stepAngle = (Math.PI * 2) / total;
                let angle = 0;                 // current angle (radians)
                let targetAngle = null;        // snapped destination angle when stepping
                let isPaused = Boolean(prefersReducedMotion);
                let isHovered = false;
                let isFocused = false;
                let isDragging = false;
                let isInViewport = true;
                let userTriggeredChange = false;
                let rafId = 0;
                let dragStartX = 0;
                let dragStartAngle = 0;
                let dragMoved = false;
                let activeIndex = 0;
                let lastTime = performance.now();

                function syncToggleButton() {
                    if (!toggleBtn) return;
                    toggleBtn.setAttribute('aria-pressed', isPaused ? 'true' : 'false');
                    const isShort = toggleBtn.textContent.trim() === 'Pause' || toggleBtn.textContent.trim() === 'Resume';
                    if (isShort) {
                        toggleBtn.textContent = isPaused ? 'Resume' : 'Pause';
                    } else {
                        toggleBtn.textContent = isPaused ? 'Resume Orbit' : 'Pause Orbit';
                    }
                }

                function ensureLoop() {
                    if (rafId || prefersReducedMotion) return;
                    const needsLoop = targetAngle !== null || (!isPaused && !isHovered && !isFocused && !document.hidden && isInViewport);
                    if (needsLoop) {
                        lastTime = performance.now();
                        rafId = window.requestAnimationFrame(tick);
                    }
                }

                function pad2(n) {
                    return n < 10 ? '0' + n : String(n);
                }

                function updateReadout(idx) {
                    if (idx === activeIndex && counterEl && counterEl.textContent) return;
                    activeIndex = idx;
                    const active = items[idx];
                    if (!active) return;
                    if (announceEl) {
                        announceEl.setAttribute('aria-live', userTriggeredChange ? 'polite' : 'off');
                    }
                    if (counterEl) {
                        counterEl.textContent = pad2(idx + 1) + ' / ' + pad2(total);
                    }
                    if (titleEl) titleEl.textContent = active.getAttribute('data-title') || '';
                    if (locEl) {
                        const loc = active.getAttribute('data-location') || '';
                        const cat = active.getAttribute('data-category') || '';
                        locEl.textContent = cat ? (loc + ' \u2022 ' + cat) : loc;
                    }
                    if (ctaEl) {
                        ctaEl.setAttribute('href', active.getAttribute('data-url') || '#');
                    }
                    if (creditEl) {
                        const artist = active.getAttribute('data-credit-artist') || '';
                        const license = active.getAttribute('data-credit-license') || '';
                        const licUrl = active.getAttribute('data-credit-license-url') || '';
                        const srcUrl = active.getAttribute('data-credit-source-url') || '';
                        creditEl.textContent = '';
                        if (artist) {
                            creditEl.appendChild(document.createTextNode('Photo: ' + artist));
                            if (license) {
                                creditEl.appendChild(document.createTextNode(' \u2022 '));
                                if (licUrl && /^https?:\/\//i.test(licUrl)) {
                                    const la = document.createElement('a');
                                    la.href = licUrl;
                                    la.target = '_blank';
                                    la.rel = 'noopener noreferrer';
                                    la.textContent = license;
                                    creditEl.appendChild(la);
                                } else {
                                    creditEl.appendChild(document.createTextNode(license));
                                }
                            }
                            if (srcUrl && /^https?:\/\//i.test(srcUrl)) {
                                creditEl.appendChild(document.createTextNode(' \u2022 '));
                                const sa = document.createElement('a');
                                sa.href = srcUrl;
                                sa.target = '_blank';
                                sa.rel = 'noopener noreferrer';
                                sa.textContent = 'Source';
                                creditEl.appendChild(sa);
                            }
                        }
                    }
                    items.forEach(function (el, i) {
                        const isAct = i === idx;
                        el.classList.toggle('is-active', isAct);
                    });
                    userTriggeredChange = false;
                }

                function layoutOrbit() {
                    const width = orbitStage.clientWidth || 1000;
                    const compact = width < 640;
                    const rx = compact ? Math.min(width * 0.44, 175) : Math.min(width * 0.37, 460);
                    const ry = compact ? 24 : 44;

                    let frontIdx = 0;
                    let bestDepth = -999;

                    items.forEach(function (el, i) {
                        const theta = angle + i * stepAngle;
                        const x = Math.sin(theta) * rx;
                        const depth = Math.cos(theta); // -1 back .. +1 front
                        const norm = (depth + 1) / 2;  // 0 back .. 1 front
                        const y = (1 - depth) * (ry * 0.35) - ry * 0.18;
                        const scale = compact
                            ? 0.72 + norm * 0.28
                            : 0.68 + norm * 0.32;
                        // Hide far-back plates cleanly so zero silhouettes bleed behind hero cards
                        const opacity = compact
                            ? (depth < 0.05 ? 0 : Math.min(1, (depth - 0.05) * 1.45))
                            : (depth < -0.18 ? 0 : Math.min(1, (depth + 0.18) * 1.15));
                        const brightness = 0.46 + norm * 0.54;
                        const z = Math.round(depth * 100) + 120;

                        el.style.transform =
                            'translate(-50%, -50%) translate3d(' + x.toFixed(1) + 'px, ' + y.toFixed(1) + 'px, 0) scale(' + scale.toFixed(3) + ')';
                        el.style.opacity = opacity.toFixed(3);
                        el.style.filter = 'brightness(' + brightness.toFixed(2) + ') saturate(' + (0.72 + norm * 0.32).toFixed(2) + ')';
                        el.style.pointerEvents = opacity < 0.15 ? 'none' : 'auto';
                        el.style.zIndex = String(z);

                        if (depth > bestDepth) {
                            bestDepth = depth;
                            frontIdx = i;
                        }
                    });

                    updateReadout(frontIdx);
                }

                function snapStep(delta) {
                    const currentNearest = Math.round((-angle) / stepAngle);
                    const nextIdx = currentNearest + delta;
                    targetAngle = -nextIdx * stepAngle;
                    isPaused = true;
                    userTriggeredChange = true;
                    syncToggleButton();
                    if (prefersReducedMotion) {
                        angle = targetAngle;
                        targetAngle = null;
                        layoutOrbit();
                    } else {
                        ensureLoop();
                    }
                }

                if (toggleBtn) {
                    toggleBtn.addEventListener('click', function () {
                        isPaused = !isPaused;
                        syncToggleButton();
                        ensureLoop();
                    });
                }
                if (prevBtn) {
                    prevBtn.addEventListener('click', function () {
                        snapStep(-1);
                    });
                }
                if (nextBtn) {
                    nextBtn.addEventListener('click', function () {
                        snapStep(1);
                    });
                }

                orbitStage.addEventListener('keydown', function (e) {
                    if (e.key === 'ArrowRight') {
                        e.preventDefault();
                        snapStep(1);
                    } else if (e.key === 'ArrowLeft') {
                        e.preventDefault();
                        snapStep(-1);
                    } else if (e.key === ' ') {
                        e.preventDefault();
                        isPaused = !isPaused;
                        syncToggleButton();
                    }
                });

                orbitStage.addEventListener('pointerenter', function () { isHovered = true; });
                orbitStage.addEventListener('pointerleave', function () { isHovered = false; ensureLoop(); });
                orbitStage.addEventListener('focusin', function () { isFocused = true; });
                orbitStage.addEventListener('focusout', function () { isFocused = false; ensureLoop(); });

                function endDrag(snapNearest) {
                    if (!isDragging) return;
                    isDragging = false;
                    orbitStage.classList.remove('is-dragging');
                    if (snapNearest) {
                        const nearest = Math.round((-angle) / stepAngle);
                        targetAngle = -nearest * stepAngle;
                        if (prefersReducedMotion) {
                            angle = targetAngle;
                            targetAngle = null;
                            layoutOrbit();
                        }
                    }
                }

                orbitStage.addEventListener('dragstart', function (e) {
                    e.preventDefault();
                });

                orbitStage.addEventListener('pointerdown', function (e) {
                    if (e.button !== undefined && e.button !== 0) return;
                    isDragging = true;
                    dragMoved = false;
                    dragStartX = e.clientX;
                    dragStartAngle = angle;
                    targetAngle = null;
                    orbitStage.classList.add('is-dragging');
                });

                window.addEventListener('pointermove', function (e) {
                    if (!isDragging) return;
                    const dx = e.clientX - dragStartX;
                    if (Math.abs(dx) > 6) dragMoved = true;
                    angle = dragStartAngle + dx * 0.0052;
                    layoutOrbit();
                });

                window.addEventListener('pointerup', function () {
                    endDrag(true);
                });

                window.addEventListener('pointercancel', function () {
                    endDrag(true);
                });

                orbitStage.addEventListener('lostpointercapture', function () {
                    endDrag(true);
                });

                // Prevent accidental link navigation right after dragging the orbit
                items.forEach(function (el) {
                    el.addEventListener('click', function (e) {
                        if (dragMoved) {
                            e.preventDefault();
                            dragMoved = false;
                        } else if (!el.classList.contains('is-active')) {
                            e.preventDefault();
                            const idx = parseInt(el.getAttribute('data-index') || '0', 10);
                            const currentMod = ((Math.round((-angle) / stepAngle) % total) + total) % total;
                            let diff = idx - currentMod;
                            if (diff > total / 2) diff -= total;
                            if (diff < -total / 2) diff += total;
                            snapStep(diff);
                        }
                    });
                });

                window.addEventListener('resize', layoutOrbit);

                if (motionQuery && typeof motionQuery.addEventListener === 'function') {
                    motionQuery.addEventListener('change', function (ev) {
                        if (ev.matches) {
                            isPaused = true;
                            syncToggleButton();
                        }
                    });
                }

                syncToggleButton();
                activeIndex = -1;
                layoutOrbit();

                function tick(now) {
                    rafId = 0;
                    const dt = Math.min(0.05, (now - lastTime) / 1000);
                    lastTime = now;

                    if (!isDragging) {
                        if (targetAngle !== null) {
                            const delta = targetAngle - angle;
                            if (Math.abs(delta) < 0.002) {
                                angle = targetAngle;
                                targetAngle = null;
                            } else {
                                angle += delta * Math.min(1, dt * 8.5);
                            }
                            layoutOrbit();
                        } else if (!isPaused && !isHovered && !isFocused && !document.hidden && isInViewport) {
                            angle -= dt * 0.22; // gentle, legible cinematic revolution
                            layoutOrbit();
                        }
                    }

                    ensureLoop();
                }

                if ('IntersectionObserver' in window) {
                    const io = new IntersectionObserver(function (entries) {
                        entries.forEach(function (entry) {
                            isInViewport = entry.isIntersecting;
                            if (isInViewport) ensureLoop();
                        });
                    }, { threshold: 0.05 });
                    io.observe(orbitStage);
                }

                document.addEventListener('visibilitychange', function () {
                    if (!document.hidden) ensureLoop();
                });

                ensureLoop();
            }
        }

        // 12. Accessible Searchable Combobox (D1)
        // Replaces large <select data-combobox="true"> and <input data-combobox-options="[...]">
        // with one keyboard-navigable ARIA combobox while preserving native form submission.
        function mountCombobox(inputEl, options, onSelect, allowFreeText) {
            if (!inputEl || !Array.isArray(options) || options.length === 0) return;
            const baseId = inputEl.id || ('ysCombo' + Math.random().toString(36).slice(2, 8));
            const listId = baseId + '-listbox';
            const wrapper = document.createElement('div');
            wrapper.className = 'ys-combobox';
            inputEl.parentNode.insertBefore(wrapper, inputEl);
            wrapper.appendChild(inputEl);

            const listbox = document.createElement('ul');
            listbox.id = listId;
            listbox.className = 'ys-combobox__listbox';
            listbox.setAttribute('role', 'listbox');
            listbox.hidden = true;
            wrapper.appendChild(listbox);

            inputEl.setAttribute('role', 'combobox');
            inputEl.setAttribute('aria-autocomplete', 'list');
            inputEl.setAttribute('aria-expanded', 'false');
            inputEl.setAttribute('aria-controls', listId);
            inputEl.setAttribute('aria-activedescendant', '');
            inputEl.setAttribute('autocomplete', 'off');

            let filtered = [];
            let activeIdx = -1;

            function closeList() {
                listbox.hidden = true;
                inputEl.setAttribute('aria-expanded', 'false');
                inputEl.setAttribute('aria-activedescendant', '');
                activeIdx = -1;
            }

            function highlight(idx) {
                const nodes = listbox.querySelectorAll('[role="option"]');
                nodes.forEach(function (node, i) {
                    const selected = i === idx;
                    node.classList.toggle('is-active', selected);
                    node.setAttribute('aria-selected', selected ? 'true' : 'false');
                    if (selected) {
                        inputEl.setAttribute('aria-activedescendant', node.id);
                        node.scrollIntoView({ block: 'nearest' });
                    }
                });
                activeIdx = idx;
                if (idx < 0) inputEl.setAttribute('aria-activedescendant', '');
            }

            function choose(opt) {
                inputEl.value = opt.label;
                if (typeof onSelect === 'function') onSelect(opt);
                closeList();
            }

            function render(query) {
                const q = (query || '').trim().toLowerCase();
                filtered = q
                    ? options.filter(function (o) { return o.searchText.indexOf(q) !== -1; })
                    : options.slice();
                const visible = filtered.slice(0, 40);
                listbox.textContent = '';

                if (visible.length === 0) {
                    const empty = document.createElement('li');
                    empty.className = 'ys-combobox__empty';
                    empty.textContent = 'No matching temples';
                    listbox.appendChild(empty);
                } else {
                    visible.forEach(function (opt, i) {
                        const li = document.createElement('li');
                        li.id = baseId + '-opt-' + i;
                        li.className = 'ys-combobox__option';
                        li.setAttribute('role', 'option');
                        li.setAttribute('aria-selected', 'false');
                        li.textContent = opt.label;
                        li.addEventListener('mousedown', function (e) {
                            e.preventDefault();
                            choose(opt);
                        });
                        listbox.appendChild(li);
                    });
                }
                listbox.hidden = false;
                inputEl.setAttribute('aria-expanded', 'true');
                activeIdx = -1;
                inputEl.setAttribute('aria-activedescendant', '');
            }

            inputEl.addEventListener('focus', function () {
                render(inputEl.value);
            });

            inputEl.addEventListener('input', function () {
                if (!allowFreeText && typeof onSelect === 'function') {
                    const exact = options.find(function (o) {
                        return o.label.toLowerCase() === inputEl.value.trim().toLowerCase();
                    });
                    onSelect(exact || null);
                }
                render(inputEl.value);
            });

            inputEl.addEventListener('keydown', function (e) {
                const maxIdx = Math.min(filtered.length, 40) - 1;
                if (e.key === 'ArrowDown') {
                    e.preventDefault();
                    if (listbox.hidden) {
                        render(inputEl.value);
                    }
                    if (maxIdx >= 0) highlight(activeIdx < maxIdx ? activeIdx + 1 : 0);
                } else if (e.key === 'ArrowUp') {
                    e.preventDefault();
                    if (listbox.hidden) {
                        render(inputEl.value);
                    }
                    if (maxIdx >= 0) highlight(activeIdx > 0 ? activeIdx - 1 : maxIdx);
                } else if (e.key === 'Enter' && !listbox.hidden && activeIdx >= 0 && filtered[activeIdx]) {
                    e.preventDefault();
                    choose(filtered[activeIdx]);
                } else if (e.key === 'Escape' && !listbox.hidden) {
                    e.preventDefault();
                    closeList();
                }
            });

            inputEl.addEventListener('blur', function () {
                window.setTimeout(closeList, 120);
            });
        }

        // Enhance <select data-combobox="true">
        document.querySelectorAll('select[data-combobox="true"]').forEach(function (selectEl) {
            const opts = Array.from(selectEl.options)
                .filter(function (o) { return o.value !== ''; })
                .map(function (o) {
                    const label = o.textContent.trim().replace(/\s+/g, ' ');
                    return { value: o.value, label: label, searchText: label.toLowerCase() };
                });
            if (opts.length === 0) return;

            const proxyId = (selectEl.id || 'select') + '-combobox';
            const input = document.createElement('input');
            input.type = 'text';
            input.id = proxyId;
            input.className = selectEl.className || 'form-control';
            input.placeholder = selectEl.getAttribute('data-combobox-placeholder') || 'Type to search...';

            const currentOpt = opts.find(function (o) { return o.value === selectEl.value; });
            if (currentOpt) input.value = currentOpt.label;

            const labelEl = selectEl.id ? document.querySelector('label[for="' + CSS.escape(selectEl.id) + '"]') : null;
            if (labelEl) labelEl.setAttribute('for', proxyId);

            selectEl.setAttribute('data-combobox-input', proxyId);
            selectEl.setAttribute('tabindex', '-1');
            selectEl.setAttribute('aria-hidden', 'true');
            selectEl.classList.add('ys-combobox__native');
            selectEl.parentNode.insertBefore(input, selectEl);

            mountCombobox(input, opts, function (opt) {
                selectEl.value = opt ? opt.value : '';
                selectEl.dispatchEvent(new Event('change', { bubbles: true }));
            }, false);
        });

        // Enhance <input data-combobox-options="[...]">
        document.querySelectorAll('input[data-combobox-options]').forEach(function (inputEl) {
            let names = [];
            try {
                names = JSON.parse(inputEl.getAttribute('data-combobox-options') || '[]');
            } catch (err) {
                names = [];
            }
            const opts = names
                .filter(function (n) { return typeof n === 'string' && n.trim(); })
                .map(function (n) {
                    const label = n.trim();
                    return { value: label, label: label, searchText: label.toLowerCase() };
                });
            mountCombobox(inputEl, opts, null, true);
        });

        // 13. Mobile Collapsible Destination Filters (D5)
        const filterToggleBtn = document.getElementById('explorerFilterToggle');
        const filterPanel = document.getElementById('explorerFilterPanel');
        if (filterToggleBtn && filterPanel) {
            const hasActive = filterToggleBtn.getAttribute('data-has-active-filters') === 'true';
            const mobileMq = window.matchMedia ? window.matchMedia('(max-width: 768px)') : null;

            function syncFilterState() {
                const isMobile = Boolean(mobileMq && mobileMq.matches);
                if (!isMobile) {
                    filterPanel.classList.remove('is-mobile-collapsed');
                    filterToggleBtn.setAttribute('aria-expanded', 'true');
                }
            }

            if (mobileMq && mobileMq.matches && !hasActive) {
                filterPanel.classList.add('is-mobile-collapsed');
                filterToggleBtn.setAttribute('aria-expanded', 'false');
            }

            filterToggleBtn.addEventListener('click', function () {
                const collapsed = filterPanel.classList.toggle('is-mobile-collapsed');
                filterToggleBtn.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
            });

            if (mobileMq && typeof mobileMq.addEventListener === 'function') {
                mobileMq.addEventListener('change', syncFilterState);
            }
        }
    });
})();
