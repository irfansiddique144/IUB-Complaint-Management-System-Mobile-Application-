/**
 * IUB CMS - Admin Panel Frontend Interactions
 * Handles sidebar toggles, mobile drawer, dropdowns, modals, alerts, and Chart.js setup.
 */

(function () {
  'use strict';

  document.addEventListener('DOMContentLoaded', function () {
    initSidebar();
    initNavGroups();
    initDropdowns();
    initNotificationsFeed();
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

    /**
     * Refresh the notification badge and recent complaint alerts.
     */
    function initNotificationsFeed() {
      var feed = document.querySelector('[data-notifications-feed]');
      if (!feed || !window.fetch) return;

      var list = feed.querySelector('[data-notification-list]');
      var countBadge = feed.querySelector('[data-notification-count]');
      var summary = feed.querySelector('[data-notification-summary]');
      var markAllButton = feed.querySelector('[data-mark-all-notifications-read]');
      if (!list || !countBadge || !summary) return;

      function renderNotifications(data) {
        var unreadCount = data.unread_count || 0;
        countBadge.textContent = unreadCount > 99 ? '99+' : String(unreadCount);
        countBadge.classList.toggle('hidden', unreadCount === 0);
        countBadge.classList.toggle('flex', unreadCount > 0);
        summary.textContent = unreadCount + ' unread notification' + (unreadCount === 1 ? '' : 's');
        if (markAllButton) markAllButton.disabled = unreadCount === 0;

        list.replaceChildren();
        if (!data.notifications.length) {
          var emptyMessage = document.createElement('p');
          emptyMessage.className = 'px-4 py-6 text-center text-xs text-slate-500';
          emptyMessage.textContent = 'No notifications yet.';
          list.appendChild(emptyMessage);
          return;
        }

        data.notifications.forEach(function (notification) {
          var link = document.createElement('a');
          link.href = notification.url;
          link.className = 'flex items-start gap-3 px-4 py-3 transition-colors hover:bg-slate-50';
          if (!notification.is_read) link.classList.add('bg-indigo-50/50');

          var icon = document.createElement('span');
          icon.className = 'mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-indigo-600';
          var bell = document.createElement('i');
          bell.className = 'fa-regular fa-bell text-xs';
          icon.appendChild(bell);

          var content = document.createElement('div');
          content.className = 'min-w-0 flex-1';
          var title = document.createElement('p');
          title.className = 'text-xs font-semibold text-slate-900';
          title.textContent = 'New Complaint Submitted';
          var message = document.createElement('p');
          message.className = 'mt-0.5 truncate text-xs text-slate-600';
          message.textContent = notification.message;
          var time = document.createElement('p');
          time.className = 'mt-1 text-[11px] text-slate-400';
          time.textContent = notification.time_ago;
          content.appendChild(title);
          content.appendChild(message);
          content.appendChild(time);
          link.appendChild(icon);
          link.appendChild(content);
          list.appendChild(link);
        });
      }

      function refreshNotifications() {
        window.fetch(feed.getAttribute('data-feed-url'), {
          credentials: 'same-origin',
          headers: {'X-Requested-With': 'XMLHttpRequest'}
        })
          .then(function (response) {
            if (!response.ok) throw new Error('Notification refresh failed with status ' + response.status);
            return response.json();
          })
          .then(renderNotifications)
          .catch(function (error) {
            console.error('Unable to refresh admin notifications.', error);
          });
      }

      window.setInterval(refreshNotifications, 15000);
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
    var chartDataElement = document.getElementById('dashboard-chart-data');
    if (!chartDataElement) return;
    var chartData = JSON.parse(chartDataElement.textContent);

    Chart.defaults.font.family = "'Inter', sans-serif";
    Chart.defaults.color = '#64748b';

    // 1. Line Chart: Complaints Overview
    var overviewCtx = document.getElementById('complaintsOverviewChart');
    if (overviewCtx) {
      new Chart(overviewCtx, {
        type: 'line',
        data: {
          labels: chartData.monthly_labels,
          datasets: [
            {
              label: 'Submitted',
              data: chartData.submitted_values,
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
              data: chartData.resolved_values,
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
      var hasStatusData = chartData.status_values.some(function (value) {
        return value > 0;
      });
      new Chart(statusCtx, {
        type: 'doughnut',
        data: {
          labels: hasStatusData ? chartData.status_labels : ['No complaints'],
          datasets: [
            {
              data: hasStatusData ? chartData.status_values : [1],
              backgroundColor: hasStatusData
                ? ['#d4af37', '#102a43', '#10b981', '#e11d48']
                : ['#e2e8f0'],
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
          labels: chartData.category_labels,
          datasets: [
            {
              label: 'Complaints',
              data: chartData.category_values,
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
