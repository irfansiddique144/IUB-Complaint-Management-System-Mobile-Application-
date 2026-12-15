/**
 * UniResolve CMS - Admin Panel Frontend Interactions
 * Handles sidebar toggles, mobile drawer, dropdowns, modals, alerts, and Chart.js setup.
 */

(function () {
  'use strict';

  document.addEventListener('DOMContentLoaded', function () {
    initSidebar();
    initNavGroups();
    initDropdowns();
    initDeleteModal();
    initAlerts();
    initSearchShortcut();
    initDashboardCharts();
  });

  /**
   * Sidebar collapse (desktop) and slide-over drawer (mobile).
   */
  function initSidebar() {
    var toggleBtn = document.getElementById('sidebar-toggle-btn');
    var closeBtn = document.getElementById('sidebar-close-btn');
    var backdrop = document.getElementById('sidebar-backdrop');
    var desktopBreakpoint = 1024;

    function openMobileSidebar() {
      document.body.classList.add('sidebar-mobile-open');
      if (backdrop) {
        backdrop.classList.remove('hidden');
      }
      if (toggleBtn) {
        toggleBtn.setAttribute('aria-expanded', 'true');
      }
    }

    function closeMobileSidebar() {
      document.body.classList.remove('sidebar-mobile-open');
      if (backdrop) {
        backdrop.classList.add('hidden');
      }
      if (toggleBtn) {
        toggleBtn.setAttribute('aria-expanded', 'false');
      }
    }

    if (toggleBtn) {
      toggleBtn.addEventListener('click', function () {
        if (window.innerWidth >= desktopBreakpoint) {
          var collapsed = document.body.classList.toggle('sidebar-collapsed');
          toggleBtn.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
        } else {
          if (document.body.classList.contains('sidebar-mobile-open')) {
            closeMobileSidebar();
          } else {
            openMobileSidebar();
          }
        }
      });
    }

    if (closeBtn) {
      closeBtn.addEventListener('click', closeMobileSidebar);
    }

    if (backdrop) {
      backdrop.addEventListener('click', closeMobileSidebar);
    }

    window.addEventListener('resize', function () {
      if (window.innerWidth >= desktopBreakpoint) {
        closeMobileSidebar();
      }
    });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && document.body.classList.contains('sidebar-mobile-open')) {
        closeMobileSidebar();
      }
    });
  }

  /**
   * Expandable sidebar menu groups.
   */
  function initNavGroups() {
    var groups = document.querySelectorAll('[data-nav-group]');
    groups.forEach(function (group) {
      var toggle = group.querySelector('[data-nav-group-toggle]');
      var submenu = group.querySelector('[data-nav-submenu]');
      var chevron = group.querySelector('[data-nav-chevron]');

      if (!toggle || !submenu) return;

      toggle.addEventListener('click', function () {
        var isHidden = submenu.classList.toggle('hidden');
        toggle.setAttribute('aria-expanded', isHidden ? 'false' : 'true');
        if (chevron) {
          chevron.classList.toggle('rotate-180', !isHidden);
        }
      });
    });
  }

  /**
   * Header dropdown menus (Notifications & Admin Profile).
   */
  function initDropdowns() {
    var dropdowns = document.querySelectorAll('[data-dropdown]');

    function closeAllDropdowns(exceptDropdown) {
      dropdowns.forEach(function (dropdown) {
        if (dropdown === exceptDropdown) return;
        var menu = dropdown.querySelector('[data-dropdown-menu]');
        var toggle = dropdown.querySelector('[data-dropdown-toggle]');
        if (menu) menu.classList.add('hidden');
        if (toggle) toggle.setAttribute('aria-expanded', 'false');
      });
    }

    dropdowns.forEach(function (dropdown) {
      var toggle = dropdown.querySelector('[data-dropdown-toggle]');
      var menu = dropdown.querySelector('[data-dropdown-menu]');
      if (!toggle || !menu) return;

      toggle.addEventListener('click', function (event) {
        event.stopPropagation();
        var willOpen = menu.classList.contains('hidden');
        closeAllDropdowns(dropdown);
        menu.classList.toggle('hidden', !willOpen);
        toggle.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
      });
    });

    document.addEventListener('click', function (event) {
      var targetDropdown = event.target.closest('[data-dropdown]');
      if (!targetDropdown) {
        closeAllDropdowns(null);
      }
    });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        closeAllDropdowns(null);
      }
    });
  }

  /**
   * Global Delete Confirmation Modal open/close handling.
   */
  function initDeleteModal() {
    var modal = document.getElementById('delete-confirm-modal');
    if (!modal) return;

    var overlay = document.getElementById('delete-modal-overlay');
    var targetLabel = document.getElementById('delete-modal-target');
    var form = document.getElementById('delete-modal-form');
    var closeButtons = modal.querySelectorAll('[data-modal-close="delete-confirm-modal"]');
    var triggers = document.querySelectorAll('[data-delete-trigger]');

    function openModal(recordName, actionUrl) {
      if (targetLabel) {
        targetLabel.textContent = recordName || 'this record';
      }
      if (form && actionUrl) {
        form.setAttribute('action', actionUrl);
      }
      modal.classList.remove('hidden');
      modal.classList.add('flex');
    }

    function closeModal() {
      modal.classList.add('hidden');
      modal.classList.remove('flex');
    }

    triggers.forEach(function (trigger) {
      trigger.addEventListener('click', function () {
        var name = trigger.getAttribute('data-delete-name');
        var url = trigger.getAttribute('data-delete-url');
        openModal(name, url);
      });
    });

    closeButtons.forEach(function (btn) {
      btn.addEventListener('click', closeModal);
    });

    if (overlay) {
      overlay.addEventListener('click', closeModal);
    }

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && !modal.classList.contains('hidden')) {
        closeModal();
      }
    });
  }

  /**
   * Dismissible Flash / System Alerts.
   */
  function initAlerts() {
    var closeButtons = document.querySelectorAll('[data-alert-close]');
    closeButtons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var alertEl = btn.closest('.alert-dismissible');
        if (!alertEl) return;
        alertEl.classList.add('is-dismissing');
        setTimeout(function () {
          alertEl.remove();
        }, 200);
      });
    });
  }

  /**
   * Ctrl+K / Cmd+K focuses the header search input.
   */
  function initSearchShortcut() {
    document.addEventListener('keydown', function (event) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        var headerSearch = document.querySelector('header input[type="search"]');
        if (headerSearch) {
          event.preventDefault();
          headerSearch.focus();
        }
      }
    });
  }

  /**
   * Initialize Dashboard Chart.js charts if present on the page.
   */
  function initDashboardCharts() {
    if (typeof Chart === 'undefined') return;

    Chart.defaults.font.family = "'Inter', sans-serif";
    Chart.defaults.color = '#64748b';

    // 1. Line Chart: Complaints Overview
    var overviewCtx = document.getElementById('complaintsOverviewChart');
    if (overviewCtx) {
      new Chart(overviewCtx, {
        type: 'line',
        data: {
          labels: ['Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
          datasets: [
            {
              label: 'Submitted',
              data: [44, 52, 68, 79, 64, 71, 50],
              borderColor: '#102a43',
              backgroundColor: 'rgba(16, 42, 67, 0.10)',
              borderWidth: 2.5,
              fill: true,
              tension: 0.35,
              pointRadius: 4,
              pointBackgroundColor: '#102a43'
            },
            {
              label: 'Resolved',
              data: [38, 45, 54, 61, 58, 63, 42],
              borderColor: '#10b981',
              backgroundColor: 'rgba(16, 185, 129, 0.06)',
              borderWidth: 2.5,
              fill: true,
              tension: 0.35,
              pointRadius: 4,
              pointBackgroundColor: '#10b981'
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: {
              position: 'top',
              align: 'end',
              labels: { usePointStyle: true, boxWidth: 8 }
            }
          },
          scales: {
            y: {
              beginAtZero: true,
              grid: { color: '#f1f5f9' },
              border: { display: false }
            },
            x: {
              grid: { display: false },
              border: { display: false }
            }
          }
        }
      });
    }

    // 2. Doughnut Chart: Complaints by Status
    var statusCtx = document.getElementById('complaintsStatusChart');
    if (statusCtx) {
      new Chart(statusCtx, {
        type: 'doughnut',
        data: {
          labels: ['Pending', 'In Progress', 'Resolved', 'Rejected'],
          datasets: [
            {
              data: [47, 92, 271, 18],
              backgroundColor: ['#d4af37', '#102a43', '#10b981', '#e11d48'],
              borderWidth: 2,
              borderColor: '#ffffff',
              hoverOffset: 6
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: '68%',
          plugins: {
            legend: { display: false }
          }
        }
      });
    }

    // 3. Bar Chart: Complaints by Category
    var categoryCtx = document.getElementById('complaintsCategoryChart');
    if (categoryCtx) {
      new Chart(categoryCtx, {
        type: 'bar',
        data: {
          labels: [
            'IT & Network',
            'Electrical & Utilities',
            'Hostel & Housing',
            'Finance & Billing',
            'Classroom AV',
            'Campus Security'
          ],
          datasets: [
            {
              label: 'Complaints',
              data: [128, 76, 94, 52, 46, 32],
              backgroundColor: '#102a43',
              borderRadius: 8,
              barPercentage: 0.55
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false }
          },
          scales: {
            y: {
              beginAtZero: true,
              grid: { color: '#f1f5f9' },
              border: { display: false }
            },
            x: {
              grid: { display: false },
              border: { display: false }
            }
          }
        }
      });
    }
  }
})();
